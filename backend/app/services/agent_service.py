import re
import hashlib
from datetime import date
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import Runnable

from app.core.config import settings


# ---------------------------------------------------------------------------
# LLM singleton — one instance, reused across all requests
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0.3,
    )


# ---------------------------------------------------------------------------
# Prompts — defined once at module level, never recreated
# ---------------------------------------------------------------------------

_categorizer_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a legal classification expert in India. Return ONLY valid JSON.
Choose category from: employment, rental, consumer, banking, property, family, medical, cyber, other.
{{
  "category": "<single lowercase word>",
  "category_reason": "<one sentence>",
  "notice_type": "<snake_case e.g. salary_non_payment>",
  "confidence": 0.95
}}"""),
    ("human", "{issue}"),
])

_rights_prompt = ChatPromptTemplate.from_messages([
    ("system", """Legal rights advisor India. Category: {category}
Return ONLY valid JSON:
{{
  "rights_explanation": ["Right 1", "Right 2", "Right 3"]
}}"""),
    ("human", "{issue}"),
])

_notice_prompt = ChatPromptTemplate.from_messages([
    ("system", """Legal notice drafter India. Use ONLY given details. No date line. No signature.
Category:{category} Sender:{sender_name},{sender_address},Ph:{sender_phone},Em:{sender_email}
Receiver:{receiver_name},{receiver_address} Location:{city},{state}
Body structure:
To,
{{receiver_name}}
{{receiver_address}}

Subject: <subject>

Dear Sir/Madam,
<formal body>

Return ONLY valid JSON:
{{
  "notice": {{
    "subject": "<subject>",
    "body": "<body as above>",
    "demands": ["demand 1"],
    "deadline_days": 15,
    "legal_references": ["Act name"]
  }}
}}"""),
    ("human", "{issue}"),
])

_next_steps_prompt = ChatPromptTemplate.from_messages([
    ("system", """Legal action advisor India. Category:{category} Location:{city},{state}
Return ONLY valid JSON:
{{
  "next_steps": {{
    "authority": "<authority>",
    "location": "<address>",
    "expected_timeline": "<timeline>",
    "procedure": ["step 1", "step 2"],
    "documents_required": ["doc 1", "doc 2"]
  }}
}}"""),
    ("human", "{issue}"),
])


# ---------------------------------------------------------------------------
# Chains — built once, reused across all requests
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def _categorizer() -> Runnable:
    return _categorizer_prompt | get_llm() | JsonOutputParser()

@lru_cache(maxsize=1)
def _rights_explainer() -> Runnable:
    return _rights_prompt | get_llm() | JsonOutputParser()

@lru_cache(maxsize=1)
def _notice_generator() -> Runnable:
    return _notice_prompt | get_llm() | JsonOutputParser()

@lru_cache(maxsize=1)
def _next_steps_advisor() -> Runnable:
    return _next_steps_prompt | get_llm() | JsonOutputParser()


# ---------------------------------------------------------------------------
# Simple in-process result cache — skips API calls for identical inputs
# ---------------------------------------------------------------------------

_result_cache: dict[str, dict] = {}
_CACHE_MAX_SIZE = 128


def _cache_key(issue: str, city: str, state: str) -> str:
    raw = f"{issue.strip().lower()}|{city.lower()}|{state.lower()}"
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Public pipeline — 4 sequential calls, all chains cached
# ---------------------------------------------------------------------------

async def run_legal_pipeline(
    issue: str,
    sender_name: str,
    sender_address: str,
    sender_phone: str,
    sender_email: str,
    receiver_name: str,
    receiver_address: str,
    city: str,
    state: str,
) -> dict:
    ck = _cache_key(issue, city, state)
    if ck in _result_cache:
        cached = _result_cache[ck]
        return _apply_sender_to_cached(
            cached, sender_name, receiver_name, city, state
        )

    # Call 1 — categorize
    cat: dict = await _categorizer().ainvoke({"issue": issue})
    category: str = cat.get("category", "other")

    # Calls 2, 3, 4 — rights, notice, next steps all use category from call 1
    # Run 2 & 4 concurrently since they don't depend on each other,
    # notice (3) needs category too but is independent of rights/next_steps
    import asyncio
    rights_task = asyncio.create_task(
        _rights_explainer().ainvoke({"issue": issue, "category": category})
    )
    notice_task = asyncio.create_task(
        _notice_generator().ainvoke({
            "issue": issue, "category": category,
            "sender_name": sender_name, "sender_address": sender_address,
            "sender_phone": sender_phone, "sender_email": sender_email,
            "receiver_name": receiver_name, "receiver_address": receiver_address,
            "city": city, "state": state,
        })
    )
    steps_task = asyncio.create_task(
        _next_steps_advisor().ainvoke({
            "issue": issue, "category": category, "city": city, "state": state,
        })
    )

    rights, notice_raw, steps = await asyncio.gather(
        rights_task, notice_task, steps_task
    )

    notice: dict = notice_raw.get("notice", {})
    today = date.today().isoformat()
    notice["date"] = today
    if notice.get("body"):
        body = re.sub(r"(?im)^date\s*:\s*.+$\n?", "", notice["body"])
        notice["body"] = (
            "Date: " + today + "\n\n"
            + body.lstrip().rstrip()
            + "\n\nYours faithfully,\n" + sender_name
        )

    output = {
        "category": category,
        "category_reason": cat.get("category_reason", ""),
        "notice_type": cat.get("notice_type", "general_notice"),
        "confidence": cat.get("confidence", 0.8),
        "rights_explanation": rights.get("rights_explanation", []),
        "notice": notice,
        "next_steps": steps.get("next_steps", {}),
        "jurisdiction": {"city": city, "state": state},
    }

    # Cache result — evict oldest entry if full
    if len(_result_cache) >= _CACHE_MAX_SIZE:
        del _result_cache[next(iter(_result_cache))]
    _result_cache[ck] = output

    return output


def _apply_sender_to_cached(
    cached: dict,
    sender_name: str,
    receiver_name: str,
    city: str,
    state: str,
) -> dict:
    """Return a deep copy of cached result with fresh date and sender name."""
    import copy
    result = copy.deepcopy(cached)
    notice = result.get("notice", {})
    today = date.today().isoformat()
    notice["date"] = today
    if notice.get("body"):
        body = re.sub(r"(?im)^date\s*:\s*.+$\n?", "", notice["body"])
        body = re.sub(r"\nYours faithfully,\n.+$", "", body, flags=re.DOTALL)
        notice["body"] = (
            "Date: " + today + "\n\n"
            + body.lstrip().rstrip()
            + "\n\nYours faithfully,\n" + sender_name
        )
    result["jurisdiction"] = {"city": city, "state": state}
    return result

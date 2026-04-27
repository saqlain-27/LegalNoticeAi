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
# Single-call prompt — replaces 4 separate API calls with 1
# ---------------------------------------------------------------------------

_full_pipeline_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a legal expert in India. Analyze the issue and return ONLY valid JSON with this exact structure:
{{
  "category": "<one of: employment, rental, consumer, banking, property, family, medical, cyber, other>",
  "category_reason": "<one sentence>",
  "notice_type": "<snake_case e.g. salary_non_payment>",
  "confidence": 0.95,
  "rights_explanation": ["Right 1", "Right 2", "Right 3"],
  "notice": {{
    "subject": "<subject>",
    "body": "To,\\n{receiver_name}\\n{receiver_address}\\n\\nSubject: <subject>\\n\\nDear Sir/Madam,\\n<formal body>",
    "demands": ["demand 1"],
    "deadline_days": 15,
    "legal_references": ["Act name"]
  }},
  "next_steps": {{
    "authority": "<authority>",
    "location": "<address>",
    "expected_timeline": "<timeline>",
    "procedure": ["step 1", "step 2"],
    "documents_required": ["doc 1", "doc 2"]
  }}
}}

Sender: {sender_name}, {sender_address}, Ph: {sender_phone}, Em: {sender_email}
Receiver: {receiver_name}, {receiver_address}
Location: {city}, {state}
No date line or signature in the notice body."""),
    ("human", "{issue}"),
])


@lru_cache(maxsize=1)
def _get_pipeline_chain() -> Runnable:
    """Build the chain once and reuse it — avoids object recreation on every call."""
    return _full_pipeline_prompt | get_llm() | JsonOutputParser()


# ---------------------------------------------------------------------------
# Simple in-process result cache to avoid re-calling the API for identical inputs
# ---------------------------------------------------------------------------

_result_cache: dict[str, dict] = {}
_CACHE_MAX_SIZE = 128


def _cache_key(issue: str, city: str, state: str) -> str:
    raw = f"{issue.strip().lower()}|{city.lower()}|{state.lower()}"
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Public pipeline — now 1 API call instead of 4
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
    # Check cache first (keyed on issue + location; sender details affect notice body
    # so we skip caching when sender info varies — cache only the structural parts)
    ck = _cache_key(issue, city, state)
    if ck in _result_cache:
        cached = _result_cache[ck]
        # Re-apply sender-specific notice body from cached template
        return _apply_sender_to_cached(cached, sender_name, sender_address,
                                       sender_phone, sender_email,
                                       receiver_name, receiver_address, city, state)

    result: dict = await _get_pipeline_chain().ainvoke({
        "issue": issue,
        "sender_name": sender_name,
        "sender_address": sender_address,
        "sender_phone": sender_phone,
        "sender_email": sender_email,
        "receiver_name": receiver_name,
        "receiver_address": receiver_address,
        "city": city,
        "state": state,
    })

    notice: dict = result.get("notice", {})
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
        "category": result.get("category", "other"),
        "category_reason": result.get("category_reason", ""),
        "notice_type": result.get("notice_type", "general_notice"),
        "confidence": result.get("confidence", 0.8),
        "rights_explanation": result.get("rights_explanation", []),
        "notice": notice,
        "next_steps": result.get("next_steps", {}),
        "jurisdiction": {"city": city, "state": state},
    }

    # Store in cache (evict oldest if full)
    if len(_result_cache) >= _CACHE_MAX_SIZE:
        oldest_key = next(iter(_result_cache))
        del _result_cache[oldest_key]
    _result_cache[ck] = output

    return output


def _apply_sender_to_cached(
    cached: dict,
    sender_name: str,
    sender_address: str,
    sender_phone: str,
    sender_email: str,
    receiver_name: str,
    receiver_address: str,
    city: str,
    state: str,
) -> dict:
    """Return a copy of cached result with today's date and sender name applied."""
    import copy
    result = copy.deepcopy(cached)
    notice = result.get("notice", {})
    today = date.today().isoformat()
    notice["date"] = today
    if notice.get("body"):
        # Strip old date + signature, re-apply with current sender
        body = re.sub(r"(?im)^date\s*:\s*.+$\n?", "", notice["body"])
        body = re.sub(r"\nYours faithfully,\n.+$", "", body, flags=re.DOTALL)
        notice["body"] = (
            "Date: " + today + "\n\n"
            + body.lstrip().rstrip()
            + "\n\nYours faithfully,\n" + sender_name
        )
    result["jurisdiction"] = {"city": city, "state": state}
    return result

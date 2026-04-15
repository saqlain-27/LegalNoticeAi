import re
from datetime import date
from functools import lru_cache

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from langchain_core.runnables import Runnable

from app.core.config import settings


@lru_cache(maxsize=1)
def get_llm() -> ChatGoogleGenerativeAI:
    return ChatGoogleGenerativeAI(
        model=settings.GEMINI_MODEL,
        google_api_key=settings.GOOGLE_API_KEY,
        temperature=0.3,
    )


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
{receiver_name}
{receiver_address}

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


def _categorizer() -> Runnable:
    return _categorizer_prompt | get_llm() | JsonOutputParser()

def _rights_explainer() -> Runnable:
    return _rights_prompt | get_llm() | JsonOutputParser()

def _notice_generator() -> Runnable:
    return _notice_prompt | get_llm() | JsonOutputParser()

def _next_steps_advisor() -> Runnable:
    return _next_steps_prompt | get_llm() | JsonOutputParser()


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
    cat: dict = await _categorizer().ainvoke({"issue": issue})
    category: str = cat.get("category", "other")

    rights: dict = await _rights_explainer().ainvoke({"issue": issue, "category": category})

    notice_raw: dict = await _notice_generator().ainvoke({
        "issue": issue, "category": category,
        "sender_name": sender_name, "sender_address": sender_address,
        "sender_phone": sender_phone, "sender_email": sender_email,
        "receiver_name": receiver_name, "receiver_address": receiver_address,
        "city": city, "state": state,
    })
    notice: dict = notice_raw.get("notice", {})

    today = date.today().isoformat()
    notice["date"] = today
    if notice.get("body"):
        body = re.sub(r"(?im)^date\s*:\s*.+$\n?", "", notice["body"])
        notice["body"] = "Date: " + today + "\n\n" + body.lstrip().rstrip() + "\n\nYours faithfully,\n" + sender_name

    steps: dict = await _next_steps_advisor().ainvoke({
        "issue": issue, "category": category, "city": city, "state": state,
    })

    return {
        "category": category,
        "category_reason": cat.get("category_reason", ""),
        "notice_type": cat.get("notice_type", "general_notice"),
        "confidence": cat.get("confidence", 0.8),
        "rights_explanation": rights.get("rights_explanation", []),
        "notice": notice,
        "next_steps": steps.get("next_steps", {}),
        "jurisdiction": {"city": city, "state": state},
    }

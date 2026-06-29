"""Parse raw CV text into a structured ResumeSchema using ChatGroq.

Uses LangChain's `with_structured_output`, so the model returns a validated
`ResumeSchema` directly — no manual JSON parsing.
"""

from fastapi import HTTPException

from app.core.llm import get_chat
from app.cv.schemas.cv import ResumeSchema


SYSTEM_PROMPT = (
    "You are an expert ATS resume parser. Extract structured information from the "
    "resume into the required schema. Leave unknown fields null or as empty lists. "
    "Do not invent information that is not present in the resume."
)


async def extract_resume_with_llm(raw_text: str) -> ResumeSchema:
    model = get_chat().with_structured_output(ResumeSchema)
    try:
        parsed: ResumeSchema = await model.ainvoke(
            [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Resume:\n{raw_text}"},
            ]
        )
    except Exception as e:
        raise HTTPException(
            status_code=502,
            detail=f"LLM resume extraction failed: {e}",
        )

    parsed.raw_text = raw_text
    return parsed

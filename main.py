import json

import os

from pathlib import Path

from typing import Literal



from dotenv import load_dotenv

from fastapi import FastAPI, HTTPException

from fastapi.responses import FileResponse

from openai import OpenAI

from pydantic import BaseModel, Field



ROOT_DIR = Path(__file__).parent

load_dotenv(ROOT_DIR / ".env")



app = FastAPI(title="TCM Triage Agent")

PROMPT_PATH = ROOT_DIR / "prompts" / "case_prompt.txt"

INDEX_PATH = ROOT_DIR / "index.html"





class ChatMessage(BaseModel):

    role: Literal["user", "assistant"]

    content: str





class AnalyzeRequest(BaseModel):

    case_text: str = ""

    messages: list[ChatMessage] = Field(default_factory=list)





def get_client() -> OpenAI:

    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:

        raise HTTPException(status_code=500, detail="DEEPSEEK_API_KEY is not configured")

    return OpenAI(api_key=api_key, base_url="https://api.deepseek.com")





def load_system_prompt() -> str:

    if not PROMPT_PATH.exists():

        raise HTTPException(status_code=500, detail="System prompt file not found")

    return PROMPT_PATH.read_text(encoding="utf-8")





def is_chinese_input(text: str) -> bool:

    chars = [char for char in text if not char.isspace()]

    if not chars:

        return False



    cjk_count = sum(

        1

        for char in chars

        if "\u4e00" <= char <= "\u9fff" or "\u3400" <= char <= "\u4dbf"

    )

    return cjk_count / len(chars) >= 0.2





def resolve_messages(request: AnalyzeRequest) -> list[ChatMessage]:

    if request.messages:

        messages = [message for message in request.messages if message.content.strip()]

        if not messages:

            raise HTTPException(status_code=400, detail="messages cannot be empty")

        if messages[-1].role != "user":

            raise HTTPException(status_code=400, detail="the last message must be from the user")

        return messages



    case_text = request.case_text.strip()

    if not case_text:

        raise HTTPException(status_code=400, detail="case_text cannot be empty")

    return [ChatMessage(role="user", content=case_text)]





def conversation_text(messages: list[ChatMessage]) -> str:

    return "\n".join(message.content for message in messages if message.role == "user")





def append_language_instruction(messages: list[ChatMessage]) -> list[ChatMessage]:

    if not is_chinese_input(conversation_text(messages)):

        return messages



    language_note = ChatMessage(

        role="user",

        content=(

            "请用简体中文填写 JSON 中的 symptom_summary、red_flags、suggested_department、symptom_relief_suggestions、guidance、next_steps、disclaimer。"

            "recommended_system 只能填 tcm 或 wm；urgency_level 只能填 routine、soon、urgent 或 emergency；status 必须为 complete。"

        ),

    )

    return [*messages, language_note]





def normalize_recommended_system(value: object) -> str:

    if not isinstance(value, str):

        raise HTTPException(status_code=502, detail="recommended_system must be a string")



    normalized = value.strip().lower()

    aliases = {

        "tcm": "tcm",

        "traditional chinese medicine": "tcm",

        "wm": "wm",

        "western medicine": "wm",

    }

    if normalized in aliases:

        return aliases[normalized]



    if normalized in {"either", "both"}:

        raise HTTPException(

            status_code=502,

            detail='recommended_system must be "tcm" or "wm", not "either" or "both"',

        )



    raise HTTPException(

        status_code=502,

        detail='recommended_system must be exactly "tcm" or "wm"',

    )





def validate_result(result: dict) -> dict:

    status = result.get("status")

    if status == "needs_clarification":

        raise HTTPException(

            status_code=502,

            detail="Follow-up questions are disabled. The agent must return complete triage advice.",

        )

    if status != "complete":

        raise HTTPException(

            status_code=502,

            detail='AI response must include status "complete"',

        )



    required_fields = [

        "urgency_level",

        "red_flags",

        "symptom_summary",

        "recommended_system",

        "suggested_department",

        "symptom_relief_suggestions",

        "guidance",

        "next_steps",

        "disclaimer",

    ]

    missing = [field for field in required_fields if field not in result]

    if missing:

        raise HTTPException(

            status_code=502,

            detail=f"Complete analysis is missing fields: {', '.join(missing)}",

        )



    if not isinstance(result.get("red_flags"), list):

        raise HTTPException(status_code=502, detail="red_flags must be an array")

    relief_suggestions = result.get("symptom_relief_suggestions")
    if not isinstance(relief_suggestions, list):
        raise HTTPException(status_code=502, detail="symptom_relief_suggestions must be an array")
    cleaned_relief = [str(item).strip() for item in relief_suggestions if str(item).strip()]
    if not cleaned_relief:
        raise HTTPException(status_code=502, detail="symptom_relief_suggestions cannot be empty")
    result["symptom_relief_suggestions"] = cleaned_relief



    result["recommended_system"] = normalize_recommended_system(result["recommended_system"])

    return result





@app.get("/")

def read_index():

    return FileResponse(INDEX_PATH)





@app.post("/analyze")

def analyze(request: AnalyzeRequest):

    messages = resolve_messages(request)

    client = get_client()

    system_prompt = load_system_prompt()

    chat_messages = append_language_instruction(messages)



    try:

        response = client.chat.completions.create(

            model="deepseek-chat",

            messages=[

                {"role": "system", "content": system_prompt},

                *[message.model_dump() for message in chat_messages],

            ],

            response_format={"type": "json_object"},

        )

    except Exception as exc:

        raise HTTPException(status_code=502, detail=f"AI request failed: {exc}") from exc



    content = response.choices[0].message.content

    if not content:

        raise HTTPException(status_code=502, detail="AI returned an empty response")



    try:

        result = json.loads(content)

    except json.JSONDecodeError as exc:

        raise HTTPException(status_code=502, detail="AI response was not valid JSON") from exc



    if not isinstance(result, dict):

        raise HTTPException(status_code=502, detail="AI response must be a JSON object")



    result = validate_result(result)

    result["response_language"] = "zh" if is_chinese_input(conversation_text(messages)) else "en"

    return result



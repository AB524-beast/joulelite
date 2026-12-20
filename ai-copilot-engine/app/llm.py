import os
from openai import OpenAI

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"

def get_llm_client() -> tuple[OpenAI, str]:
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("Missing GEMINI_API_KEY in .env")
    base_url = os.getenv("OPENAI_BASE_URL") or GEMINI_BASE_URL
    model = os.getenv("LLM_MODEL") or "gemini-3.5-flash-lite"
    client = OpenAI(api_key=api_key, base_url=base_url)
    return client, model

from langchain_google_genai import ChatGoogleGenerativeAI
from core.config import MODEL_NAME

def get_llm():
    return ChatGoogleGenerativeAI(
        model=MODEL_NAME,
        temperature=0
    )
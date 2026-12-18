
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv

load_dotenv()

def pick_llm(level: str):
    """
    Picks the appropriate Gemini LLM based on the level.

    Args:
        level (str): "low", "medium", or "high".

    Returns:
        ChatGoogleGenerativeAI: The LLM instance to be used.
    """

    if level.lower() == "low":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.1-flash-lite",
            temperature=0
        )

    elif level.lower() == "medium":
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.5-flash",
            temperature=0
        )

    elif level.lower() == "high":
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-pro",
            temperature=0
        )

    else:
        raise ValueError(f"Unsupported level: {level}")

    return llm


if __name__ == "__main__":
    llm_obj = pick_llm("low")
    print(llm_obj.invoke("What is the capital of France?"))

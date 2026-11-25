import ollama
from src.config import MODEL_NAME


def ask_llm(system_prompt, user_message, json_mode=False):
    response = ollama.chat(
        model=MODEL_NAME,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        format="json" if json_mode else None,
        options={"temperature": 0},
    )
    return response["message"]["content"]
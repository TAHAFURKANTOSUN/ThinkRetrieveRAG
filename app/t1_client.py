import os
import re
import requests

from dotenv import load_dotenv


load_dotenv()


T1_API_URL = os.getenv("T1_API_URL")
T1_API_KEY = os.getenv("T1_API_KEY", "")

T1_MODEL = os.getenv(
    "T1_MODEL",
    "Trendyol/Trendyol-LLM-8B-T1"
)


def clean_response(text: str) -> str:

    text = re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.DOTALL
    )

    return text.strip()


def chat_with_t1(
    messages,
    temperature=0.2,
    max_tokens=1024
):

    url = (
        T1_API_URL.rstrip("/")
        + "/v1/chat/completions"
    )


    headers = {
        "Content-Type":
            "application/json"
    }


    if T1_API_KEY:

        headers[
            "Authorization"
        ] = f"Bearer {T1_API_KEY}"


    payload = {

        "model":
            T1_MODEL,

        "messages":
            messages,

        "temperature":
            temperature,

        "max_tokens":
            max_tokens

    }


    response = requests.post(

        url,

        headers=headers,

        json=payload,

        timeout=180

    )


    response.raise_for_status()


    data = response.json()


    try:

        content = (
            data["choices"][0]
            ["message"]["content"]
        )

    except (
        KeyError,
        IndexError,
        TypeError
    ) as exc:

        raise RuntimeError(
            f"T1 beklenmeyen response: {data}"
        ) from exc


    content = clean_response(
        content
    )


    return {

        "content":
            content,

        "raw":
            data

    }
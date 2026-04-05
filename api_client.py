import httpx
from config import API_URL


HEADERS = {
    "Content-Type": "application/json",
    "Accept": "text/event-stream",
    "User-Agent": "Mozilla/5.0",
}


async def ask_manifesto(prompt: str, lang: str) -> str:
    payload = {"prompt": prompt, "isCachedPrompt": False, "lang": lang}
    chunks = []
    async with httpx.AsyncClient(timeout=60) as client:
        async with client.stream("POST", API_URL, json=payload, headers=HEADERS) as response:
            if response.status_code != 200:
                await response.aread()
                response.raise_for_status()
            async for chunk in response.aiter_text():
                if chunk:
                    chunks.append(chunk)
    return "".join(chunks)

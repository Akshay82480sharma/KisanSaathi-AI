import os
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("GNANI_API_KEY", "").strip()
URL = os.getenv("GNANI_STT_URL", "https://api.vachana.ai/stt/v3").strip()
MODEL = os.getenv("GNANI_STT_MODEL", "prisma-v2.5").strip()
LANGUAGE = os.getenv("DEFAULT_LANGUAGE", "hi-IN").strip()
AUDIO_PATH = Path(__file__).with_name("test_audio.wav")


def main() -> None:
    if not API_KEY or API_KEY == "YOUR_API_KEY_ID_HERE":
        raise RuntimeError(
            "GNANI_API_KEY is not configured. Add your API key ID to backend/.env locally."
        )
    if not AUDIO_PATH.is_file():
        raise FileNotFoundError(
            f"Add a real Hindi audio sample at {AUDIO_PATH} before running this test."
        )

    with AUDIO_PATH.open("rb") as audio:
        response = requests.post(
            URL,
            headers={"X-API-Key-ID": API_KEY},
            files={"audio_file": (AUDIO_PATH.name, audio, "audio/wav")},
            data={"language_code": LANGUAGE},
            timeout=60,
        )

    response.raise_for_status()
    result = response.json()

    print("--- GNANI PRISMA RESULT ---")
    print("Success:", result.get("success"))
    print("Transcript:", result.get("transcript"))
    print("Model:", result.get("model", MODEL))


if __name__ == "__main__":
    main()
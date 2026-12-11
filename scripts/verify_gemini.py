from __future__ import annotations

import os
import sys


def main() -> int:
    api_key = os.getenv("ECHO_GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: ECHO_GEMINI_API_KEY is not available to this workflow.")
        return 2

    try:
        from google import genai
    except ImportError:
        print("ERROR: google-genai is not installed.")
        return 3

    model = os.getenv("ECHO_GEMINI_MODEL", "gemini-2.5-flash")
    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents="Reply with exactly the single word ECHO_OK.",
        )
        answer = (response.text or "").strip()
        if "ECHO_OK" not in answer:
            print("ERROR: Gemini responded, but the verification phrase was not returned.")
            return 4
    except Exception as exc:
        # Never print the key or request headers.
        print(f"ERROR: Gemini authentication or model request failed: {type(exc).__name__}: {exc}")
        return 5

    print(f"SUCCESS: Gemini API key authenticated and model '{model}' responded.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

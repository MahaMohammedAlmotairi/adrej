"""One-off check that the OpenAI API key works.

Run from the backend/ folder with the venv active:
    python -m scripts.test_openai
"""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv
import openai
from openai import OpenAI

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
MODEL = "gpt-6.1-sol"

# Price per 1M tokens for MODEL (standard tier), used only for the cost printout.
INPUT_PRICE = 0.10
OUTPUT_PRICE = 0.50


def main() -> None:
    load_dotenv(ENV_PATH)
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        sys.exit(f"OPENAI_API_KEY not found. Check that {ENV_PATH} exists and contains it.")

    client = OpenAI(api_key=api_key)

    try:
        response = client.responses.create(
            model=MODEL,
            input=(
                "In one sentence: what does the Saudi Capital Market Authority (CMA) "
                "regulate?"
            ),
        )
    except openai.AuthenticationError:
        sys.exit("The API key was rejected. Copy it again into .env (no spaces, no quotes).")
    except openai.RateLimitError as exc:
        sys.exit(f"Rate limit or no credit left. Check Billing on platform.openai.com.\n{exc}")
    except openai.NotFoundError:
        sys.exit(f"Model '{MODEL}' was not found. The model name may have changed.")
    except openai.APIConnectionError:
        sys.exit("Could not reach OpenAI. Check your internet connection.")

    usage = response.usage
    cost = (usage.input_tokens * INPUT_PRICE + usage.output_tokens * OUTPUT_PRICE) / 1_000_000

    print("Model answer:")
    print(response.output_text)
    print()
    print(f"Tokens: {usage.input_tokens} in, {usage.output_tokens} out")
    print(f"Approximate cost: ${cost:.6f}")


if __name__ == "__main__":
    main()
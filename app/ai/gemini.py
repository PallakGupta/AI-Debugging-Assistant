import time
import logging

from google import genai
from google.genai import errors

from app.core.config import settings


logger = logging.getLogger(__name__)

client = genai.Client(
    api_key=settings.GEMINI_API_KEY
)


def analyze_text(prompt: str) -> str:

    max_attempts = 3

    for attempt in range(max_attempts):
        try:
            response = client.models.generate_content(
                model=settings.GEMINI_MODEL,
                contents=prompt,
            )

            if response.text:
                return response.text

            raise ValueError(
                "Gemini returned an empty response."
            )

        except errors.ServerError as exc:

            if exc.code != 503:
                raise

            if attempt == max_attempts - 1:
                raise ValueError(
                    "Gemini is temporarily unavailable. "
                    "Please try again later."
                ) from exc

            wait_time = 2 ** (attempt + 1)

            logger.warning(
                "Gemini unavailable. Retrying in %s seconds.",
                wait_time,
            )

            time.sleep(wait_time)
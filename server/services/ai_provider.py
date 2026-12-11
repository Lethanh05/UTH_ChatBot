"""Bounded calls to a single configured model provider."""

from collections import deque
from dataclasses import dataclass
from threading import BoundedSemaphore, Lock
import time

import httpx

from server.config import settings


GEMINI_MODEL = "gemini-3.1-flash-lite"


class AIUnavailable(Exception):
    pass


@dataclass(frozen=True)
class ModelReply:
    text: str
    calls: tuple = ()


class RequestBudget:
    def __init__(self):
        self.attempts = deque()
        self.lock = Lock()
        self.cooldown_until = 0.0

    def reserve(self, minute_limit, day_limit):
        with self.lock:
            now = time.monotonic()
            while self.attempts and self.attempts[0] <= now - 86400:
                self.attempts.popleft()
            if now < self.cooldown_until or len(self.attempts) >= day_limit:
                raise AIUnavailable("rate_limit")
            if sum(attempt > now - 60 for attempt in self.attempts) >= minute_limit:
                raise AIUnavailable("rate_limit")
            self.attempts.append(now)

    def postpone(self, retry_after):
        with self.lock:
            delay = min(86400, int(retry_after)) if retry_after.isascii() and retry_after.isdecimal() and len(retry_after) < 9 else 60
            self.cooldown_until = max(self.cooldown_until, time.monotonic() + delay)


budget = RequestBudget()
workers = BoundedSemaphore(2)


def _request_body(prompt, tool, json_mode):
    if settings.ai_provider == "gemini" and settings.gemini_api_key and settings.gemini_free_tier_confirmed:
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"maxOutputTokens": settings.ai_max_output_tokens}}
        if tool:
            declaration = {"name": tool["name"], "description": tool["description"],
                           "parametersJsonSchema": tool["parameters"]}
            body["tools"] = [{"functionDeclarations": [declaration]}]
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
        return url, {"x-goog-api-key": settings.gemini_api_key}, body

    raise AIUnavailable("disabled")


def _parse_reply(payload):
    parts = payload["candidates"][0]["content"]["parts"]
    public_parts = [part for part in parts if not part.get("thought")]
    return ModelReply("".join(part.get("text", "") for part in public_parts).strip(),
                      tuple(part["functionCall"] for part in public_parts if "functionCall" in part))


def ask_model(prompt, *, tool=None, json_mode=False):
    if len(prompt) > settings.ai_max_input_chars:
        raise AIUnavailable("input_limit")
    url, headers, body = _request_body(prompt, tool, json_mode)
    if not workers.acquire(blocking=False):
        raise AIUnavailable("rate_limit")
    try:
        with httpx.Client(timeout=httpx.Timeout(20, connect=4), trust_env=False) as client:
            for attempt in range(settings.ai_retries + 1):
                budget.reserve(settings.ai_requests_per_minute, settings.ai_requests_per_day)
                try:
                    response = client.post(url, headers=headers, json=body)
                    response.raise_for_status()
                    reply = _parse_reply(response.json())
                    if not reply.text and not reply.calls:
                        raise ValueError("Empty model reply")
                    return reply
                except httpx.HTTPStatusError as error:
                    status = error.response.status_code
                    if status == 429:
                        budget.postpone(error.response.headers.get("Retry-After", ""))
                        raise AIUnavailable("rate_limit") from None
                    if status not in (502, 503, 504) or attempt == settings.ai_retries:
                        raise AIUnavailable("unavailable") from None
                except (httpx.ConnectError, httpx.ConnectTimeout):
                    if attempt == settings.ai_retries:
                        raise AIUnavailable("unavailable") from None
                except (httpx.HTTPError, KeyError, IndexError, AttributeError, TypeError, ValueError):
                    raise AIUnavailable("unavailable") from None
    finally:
        workers.release()

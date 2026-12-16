import json
import logging
from collections.abc import AsyncGenerator
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMClient:
    """Configurable LLM API client supporting OpenAI-compatible, Anthropic, and Gemini providers."""

    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def is_configured(self) -> bool:
        return bool(
            self.settings.LLM_API_KEY.strip()
            and self.settings.LLM_PROVIDER.lower() != "extractive_fallback"
        )

    async def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> Optional[str]:
        """Generate a completion using the configured provider, or return None if unconfigured."""
        if not self.is_configured:
            return None

        provider = self.settings.LLM_PROVIDER.lower()
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                if provider in {"openai", "openai_compatible"}:
                    base_url = (self.settings.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
                    resp = await client.post(
                        f"{base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.settings.LLM_API_KEY}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self.settings.LLM_MODEL,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return data["choices"][0]["message"]["content"].strip()

                if provider == "anthropic":
                    base_url = (self.settings.LLM_BASE_URL or "https://api.anthropic.com/v1").rstrip("/")
                    resp = await client.post(
                        f"{base_url}/messages",
                        headers={
                            "x-api-key": self.settings.LLM_API_KEY,
                            "anthropic-version": "2023-06-01",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self.settings.LLM_MODEL or "claude-3-5-sonnet-latest",
                            "max_tokens": max_tokens,
                            "temperature": temperature,
                            "system": system_prompt,
                            "messages": [{"role": "user", "content": user_prompt}],
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    parts = [b.get("text", "") for b in data.get("content", []) if b.get("type") == "text"]
                    return "\n".join(parts).strip()

                if provider == "gemini":
                    model = self.settings.LLM_MODEL or "gemini-2.0-flash"
                    url = (
                        f"https://generativelanguage.googleapis.com/v1beta/models/{model}"
                        f":generateContent?key={self.settings.LLM_API_KEY}"
                    )
                    resp = await client.post(
                        url,
                        headers={"Content-Type": "application/json"},
                        json={
                            "systemInstruction": {"parts": [{"text": system_prompt}]},
                            "contents": [{"parts": [{"text": user_prompt}]}],
                            "generationConfig": {
                                "temperature": temperature,
                                "maxOutputTokens": max_tokens,
                            },
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        return "".join(p.get("text", "") for p in parts).strip()
        except Exception as exc:
            logger.warning("LLM API request failed (%s): %s", provider, exc)
            return None

        return None

    async def stream_generate(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> AsyncGenerator[str, None]:
        """Stream tokens from OpenAI-compatible provider, or yield full response for others."""
        provider = self.settings.LLM_PROVIDER.lower()
        if self.is_configured and provider in {"openai", "openai_compatible"}:
            base_url = (self.settings.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
            try:
                async with httpx.AsyncClient(timeout=60.0) as client:
                    async with client.stream(
                        "POST",
                        f"{base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.settings.LLM_API_KEY}",
                            "Content-Type": "application/json",
                        },
                        json={
                            "model": self.settings.LLM_MODEL,
                            "temperature": temperature,
                            "max_tokens": max_tokens,
                            "stream": True,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                        },
                    ) as resp:
                        resp.raise_for_status()
                        async for line in resp.aiter_lines():
                            if not line.startswith("data: "):
                                continue
                            payload = line[6:].strip()
                            if payload == "[DONE]":
                                break
                            try:
                                chunk = json.loads(payload)
                                delta = chunk["choices"][0]["delta"].get("content")
                                if delta:
                                    yield delta
                            except Exception:
                                continue
                        return
            except Exception as exc:
                logger.warning("Streaming LLM call failed, falling back: %s", exc)

        full = await self.generate(system_prompt, user_prompt, temperature, max_tokens)
        if full:
            for word in full.split(" "):
                yield word + " "


llm_client = LLMClient()

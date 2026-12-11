"""Step 7: Generate answer (LLM) — Strictly grounded in retrieved context with page citations & refusal."""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from typing import List, Union

import requests
from anthropic import Anthropic

from src.config import (
    ANTHROPIC_AUTH_TOKEN,
    ANTHROPIC_BASE_URL,
    ANTHROPIC_MODEL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    LLM_MODEL,
    REFUSAL_PHRASE,
)
from src.step6_retrieve import RetrievedChunk


SYSTEM_PROMPT = (
    "You are a precise assistant answering questions strictly from the provided document "
    "(Helios Orbital Systems — Satellite Telemetry & Ground Operations Manual, Rev 3.1).\n"
    "RULES (follow every rule strictly):\n"
    "1. Answer ONLY using facts explicitly stated in the provided Retrieved Context chunks.\n"
    "2. Cite the exact source page number for every fact using [Page X] notation (e.g., [Page 3]).\n"
    "3. If the retrieved context does not contain enough information to answer the question—or if the "
    "question asks about topics not covered in the retrieved chunks—you MUST refuse by replying:\n"
    f'   "{REFUSAL_PHRASE}. The retrieved pages do not contain this information."\n'
    "4. Do NOT use outside knowledge, do NOT guess, and do NOT invent policies, numbers, or commands.\n"
    "5. Verify all numeric comparisons, thresholds, and tier boundaries accurately before answering."
)


@dataclass
class GenerationResult:
    answer: str
    cited_pages: List[int]
    refused: bool


class GeminiClient:
    """Lightweight Gemini REST client using the generateContent endpoint."""

    def __init__(self, api_key: str, model: str = GEMINI_MODEL, timeout: float = 30.0):
        self.api_key = api_key
        self.model = model
        self.timeout = timeout

    def generate(
        self,
        user_prompt: str,
        system_prompt: str | None = None,
        max_tokens: int = 450,
    ) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload: dict = {
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.0},
        }
        if system_prompt:
            payload["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        last_err: Exception | None = None
        for attempt in range(6):
            try:
                resp = requests.post(
                    url,
                    headers={"x-goog-api-key": self.api_key, "Content-Type": "application/json"},
                    json=payload,
                    timeout=self.timeout,
                )
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 5:
                    retry_after = resp.headers.get("Retry-After")
                    wait_s = float(retry_after) if retry_after and retry_after.isdigit() else (8.0 * (attempt + 1))
                    time.sleep(wait_s)
                    continue
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    return ""
                parts = (candidates[0].get("content") or {}).get("parts") or []
                return "".join(p.get("text", "") for p in parts if "text" in p).strip()
            except requests.RequestException as exc:
                last_err = exc
                if attempt < 5:
                    time.sleep(8.0 * (attempt + 1))
                    continue
                raise
        if last_err:
            raise last_err
        return ""


LLMClient = Union[GeminiClient, Anthropic]


def get_llm_client() -> LLMClient:
    """Create Gemini client when GEMINI_API_KEY is set, otherwise Anthropic client."""
    gemini_key = os.environ.get("GEMINI_API_KEY", "") or GEMINI_API_KEY
    if gemini_key:
        return GeminiClient(api_key=gemini_key, model=os.environ.get("GEMINI_MODEL", GEMINI_MODEL))
    if os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return Anthropic(
            auth_token=ANTHROPIC_AUTH_TOKEN,
            base_url=ANTHROPIC_BASE_URL,
            timeout=30.0,
            max_retries=2,
        )
    return Anthropic(
        api_key=ANTHROPIC_AUTH_TOKEN,
        base_url=ANTHROPIC_BASE_URL,
        timeout=30.0,
        max_retries=2,
    )


def call_llm(
    client: LLMClient,
    user_prompt: str,
    system_prompt: str | None = None,
    max_tokens: int = 450,
    model: str | None = None,
) -> str:
    """Invoke the configured LLM client (Gemini or Anthropic) and return plain text."""
    if isinstance(client, GeminiClient):
        return client.generate(user_prompt=user_prompt, system_prompt=system_prompt, max_tokens=max_tokens)
    kwargs: dict = {
        "model": model or ANTHROPIC_MODEL,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": user_prompt}],
    }
    if system_prompt:
        kwargs["system"] = system_prompt
    resp = client.messages.create(**kwargs)
    return "".join(
        block.text for block in resp.content if getattr(block, "type", None) == "text"
    ).strip()


def format_context(chunks: List[RetrievedChunk]) -> str:
    blocks = []
    for i, c in enumerate(chunks, start=1):
        blocks.append(f"[Chunk {i} | Page {c.page_number} | ID: {c.chunk_id}]\n{c.text}")
    return "\n\n---\n\n".join(blocks)


def is_refusal_response(text: str) -> bool:
    """Detect whether the LLM output is a refusal."""
    lower = text.lower()
    refusal_signals = [
        "cannot answer this based on the provided document",
        "not contain this information",
        "not contain enough information",
        "not mentioned in the provided",
        "not covered in the provided",
        "not in the document",
        "cannot find this information",
        "do not contain information",
        "does not contain information",
        "unable to answer",
        "no information about",
    ]
    return any(sig in lower for sig in refusal_signals)


def extract_cited_pages(text: str) -> List[int]:
    import re
    matches = re.findall(r"\[Page\s+(\d+)\]", text, flags=re.IGNORECASE)
    seen: List[int] = []
    for m in matches:
        p = int(m)
        if p not in seen:
            seen.append(p)
    return seen


def generate_answer(
    question: str,
    retrieved_chunks: List[RetrievedChunk],
    client: LLMClient | None = None,
    model: str = LLM_MODEL,
) -> GenerationResult:
    """Generate a grounded, page-cited answer or explicit refusal from top-3 retrieved chunks."""
    if client is None:
        client = get_llm_client()

    context_str = format_context(retrieved_chunks)
    user_prompt = (
        f"Retrieved Context:\n{context_str}\n\n"
        f"User Question: {question}\n\n"
        "Provide a concise, accurate answer strictly from the Retrieved Context above, "
        "citing [Page X] for every fact, or refuse if the answer is not in the retrieved context."
    )

    answer_text = call_llm(
        client=client,
        user_prompt=user_prompt,
        system_prompt=SYSTEM_PROMPT,
        max_tokens=450,
        model=model,
    )

    return GenerationResult(
        answer=answer_text,
        cited_pages=extract_cited_pages(answer_text),
        refused=is_refusal_response(answer_text),
    )

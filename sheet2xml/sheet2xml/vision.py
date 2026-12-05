"""Vision transcription via OpenAI-compatible chat API (images → score JSON)."""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import sys
from pathlib import Path
from typing import Any

from .schema import DEFAULT_MODEL, VISION_SYSTEM_PROMPT, merge_scores, normalize_score


def _b64_image(path: Path) -> tuple[str, str]:
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return mime, data


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    # find outermost object
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end < 0:
        raise ValueError("model response contained no JSON object")
    return json.loads(text[start : end + 1])


def _is_reasoning_model(model: str) -> bool:
    m = model.lower()
    return any(x in m for x in ("gpt-6", "o1", "o3", "o4", "astra"))


def _image_detail(model: str) -> str:
    """Prefer original detail on GPT-6 family for dense TAB OCR."""
    m = model.lower()
    if "gpt-6" in m or "astra" in m:
        return "original"
    return "high"


def _build_client(api_key: str, base_url: str | None):
    try:
        from openai import OpenAI
    except ImportError as e:
        raise SystemExit(
            "openai package required for --from-images/--from-pdf. Run:\n"
            "  pip install -r requirements.txt\n"
            "Or use --from-json with a hand/LLM-produced score JSON."
        ) from e
    client_kwargs: dict[str, Any] = {"api_key": api_key}
    if base_url:
        client_kwargs["base_url"] = base_url
    return OpenAI(**client_kwargs)


def _resolve_auth(
    api_key: str | None,
    base_url: str | None,
    model: str | None,
) -> tuple[str, str | None, str]:
    api_key = api_key or os.environ.get("OPENAI_API_KEY") or os.environ.get("SHEET2XML_API_KEY")
    if not api_key:
        raise SystemExit(
            "Set OPENAI_API_KEY (or SHEET2XML_API_KEY) for vision transcription.\n"
            "Optional: OPENAI_BASE_URL for compatible providers.\n"
            "Without a key, use: sheet2xml --from-json score.json -o out.musicxml"
        )
    base_url = base_url or os.environ.get("OPENAI_BASE_URL") or os.environ.get("SHEET2XML_BASE_URL")
    model = model or os.environ.get("SHEET2XML_MODEL") or os.environ.get("OPENAI_MODEL") or DEFAULT_MODEL
    return api_key, base_url, model


def _transcribe_batch(
    client: Any,
    images: list[Path],
    *,
    model: str,
    hint: str | None,
    start_measure: int,
    reasoning_effort: str | None,
) -> dict[str, Any]:
    detail = _image_detail(model)
    user_text = (
        "Transcribe every visible musical measure from these page image(s) of a guitar "
        "notation+TAB score into the JSON schema. Prefer TAB frets. "
        "Ensure each measure's durations sum to the printed time signature's beats "
        f"(often 4 or 3). Continue measure numbering from {start_measure} unless "
        "printed measure numbers clearly say otherwise."
    )
    if hint:
        user_text += f"\n\nExtra hint from user:\n{hint}"

    user_content: list[dict[str, Any]] = [{"type": "text", "text": user_text}]
    for img in images:
        mime, data = _b64_image(img)
        user_content.append(
            {
                "type": "image_url",
                "image_url": {"url": f"data:{mime};base64,{data}", "detail": detail},
            }
        )

    kwargs: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": VISION_SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "response_format": {"type": "json_object"},
    }
    # Reasoning models (gpt-6-astra) reject temperature; use reasoning_effort instead.
    if _is_reasoning_model(model):
        effort = reasoning_effort or os.environ.get("SHEET2XML_REASONING_EFFORT") or "high"
        kwargs["reasoning_effort"] = effort
    else:
        kwargs["temperature"] = 0

    resp = client.chat.completions.create(**kwargs)
    raw = resp.choices[0].message.content or ""
    data = _extract_json(raw)
    return normalize_score(data)


def transcribe_images(
    images: list[Path],
    *,
    model: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    hint: str | None = None,
    batch_size: int = 2,
    reasoning_effort: str | None = None,
) -> dict[str, Any]:
    """Call a vision chat model and return normalized score JSON.

    Processes images in batches (default 2 pages) so dense book scans fit
    context and stay accurate, then merges measures across batches.
    """
    api_key, base_url, model = _resolve_auth(api_key, base_url, model)
    client = _build_client(api_key, base_url)

    if batch_size < 1:
        batch_size = 1

    parts: list[dict[str, Any]] = []
    start_measure = 1
    total = len(images)
    for i in range(0, total, batch_size):
        chunk = images[i : i + batch_size]
        batch_no = i // batch_size + 1
        n_batches = (total + batch_size - 1) // batch_size
        names = ", ".join(p.name for p in chunk)
        print(
            f"transcribing batch {batch_no}/{n_batches} "
            f"({names}) with {model}…",
            file=sys.stderr,
        )
        part = _transcribe_batch(
            client,
            chunk,
            model=model,
            hint=hint,
            start_measure=start_measure,
            reasoning_effort=reasoning_effort,
        )
        parts.append(part)
        if part["measures"]:
            start_measure = max(int(k) for k in part["measures"]) + 1

    if len(parts) == 1:
        return parts[0]
    return merge_scores(parts)

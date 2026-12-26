"""Tiny Gemini REST client: retries 429/5xx, falls back when a model is retired."""
import json
import os
import random
import re
import time
import urllib.error
import urllib.request

BASE = os.environ.get("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
MODELS = list(dict.fromkeys(
    [os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]))
ATTEMPTS = 5
DEAD = set()          # models that are retired or out of quota, skipped for the rest of this run


class GeminiError(RuntimeError):
    pass


def available():
    return bool(os.environ.get("GEMINI_API_KEY"))


def _call(model, body):
    req = urllib.request.Request(
        f"{BASE}/models/{model}:generateContent", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    try:
        return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
    except (KeyError, IndexError):
        raise GeminiError(f"{model} returned no text: {json.dumps(data)[:300]}")


def ask(prompt, system=None, as_json=False):
    if not available():
        raise GeminiError("GEMINI_API_KEY is not set")
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}]}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if as_json:
        body["generationConfig"] = {"responseMimeType": "application/json"}
    last = None
    for model in [m for m in MODELS if m not in DEAD] or MODELS[-1:]:
        limited = 0
        for attempt in range(ATTEMPTS):
            try:
                text = _call(model, body)
                result = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())) if as_json else text
                print(f"[gemini] answered by {model}, try {attempt + 1}, {len(text)} chars", flush=True)
                return result
            except urllib.error.HTTPError as e:
                detail = e.read().decode(errors="replace")
                last = f"{model}: HTTP {e.code} {detail[:300]}"
                if e.code == 404:
                    print(f"[gemini] {model} unavailable, trying the next model", flush=True)
                    DEAD.add(model)
                    break
                if e.code != 429 and e.code < 500:
                    raise GeminiError(last)
                quota = re.findall(r'"quotaId":\s*"([^"]+)"', detail)
                limited += e.code == 429
                # A daily quota does not come back by waiting; neither does one that survives two waits.
                if model != MODELS[-1] and (any("PerDay" in q for q in quota) or limited > 2):
                    print(f"[gemini] {model} is out of quota {quota}, trying the next model", flush=True)
                    DEAD.add(model)
                    break
                last = f"{model}: HTTP {e.code} {quota or ''} " + " ".join(detail.split())[:200]
                hint = re.search(r'"retryDelay":\s*"(\d+)', detail)
                wait = min(int(hint.group(1)) + 1 if hint else 5 * 2 ** attempt, 65)
            except (json.JSONDecodeError, GeminiError, OSError) as e:
                last, wait = f"{model}: {e}", 3
            print(f"[gemini] {last[:160]} - retry in {wait}s", flush=True)
            time.sleep(wait + random.random() * 3)
    raise GeminiError(f"all models failed; last error: {last}")

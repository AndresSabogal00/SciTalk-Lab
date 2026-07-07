"""Client for a local Ollama server.

All calls are blocking; the UI runs them inside QThread workers. The client
raises OllamaNotRunning / OllamaModelMissing so the UI can show actionable
instructions instead of stack traces.
"""

import json
import re

import requests


class OllamaNotRunning(Exception):
    """The Ollama server did not answer on the configured URL."""


class OllamaModelMissing(Exception):
    """The configured model is not present in `ollama list`."""


FEEDBACK_PROMPT = """You are an expert coach in scientific English for Spanish-speaking \
STEM students. Below is the transcript of a spoken practice session. The user was the \
"user" role; ignore the assistant's language quality, evaluate ONLY the user.

Scenario: {scenario} | Discipline: {discipline}

Transcript:
{transcript}

Evaluate the user's spoken English with this rubric and respond with ONLY a valid JSON \
object — no markdown fences, no commentary before or after:

{{
  "technical_vocabulary": <integer 1-10, precision and richness of scientific terms>,
  "clarity": <integer 1-10, how clearly they explained concepts>,
  "register": <integer 1-10, academic register vs colloquial (10 = fully academic)>,
  "fluency_notes": "<2-4 sentences: filler words detected, badly constructed phrases, \
concrete examples quoted from the transcript>",
  "words_to_review": ["<term the user misused, avoided, or should learn>", "..."]
}}

Rules: words_to_review must contain 3 to 8 single terms or short collocations in \
English, relevant to {discipline}. Scores must be honest integers between 1 and 10. \
If the user spoke very little, score low and say so in fluency_notes."""

RETRY_PROMPT = """Your previous response was not valid JSON. Respond again with ONLY the \
JSON object described before: keys technical_vocabulary, clarity, register (integers \
1-10), fluency_notes (string), words_to_review (array of strings). No markdown fences, \
no text outside the JSON object."""


class OllamaClient:
    def __init__(self, base_url: str = "http://localhost:11434", model: str = "llama3.2"):
        self.base_url = base_url.rstrip("/")
        self.model = model

    # ---------------------------------------------------------- health

    def is_running(self, timeout: float = 2.0) -> bool:
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=timeout)
            return r.ok
        except requests.RequestException:
            return False

    def list_models(self) -> list[str]:
        try:
            r = requests.get(f"{self.base_url}/api/tags", timeout=5)
            r.raise_for_status()
        except requests.RequestException as e:
            raise OllamaNotRunning(str(e)) from e
        return [m.get("name", "") for m in r.json().get("models", [])]

    def has_model(self) -> bool:
        wanted = self.model.split(":")[0]
        return any(name.split(":")[0] == wanted for name in self.list_models())

    # ------------------------------------------------------------ chat

    def chat(self, messages: list[dict], on_chunk=None, timeout: float = 300.0,
             force_json: bool = False) -> str:
        """Send a /api/chat request. Streams; on_chunk(text) is called per token
        batch if given. force_json constrains generation to valid JSON (used by
        the rubric). Returns the full assistant reply."""
        payload = {"model": self.model, "messages": messages, "stream": True}
        if force_json:
            payload["format"] = "json"
        try:
            r = requests.post(
                f"{self.base_url}/api/chat", json=payload, stream=True, timeout=timeout
            )
        except requests.RequestException as e:
            raise OllamaNotRunning(str(e)) from e

        if r.status_code == 404:
            raise OllamaModelMissing(self.model)
        r.raise_for_status()

        parts = []
        for line in r.iter_lines():
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if data.get("error"):
                if "not found" in data["error"].lower():
                    raise OllamaModelMissing(self.model)
                raise RuntimeError(data["error"])
            chunk = data.get("message", {}).get("content", "")
            if chunk:
                parts.append(chunk)
                if on_chunk:
                    on_chunk(chunk)
            if data.get("done"):
                break
        return "".join(parts)

    # -------------------------------------------------------- feedback

    def evaluate_session(self, transcript: list[dict], discipline: str,
                         scenario: str) -> tuple[dict | None, str]:
        """Run the rubric over a transcript.

        Returns (parsed_feedback, raw_text). parsed_feedback is None when the
        model could not produce valid JSON even after one corrective retry —
        the UI then shows raw_text as-is.
        """
        lines = []
        for msg in transcript:
            if msg["role"] == "user":
                lines.append(f'USER: {msg["content"]}')
            elif msg["role"] == "assistant":
                lines.append(f'INTERLOCUTOR: {msg["content"]}')
        prompt = FEEDBACK_PROMPT.format(
            scenario=scenario, discipline=discipline, transcript="\n".join(lines)
        )

        messages = [{"role": "user", "content": prompt}]
        raw = self.chat(messages, force_json=True)
        parsed = extract_json(raw)
        if parsed is not None:
            return parsed, raw

        # One corrective retry with the failed output in context.
        messages += [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": RETRY_PROMPT},
        ]
        raw2 = self.chat(messages, force_json=True)
        parsed = extract_json(raw2)
        return parsed, raw2 if parsed is not None else raw + "\n\n---\n\n" + raw2


def extract_json(text: str) -> dict | None:
    """Best-effort extraction of a JSON object from LLM output.

    Tries the whole string, then fenced blocks, then the outermost braces.
    Returns None when nothing parses into a dict with the rubric keys.
    """
    candidates = [text.strip()]
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        candidates.append(fence.group(1).strip())
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start : end + 1])

    for candidate in candidates:
        try:
            data = json.loads(candidate)
        except json.JSONDecodeError:
            # Common LLM slip: trailing commas before } or ].
            try:
                data = json.loads(re.sub(r",\s*([}\]])", r"\1", candidate))
            except json.JSONDecodeError:
                continue
        if isinstance(data, dict) and any(
            k in data for k in ("technical_vocabulary", "clarity", "register")
        ):
            return data
    return None

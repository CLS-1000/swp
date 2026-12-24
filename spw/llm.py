"""LLM seam. Runtime uses httpx only. The model only phrases and extracts; it never decides."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from typing import Protocol

import httpx

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"

EXTRACT_SYSTEM = (
    "Extract diagnostic readings from the mechanic's message. Reply with JSON only, no prose: "
    '{"readings":[{"value":<number>,"unit":"V|mV|ohm|kohm|A|mA|kPa|psi|Hz|ms|null",'
    '"state":"KEY_OFF|KOEO|CRANKING|RUNNING|UNPLUGGED|null"}],"dtcs":["P0300"],"yes_no":true|false|null}. '
    "Only include what the message literally says. Never infer or compute a value."
)


class LLMError(RuntimeError):
    pass


class LLM(Protocol):
    def explain(self, system: str, user: str) -> str: ...

    def extract(self, text: str) -> dict: ...


class AnthropicHTTP:
    def __init__(self, model: str | None = None, api_key: str | None = None, timeout: float = 20.0):
        from spw.sop import DEFAULT_MODEL

        self.model = model or os.environ.get("SPW_CHAT_MODEL") or DEFAULT_MODEL
        self.api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _post(self, system: str, user: str, max_tokens: int) -> str:
        if not self.configured:
            raise LLMError("no ANTHROPIC_API_KEY")
        try:
            resp = httpx.post(
                API_URL,
                headers={"x-api-key": self.api_key, "anthropic-version": API_VERSION, "content-type": "application/json"},
                json={"model": self.model, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            return "".join(b.get("text", "") for b in resp.json().get("content", []) if b.get("type") == "text")
        except (httpx.HTTPError, ValueError) as exc:
            raise LLMError(str(exc)) from exc

    def explain(self, system: str, user: str) -> str:
        return self._post(system, user, 700)

    def extract(self, text: str) -> dict:
        raw = self._post(EXTRACT_SYSTEM, text, 300)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise LLMError("extractor returned no JSON")
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError as exc:
            raise LLMError("extractor returned bad JSON") from exc


_API_CREDENTIALS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


class ClaudePlan:
    """Claude Code's `claude -p`, signed in with the operator's own Claude plan. No API key.

    The mechanic's message is outside text, so the call gets no tools, no MCP servers,
    no settings files and an empty working folder: Claude can answer and nothing else.
    The message goes in on stdin, never as an argument, and API credentials are taken
    out of its environment so the plan, not a key, pays for it.
    """

    def __init__(self, model: str | None = None, timeout: float = 90.0):
        from spw.sop import DEFAULT_MODEL

        self.model = model or os.environ.get("SPW_CHAT_MODEL") or DEFAULT_MODEL
        self.timeout = timeout

    @staticmethod
    def command() -> str | None:
        return shutil.which("claude")

    @property
    def configured(self) -> bool:
        return self.command() is not None

    def _ask(self, system: str, user: str) -> str:
        exe = self.command()
        if not exe:
            raise LLMError("claude command not found; install Claude Code and sign in")
        cmd = [exe, "-p", "--output-format", "json", "--model", self.model, "--tools", "",
               "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
               "--system-prompt", system]
        env = {k: v for k, v in os.environ.items() if k not in _API_CREDENTIALS}
        with tempfile.TemporaryDirectory(prefix="spw-claude-") as workdir:
            try:
                proc = subprocess.run(cmd, input=user, capture_output=True, text=True, encoding="utf-8",
                                      timeout=self.timeout, cwd=workdir, env=env, check=False)
            except subprocess.TimeoutExpired as exc:
                raise LLMError(f"claude -p gave no answer in {exc.timeout:.0f}s") from None
        try:
            reply = json.loads(proc.stdout)
        except json.JSONDecodeError:
            reply = None
        if not isinstance(reply, dict):
            raise LLMError(f"claude -p exited {proc.returncode} without a JSON reply")
        text = str(reply.get("result") or "").strip()
        # A signed-out or over-limit call still says "success"; trust is_error and the exit code.
        if proc.returncode != 0 or reply.get("is_error") is not False:
            raise LLMError(f"claude -p failed: {text[:200] or 'no message'}")
        if not text:
            raise LLMError("claude -p returned an empty answer")
        return text

    def explain(self, system: str, user: str) -> str:
        return self._ask(system, user)

    def extract(self, text: str) -> dict:
        raw = self._ask(EXTRACT_SYSTEM, text)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            raise LLMError("extractor returned no JSON")
        try:
            return json.loads(m.group(0))
        except json.JSONDecodeError as exc:
            raise LLMError("extractor returned bad JSON") from exc


def default_llm() -> LLM | None:
    """Claude on the operator's own plan first, then the API key, else none (offline).

    Matthew's rule (2026-12-23), the default for now in every CLS-1000 repo: Claude writes
    from his own Claude subscription. SPW_LLM_BACKEND=api keeps the API key first.
    """
    plan, api = ClaudePlan(), AnthropicHTTP()
    order = [api, plan] if os.environ.get("SPW_LLM_BACKEND", "").lower() == "api" else [plan, api]
    for client in order:
        if client.configured:
            return client
    return None

"""The LLM seam: Claude on the operator's plan first, the API key second."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from spw import llm


@pytest.fixture
def fake_claude(monkeypatch):
    calls = []
    state = {"reply": {"is_error": False, "result": "Check the stator."}, "code": 0}

    def run(cmd, **kwargs):
        calls.append((cmd, kwargs, list(Path(kwargs["cwd"]).iterdir())))
        return subprocess.CompletedProcess(cmd, state["code"], stdout=json.dumps(state["reply"]), stderr="")

    monkeypatch.setattr(llm.shutil, "which", lambda name: "/usr/bin/claude" if name == "claude" else None)
    monkeypatch.setattr(llm.subprocess, "run", run)
    return calls, state


def test_plan_is_the_default_even_with_a_key(fake_claude, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    assert isinstance(llm.default_llm(), llm.ClaudePlan)


def test_api_key_when_claude_is_not_installed(monkeypatch):
    monkeypatch.setattr(llm.shutil, "which", lambda name: None)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    assert isinstance(llm.default_llm(), llm.AnthropicHTTP)
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert llm.default_llm() is None


def test_api_first_when_asked(fake_claude, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    monkeypatch.setenv("SPW_LLM_BACKEND", "api")
    assert isinstance(llm.default_llm(), llm.AnthropicHTTP)


def test_plan_call_is_sandboxed_and_keyless(fake_claude, monkeypatch):
    calls, _ = fake_claude
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-x")
    assert llm.ClaudePlan().explain("You are a shop manual.", "No spark on cylinder 2") == "Check the stator."
    cmd, kwargs, cwd_files = calls[0]
    assert cmd[cmd.index("--tools") + 1] == ""
    assert "--strict-mcp-config" in cmd
    assert "No spark on cylinder 2" not in cmd  # on stdin, never an argument
    assert kwargs["input"] == "No spark on cylinder 2"
    assert "ANTHROPIC_API_KEY" not in kwargs["env"]
    assert cwd_files == []


def test_plan_extract_reads_json(fake_claude):
    _, state = fake_claude
    state["reply"] = {"is_error": False, "result": 'Sure: {"readings":[{"value":12.4,"unit":"V","state":"KEY_OFF"}],"dtcs":[],"yes_no":null}'}
    assert llm.ClaudePlan().extract("12.4 volts key off")["readings"][0]["value"] == 12.4


@pytest.mark.parametrize("reply,code", [
    ({"is_error": True, "result": "Not logged in"}, 1),
    ({"is_error": False, "result": "You've hit your limit"}, 1),
    ({"is_error": False, "result": ""}, 0),
])
def test_a_failed_plan_call_is_an_error(fake_claude, reply, code):
    _, state = fake_claude
    state["reply"], state["code"] = reply, code
    with pytest.raises(llm.LLMError):
        llm.ClaudePlan().explain("s", "m")

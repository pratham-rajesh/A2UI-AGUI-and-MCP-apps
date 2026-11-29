"""Offline tests for shared/llm.py."""

import sys
from pathlib import Path

import pytest

from shared import llm


def test_mock_replays_in_order_and_records_calls():
    mock = llm.MockLLM(["first", {"text": "second", "tool_calls": [{"name": "show", "arguments": {"a": 1}}]}])
    assert mock.complete([{"role": "user", "content": "hi"}]).text == "first"
    reply = mock.complete([])
    assert reply.text == "second"
    assert reply.tool_calls[0].name == "show" and reply.tool_calls[0].arguments == {"a": 1}
    assert len(mock.calls) == 2


def test_mock_raises_when_script_runs_out():
    mock = llm.MockLLM(["only"])
    mock.complete([])
    with pytest.raises(llm.ScriptExhausted):
        mock.complete([])


def test_stream_chunks_rejoin_to_the_reply():
    mock = llm.MockLLM(["abcdefghijklmnopqrstuvwxyz"])
    chunks = list(mock.stream([], chunk_size=5))
    assert len(chunks) > 1 and "".join(chunks) == "abcdefghijklmnopqrstuvwxyz"


def test_default_is_mock_even_when_a_key_is_present(monkeypatch):
    monkeypatch.setenv("API_KEY", "not-a-real-key")
    monkeypatch.delenv("LIVE", raising=False)
    monkeypatch.setattr(llm, "load_env_file", lambda *a, **k: {})
    assert not llm.live_enabled()
    assert isinstance(llm.get_llm(["x"]), llm.MockLLM)


def test_live_needs_both_flag_and_key(monkeypatch):
    monkeypatch.setattr(llm, "load_env_file", lambda *a, **k: {})
    monkeypatch.setenv("LIVE", "1")
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert not llm.live_enabled()
    monkeypatch.setenv("API_KEY", "not-a-real-key")
    assert llm.live_enabled()


def test_env_file_parsing(tmp_path):
    f = tmp_path / "env"
    f.write_text('# c\nMODEL=gpt-test\nBASE_URL="http://x/v1"\nbad line\n', encoding="utf-8")
    assert llm.load_env_file(f) == {"MODEL": "gpt-test", "BASE_URL": "http://x/v1"}


def test_offline_without_script_is_an_error(monkeypatch):
    monkeypatch.setattr(llm, "load_env_file", lambda *a, **k: {})
    monkeypatch.delenv("LIVE", raising=False)
    with pytest.raises(ValueError):
        llm.get_llm()


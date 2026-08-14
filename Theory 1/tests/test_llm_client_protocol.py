from __future__ import annotations

import importlib
from types import SimpleNamespace


llm_module = importlib.import_module("agent-backend.llm_client")


def test_deepseek_v4_explicitly_disables_thinking_for_tool_calls() -> None:
    requests: list[dict] = []

    class Completions:
        def create(self, **kwargs):
            requests.append(kwargs)
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="Done", tool_calls=[])
                    )
                ]
            )

    client = llm_module.DeepSeekClient.__new__(llm_module.DeepSeekClient)
    client.model = "deepseek-v4-flash"
    client.client = SimpleNamespace(
        chat=SimpleNamespace(completions=Completions())
    )

    turn = client.next_turn(
        [{"role": "user", "content": "Check P101"}],
        [{"type": "function", "function": {"name": "query_inventory"}}],
    )

    assert turn.content == "Done"
    assert requests[0]["tool_choice"] == "auto"
    assert requests[0]["extra_body"] == {"thinking": {"type": "disabled"}}

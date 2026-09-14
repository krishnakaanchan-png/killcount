import json
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from openai.types.chat import ChatCompletion, ChatCompletionMessage

from testguard.agent import generate
from testguard.cases import Variant, freeze
from testguard.runner import RunResult
from testguard.store import Store


class DeterministicRunner:
    identity = {"isolated": True, "mode": "fake"}

    def run(self, module, source, suite, **kwargs):
        return RunResult("passed", tests=1)


def response(calls=None, content=None):
    message = ChatCompletionMessage(role="assistant", content=content, tool_calls=calls)
    return ChatCompletion(id="test", created=0, model="azure-deployment", object="chat.completion",
                          choices=[{"index": 0, "finish_reason": "tool_calls" if calls else "stop", "message": message}],
                          usage={"prompt_tokens": 20, "completion_tokens": 10, "total_tokens": 30})


def call(name, arguments, identity="tool"):
    return {"id": identity, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments)}}


class FakeModel:
    config = SimpleNamespace(deployment="azure-deployment")

    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []

    def complete(self, messages, **kwargs):
        self.requests.append(json.loads(json.dumps(messages)))
        return next(self.responses)


class AgentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = Store(temporary.name, DeterministicRunner())
        self.case = freeze("sample", "def inc(value):\n    if value < 0:\n        return 0\n    return value + 1\n", max_mutants=8)

    def test_model_cannot_exceed_submission_budget_in_one_response(self):
        model = FakeModel([response([call("submit_tests", {"source": "suite"}, "one"), call("submit_tests", {"source": "other"}, "two")])])
        result = generate(self.store, self.case, model=model, budget=1)
        _, metadata = self.store.load(result["run_id"])
        self.assertEqual(metadata["submissions"], 1)
        self.assertEqual(metadata["state"], "final")
        self.assertEqual(result["usage"]["provider"], "Microsoft Azure OpenAI")

    def test_final_evidence_is_never_sent_back_to_the_model(self):
        model = FakeModel([response([call("submit_tests", {"source": "suite"})]), response([call("finish", {"notes": "done"})])])
        result = generate(self.store, self.case, model=model, budget=2)
        self.assertEqual(len(model.requests), 2)
        for message in model.requests[-1]:
            if message["role"] == "tool":
                self.assertNotIn("holdout", message["content"])
        self.assertIn("holdout", result["report"]["faults"])

    def test_hidden_contracts_are_not_in_the_prompt(self):
        hidden = Variant("hidden", "bug", "value = 0", "contract", "secret hidden requirement", "authority", partition="holdout")
        case = freeze("sample", self.case.source, variants=[hidden], max_mutants=8)
        model = FakeModel([response(content="suite")])
        generate(self.store, case, model=model, arm="baseline")
        self.assertNotIn("secret hidden requirement", json.dumps(model.requests))

    def test_control_feedback_does_not_include_coverage_or_mutations(self):
        model = FakeModel([response([call("submit_tests", {"source": "suite"})]), response([call("finish", {"notes": "done"})])])
        generate(self.store, self.case, model=model, arm="control", budget=2)
        feedback = [message["content"] for message in model.requests[-1] if message["role"] == "tool"][0]
        self.assertNotIn("coverage", feedback)
        self.assertNotIn("survivors", feedback)

    def test_unknown_tool_is_not_executed(self):
        model = FakeModel([response([call("execute_shell", {"command": "no"})]), response([call("finish", {"notes": "done"})])])
        with patch.object(self.store, "submit") as submit:
            generate(self.store, self.case, model=model, budget=1)
        submit.assert_not_called()
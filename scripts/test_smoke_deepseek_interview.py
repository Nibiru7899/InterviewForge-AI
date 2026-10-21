"""Offline tests for the paid smoke's outbound bounds; no application or provider access."""

import asyncio
import time
import unittest

import httpx
from smoke_deepseek_interview import CAPS, MODELS, Gate, SmokeFailure, candidate_safe


class GateTests(unittest.TestCase):
    def run_gate(self, *, usage=None, finish="stop", url=None):
        async def execute():
            forwarded = []

            def respond(request):
                forwarded.append(request)
                return httpx.Response(
                    200,
                    json={
                        "model": MODELS["profile"],
                        "usage": usage or {"prompt_tokens": 20, "completion_tokens": 5},
                        "choices": [{"finish_reason": finish}],
                    },
                )

            gate = Gate(httpx.MockTransport(respond))
            gate.deadline = time.monotonic() + 10
            gate.role = "profile"
            request = httpx.Request(
                "POST",
                url or "https://api.deepseek.com/chat/completions",
                json={"model": MODELS["profile"], "max_tokens": CAPS["profile"], "stream": False},
            )
            if url:
                with self.assertRaises(SmokeFailure):
                    await gate.handle_async_request(request)
                self.assertEqual(forwarded, [])
            else:
                await gate.handle_async_request(request)
                self.assertEqual(len(forwarded), 1)
            await gate.aclose()
            return gate

        return asyncio.run(execute())

    def test_one_paid_attempt_per_role(self):
        gate = self.run_gate()
        with self.assertRaises(SmokeFailure):
            gate.before("profile")
        self.assertEqual(len(gate.records), 1)

    def test_unapproved_endpoint_never_forwards(self):
        gate = self.run_gate(url="https://unapproved.invalid/chat/completions")
        self.assertEqual(gate.failure, "outbound_contract_rejected")

    def test_unknown_usage_stops_every_later_role(self):
        gate = self.run_gate(usage={"prompt_tokens": 20})
        with self.assertRaises(SmokeFailure):
            gate.before("planner")
        self.assertEqual(gate.failure, "provider_usage_unknown")

    def test_truncated_completion_stops_every_later_role(self):
        gate = self.run_gate(finish="length")
        with self.assertRaises(SmokeFailure):
            gate.before("planner")
        self.assertEqual(gate.failure, "provider_incomplete_output")

    def test_expired_deadline_and_hidden_fields_rejected(self):
        gate = Gate(None)
        gate.deadline = time.monotonic() - 1
        with self.assertRaises(SmokeFailure):
            gate.before("profile")
        with self.assertRaises(SmokeFailure):
            candidate_safe({"turn": {"question": "A question", "rubric": {}}})
        candidate_safe({"turn": {"question": "A question"}})

    def test_global_deadline_interrupts_provider_wait(self):
        async def execute():
            async def slow(request):
                await asyncio.sleep(0.2)
                return httpx.Response(200)

            gate = Gate(httpx.MockTransport(slow))
            gate.deadline, gate.role = time.monotonic() + 0.01, "profile"
            with self.assertRaises(TimeoutError):
                await gate.handle_async_request(
                    httpx.Request(
                        "POST",
                        "https://api.deepseek.com/chat/completions",
                        json={
                            "model": MODELS["profile"],
                            "max_tokens": CAPS["profile"],
                            "stream": False,
                        },
                    )
                )
            self.assertEqual(gate.failure, "provider_transport_or_envelope_failure")
            await gate.aclose()

        asyncio.run(execute())


if __name__ == "__main__":
    unittest.main()

"""Seen on testnet, 27 December 2026: the chain refused a second update inside its rate limit and the validator stopped."""
import asyncio
from types import SimpleNamespace

import pytest

bt = pytest.importorskip("bittensor")
from neurons.validator import next_send, send_weights  # noqa: E402


def run(answer):
    async def execute(intent, wallet):
        if isinstance(answer, Exception):
            raise answer
        return answer
    return asyncio.run(send_weights(SimpleNamespace(execute=execute), None, None, 797, [1, 2], [1.0, 0.0]))


def test_a_refused_update_is_reported_and_does_not_raise():
    ok, error = run(bt.ChainError("Weights on netuid 797 were last set 15 blocks ago; the rate limit is 100 blocks."))
    assert not ok and "rate limit" in error


def test_an_accepted_update_has_no_error():
    assert run(SimpleNamespace(success=True, error=None)) == (True, None)


def test_a_failed_result_keeps_its_reason():
    assert run(SimpleNamespace(success=False, error="NotEnoughStake")) == (False, "NotEnoughStake")


def test_a_network_error_is_reported_and_does_not_raise():
    ok, error = run(ConnectionResetError("reset by peer"))
    assert not ok and "reset" in error


def test_a_failed_update_is_tried_again_soon():
    assert next_send(44, True, 45) == 89
    assert next_send(44, False, 45) == 49
    assert next_send(2, False, 3) == 5

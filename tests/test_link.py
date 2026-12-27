"""Seen on testnet, 27 December 2026: the public node dropped the connection and the validator stopped."""
import asyncio

import pytest

from thresh.link import Link


class Lost(Exception):
    pass


class Node:
    """Refuses the first `down` connections, and drops one read in the middle of a run."""
    def __init__(self, down=0, drop_at=None):
        self.down, self.drop_at, self.opened, self.closed, self.reads = down, drop_at, 0, 0, 0

    async def __aenter__(self):
        if self.down:
            self.down -= 1
            raise Lost("no endpoint")
        self.opened += 1
        return self

    async def __aexit__(self, *exc):
        self.closed += 1

    async def block(self):
        self.reads += 1
        if self.reads == self.drop_at:
            raise Lost("dropped")
        return self.reads


def run(node, times):
    async def go():
        async with Link(lambda: node, (Lost,), wait=0) as link:
            return [await link.read(lambda c: c.block()) for _ in range(times)]
    return asyncio.run(go())


def test_a_dropped_read_is_asked_again_on_a_new_connection():
    node = Node(drop_at=2)
    assert run(node, 3) == [1, 3, 4]
    assert node.opened == 2 and node.closed == 2


def test_it_waits_for_a_node_that_is_down_at_the_start():
    assert run(Node(down=3), 1) == [1]


def test_other_errors_are_not_hidden():
    async def go():
        async with Link(lambda: Node(), (Lost,), wait=0) as link:
            async def bad(c):
                raise ValueError("a bug")
            await link.read(bad)
    with pytest.raises(ValueError):
        asyncio.run(go())

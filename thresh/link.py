"""A chain connection that outlives a lost network. Reads wait and try again on a new connection; writes are never repeated here."""
from __future__ import annotations

import asyncio
import logging

log = logging.getLogger("chain")


class Link:
    def __init__(self, connect, lost: tuple[type[Exception], ...], wait: float = 5.0, longest: float = 120.0):
        self.connect, self.lost, self.wait, self.longest = connect, lost, wait, longest   # connect() returns an async context manager
        self.client, self._open = None, None

    async def _start(self):
        opened = self.connect()
        self.client, self._open = await opened.__aenter__(), opened

    async def close(self):
        opened, self.client, self._open = self._open, None, None
        if opened is not None:
            try:
                await opened.__aexit__(None, None, None)
            except Exception as e:  # noqa: BLE001  the connection is gone already
                log.debug("closing a lost connection: %s", e)

    async def read(self, ask):
        """Return await ask(client). When the connection is lost, open a new one and ask again, for as long as it takes."""
        pause = self.wait
        while True:
            try:
                if self.client is None:
                    await self._start()
                return await ask(self.client)
            except self.lost as e:
                log.warning("chain connection lost (%s); trying again in %.0f s", e, pause)
                await self.close()
                await asyncio.sleep(pause)
                pause = min(self.longest, pause * 2)

    async def __aenter__(self):
        await self.read(lambda c: asyncio.sleep(0))
        return self

    async def __aexit__(self, *exc):
        await self.close()

"""投げっぱなしの非同期タスクが回収されず、終われば外れることを確かめる。"""
import asyncio

import app as A


def test_keep_task_holds_reference_until_done():
    async def run():
        started = asyncio.Event()
        release = asyncio.Event()

        async def work():
            started.set()
            await release.wait()

        t = A._keep_task(asyncio.ensure_future(work()))
        await started.wait()
        assert t in A._background_tasks
        release.set()
        await t
        await asyncio.sleep(0)
        assert t not in A._background_tasks

    asyncio.run(run())


def test_lifespan_starts_and_stops_cleanly():
    from fastapi.testclient import TestClient
    with TestClient(A.app) as c:
        assert c.get('/api/ai/status').status_code == 200

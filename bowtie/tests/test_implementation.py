from attrs import frozen
import pytest

from bowtie._core import HarnessClient, Implementation, Restarted


@frozen
class _FakeCommand:
    name: str

    def to_request(self, registry):
        return {"cmd": self.name}

    def from_response(self, response, registry):
        return response


class _ScriptedConnection:
    def __init__(self, outcomes):
        self._outcomes = list(outcomes)
        self.sent = []

    async def request(self, message):
        self.sent.append(message)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome


def test_known():
    assert "python-jsonschema" in Implementation.known()


@pytest.mark.asyncio
async def test_request_replays_once_after_restart():
    conn = _ScriptedConnection(
        [
            {"ok": True},
            Restarted(),
            {"ok": True},
            {"result": "done"},
        ],
    )
    client = HarnessClient(connection=conn, registry=None)  # type: ignore[arg-type]
    client, _ = await client.transition(_FakeCommand("init"))  # type: ignore[arg-type]

    response = await client.request(_FakeCommand("run"))  # type: ignore[arg-type]

    assert response == {"result": "done"}
    assert conn.sent == [
        {"cmd": "init"},
        {"cmd": "run"},
        {"cmd": "init"},
        {"cmd": "run"},
    ]


@pytest.mark.asyncio
async def test_request_does_not_recurse_when_replay_restarts():
    conn = _ScriptedConnection(
        [
            {"ok": True},
            Restarted(),
            Restarted(),
        ],
    )
    client = HarnessClient(connection=conn, registry=None)  # type: ignore[arg-type]
    client, _ = await client.transition(_FakeCommand("init"))  # type: ignore[arg-type]

    with pytest.raises(Restarted):
        await client.request(_FakeCommand("run"))  # type: ignore[arg-type]

    assert conn.sent == [
        {"cmd": "init"},
        {"cmd": "run"},
        {"cmd": "init"},
    ]

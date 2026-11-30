"""Unit tests for the ``Assistance/Ticket/Timeline/Solution`` endpoint mixin.

The tests cover listing, fetching, creating, updating, and deleting ticket
solutions, using the shared transport recorders to stub the four transport
helpers without any HTTP plumbing.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from glpi_python_client import GlpiProtocolError, PatchSolution, PostSolution
from glpi_python_client._async._testing import (
    FailingTransportRecorder,
    TransportRecorder,
)


async def test_list_get_update_delete_ticket_solutions(client: Any) -> None:
    """All four solution helpers target the solution timeline endpoint."""

    rec = TransportRecorder(
        get_payload=[
            {"type": "ITILSolution", "item": {"id": 1, "content": "x"}},
        ]
    )
    rec.install(client)
    sols = await client.list_ticket_solutions(7)
    assert sols[0].id == 1

    rec._get_payload = {"id": 1, "content": "x"}  # type: ignore[attr-defined]
    sol = await client.get_ticket_solution(7, 1)
    assert sol.id == 1

    await client.update_ticket_solution(7, 1, PatchSolution(content="<p>up</p>"))
    await client.delete_ticket_solution(7, 1, force=True)

    methods = [c["method"] for c in rec.calls]
    assert methods == ["GET", "GET", "PATCH", "DELETE"]
    endpoints = {c["endpoint"] for c in rec.calls if c["method"] != "GET"} | {
        c["endpoint"] for c in rec.calls if c["method"] == "GET"
    }
    assert any("Solution" in e for e in endpoints)


async def test_create_ticket_solution_uses_solution_endpoint(client: Any) -> None:
    """``create_ticket_solution`` targets the ticket solution endpoint."""

    rec = TransportRecorder()
    rec.install(client)
    await client.create_ticket_solution(9, PostSolution(content="ok"))
    call = rec.calls[0]
    assert call["endpoint"] == "Assistance/Ticket/9/Timeline/Solution"


# ---------------------------------------------------------------------------
# Answering a waiting solution (legacy v1 approval form)
# ---------------------------------------------------------------------------


class _FakeV1:
    """Stand-in for the v1 session that replays queued ``request_json`` answers."""

    def __init__(self, responses: list[object]) -> None:
        self.responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    async def request_json(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, object] | None = None,
        json_body: dict[str, object] | None = None,
        success_statuses: tuple[int, ...] = (200, 201, 204, 206),
        failure_message: str | None = None,
    ) -> object:
        self.calls.append({"method": method, "path": path, "json_body": json_body})
        return self.responses.pop(0)

    async def close(self) -> None:
        """No-op; the real session is closed with the client."""


@pytest.mark.parametrize(
    ("accepted", "flag"), [(True, "add_close"), (False, "add_reopen")]
)
async def test_answer_ticket_solution_posts_the_approval_form(
    client: Any, accepted: bool, flag: str
) -> None:
    """One v1 ``POST ITILFollowup`` with the answer's flag and the rendered text."""

    fake = _FakeV1([{"id": 501, "message": ""}])
    client._v1 = fake  # type: ignore[assignment]

    followup_id = await client.answer_ticket_solution(
        42, accepted=accepted, content="Works **now**"
    )

    assert followup_id == 501
    assert fake.calls == [
        {
            "method": "POST",
            "path": "ITILFollowup",
            "json_body": {
                "input": {
                    "itemtype": "Ticket",
                    "items_id": 42,
                    "content": "<p>Works <strong>now</strong></p>",
                    flag: 1,
                }
            },
        }
    ]


@pytest.mark.parametrize("payload", [{"message": ""}, {"id": True}, {"id": "x"}, []])
async def test_answer_ticket_solution_without_a_followup_id_is_a_protocol_error(
    client: Any, payload: object
) -> None:
    """An answer GLPI reports without a numeric followup id raises."""

    client._v1 = _FakeV1([payload])  # type: ignore[assignment]

    with pytest.raises(GlpiProtocolError):
        await client.answer_ticket_solution(42, accepted=True, content="ok")


async def test_answer_ticket_solution_needs_the_v1_session(client: Any) -> None:
    """Without a v1 session the answer raises the missing-session error."""

    assert client._v1 is None
    with pytest.raises(RuntimeError, match="v1 session"):
        await client.answer_ticket_solution(42, accepted=False, content="Not fixed")


# ---------------------------------------------------------------------------
# Generic error handling (this mixin's share of the shared failure suites)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.get_ticket_solution(1, 2),
        lambda c: c.list_ticket_solutions(1),
    ],
)
async def test_get_helpers_raise_on_failure_status(
    client: Any, call: Callable[[Any], Any]
) -> None:
    """Every read helper raises on a non-success status."""

    FailingTransportRecorder(404).install(client)
    with pytest.raises(ValueError):
        await call(client)


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.update_ticket_solution(1, 2, PatchSolution(content="<p>x</p>")),
    ],
)
async def test_update_helpers_raise_on_failure_status(
    client: Any, call: Callable[[Any], Any]
) -> None:
    """Every update helper raises on a non-success status."""

    FailingTransportRecorder(500).install(client)
    with pytest.raises(ValueError):
        await call(client)


@pytest.mark.parametrize(
    "call",
    [
        lambda c: c.delete_ticket_solution(1, 2, force=True),
    ],
)
async def test_delete_helpers_raise_on_failure_status(
    client: Any, call: Callable[[Any], Any]
) -> None:
    """Every delete helper raises on a non-success status."""

    FailingTransportRecorder(500).install(client)
    with pytest.raises(ValueError):
        await call(client)

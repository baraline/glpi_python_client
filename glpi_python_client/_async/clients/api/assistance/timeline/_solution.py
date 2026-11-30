"""GLPI ``/Assistance/Ticket/{id}/Timeline/Solution`` mixin.

The mixin exposes list, fetch, create, update, and delete helpers for the
ticket solution timeline endpoint using the ``api_schema`` solution models,
and answers a waiting solution through GLPI's legacy v1 approval form.

Notes
-----
The live GLPI v2 server returns each entry of the list endpoint wrapped
in a ``{"type": "ITILSolution", "item": {...}}`` envelope, even though
the OpenAPI contract documents a flat array of ``ITILSolution``. Real
behaviour wins over the contract, so :func:`list_ticket_solutions`
unwraps the envelope through the shared
:meth:`~glpi_python_client._async.clients.commons._transport.TransportMixin._resource_list`
helper and tolerates both shapes.
"""

from __future__ import annotations

from pydantic import TypeAdapter

from glpi_python_client._async.clients.commons._constants import (
    SOLUTION_SUFFIX,
    TICKET_ENDPOINT,
    GlpiId,
)
from glpi_python_client._async.clients.commons._transport import TransportMixin
from glpi_python_client._errors import GlpiProtocolError
from glpi_python_client.models.api_schema._content import (
    GlpiMarkdownContent,
    restoring_content_faults,
)
from glpi_python_client.models.api_schema.assistance.timeline._solution import (
    DeleteSolution,
    GetSolution,
    PatchSolution,
    PostSolution,
)

_V1_FEATURE_LABEL = "solution answers"
_FOLLOWUP_RESOURCE = "ITILFollowup"
_TICKET_ITEMTYPE = "Ticket"
_CONTENT: TypeAdapter[str | None] = TypeAdapter(GlpiMarkdownContent)
"""Renders an answer's Markdown exactly as a followup body is rendered."""


class SolutionMixin(TransportMixin):
    """CRUD helpers for the ticket solution timeline endpoint."""

    async def list_ticket_solutions(self, ticket_id: GlpiId) -> list[GetSolution]:
        """List all solutions linked to one ticket.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the parent ticket.

        Returns
        -------
        list[GetSolution]
            Solutions returned by the GLPI server, with the timeline
            envelope unwrapped where present.
        """

        return await self._resource_list(
            f"{TICKET_ENDPOINT}/{ticket_id}/{SOLUTION_SUFFIX}",
            GetSolution,
            failure_message=f"Failed to list solutions for ticket {ticket_id}",
            unwrap_envelope=True,
        )

    async def get_ticket_solution(
        self, ticket_id: GlpiId, solution_id: GlpiId
    ) -> GetSolution:
        """Fetch one ticket solution by identifier.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the parent ticket.
        solution_id : GlpiId
            Numeric identifier of the solution to retrieve.

        Returns
        -------
        GetSolution
            Validated solution payload.

        Raises
        ------
        GlpiStatusError
            If the GLPI server returns a non-success HTTP status.
        """

        return await self._resource_get(
            f"{TICKET_ENDPOINT}/{ticket_id}/{SOLUTION_SUFFIX}/{solution_id}",
            GetSolution,
            failure_message=(
                f"Failed to get solution {solution_id} on ticket {ticket_id}"
            ),
        )

    async def create_ticket_solution(
        self, ticket_id: GlpiId, solution: PostSolution
    ) -> int:
        """Create one solution on a ticket.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the parent ticket.
        solution : PostSolution
            Request body describing the solution to create.

        Returns
        -------
        int
            Identifier assigned by the GLPI server to the new solution.

        Raises
        ------
        GlpiStatusError
            If the GLPI server returns a non-success HTTP status.
        GlpiProtocolError
            If the create response is missing the ``id`` field.
        """

        return await self._resource_create(
            f"{TICKET_ENDPOINT}/{ticket_id}/{SOLUTION_SUFFIX}",
            solution,
            failure_message=f"Failed to create solution on ticket {ticket_id}",
            missing_message="GLPI solution create response did not include an ID",
            id_keys=("id", "solution_id"),
            log_message_factory=(
                lambda new_id: f"API created solution {new_id} on ticket {ticket_id}"
            ),
        )

    async def update_ticket_solution(
        self,
        ticket_id: GlpiId,
        solution_id: GlpiId,
        solution: PatchSolution,
    ) -> None:
        """Update one ticket solution with a partial body.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the parent ticket.
        solution_id : GlpiId
            Numeric identifier of the solution to update.
        solution : PatchSolution
            Partial request body.

        Returns
        -------
        None

        Raises
        ------
        GlpiStatusError
            If the GLPI server returns a non-success HTTP status.
        """

        await self._resource_update(
            f"{TICKET_ENDPOINT}/{ticket_id}/{SOLUTION_SUFFIX}/{solution_id}",
            solution,
            failure_message=(
                f"Failed to update solution {solution_id} on ticket {ticket_id}"
            ),
            log_message=f"API updated solution {solution_id} on ticket {ticket_id}",
        )

    async def delete_ticket_solution(
        self,
        ticket_id: GlpiId,
        solution_id: GlpiId,
        *,
        force: bool | None = None,
    ) -> None:
        """Delete one ticket solution by identifier.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the parent ticket.
        solution_id : GlpiId
            Numeric identifier of the solution to delete.
        force : bool | None, optional
            When ``True`` the solution is permanently deleted instead of
            being moved to the trash.

        Returns
        -------
        None

        Raises
        ------
        GlpiStatusError
            If the GLPI server returns a non-success HTTP status.
        """

        await self._resource_delete(
            f"{TICKET_ENDPOINT}/{ticket_id}/{SOLUTION_SUFFIX}/{solution_id}",
            failure_message=(
                f"Failed to delete solution {solution_id} on ticket {ticket_id}"
            ),
            log_message=f"API deleted solution {solution_id} on ticket {ticket_id}",
            force=force,
            delete_model_cls=DeleteSolution,
        )

    async def answer_ticket_solution(
        self, ticket_id: GlpiId, *, accepted: bool, content: str
    ) -> int:
        """Accept or refuse a ticket's waiting solution, with the answer as a followup.

        This is GLPI's approval form, sent through the legacy v1 API: one
        ``POST ITILFollowup`` carrying ``add_close`` to accept or
        ``add_reopen`` to refuse. GLPI adds a public followup holding
        ``content`` and records the answer on the solution. No v2 route does
        this: a ``PATCH`` of the solution's ``status`` changes that field
        only, so the ticket stays solved, no approver is set and no followup
        is added.

        Measured on a GLPI 11 server exposing both APIs, on a solved ticket
        whose solution was waiting:

        * accepted: the solution reads ``ACCEPTED`` with the API user as
          approver, and the ticket is closed (status ``6``);
        * refused: the solution reads ``REFUSED`` and the ticket leaves
          *Solved*, for status ``1`` (New) on a ticket with no one assigned.

        Other ticket states were not measured. GLPI's form asks a reason for
        a refusal, so pass a non-empty ``content`` when ``accepted`` is
        ``False``.

        Parameters
        ----------
        ticket_id : GlpiId
            Numeric identifier of the ticket whose solution is answered.
        accepted : bool
            ``True`` accepts the solution, ``False`` refuses it.
        content : str
            The answer, in Markdown, rendered to GLPI's HTML like any
            followup body.

        Returns
        -------
        int
            Identifier of the followup GLPI created for the answer.

        Raises
        ------
        RuntimeError
            If the client has no v1 session (``v1_base_url`` and
            ``v1_user_token``).
        GlpiContentError
            If ``content`` cannot be rendered to HTML.
        GlpiStatusError
            If the v1 server returns a non-success HTTP status.
        GlpiProtocolError
            If the answer carries no followup id.
        """

        v1 = self._require_v1_session(_V1_FEATURE_LABEL)
        with restoring_content_faults():
            html = _CONTENT.dump_python(content)
        answer = "accept" if accepted else "refuse"
        payload = await v1.request_json(
            "POST",
            _FOLLOWUP_RESOURCE,
            json_body={
                "input": {
                    "itemtype": _TICKET_ITEMTYPE,
                    "items_id": ticket_id,
                    "content": html,
                    ("add_close" if accepted else "add_reopen"): 1,
                }
            },
            failure_message=f"Failed to {answer} the solution of ticket {ticket_id}",
        )
        new_id = payload.get("id") if isinstance(payload, dict) else None
        if new_id is None or isinstance(new_id, bool):
            raise GlpiProtocolError(
                f"GLPI solution answer response missing the followup id: {payload!r}"
            )
        try:
            return int(new_id)
        except (TypeError, ValueError) as exc:
            raise GlpiProtocolError(
                "GLPI solution answer response has a non-numeric followup id: "
                f"{payload!r}"
            ) from exc


__all__ = ["SolutionMixin"]

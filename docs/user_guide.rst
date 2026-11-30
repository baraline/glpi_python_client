User Guide
==========

The ``glpi_python_client`` package exposes two high-level clients
whose surface is built from contract-aligned per-endpoint mixins:

* :class:`glpi_python_client.GlpiClient` — synchronous, blocking
  client.
* :class:`glpi_python_client.AsyncGlpiClient` — asynchronous client
  doing real non-blocking I/O on the event loop.

Neither is a wrapper around the other; both are the same code, as
*Sync vs async surface* below explains.

Both clients speak the GLPI **v2** high-level API and fall back to the
legacy v1 API for features that are not exposed by v2, currently
binary document uploads, the ``Fields`` plugin custom-field
helpers and the ticket pending-reason item methods. They expose the exact same endpoint methods and accept the
same constructor arguments.
Public methods always return Pydantic models (or simple Python types)
and never raw dictionaries.

.. contents::
   :local:
   :depth: 2

How this guide is organised
---------------------------

The guide is split into the following sections:

1. **Creating a client** — how to instantiate either client from
   explicit parameters or from environment variables.
2. **Sync vs async surface** — when to pick which client and how both
   are produced from a single source.
3. **Seed data for the examples** — a self-contained snippet that
   creates the records reused by every later example. Run it once on a
   throwaway GLPI instance to follow along.
4. **GLPI API interface** — the contract-aligned helpers that map
   one-to-one to GLPI v2 endpoints (tickets, timeline, team members,
   users, locations, entities, documents, computers, contracts).
5. **Added functionalities** — helpers built on top of the API mixins:
    the ``Fields`` plugin custom-field helpers, the aggregated ticket
    context view, and the reporting helpers.
6. **End-to-end examples** — full workflows that combine the previous
   building blocks.
7. **Error handling** — the public exception hierarchy, what each
   branch means, and how retries behave.

The sample snippets in sections 3 to 6 use the synchronous
:class:`GlpiClient`. Every snippet works on the asynchronous client by
replacing ``with ... as client:`` with ``async with ... as client:`` and
prefixing every client method call with ``await`` — the public method
names and signatures are identical.

.. _create-a-client:

1. Create a client
------------------

Provide the GLPI v2 API URL and at least one complete authentication
pair. The OAuth password grant accepts either ``client_id`` /
``client_secret``, ``username`` / ``password``, or both pairs at once.

.. code-block:: python

   from glpi_python_client import GlpiClient

   with GlpiClient(
       glpi_api_url="https://glpi.example.com/api.php/v2",
       server_timezone="Europe/Paris",
       client_id="oauth-client-id",
       client_secret="oauth-client-secret",
       username="api-user",
       password="api-password",
       glpi_entity=1,
       glpi_profile=4,
   ) as client:
       tickets = client.search_tickets("status==1", limit=10)
       for ticket in tickets:
           print(ticket.id, ticket.name)

The asynchronous client takes the same arguments and is used inside an
``async with`` block:

.. code-block:: python

   import asyncio

   from glpi_python_client import AsyncGlpiClient


   async def main() -> None:
       async with AsyncGlpiClient(
           glpi_api_url="https://glpi.example.com/api.php/v2",
           server_timezone="Europe/Paris",
           client_id="oauth-client-id",
           client_secret="oauth-client-secret",
           username="api-user",
           password="api-password",
       ) as client:
           tickets = await client.search_tickets("status==1", limit=10)
           for ticket in tickets:
               print(ticket.id, ticket.name)


   asyncio.run(main())

Optional constructor arguments
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

* ``glpi_entity`` — numeric GLPI entity ID sent as the ``GLPI-Entity`` header.
* ``glpi_profile`` — numeric GLPI profile ID sent as the ``GLPI-Profile`` header.
* ``entity_recursive`` — when ``True`` the request scope includes child
  entities.
* ``language`` — value of the ``Accept-Language`` header (defaults to
  ``"en_GB"``).
* ``verify_ssl`` — set to ``False`` only on test instances with
  self-signed certificates.
* ``max_retries`` — automatic retries after the first attempt (default
  ``2``, so 3 attempts in total); ``0`` disables retrying. See
  :ref:`retry-behaviour`.
* ``retry_wait_seconds`` — pause between two attempts (default 3 seconds).
* ``auth_token_refresh`` — number of seconds before token expiry at
  which the auth manager proactively refreshes the OAuth access token.
* ``v1_base_url`` and ``v1_user_token`` — together enable the legacy v1
    fallback used by :meth:`GlpiClient.upload_document` and the
    ``Fields`` plugin helpers such as
    :meth:`GlpiClient.get_ticket_custom_fields`, and the ticket
    pending-reason methods such as
    :meth:`GlpiClient.set_ticket_pending_reason`.

``from_env``
~~~~~~~~~~~~

When the same configuration is already exposed through environment
variables, :meth:`GlpiClient.from_env` (and
:meth:`AsyncGlpiClient.from_env`) read the ``GLPI_``-prefixed keys and
build the client for you:

* ``GLPI_API_URL``
* ``GLPI_CLIENT_ID`` and ``GLPI_CLIENT_SECRET``
* ``GLPI_USERNAME`` and ``GLPI_PASSWORD``
* ``GLPI_ENTITY``, ``GLPI_PROFILE``, ``GLPI_ENTITY_RECURSIVE``
* ``GLPI_SERVER_TIMEZONE`` -- **required**. IANA name of the timezone the
  GLPI server runs in (e.g. ``Europe/Paris``). GLPI does not advertise it,
  and it is needed to interpret the timestamps the server sends without an
  offset. There is no default: guessing UTC against a Europe/Paris instance
  shifts those values by an hour or two and never raises.
* ``GLPI_LANGUAGE``, ``GLPI_VERIFY_SSL``
* ``GLPI_MAX_RETRIES``, ``GLPI_RETRY_WAIT_SECONDS`` -- see :ref:`retry-behaviour`.
* ``GLPI_V1_BASE_URL``, ``GLPI_V1_USER_TOKEN``, ``GLPI_V1_APP_TOKEN``

.. code-block:: python

   from glpi_python_client import AsyncGlpiClient, GlpiClient

   sync_client = GlpiClient.from_env()
   async_client = AsyncGlpiClient.from_env()

.. _sync-vs-async:

2. Sync vs async surface
------------------------

Both :class:`GlpiClient` and :class:`AsyncGlpiClient` expose the same
public endpoint methods. The parity is enforced by a unit test so any
new sync endpoint is automatically reflected on the async client.

When to pick which
~~~~~~~~~~~~~~~~~~

* Use :class:`GlpiClient` for plain Python scripts, CLI tools, cron
  entries, and synchronous services. No event loop, no ``await``.
* Use :class:`AsyncGlpiClient` when your application already runs an
  event loop (for example a FastAPI or aiohttp service, an async CLI,
  or a Jupyter notebook cell), or when you want concurrent fan-out.

How the two clients stay in step
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Both clients are the same code. The asynchronous tree is written by hand
and the synchronous one is *generated* from it: a build step strips
``async``/``await`` and renames the handful of tokens that differ between
the two surfaces. The generated tree is committed, and CI regenerates it
and fails on any difference, so the two cannot drift apart.

This is why the endpoint surfaces are identical and why a fix never has
to be applied twice. It also means neither client is a wrapper around the
other: :class:`AsyncGlpiClient` performs real non-blocking I/O on the
event loop, and :class:`GlpiClient` performs real blocking I/O with no
thread pool, no executor, and no coroutine scheduling.

Exactly one module is maintained separately for each surface, because the
two need genuinely different primitives rather than differently-spelled
ones:

* **Fan-out.** Aggregating helpers such as
  :meth:`AsyncGlpiClient.get_ticket_context` issue several GLPI calls
  through a shared ``gather`` helper. On the async surface that is
  :func:`asyncio.gather` and the calls overlap; on the sync surface the
  arguments have already been evaluated by the time ``gather`` is
  entered, so the same expression means "one after the other". The
  calling code is identical.
* **The auth lock.** :class:`AsyncGlpiClient` uses an
  :class:`asyncio.Lock` and :class:`GlpiClient` a
  :class:`threading.Lock`. Neither substitutes for the other. A
  :class:`threading.Lock` on the event loop would be held across an
  ``await``, so a second task waiting on it would block the loop and the
  task holding it could never resume to release it. An
  :class:`asyncio.Lock` in the sync client would bind itself to whichever
  event loop first contended it, breaking the guarantee that one
  :class:`GlpiClient` may be shared across threads.

Pagination helpers (``iter_search_tickets``, ``iter_search_users``,
``iter_search_entities``) are exposed as **async generators** on the
async client. Iterate them with ``async for`` to walk every page
without blocking the event loop:

.. code-block:: python

   async for batch in client.iter_search_tickets("status==1", batch_size=200):
       for ticket in batch:
           ...

The synchronous versions of the same helpers issue the calls
sequentially.

Bounding concurrency
~~~~~~~~~~~~~~~~~~~~

There is no thread pool to size and no ``executor`` argument: the async
client issues real non-blocking requests, so concurrency is bounded by
the underlying HTTP connection pool rather than by worker threads.

To keep a large fan-out from overwhelming the GLPI server, bound it on
your side with an :class:`asyncio.Semaphore`:

.. code-block:: python

   import asyncio

   from glpi_python_client import AsyncGlpiClient


   async def main() -> None:
       limit = asyncio.Semaphore(8)

       async with AsyncGlpiClient.from_env() as client:

           async def fetch(ticket_id: int):
               async with limit:
                   return await client.get_ticket(ticket_id)

           tickets = await asyncio.gather(*(fetch(i) for i in range(1, 101)))
           print(len(tickets))


   asyncio.run(main())

.. _seed-data:

3. Seed data for the examples
-----------------------------

Every later snippet operates on a small, predictable set of records.
Run the seed coroutine below once against a throwaway GLPI instance to
materialise the records; the rest of the guide assumes the identifiers
it prints are available under the variable names ``location_id``,
``alice_id``, ``bob_id``, and ``ticket_id``.

.. warning::

   This guide intentionally creates and deletes real records. Always
   target a development or sandbox GLPI environment, never a production
   tenant.

.. code-block:: python

   from glpi_python_client import (
       GlpiClient,
       PostFollowup,
       PostLocation,
       PostTeamMember,
       PostTicket,
       PostUser,
   )


   def seed() -> dict[str, int]:
       """Create the demo records reused by the rest of the user guide."""

       with GlpiClient.from_env() as client:
           location_id = client.create_location(
               PostLocation(name="HQ Paris")
           )
           alice_id = client.create_user(
               PostUser(
                   username="alice.dupont",
                   password="initial-pwd",
                   password2="initial-pwd",
                   realname="Dupont",
                   firstname="Alice",
               )
           )
           bob_id = client.create_user(
               PostUser(
                   username="bob.martin",
                   password="initial-pwd",
                   password2="initial-pwd",
                   realname="Martin",
                   firstname="Bob",
               )
           )
           ticket_id = client.create_ticket(
               PostTicket(
                   name="Wi-Fi unreachable",
                   content="802.1X handshake fails on the 5 GHz radio.",
               )
           )
           client.add_ticket_team_member(
               ticket_id,
               PostTeamMember(type="User", id=bob_id, role="assigned"),
           )
           client.create_ticket_followup(
               ticket_id,
               PostFollowup(content="Reproduced on the lab laptop."),
           )
           return {
               "location_id": location_id,
               "alice_id": alice_id,
               "bob_id": bob_id,
               "ticket_id": ticket_id,
           }


   if __name__ == "__main__":
       print(seed())

Example output (identifiers vary across instances)::

   {'location_id': 7, 'alice_id': 21, 'bob_id': 22, 'ticket_id': 123}

A teardown snippet to drop the seed records once the walkthrough is
complete:

.. code-block:: python

   def cleanup(ids: dict[str, int]) -> None:
       """Delete the seed records previously created by ``seed``."""

       with GlpiClient.from_env() as client:
           client.delete_ticket(ids["ticket_id"], force=True)
           client.delete_user(ids["alice_id"], force=True)
           client.delete_user(ids["bob_id"], force=True)
           client.delete_location(ids["location_id"], force=True)

In the rest of the guide every snippet is wrapped in an
``with GlpiClient.from_env() as client:`` block. The integer
variables ``ticket_id``, ``alice_id``, ``bob_id``, and ``location_id``
are assumed to come from the seed dictionary above.

.. _api-interface:

4. GLPI API interface
---------------------

The helpers in this section map one-to-one to GLPI v2 endpoints. They
all return Pydantic models from the public package root.

Get / Post / Patch / Delete models
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Each GLPI resource is represented by four Pydantic models named after
the verb of the HTTP operation:

* ``Get<Name>`` — what the server returns from list and read endpoints.
* ``Post<Name>`` — request body for the create endpoint.
* ``Patch<Name>`` — partial body for the update endpoint.
* ``Delete<Name>`` — optional body for the delete endpoint (typically a
  single ``force`` flag).

The full set is re-exported from the package root, including
``GetTicket`` / ``PostTicket`` / ``PatchTicket`` / ``DeleteTicket``,
``GetUser`` / ``PostUser`` / ``PatchUser`` / ``DeleteUser``,
``GetLocation`` / ``PostLocation`` / ``PatchLocation`` / ``DeleteLocation``,
``GetITILCategory`` / ``PostITILCategory`` / ``PatchITILCategory`` /
``DeleteITILCategory``,
``GetEntity`` / ``PostEntity`` / ``PatchEntity`` / ``DeleteEntity``,
``GetGroup`` / ``PostGroup`` / ``PatchGroup`` / ``DeleteGroup``,
``UserAuthorization``,
``GetFollowup``, ``GetTicketTask``, ``GetSolution``, ``GetTimelineDocument``,
``GetTeamMember``, and ``GetDocument`` together with their post / patch /
delete variants. The read-only ``GetDocumentItem`` and ``FollowupDocuments``
have no post / patch / delete variants.

All models inherit from a permissive base: the GLPI server is the
authoritative validator, so any extra keys returned by the live server
flow into the public ``extra_payload`` attribute rather than raising a
validation error. Caller-provided ``extra_payload`` keys win over
ambient extras when both are present.

.. code-block:: python

   from glpi_python_client import PostTicket

   ticket = PostTicket(
       name="Printer offline",
       content="The third-floor printer cannot be reached.",
       extra_payload={"_room_code": "PAR-3F-12"},
   )
   new_id = client.create_ticket(ticket)

   fetched = client.get_ticket(new_id)
   print(fetched.id, fetched.name)
   print(fetched.extra_payload)

Example output::

   124 Printer offline
   {'_room_code': 'PAR-3F-12'}

Tickets
~~~~~~~

The ticket mixin exposes search, fetch, create, update, and delete
helpers under ``/Assistance/Ticket``.

.. code-block:: python

   from glpi_python_client import PatchTicket

   client.update_ticket(
       ticket_id,
       PatchTicket(content="Updated diagnosis: radius timeout."),
   )
   ticket = client.get_ticket(ticket_id)
   print(ticket.id, ticket.name, ticket.status)

   results = client.search_tickets("status==1", limit=3)
   for t in results:
       print(t.id, t.name)

Example output::

   123 Wi-Fi unreachable id=1 name='New'
   123 Wi-Fi unreachable
   124 Printer offline
   125 VPN drops

``force=True`` on :meth:`GlpiClient.delete_ticket` permanently deletes
the ticket; omit it (or pass ``force=False``) to send the record to the
GLPI trash. ``search_tickets`` accepts a raw RSQL filter string and
forwards ``limit`` / ``start`` to the API for pagination.

Ticket timeline
~~~~~~~~~~~~~~~

The ticket timeline groups followups, tasks, solutions, and document
links under ``/Assistance/Ticket/{id}/Timeline/{Followup|Task|Solution|Document}``.
Each subresource exposes the same ``list_ / get_ / create_ / update_ /
delete_`` shape (``link_`` / ``unlink_`` for documents).

.. code-block:: python

   from glpi_python_client import (
       PostFollowup,
       PostSolution,
       PostTicketTask,
   )

   followup_id = client.create_ticket_followup(
       ticket_id,
       PostFollowup(content="Triaged: ongoing"),
   )
   task_id = client.create_ticket_task(
       ticket_id,
       PostTicketTask(content="On-site visit", duration=900),
   )
   solution_id = client.create_ticket_solution(
       ticket_id,
       PostSolution(content="Replaced the access point"),
   )

   followups = client.list_ticket_followups(ticket_id)
   tasks = client.list_ticket_tasks(ticket_id)
   solutions = client.list_ticket_solutions(ticket_id)

   print(len(followups), len(tasks), len(solutions))
   print(followups[0].content)

Example output::

   2 1 1
   Reproduced on the lab laptop.

.. note::

   The live GLPI v2 server returns each timeline list entry wrapped in a
   ``{"type": ..., "item": {...}}`` envelope, even when the OpenAPI
   contract documents a flat array. The client unwraps that envelope
   transparently for ``list_ticket_followups``, ``list_ticket_tasks``,
   ``list_ticket_solutions``, and ``list_ticket_timeline_documents``.

A waiting solution is answered the way a requester answers it in GLPI:
``answer_ticket_solution`` sends GLPI's approval form through the legacy v1
API, so it needs ``v1_base_url`` and ``v1_user_token``. GLPI adds a public
followup holding the text and records the answer on the solution.

.. code-block:: python

   # Accept: the solution reads ACCEPTED and the ticket is closed.
   followup_id = client.answer_ticket_solution(
       ticket_id, accepted=True, content="Works again, thanks."
   )

   # Refuse: the solution reads REFUSED and the ticket leaves Solved.
   followup_id = client.answer_ticket_solution(
       ticket_id, accepted=False, content="Still down after the reboot."
   )

Patching a solution's ``status`` through v2 changes that field only: the
ticket stays solved, no approver is set and no followup is added. GLPI's
form asks a reason for a refusal, so pass a non-empty text.

Team members
~~~~~~~~~~~~

Team members are managed via ``/Assistance/Ticket/{id}/TeamMember``.

.. code-block:: python

   from glpi_python_client import PostTeamMember

   client.add_ticket_team_member(
       ticket_id,
       PostTeamMember(type="User", id=alice_id, role="observer"),
   )
   members = client.list_ticket_team_members(ticket_id)
   for m in members:
       print(m.id, m.type, m.name, m.role)

   client.remove_ticket_team_member(
       ticket_id,
       team_member_id=members[0].id,
   )

Example output::

   22 User bob.martin assigned
   21 User alice.dupont observer

The OpenAPI contract marks the ``id`` field as read-only, but the live
server requires it on the ``POST`` body. The client honours the live
behaviour and exposes ``id`` as a writable field on
:class:`glpi_python_client.PostTeamMember`.

Users, locations, entities
~~~~~~~~~~~~~~~~~~~~~~~~~~

Each of these resources exposes the same ``search_ / get_ / create_ /
update_ / delete_`` shape:

.. code-block:: python

   alice = client.get_user(alice_id)
   print(alice.id, alice.username, alice.realname, alice.firstname)

   matches = client.search_users(f"username=={alice.username}")
   print([(u.id, u.username) for u in matches])

   location = client.get_location(location_id)
   print(location.id, location.name)

   entities = client.search_entities(limit=2)
   for e in entities:
       print(e.id, e.name, e.completename)

Example output::

   21 alice.dupont Dupont Alice
   [(21, 'alice.dupont')]
   7 HQ Paris
   0 Root entity Root entity
   1 Paris Root entity > Paris

Documents
~~~~~~~~~

Document metadata is handled with the standard ``Get/Post/Patch/Delete``
helpers under ``/Management/Document``. Binary content goes through two
dedicated helpers:

.. code-block:: python

   uploaded_id = client.upload_document(
       filename="diagnostic.txt",
       content=b"link layer ok\nradius timeout 3s\n",
       mime_type="text/plain",
       ticket_id=ticket_id,
   )
   print("uploaded document", uploaded_id)

   raw_bytes = client.download_document_content(uploaded_id)
   print(len(raw_bytes), "bytes downloaded")

Example output::

   uploaded document 88
   34 bytes downloaded

``upload_document`` requires the legacy v1 session to be configured on
the client (``v1_base_url`` and ``v1_user_token``) because the GLPI v2
contract does not advertise a binary upload endpoint.

Group recursion and user authorizations
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

GLPI lets a group, and a user's profile in an entity, apply to the
sub-entities of that entity too. The v2 API cannot set either: its ``Group``
schema has no ``is_recursive`` property (a v2 create silently drops the key)
and it has no route at all for a user's profile and entity authorizations.
Five helpers go through the legacy v1 session instead (``v1_base_url`` and
``v1_user_token``); without one they raise ``RuntimeError``.

* ``set_group_recursive(group_id, recursive=True)`` sets the flag on one
  group.
* ``list_user_authorizations(user_id)`` returns the user's profiles as
  :class:`~glpi_python_client.UserAuthorization` rows: the row ``id``, the
  ``profile_id`` and ``entity_id``, and the ``is_recursive``, ``is_dynamic``
  and ``is_default_profile`` flags.
* ``add_user_authorization(user_id, profile_id=..., entity_id=...,
  recursive=False)`` grants a profile in an entity and returns the new row id.
* ``update_user_authorization(authorization_id, entity_id=None,
  recursive=None)`` moves a row to another entity or changes its recursion;
  with neither argument it raises ``GlpiValidationError`` without a request.
* ``delete_user_authorization(authorization_id)`` removes a row.

The v1 API answers a refused write with a success status and a body such as
``[{"7": false, "message": "..."}]``. These helpers raise
``GlpiProtocolError`` with that message instead of returning as if it had
worked.

.. code-block:: python

   await client.set_group_recursive(119)
   rows = await client.list_user_authorizations(2568)
   await client.update_user_authorization(rows[0].id, entity_id=493, recursive=True)

Writing the take-into-account stamp
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

GLPI stamps ``take_into_account_date`` on a ticket the first time an account
allowed to take it into account writes to it, which makes the time-to-own
statistic nearly zero for a ticket a connector has just created. The v2
``Ticket`` schema exposes the date as read-only and ignores the
``_do_not_compute_takeintoaccount`` flag, so both helpers below go through the
legacy v1 session (``v1_base_url`` and ``v1_user_token``); without one they
raise ``RuntimeError``, and a refused write raises ``GlpiProtocolError``.

* ``change_ticket_take_into_account(ticket_id, *, take_into_account_date,
  take_into_account_duration, do_not_compute=True, disable_notifications=True)``
  writes the date (an aware value is converted to ``server_timezone``, a
  naive one is taken as already on it) and the duration in seconds. GLPI
  writes a null date whenever the duration is 0.
* ``clear_ticket_take_into_account(ticket_id, *, do_not_compute=True,
  disable_notifications=True)`` is that change with a null date and a 0
  duration.

``do_not_compute`` sends ``_do_not_compute_takeintoaccount``, which keeps GLPI
from stamping the ticket again in the same write; with it off, a clear made
by an account allowed to take the ticket into account is undone at once.
``disable_notifications`` sends ``_disablenotif``, which suppresses the
"ticket updated" notification. GLPI tests ``_disablenotif`` for presence, so a
``False`` flag is left out of the request rather than sent as ``false``. Read
the result back with ``get_ticket`` (``take_into_account_date`` and
``take_into_account_duration``).

.. code-block:: python

   await client.clear_ticket_take_into_account(321)
   await client.change_ticket_take_into_account(
       321,
       take_into_account_date=datetime(2026, 11, 2, 9, 30, tzinfo=UTC),
       take_into_account_duration=600,
       disable_notifications=False,
   )

Documents linked to a followup
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

GLPI's editor links an image pasted into a followup to the followup, not to
the ticket, so ``list_ticket_timeline_documents`` never returns it. Two
helpers read those links through the legacy v1 session (``v1_base_url`` and
``v1_user_token``); without one they raise ``RuntimeError``.

``list_item_documents(itemtype, items_id)`` returns the document links of any
item as :class:`~glpi_python_client.GetDocumentItem` rows: the link ``id``, the
``documents_id``, the ``itemtype`` and ``items_id`` it names, and a
``timeline_position``. It does not filter anything, private followups
included. A page of 1000 rows or more raises ``GlpiValidationError`` rather
than return a possibly truncated list.

``list_ticket_followup_documents(ticket_id, *, include_private=False)`` walks
the ticket's followups and returns one
:class:`~glpi_python_client.FollowupDocuments` per followup, in ascending
followup id, holding the followup and its links (an empty list for a followup
without any). By default private followups, and followups whose ``is_private``
flag is missing, are dropped and not queried; pass ``include_private=True`` to
keep them all.

.. code-block:: python

   for entry in client.list_ticket_followup_documents(ticket_id):
       for link in entry.documents:
           print(entry.followup.id, link.documents_id, link.timeline_position)

``timeline_position`` is a :class:`~glpi_python_client.GlpiTimelinePosition`.
``GlpiTimelinePosition.NO_TIMELINE`` (-1) names the value GLPI gives a link
that sits outside the ticket timeline, such as an image pasted into a
followup. It is an alias of ``INVALID``, which keeps its meaning.

The followup route was measured against a live server. Tasks and solutions
were not measured, so no helper walks them.

Assets
~~~~~~

The asset mixins map to ``/Assets/*``. GLPI models roughly two dozen
asset itemtypes (computers, monitors, printers, network equipment, and
so on), and this client currently implements only ``Computer`` -- there
is no ``search_monitors`` or ``get_printer``. Treat ``Computer`` as the
one supported asset type rather than a stand-in for the rest of the
family.

``search_ / get_ / create_ / update_ / delete_`` follow the same shape
as the other resources, with ``iter_search_computers`` for streaming
pagination and the same ``rsql_filter`` / ``limit`` / ``start`` /
``sort`` arguments as ``search_tickets``:

.. code-block:: python

   from glpi_python_client import PatchComputer, PostComputer

   computer_id = client.create_computer(
       PostComputer(name="ws-1042", serial="PF3KL9QJ")
   )
   client.update_computer(
       computer_id, PatchComputer(comment="Reimaged for the finance team")
   )
   computer = client.get_computer(computer_id)
   print(computer.id, computer.name, computer.serial)

   results = client.search_computers("name==ws-1042", limit=5)
   for c in results:
       print(c.id, c.name)

Example output::

   1042 ws-1042 PF3KL9QJ
   1042 ws-1042

Linking a computer to a contract
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A computer's coverage contracts are tracked as links under
``/Assets/Computer/{id}/Contract``, exposed as
``list_computer_contracts``, ``get_computer_contract``,
``link_computer_contract``, ``update_computer_contract``, and
``unlink_computer_contract``:

.. code-block:: python

   from glpi_python_client import IdNameRef, PostContract, PostContractItem

   contract_id = client.create_contract(PostContract(name="Dell ProSupport 2026"))

   link_id = client.link_computer_contract(
       computer_id, PostContractItem(contract=IdNameRef(id=contract_id))
   )
   for link in client.list_computer_contracts(computer_id):
       print(link.id, link.itemtype, link.items_id)

   client.unlink_computer_contract(computer_id, link_id, force=True)

Example output::

   17 Computer 1042

The underlying ``Contract_Item`` GLPI resource is shared by every asset
type, so ``PostContractItem`` and ``PatchContractItem`` both carry an
``itemtype`` field typed as a free string rather than an enum --
nothing stops a caller from writing ``"Computre"``. Because of that,
``link_computer_contract`` and ``update_computer_contract`` ignore
whatever ``itemtype`` and ``items_id`` are set on the body passed in
and set both fields themselves from ``computer_id``. Pass only
``contract`` (and ``comment``, if the contract ever adds one); a typo
in the two identifying fields would otherwise attach the link to the
wrong kind of object with no error from either side.

Contracts
~~~~~~~~~

The contract mixin maps to ``/Management/Contract`` with the usual
``search_ / get_ / create_ / update_ / delete_`` shape and
``iter_search_contracts`` for streaming pagination:

.. code-block:: python

   from glpi_python_client import PatchContract, PostContract

   contract_id = client.create_contract(
       PostContract(name="Dell ProSupport 2026", number="CTR-2026-001")
   )
   client.update_contract(
       contract_id, PatchContract(comment="Renewed for another year")
   )
   contract = client.get_contract(contract_id)
   print(contract.id, contract.name, contract.date_begin)

   results = client.search_contracts("name==Dell ProSupport 2026", limit=5)
   for c in results:
       print(c.id, c.name)

Example output::

   501 Dell ProSupport 2026 2026-01-15
   501 Dell ProSupport 2026

.. warning::

   ``date_begin`` on :class:`~glpi_python_client.GetContract` and
   :class:`~glpi_python_client.PostContract` is a plain
   :class:`datetime.date`, not a :class:`~datetime.datetime`. The GLPI
   contract declares this field with ``format: date`` -- a contract has
   no time-of-day for its start. That choice is load-bearing, not
   cosmetic: the server-clock conversion in ``models/_base.py`` that
   rewrites timestamps into the configured ``server_timezone`` only
   touches values that are instances of :class:`datetime.datetime`, and
   a plain :class:`~datetime.date` is not one, so ``date_begin`` never
   enters that conversion. Had it been modelled as ``datetime`` it would
   have been eligible, and converting a midnight, offset-naive value
   between timezones can roll it onto the previous or next calendar
   day. Note the asymmetry: ``date_begin`` and ``date_end`` on
   ``ContractCost`` (below) *are* ``datetime`` fields, because the
   contract declares those two with ``format: date-time``. That
   difference comes from the GLPI contract itself and is not an
   inconsistency to reconcile.

Contract costs
^^^^^^^^^^^^^^

Cost lines live under ``/Management/Contract/{id}/Cost`` as a genuine
sub-resource with their own create, update, and delete endpoints:
``list_contract_costs``, ``get_contract_cost``,
``create_contract_cost``, ``update_contract_cost``, and
``delete_contract_cost``.

.. code-block:: python

   from glpi_python_client import PatchContractCost, PostContractCost

   cost_id = client.create_contract_cost(
       contract_id, PostContractCost(name="Year 1", cost=4200.0)
   )
   client.update_contract_cost(
       contract_id, cost_id, PatchContractCost(comment="Paid on invoice #88")
   )
   cost = client.get_contract_cost(contract_id, cost_id)
   print(cost.id, cost.name, cost.cost)

   print(len(client.list_contract_costs(contract_id)))

   client.delete_contract_cost(contract_id, cost_id, force=True)

Example output::

   9 Year 1 4200.0
   1

.. note::

   ``costs`` on :class:`~glpi_python_client.GetContract` is read-only:
   it comes back populated with references to the contract's cost
   lines, but the field does not exist at all on ``PostContract`` or
   ``PatchContract``. Write cost lines through
   ``create_contract_cost``, ``update_contract_cost``, and
   ``delete_contract_cost`` instead of trying to assign ``costs`` on
   the parent contract.

Contract types
^^^^^^^^^^^^^^

``/Dropdowns/ContractType`` is a plain dropdown: ``search_ / get_ /
create_ / update_ / delete_`` plus ``iter_search_contract_types``.
Unlike ``search_computers`` and ``search_contracts``, the contract-type
search helpers do not accept a ``sort`` argument.

.. code-block:: python

   from glpi_python_client import PostContractType

   type_id = client.create_contract_type(PostContractType(name="Maintenance"))
   contract_type = client.get_contract_type(type_id)
   print(contract_type.id, contract_type.name)

Example output::

   6 Maintenance

Assign the type -- and a renewal behaviour -- through the parent
contract:

.. code-block:: python

   from glpi_python_client import GlpiContractRenewalType, IdNameRef, PatchContract

   client.update_contract(
       contract_id,
       PatchContract(
           type=IdNameRef(id=type_id),
           renewal_type=GlpiContractRenewalType.TACIT,
       ),
   )

:class:`glpi_python_client.GlpiContractRenewalType` mirrors the three
values GLPI documents for ``Contract.renewal_type``: ``NONE`` (no
renewal), ``TACIT`` (automatic renewal), and ``EXPLICIT`` (manual
renewal).

Knowledge base
~~~~~~~~~~~~~~

The knowledge base mixins map to ``/Knowledgebase``. Articles and
categories expose the ``search_ / get_ / create_ / update_ / delete_``
shape; comments are nested under an article; revisions are read-only.
Article ``content`` and ``description`` accept and return Markdown; on
:class:`~glpi_python_client.GetKBArticle` they are properties over
``content_html`` and ``description_html``, converted on first read -- see
:ref:`content-conversion`, which matters here because searching the
knowledge base returns whole article bodies. An
article's ``categories`` association is read-only in the v2 GLPI contract,
so the client sets it through a legacy fallback — see
`Assigning categories`_.

.. note::

   The Knowledge base API was introduced in the GLPI High-Level API
   **2.2.0**. Instances serving an older API version (e.g. 2.1.0) do not
   expose ``/Knowledgebase`` and these helpers will raise a
   ``ValueError`` (HTTP 404).

.. code-block:: python

   from glpi_python_client import (
       PostKBArticle,
       PostKBArticleComment,
       PostKBCategory,
   )

   client.create_kb_category(PostKBCategory(name="Networking"))
   categories = client.search_kb_categories("name==Networking")
   print([c.name for c in categories])

   article_id = client.create_kb_article(
       PostKBArticle(
           name="Reset a Wi-Fi controller",
           content="Hold **reset** for 10s, then re-provision.",
           is_faq=True,
       )
   )
   client.create_kb_article_comment(
       article_id,
       PostKBArticleComment(comment="Confirmed on firmware 4.2."),
   )

   article = client.get_kb_article(article_id)
   print(article.id, article.name)

   faq = client.search_kb_articles("is_faq==1", limit=10)
   for entry in faq:
       print(entry.id, entry.name)

   revisions = client.list_kb_article_revisions(article_id)
   print(len(revisions), "revision(s)")

Example output::

   ['Networking']
   42 Reset a Wi-Fi controller
   42 Reset a Wi-Fi controller
   1 revision(s)

Assigning categories
^^^^^^^^^^^^^^^^^^^^^

On GLPI 11 the v2 API cannot write a KB article's categories (the nested
``categories[].id`` is ``readOnly`` and category writes are silently
dropped). GLPI 11 stores KB categories as a many-to-many relationship that
only the legacy ``apirest.php`` can write, so the client applies categories
through the legacy v1 session. Configure ``v1_base_url`` / ``v1_user_token``
(pointing at the legacy ``apirest.php``) and either pass ``categories`` on
create/update or call the helper directly. The supplied ids replace the
article's full category set; passing an empty list clears every category.

.. code-block:: python

   from glpi_python_client import IdNameRef

   # Categories set on create are applied via the legacy fallback. The
   # create is atomic: if the assignment fails, the new article is rolled
   # back and the error is re-raised.
   article_id = client.create_kb_article(
       PostKBArticle(
           name="Reset a Wi-Fi controller",
           content="Hold **reset** for 10s.",
           categories=[IdNameRef(id=14)],
       )
   )

   # Or set them explicitly at any time.
   client.set_kb_article_categories(article_id, [14])  # replace the full set
   client.set_kb_article_categories(article_id, [])    # clear all

Enums
~~~~~

Public IntEnum classes mirror the GLPI numeric constants and stay at
the package root for easy use in RSQL filters:
:class:`glpi_python_client.GlpiTicketStatus`,
:class:`glpi_python_client.GlpiTicketType`,
:class:`glpi_python_client.GlpiPriority`,
:class:`glpi_python_client.GlpiTaskState`,
:class:`glpi_python_client.GlpiSolutionStatus`,
:class:`glpi_python_client.GlpiTimelinePosition`,
:class:`glpi_python_client.GlpiUserAuthType`,
:class:`glpi_python_client.GlpiGlobalValidation`, and
:class:`glpi_python_client.GlpiContractRenewalType`.

.. code-block:: python

   from glpi_python_client import GlpiTicketStatus

   solved = client.search_tickets(
       f"status=={int(GlpiTicketStatus.SOLVED)}", limit=2
   )
   print([(t.id, t.name) for t in solved])

Example output::

   [(120, 'Replaced toner cartridge'), (121, 'Reset VPN profile')]

.. _added-functionalities:

5. Added functionalities
------------------------

The helpers in this section are not part of the GLPI contract. They are
small utilities the client builds on top of the API mixins.

Ticket custom fields via the Fields plugin
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The `Fields plugin <https://github.com/pluginsGLPI/fields>`_ exposes
ticket custom fields through the legacy v1 API rather than the GLPI v2
contract. Configure the client with ``v1_base_url`` and
``v1_user_token`` (or the matching ``GLPI_V1_*`` environment
variables), then use the discovery helpers when you need the plugin's
internal container and field names:

.. code-block:: python

   from glpi_python_client import GlpiClient

   with GlpiClient(
       glpi_api_url="https://glpi.example.com/api.php/v2",
       server_timezone="Europe/Paris",
       client_id="oauth-client-id",
       client_secret="oauth-client-secret",
       username="api-user",
       password="api-password",
       v1_base_url="https://glpi.example.com/apirest.php",
       v1_user_token="legacy-user-token",
   ) as client:
       containers = client.list_plugin_fields_containers(itemtype="Ticket")
       for container in containers:
           print(container.id, container.name)
           fields = client.list_plugin_fields_fields(container_id=container.id)
           print([field.name for field in fields])

       custom_fields = client.get_ticket_custom_fields(ticket_id)
       print(custom_fields)

       client.set_ticket_custom_fields(
           ticket_id,
           {
               "extrainfo": {
                   "extrainfofield": "<p>Handled by the NOC shift</p>",
               }
           },
       )

The high-level ``get_ticket_custom_fields`` /
``set_ticket_custom_fields`` pair uses the mapping
``{container_name: {field_name: value}}`` and automatically decides
whether the v1 plugin needs a row creation or an in-place update. Drop
to ``list_item_plugin_field_rows``, ``create_item_plugin_field_row``,
or ``update_item_plugin_field_row`` only when you need the raw v1 row
shape.

Pending reasons
~~~~~~~~~~~~~~~

A pause is ticket status ``4`` (Pending) plus at most one item linking
the ticket to an entry of the pending-reason catalogue. The catalogue is
read from the v2 API; the ticket's item needs the legacy v1 session
(``v1_base_url`` and ``v1_user_token``), because the v2 item schema does
not say *which* reason a ticket carries and no v2 route writes an item.
Without the v1 session the three ticket methods raise ``RuntimeError``.

.. code-block:: python

   from glpi_python_client import GlpiClient, GlpiTicketStatus, PatchTicket

   with GlpiClient(
       glpi_api_url="https://glpi.example.com/api.php/v2",
       server_timezone="Europe/Paris",
       client_id="oauth-client-id",
       client_secret="oauth-client-secret",
       username="api-user",
       password="api-password",
       v1_base_url="https://glpi.example.com/apirest.php",
       v1_user_token="legacy-user-token",
   ) as client:
       reasons = client.list_pending_reasons()
       reason = reasons[0]

       # The status is the caller's to set: the item alone does not pause.
       client.update_ticket(ticket_id, PatchTicket(status=GlpiTicketStatus.PENDING))
       item = client.set_ticket_pending_reason(
           ticket_id,
           reason.id,
           followup_frequency=reason.followup_frequency or 0,
           followups_before_resolution=reason.followups_before_resolution or 0,
       )
       print(item.pendingreasons_id)

       print(client.get_ticket_pending_reason(ticket_id))  # item or None

       client.clear_ticket_pending_reason(ticket_id)  # True, or False if none

Things worth knowing:

* ``set_ticket_pending_reason`` creates the item when the ticket has none
  and changes it otherwise, so it avoids GLPI's duplicate-key error
  unless another writer creates the item between its read and its write.
  It does **not** change the ticket status. An item set on a ticket that
  is not pending is stored but has no effect; GLPI removes an item when
  its ticket leaves status ``4``, but one set on a ticket that never was
  pending is not known to be cleaned up, so clear it explicitly.
* The item does not copy the catalogue's ``followup_frequency``: pass the
  frequencies wanted, or the item stores ``0``.
* ``clear_ticket_pending_reason`` leaves the ticket at status ``4``,
  without a reason. Leaving status ``4`` removes the item by itself.
* A reason id that is not in the catalogue is stored without error.
* None of these calls adds a followup to the timeline. The GLPI web
  interface pauses through a followup, which does.

Aggregated ticket context
~~~~~~~~~~~~~~~~~~~~~~~~~

:meth:`GlpiClient.get_ticket_context` runs the ticket fetch and the four
timeline list calls concurrently and returns a single
:class:`glpi_python_client.GlpiTicketContext` model:

.. code-block:: python

   bundle = client.get_ticket_context(ticket_id)
   print(bundle.ticket.id, bundle.ticket.name)
   print(
       len(bundle.followups),
       len(bundle.tasks),
       len(bundle.solutions),
       len(bundle.documents),
   )

Example output::

   123 Wi-Fi unreachable
   2 1 1 1

:meth:`GlpiTicketContext.to_markdown` renders the ticket title, a
metadata subtitle, and every timeline event (followups, tasks,
solutions, document links) as a single Markdown transcript. Events are
always ordered by ``date_creation``:

.. code-block:: python

   print(bundle.to_markdown())

Example output::

   # Ticket #123 — Wi-Fi unreachable
   > Status: New | Requester: Alice Dupont | Last edited by: Bob Martin | Created at: 2026-01-02T09:00:00+00:00 | Updated at: 2026-01-02T09:20:00+00:00

   ## Description

   802.1X handshake fails on the 5 GHz radio.

   ## Timeline

   ### Followup #45
   > Created by: Bob Martin | Created at: 2026-01-02T09:05:00+00:00

   Reproduced on the lab laptop.

   ### Task #12
   > Created by: Bob Martin | Created at: 2026-01-02T09:10:00+00:00 | Duration: 900s | State: Todo

   On-site visit.

   ### Solution #7
   > Created by: Bob Martin | Created at: 2026-01-02T09:20:00+00:00 | Status: Approved

   Replaced the access point.

   ## Documents
   - diagnostic.txt

Customising the Markdown output
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Pass a :class:`TicketMarkdownOptions` instance to select which sections
and metadata fields appear in the output. All flags default to ``True``
so the default call reproduces the full transcript shown above.

+-------------------------------+----------------------------------------------+
| Flag                          | Controls                                     |
+===============================+==============================================+
| ``include_description``       | ``## Description`` section                   |
+-------------------------------+----------------------------------------------+
| ``include_followups``         | Followup entries in ``## Timeline``          |
+-------------------------------+----------------------------------------------+
| ``include_tasks``             | Task entries in ``## Timeline``              |
+-------------------------------+----------------------------------------------+
| ``include_solutions``         | Solution entries in ``## Timeline``          |
+-------------------------------+----------------------------------------------+
| ``include_documents``         | ``## Documents`` section                     |
+-------------------------------+----------------------------------------------+
| ``show_status``               | ``Status`` in the ticket subtitle            |
+-------------------------------+----------------------------------------------+
| ``show_requester``            | ``Requester`` in the ticket subtitle         |
+-------------------------------+----------------------------------------------+
| ``show_editor``               | ``Last edited by`` in the ticket subtitle    |
+-------------------------------+----------------------------------------------+
| ``show_dates``                | All ticket-level date fields                 |
+-------------------------------+----------------------------------------------+
| ``show_event_author``         | ``Created by`` in event subtitles            |
+-------------------------------+----------------------------------------------+
| ``show_event_editor``         | ``Last edited by`` in event subtitles        |
+-------------------------------+----------------------------------------------+
| ``show_event_dates``          | All date fields in event subtitles           |
+-------------------------------+----------------------------------------------+
| ``show_event_state``          | ``State`` in event subtitles                 |
+-------------------------------+----------------------------------------------+
| ``show_event_status``         | ``Status`` in event subtitles                |
+-------------------------------+----------------------------------------------+
| ``show_duration``             | ``Duration`` in task subtitles               |
+-------------------------------+----------------------------------------------+
| ``show_technician``           | ``Technician`` / ``Technician group``        |
+-------------------------------+----------------------------------------------+
| ``show_approver``             | ``Approver`` in solution subtitles           |
+-------------------------------+----------------------------------------------+

Example — description and timeline only, no metadata fields:

.. code-block:: python

   from glpi_python_client import TicketMarkdownOptions

   opts = TicketMarkdownOptions(
       include_documents=False,
       show_status=False,
       show_requester=False,
       show_editor=False,
       show_dates=False,
       show_event_author=False,
       show_event_editor=False,
       show_event_dates=False,
       show_event_state=False,
       show_event_status=False,
       show_duration=False,
       show_technician=False,
       show_approver=False,
   )
   print(bundle.to_markdown(opts))

Reporting helpers
~~~~~~~~~~~~~~~~~

The custom statistics mixin exposes several helpers that aggregate the
ticket and ticket-task records returned by the contract-aligned mixins.
They all return plain Python dictionaries so they can be serialised or
forwarded as-is.

Streaming pagination with ``iter_search_*``
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The ``search_*`` helpers return one page at a time and require the
caller to manage the ``start`` cursor. The companion ``iter_search_*``
generators handle pagination automatically by yielding successive
batches until the API returns fewer rows than the requested
``batch_size`` (the natural end-of-stream signal):

* :meth:`GlpiClient.iter_search_tickets`
* :meth:`GlpiClient.iter_search_users`
* :meth:`GlpiClient.iter_search_entities`
* :meth:`GlpiClient.iter_search_groups`
* :meth:`GlpiClient.iter_search_itil_categories`

.. code-block:: python

   # Walk every "open" ticket without loading the full result set in memory.
   total = 0
   for batch in client.iter_search_tickets("status==1", batch_size=200):
       total += len(batch)
       for ticket in batch:
           print(ticket.id, ticket.name)
   print(f"processed {total} tickets")

.. note::

   Always pass an RSQL filter to ``iter_search_tickets``. Querying
   without any filter can return very large result sets and may cause
   the GLPI server to return a 500 errors.

On the asynchronous client the same helpers are exposed as **async
generators** through the bridge, so each ``next()`` call runs off the
event loop and the consumer uses ``async for``:

.. code-block:: python

   async for batch in async_client.iter_search_users("", batch_size=100):
       for user in batch:
           print(user.id, user.username)

``get_ticket_statistics``
^^^^^^^^^^^^^^^^^^^^^^^^^

Counts tickets created within an ISO date window and groups them by
entity, status, priority, and type. The ``start_date`` is inclusive
from 00:00:00 and the ``end_date`` is inclusive through 23:59:59, so
tickets created at any time on those days are counted. Optional
filters restrict the result set on the server side:

* ``entity_id`` — restrict to a single entity by numeric identifier.
* ``entity_name`` — substring match against the entity ``name`` column;
  the helper resolves matching IDs via ``search_entities`` and ORs
  them together. Ignored when ``entity_id`` is provided.
* ``extra_filter`` — raw RSQL fragment AND-joined with the date window.

.. code-block:: python

   # Tickets created in January 2026 on a specific entity, restricted to
   # priority "HIGH" (5) via an extra raw RSQL fragment.
   stats = client.get_ticket_statistics(
       start_date="2026-01-01",
       end_date="2026-01-31",
       entity_id=3,
       extra_filter="priority==5",
   )
   print(stats)

   # Resolve the entity by (partial) name instead of by ID:
   stats = client.get_ticket_statistics(
       start_date="2026-01-01",
       end_date="2026-01-31",
       entity_name="Helpdesk",
   )

When ``entity_name`` matches no entity the helper short-circuits and
returns ``{"entities": {}}`` without issuing any ticket search.

Returned shape (the outer key is always ``"entities"``; entity keys are
the GLPI numeric identifier as a string, ``"unknown"`` when missing)::

   {
       "entities": {
           "0": {
               "total": 12,
               "by_status": {"1": 5, "2": 3, "5": 4},
               "by_priority": {"LOW": 2, "MEDIUM": 7, "HIGH": 3},
               "by_type": {"INCIDENT": 9, "REQUEST": 3},
           },
           "1": {
               "total": 4,
               "by_status": {"1": 1, "5": 3},
               "by_priority": {"MEDIUM": 4},
               "by_type": {"INCIDENT": 4},
           },
       }
   }

* ``total`` — number of tickets in the entity bucket.
* ``by_status`` — keyed by the GLPI numeric status as a string; resolve
  with :class:`glpi_python_client.GlpiTicketStatus`.
* ``by_priority`` / ``by_type`` — keyed by the matching IntEnum member
  name (``"LOW"``, ``"INCIDENT"``, …); unknown values fall back to the
  raw numeric value as a string.

``get_task_statistics``
^^^^^^^^^^^^^^^^^^^^^^^

Aggregates task durations across a caller-supplied list of ticket
identifiers. GLPI does not expose a global task collection endpoint, so
callers typically collect the relevant ticket IDs through
``search_tickets`` first.

.. code-block:: python

   ticket_ids = [
       t.id for t in client.search_tickets("status==2", limit=200)
   ]
   tasks = client.get_task_statistics(ticket_ids)
   print(tasks)

Returned shape (durations are integer seconds, matching the GLPI
``duration`` field; user keys are the GLPI numeric user identifier as a
string, ``"unknown"`` when missing)::

   {
       "ticket_count": 3,
       "task_count": 5,
       "total_duration": 6300,
       "duration_by_user": {"22": 4500, "21": 1800},
       "duration_by_ticket": {123: 2700, 124: 1800, 125: 1800},
   }

Returned identifiers are the raw GLPI numeric values; resolve them with
the appropriate ``search_*`` helpers when human-readable labels are
needed (for example
``client.get_user(22)`` to turn user key ``"22"`` into a full
:class:`GetUser` model).

``get_task_durations``
^^^^^^^^^^^^^^^^^^^^^^

Aggregates task durations over a date window with rich server-side
filters and an optional per-task detail list. Internally the helper
iterates :meth:`iter_search_tickets` to collect every matching ticket,
then computes per-user and per-entity totals.

Available filters:

* ``start_date`` / ``end_date`` / ``default_days`` — ISO ``YYYY-MM-DD``
  date window; ``start_date`` is inclusive from 00:00:00,
  ``end_date`` is inclusive through 23:59:59, and ``default_days``
  is used when ``start_date`` is omitted.
* ``entity_id`` — restrict to a single entity by identifier.
* ``entity_name`` — substring match resolved through ``search_entities``;
  ignored when ``entity_id`` is given.
* ``user_id`` — tickets where the user is **either** assignee or
  requester (OR semantics).
* ``user_editor_id`` — tickets last updated by this user.
* ``user_recipient_id`` — tickets where this user is the requester.
* ``extra_filter`` — raw RSQL fragment AND-joined with everything else.
* ``return_task_details`` — when ``True``, fetch every non-zero ticket's
  task list and include them as ``tasks`` in the result.

.. code-block:: python

   # Sum durations for a tech on a specific entity over the last 30 days.
   summary = client.get_task_durations(
       entity_id=3,
       user_id=42,
   )
   print(summary["total_duration"], summary["task_count"])
   print(summary["duration_by_entity"])  # {"3": 7200}

   # Same query but ask for the per-task breakdown.
   detailed = client.get_task_durations(
       entity_id=3,
       user_id=42,
       return_task_details=True,
   )
   for task in detailed["tasks"] or []:
       print(task["task_id"], task["ticket_id"], task["duration"])

Returned shape::

   {
       "start_date": "2026-01-01",
       "end_date": "2026-01-31",
       "total_duration": 7200,
       "task_count": 4,
       "duration_by_user": {"42": 7200},
       "duration_by_entity": {"3": 7200},
       "tasks": None,  # or a list[dict] when return_task_details=True
   }

On the async client the same method is overridden to run the per-ticket
task fetches concurrently with :func:`asyncio.gather` when
``return_task_details=True``.

``get_user_activity``
^^^^^^^^^^^^^^^^^^^^^

Aggregates per-user activity over a date window: tickets where the
user appears as technician (``users_id_assign``), tickets where the
user appears as requester (``users_id_requester``), and the user's
task duration totals. Multiple users that resolve to the same display
key (``"<firstname> <realname>"``) are merged into a single bucket.

The helper raises ``ValueError`` when no identifier is supplied or
when the search criteria match no users in the directory.

.. code-block:: python

   # Activity for a single user identified by username (substring match).
   report = client.get_user_activity(
       username="alice",
       start_date="2026-01-01",
       end_date="2026-01-31",
   )
   for display_name, data in report["users"].items():
       print(
           display_name,
           data["tickets_as_technician"],
           data["tickets_as_recipient"],
           data["task_durations"]["total_duration"],
       )

   # Activity for every user whose last name contains "Smith".
   report = client.get_user_activity(realname="Smith", default_days=90)

Returned shape::

   {
       "users": {
           "Alice Smith": {
               "user_ids": [42],
               "tickets_as_technician": 7,
               "tickets_as_recipient": 2,
               "task_durations": {
                   "start_date": "2026-01-01",
                   "end_date": "2026-01-31",
                   "total_duration": 7200,
                   "task_count": 4,
                   "duration_by_user": {"42": 7200},
                   "duration_by_entity": {"3": 7200},
               },
           }
       }
   }

.. _end-to-end-examples:

6. End-to-end examples
----------------------

The snippets below combine the building blocks of the previous
sections. Every example is mirrored by an integration test in
``integration_tests/test_integration.py`` (named ``test_example_*``).
They all assume the seed step from :ref:`seed-data` has been executed
and that ``ticket_id`` / ``alice_id`` / ``bob_id`` are bound to the
matching identifiers.

Example 1 — Create a ticket and read it back
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

   from glpi_python_client import GlpiClient, PostTicket

   with GlpiClient.from_env() as client:
       new_id = client.create_ticket(
           PostTicket(
               name="Printer offline",
               content="The third-floor printer cannot be reached.",
           )
       )
       context = client.get_ticket_context(new_id)
       print(context.to_markdown())

Expected Markdown (abridged)::

   # Ticket #124 — Printer offline
   > Status: New

   ## Description

   The third-floor printer cannot be reached.

Example 2 — Add a followup response
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

   from glpi_python_client import PostFollowup

   client.create_ticket_followup(
       ticket_id,
       PostFollowup(content="Capturing radius logs."),
   )
   context = client.get_ticket_context(ticket_id)
   print(context.to_markdown())

Expected Markdown (abridged)::

   # Ticket #123 — Wi-Fi unreachable

   ## Timeline

   ### Followup #46
   > Created at: 2026-01-02T10:15:00+00:00

   Capturing radius logs.

Example 3 — Add a task with a duration
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. code-block:: python

   from glpi_python_client import PostTicketTask

   client.create_ticket_task(
       ticket_id,
       PostTicketTask(
           content="On-site visit to swap the access point.",
           duration=1800,
       ),
   )
   context = client.get_ticket_context(ticket_id)
   print(context.to_markdown())

Expected Markdown (abridged)::

   ### Task #13
   > Duration: 1800s

   On-site visit to swap the access point.

Example 4 — Close a ticket with a solution
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

GLPI moves a ticket to the *Solved* status as soon as a solution is
posted, so this both records *how* the ticket was resolved and advances
its lifecycle in one call. Prefer it over setting the status directly
whenever there is a resolution to record — a status moved on its own
leaves no trace of why.

.. code-block:: python

   from glpi_python_client import PostSolution

   client.create_ticket_solution(
       ticket_id,
       PostSolution(content="Replaced the access point firmware."),
   )
   context = client.get_ticket_context(ticket_id)
   print(context.to_markdown())

Expected Markdown (abridged)::

   # Ticket #123 — Wi-Fi unreachable
   > Status: Solved

   ## Timeline

   ### Solution #8

   Replaced the access point firmware.

For the transitions that have no timeline record behind them — putting a
ticket on hold, planning it, taking it back from *Solved* — set the
status directly. ``PatchTicket`` carries a ``status`` field and
``update_ticket`` sends it:

.. code-block:: python

   from glpi_python_client import GlpiTicketStatus, PatchTicket

   client.update_ticket(ticket_id, PatchTicket(status=GlpiTicketStatus.PENDING))

The field lives on ``PatchTicket`` and deliberately not on
``PostTicket``: GLPI ignores a status sent at creation time and the new
ticket comes back as *New*, so a create argument for it would do
nothing.

.. warning::

   ``status`` is typed as :class:`glpi_python_client.GlpiTicketStatus`
   and rejects anything outside it, because the server accepts
   everything and its interface hides the result. Writing ``99``
   answers ``200`` and stores it; the API then reports
   ``{"id": 99, "name": "99"}``, the web form displays the ticket as
   *New*, and the ticket disappears from the ticket list while staying
   open in the database — only the history records the change. A typo
   such as ``55`` for ``5`` would lose a ticket with no error anywhere,
   which is why the enum refuses it here.

Example 5 — Upload a document to an existing ticket
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

``upload_document`` accepts a ``ticket_id`` and links the new document
to the timeline in a single call. The call requires the legacy v1
session (``v1_base_url`` and ``v1_user_token``).

.. code-block:: python

   client.upload_document(
       filename="diagnostic.txt",
       content=b"link layer ok\nradius timeout 3s\n",
       mime_type="text/plain",
       ticket_id=ticket_id,
   )
   context = client.get_ticket_context(ticket_id)
   print(context.to_markdown())

Expected Markdown (abridged)::

   ## Documents
   - diagnostic.txt

Example 6 — Full ticket workflow with a dedicated technician
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The following script mirrors the integration test suite. It creates a
fresh ticket, exercises every timeline subresource, assigns a
technician, and tears the records down at the end.

.. code-block:: python

   from glpi_python_client import (
       GlpiClient,
       PostFollowup,
       PostSolution,
       PostTeamMember,
       PostTicket,
       PostTicketTask,
       PostUser,
   )


   def workflow() -> None:
       with GlpiClient.from_env() as client:
           user_id = client.create_user(
               PostUser(
                   username="bob.workflow",
                   password="initial-pwd",
                   password2="initial-pwd",
                   realname="Workflow",
                   firstname="Bob",
               )
           )
           new_ticket_id = client.create_ticket(
               PostTicket(name="VPN drops", content="Daily VPN drops at 11:00")
           )
           try:
               client.create_ticket_followup(
                   new_ticket_id,
                   PostFollowup(content="Reproduced on lab laptop"),
               )
               client.create_ticket_task(
                   new_ticket_id,
                   PostTicketTask(content="Capture VPN logs", duration=1800),
               )
               client.add_ticket_team_member(
                   new_ticket_id,
                   PostTeamMember(type="User", id=user_id, role="assigned"),
               )
               client.create_ticket_solution(
                   new_ticket_id,
                   PostSolution(content="Upgraded VPN client"),
               )
               context = client.get_ticket_context(new_ticket_id)
               print(context.ticket.name, len(context.followups))
           finally:
               client.delete_ticket(new_ticket_id, force=True)
               client.delete_user(user_id, force=True)


   workflow()

Example output::

   VPN drops 1

Example 7 — Build a monthly report
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Combines :meth:`get_ticket_statistics` and :meth:`get_task_statistics`
to summarise a calendar month.

.. code-block:: python

   from glpi_python_client import GlpiClient


   def monthly_report(start: str, end: str) -> dict[str, object]:
       with GlpiClient.from_env() as client:
           ticket_stats = client.get_ticket_statistics(
               start_date=start, end_date=end
           )
           solved_tickets = client.search_tickets(
               "status==5", limit=200
           )
           task_stats = client.get_task_statistics(
               [t.id for t in solved_tickets]
           )
           return {"tickets": ticket_stats, "tasks": task_stats}


   if __name__ == "__main__":
       print(monthly_report("2026-01-01", "2026-01-31"))

Example output::

   {
       'tickets': {
           'entities': {
               '0': {
                   'total': 12,
                   'by_status': {'1': 5, '2': 3, '5': 4},
                   'by_priority': {'MEDIUM': 9, 'HIGH': 3},
                   'by_type': {'INCIDENT': 9, 'REQUEST': 3},
               }
           }
       },
       'tasks': {
           'ticket_count': 4,
           'task_count': 5,
           'total_duration': 6300,
           'duration_by_user': {'22': 4500, '21': 1800},
           'duration_by_ticket': {120: 1800, 121: 900, 122: 1800, 123: 1800},
       },
   }

.. _error-handling:

7. Error handling
-----------------

Exceptions the client raises for a bad argument, an unexpected HTTP
status, an unusable response body, or content it cannot convert derive
from :class:`~glpi_python_client.GlpiError`, so one handler covers that
part of the library surface:

.. code-block:: python

   from glpi_python_client import GlpiClient, GlpiError

   client = GlpiClient.from_env()
   try:
       ticket = client.get_ticket(42)
   except GlpiError as exc:
       print(f"GLPI call failed: {exc}")

That single ``except`` clause covers network-level faults too.
Connection failures, DNS errors and timeouts are translated into
:class:`~glpi_python_client.GlpiTransportError` -- or its
:class:`~glpi_python_client.GlpiTimeoutError` subclass for a timeout --
so you never need to import the HTTP library to catch them. The original
transport exception stays attached as ``__cause__`` for debugging, and
these faults are retried (three attempts by default, see
:ref:`retry-behaviour`) before they surface:

.. code-block:: python

   from glpi_python_client import GlpiClient, GlpiTimeoutError, GlpiTransportError

   client = GlpiClient.from_env()
   try:
       ticket = client.get_ticket(42)
   except GlpiTimeoutError as exc:
       print(f"GLPI was too slow: {exc} (cause: {exc.__cause__!r})")
   except GlpiTransportError as exc:
       print(f"GLPI was unreachable: {exc}")

A handful of sites also deliberately still raise bare ``RuntimeError``
(using a closed client, a missing v1 document session, a partially
failed knowledge-base write) or ``TypeError`` (a malformed environment
value) instead of a library type, so ``except RuntimeError`` / ``except
TypeError`` code written against earlier releases keeps working.

The hierarchy lets you narrow as far as you need:

.. code-block:: text

   GlpiError
   ├── GlpiTransportError      the request never produced a response
   │   └── GlpiTimeoutError    GLPI was too slow
   ├── GlpiStatusError         GLPI answered with an unexpected status
   │   ├── GlpiAuthError       401 / 403
   │   ├── GlpiNotFoundError   404
   │   └── GlpiServerError     5xx (retried, 3 attempts by default, before it
   │                           reaches you)
   ├── GlpiValidationError     the client rejected your argument
   ├── GlpiProtocolError       GLPI answered 2xx with an unusable body
   │   └── GlpiResponseBodyError  the 2xx body is not JSON
   └── GlpiContentError        a rich-text body could not be converted
                               between HTML and Markdown

:class:`~glpi_python_client.GlpiStatusError` carries the diagnostics you
usually want:

.. code-block:: python

   from glpi_python_client import GlpiNotFoundError

   try:
       ticket = client.get_ticket(999999)
   except GlpiNotFoundError as exc:
       print(exc.status_code)    # 404
       print(exc.url)            # the absolute URL that was requested
       print(exc.response_text)  # the response body

A success status does not guarantee a usable body. When a server, or a
proxy in front of it, answers 2xx with an HTML page, a garbled body or
nothing at all on a route that must return a payload, the client raises
:class:`~glpi_python_client.GlpiResponseBodyError`, a
:class:`~glpi_python_client.GlpiProtocolError`, instead of a bare
``json.JSONDecodeError``. The request was sent and answered, so the failure
is the response, not your arguments:

.. code-block:: python

   from glpi_python_client import GlpiResponseBodyError

   try:
       ticket = client.get_ticket(1)
   except GlpiResponseBodyError as exc:
       print(exc.status_code)    # 200
       print(exc.url)            # the absolute URL that was requested
       print(exc.content_type)   # for example "text/html"
       print(exc.body_length)    # body size in bytes
       print(exc.body_excerpt)   # first 200 bytes (UTF-8, replacement), for diagnostics

The decode error is chained as ``__cause__``. The message names the status,
URL, content type and length but never the body, which may carry data. The
error is **not** retried: a 2xx means the request was processed, and
sending a write again could apply it twice. Routes that deliberately accept
an empty answer (a 204, a ``DELETE``, a v1 call with no payload) still
return normally; an empty 200 on a route that must return a payload raises
the same error with ``body_length == 0``.

.. note::

   :class:`~glpi_python_client.GlpiStatusError`,
   :class:`~glpi_python_client.GlpiValidationError` and
   :class:`~glpi_python_client.GlpiProtocolError` also inherit
   :class:`ValueError`. Code written against earlier releases, which
   raised bare ``ValueError``, keeps working unchanged.
   :class:`~glpi_python_client.GlpiContentError` and
   :class:`~glpi_python_client.GlpiTransportError` do not inherit it:
   there was never a bare ``ValueError`` at either kind of site, and
   neither is a value the caller got wrong.

.. _content-conversion:

Rich-text content: Markdown in, Markdown out
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Ticket, followup, task, solution and knowledge-base bodies travel to GLPI
as HTML. You work in Markdown in both directions and the package handles
the translation, but the two directions are not symmetric and the
difference shows up in the field names.

Writing is the simple half: give ``content`` Markdown and it is rendered
to HTML when the request is built.

Reading gives you two views of the same body:

.. code-block:: python

   ticket = client.get_ticket(42)

   ticket.content_html  # '<p>The printer is <strong>offline</strong>.</p>'
   ticket.content       # 'The printer is **offline**.'

``.content`` is what you want and what earlier releases gave you, so
read-side code needs no change. What changed is *when* the conversion
runs: on the first read of ``.content``, cached afterwards, rather than
while the model is being built. Two things follow.

Listing records is cheap. ``client.search_tickets()`` used to convert
every body on the page whether or not you looked at one; now a search
that only reads ``id`` and ``date_mod`` converts nothing at all.

A body that cannot be converted no longer takes its page down with it.
The whole page is built in one pass, so a single unconvertible record used
to make its page-mates unreadable too. The failure is now scoped to the
record whose body you actually read.

The Markdown is CommonMark with GFM tables. The aim is that rendering it --
as the package does on the way back to GLPI, with cmark-gfm -- displays what
GLPI displayed, and that reading that rendering back gives the same
Markdown. It is an aim, not a guarantee for every body: `What survives a
round trip`_ lists where it falls short. Text in a body is literal: Markdown
has one spelling for ``__init__`` typed by a user and for bold ``init``, so
text that would read as syntax is escaped:

.. code-block:: python

   from glpi_python_client.content import GlpiContentConverter

   GlpiContentConverter.from_transport(
       r"<p>Voir __init__ et \\serveur\compta</p><p># pas un titre</p>"
   )
   # Voir \_\_init\_\_ et \\\serveur\compta
   #
   # \# pas un titre

Ordinary prose stays as typed: ``fichier_de_test_v2.xlsx``, ``C:\Temp``,
``R&D``, a ``#`` mid-sentence. The spelling is canonical: a line break reads
back as ``\`` and a newline, a nested list is indented by its bullet's width,
and a table comes back unpadded. A body with no HTML element is plain text
and is read as GLPI shows it, its lines as lines.

More of what GLPI displays, and the Markdown it reads as:

.. code-block:: text

   GLPI displays                 Markdown
   ----------------------------  ----------------------------
   __init__                      \_\_init\_\_
   *important*                   \*important\*
   # 4521 (at a line start)      \# 4521
   1. pas une liste              1\. pas une liste
   - pas une liste               \- pas une liste
   > pas une citation            \> pas une citation
   [lien](x)                     \[lien\](x)
   <Entrée>                      \<Entrée>
   ~~~ (at a line start)         \~~~
   Attention!  then a link       Attention\![lien](https://example.org)

Text GLPI displays as markup is read back as that text, so ``&lt;b&gt;``
reads as ``\<b>``, never as a live ``<b>``. What each kind of element
becomes:

* **Bold and italic** become ``**`` and ``*``, or raw ``<strong>`` and
  ``<em>`` where CommonMark would not close the markers, for example bold
  that ends in punctuation directly followed by a letter:
  ``prix:<b>(10)</b>euros`` reads as ``prix:<strong>(10)</strong>euros``.
* **Underline, highlight and inserted text** (``<u>``, ``<mark>``,
  ``<ins>``) stay as those raw tags, and **struck text** (``<s>``,
  ``<del>``, ``<strike>``) as a raw ``<s>``. CommonMark has no spelling for
  any of them, and writing passes the tags through, so the formatting
  survives. The cost is raw HTML in the Markdown. Markdown has no inline tag
  round blocks, so a ``<u>``, ``<mark>`` or ``<ins>`` holding a table, a
  list, a heading, a quote, a ``<pre>``, a rule or paragraphs is dropped and
  its blocks kept; inside a table cell or a heading, which hold one line, it
  stays.
* **Links** become ``[text](https://... "title")``, and a link whose text is
  its own URL, a pasted link, becomes the autolink ``<https://...>``. No
  link target is filtered, ``javascript:`` included (see `It is not a
  sanitiser`_). An **image** becomes ``![alt](src "title")``, its alt text
  escaped like any other text.
* **Lists** nest and keep their numbers, including an ``<ol start>``. A
  ``start`` that is not a decimal number counts from 1, as a browser counts
  one holding no digit, such as ``²``; a browser reads ``" 3"``, ``"+3"``
  or ``"3abc"`` as 3. **Tables** become GFM tables, and a ``<br>`` inside a cell
  stays a raw ``<br>``, since a GFM cell is one line. A table inside a cell,
  a heading or a link is written as its cells' text, spaced apart.
* **Preformatted blocks** become fences that keep the ``language-`` class
  cmark-gfm writes, with a fence longer than any run of backticks in the
  code. **Inline code** holding a line break becomes one code span per line.
* ``<div>`` and ``<center>`` are blocks. ``<head>``, ``<script>``,
  ``<style>``, ``<template>`` and ``<title>`` are dropped, as a browser does
  not display them. Styling such as ``<font>`` colours or ``<span style>``
  keeps its text and loses the style.

Writing, your Markdown is rendered by cmark-gfm. A newline is a line break,
GFM tables work, and raw HTML passes through, so put a placeholder such as
``<login>`` in backticks. A link opens in a new window, as a link written in
GLPI's editor does: each ``<a href>`` the renderer writes carries
``target="_blank" rel="noopener noreferrer"``, which reading ignores. A write model keeps your Markdown as written,
stripped at both ends, unless it starts with ``<`` and holds an HTML
element anywhere, in which case it is read as HTML. Stripping unindents the
first line of a body that opens with an indented code block, which then
reads as a paragraph, so open such a body with a fence. Read as HTML,
Markdown that opens with an autolink and carries an inline ``<br>`` further
on loses that autolink, so start such a value with something else. A
Markdown table needs a header row, so a header-less HTML table reads back
with an empty one, and struck-through text stays as raw ``<s>``. A lone
UTF-16 surrogate in a write model's Markdown, which UTF-8 cannot encode, is
sent as U+FFFD; ``GlpiContentConverter.to_transport`` called directly raises
on one.

.. note::

   Deeply nested HTML is the case worth knowing about. The HTML-to-Markdown
   converter walks the document recursively, so a deeply nested body can
   exhaust the interpreter's stack. From a shallow stack, the deepest
   ``<div>`` document that still converts with its structure is about 326
   levels, and the deepest ``<blockquote>`` one about 194 (measured
   2026-10-02 on CPython 3.12.3 and 3.13.14 with the default recursion
   limit; 0.6.0 reached about 490 ``<div>`` levels, and 0.6.1's reader
   spends one more frame per level). ``.content`` does not try to predict
   that -- it attempts the conversion and, when the walk does not fit,
   strips the tags instead. **It degrades and never truncates**: every
   character the normal rendering would have produced still appears, so a
   body never says less because of how deeply it happened to nest. What you
   lose is structure, not words — link targets and image alt text,
   code-block fencing and ``<pre>`` indentation, and ``&nbsp;``-padded
   alignment. Any ``ValueError`` from the conversion takes the same path:
   markdownify raises one for a ``colspan`` or ``start`` it cannot read as
   a number, such as a ``colspan`` of ``"²"`` or a value of 5,000 digits.
   So does a document ``html.parser`` refuses outright. Anything else that
   goes wrong raises
   :class:`~glpi_python_client.GlpiContentError`.

   Because the budget is whatever stack is left when the call starts, the
   same body can convert from one call site and degrade from a deeper one,
   and a caller already close to the recursion limit can get an error after
   all. Measured 2026-10-02 with the default limit of 1000: an ordinary body
   converted when read from up to about 969 frames deep and degraded to text
   from about 970. From about 975 frames it raised
   :class:`~glpi_python_client.GlpiContentError`, and from about 994 a bare
   :class:`RecursionError` escaped.

   Because the result is cached on first read, treat a read model as
   immutable afterwards. Assigning to ``content_html`` -- or
   ``model_copy(update={"content_html": ...})`` -- leaves the cached
   Markdown in place, and nothing in ``repr``, ``==`` or ``model_dump``
   will tell you. Rebuild through ``model_validate`` instead.

Two smaller consequences, if you are upgrading from 0.4.x: ``content`` is
no longer in ``GetTicket.model_fields``, and ``GetTicket(...).model_dump()``
emits ``content_html`` holding HTML where it used to emit ``content``
holding Markdown. Pass ``by_alias=True`` for a dump keyed the way GLPI
keys it.

**CVE-2025-6069.** CPython's ``html.parser`` before 3.11.14, 3.12.12 and
3.13.6 takes quadratic time on some unfinished markup
(`python/cpython#135462 <https://github.com/python/cpython/issues/135462>`_).
Many unfinished tags after a body's last ``>`` is the shape that reaches the
converter, and a body is outside data, so reading spells every ``<`` after
the last ``>`` as ``&lt;`` before parsing: no ``<`` there can finish a tag.
As a side effect, whatever follows the body's last ``>`` reads as text on
every interpreter, where a patched CPython drops some of it: an unfinished
tag at the very end, ``x <a``, reads as ``x \<a``; an unterminated
comment, ``<!-- note``, as ``\<!-- note``; and a closing tag cut short
inside a link, ``<a href="...">lien</a``, leaves ``\</a`` in the link's
text.
Prefer a patched interpreter anyway: the guard covers the converter's input,
and the CPython fix covers the parser itself.

Document images, and rewriting links as they are read
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

GLPI's editor keeps an image pasted into a body as a document and embeds it
from the page that serves documents, inside a link to the same URL:
``<a href="/front/document.send.php?docid=N&itemtype=Ticket&items_id=T">``
around ``<img src="...same URL...">``. Without a callback the reader writes
that as any linked image, ``[![alt](url)](url)``, which displays nowhere but in
GLPI. Three helpers let a caller do better.

``GlpiContentConverter.document_id_of(url)`` returns the document id a URL
names -- ``front/document.send.php`` with one ``docid``, relative, rooted or
absolute, under any path -- or ``None``. ``document_image(document_id,
alt=..., itemtype=..., items_id=...)`` returns the Markdown of the editor's
form, spelled exactly as the reader spells it, so ``to_transport`` writes it
and ``from_transport`` reads it back unchanged. Its URL is rooted, as the
editor wrote it on the instance measured.

``from_transport(..., rewrite_link=callback)`` calls ``callback`` with a
:class:`~glpi_python_client.content.Link` for each link and each image it
meets outside code, an image before the link around it. A ``Link`` carries the
``href`` (an image's ``src``), the ``text`` (an image's ``alt``), the
``title``, whether it is an ``image``, the ``document_id`` its URL names, and
for an image inside a link that link's ``enclosing_href``. What the callback
answers is written:

* ``None``: what the reader writes without a callback;
* a ``str``: that text, literally -- escaped as any text the body displays, so
  it cannot become markup;
* a ``Link``: a link's ``href`` and ``title`` around the link's content as
  read, or an image's ``href`` as its ``src``, ``text`` as its ``alt`` and
  ``title``;
* a ``Link`` with an empty ``href``: a link is dropped and its content kept, an
  image is written as its ``text``.

.. code-block:: python

    from glpi_python_client.content import GlpiContentConverter, Link

    def name_documents(link: Link) -> Link | str | None:
        if link.document_id is None:
            return None
        if link.image:
            return f"[document {link.document_id}]"
        return Link("")  # the editor's link around it: keep only its content

    GlpiContentConverter.from_transport(body, rewrite_link=name_documents)

The callback is held for the duration of one read, per thread and per task,
so concurrent reads each use their own, and a read inside a callback has its
own too. What the callback raises reaches the caller unchanged -- a
``ValueError`` included, which the reader would otherwise take for one of
markdownify's and answer by reading the body as its text. An answer of any
other type raises ``TypeError``. It is not called for a value passed through
as Markdown (``plain_text_is_markdown=True``), nor for a body read as its text.
``easyvista-python-client`` 0.4.3 carries the same hook.

GLPI does not always rewrite a pasted image into a document link. A large one
can stay in the stored body as ``<img id="tag-1" src="data:image/png;base64,...">``
while GLPI still creates its Document, whose tag is the image's ``id``. For
such an image ``Link.image_id`` is that ``id`` and ``href`` is the data URI;
``GlpiContentConverter.data_image_ids(html)`` lists those ids without
converting, so a caller reads Documents only when a body needs it. A
:class:`~glpi_python_client.models.GetDocument` exposes its tag as ``tag``:

.. code-block:: python

    ids = GlpiContentConverter.data_image_ids(body)
    if ids:
        by_tag = {d.tag: d for d in documents if d.tag}
        matched = [by_tag[i] for i in ids if i in by_tag]

The ``id`` is body text, and anyone who can write the body can forge it. Match
it only against Documents the caller already trusts, such as the same
ticket's own, never against every Document the instance holds.

It is not a sanitiser
^^^^^^^^^^^^^^^^^^^^^

Spelling literal text as text is not sanitising. Neither direction
neutralises anything, by design: the Markdown is the caller's own, and
cmark-gfm runs with its ``UNSAFE`` option, which is what lets ``<u>`` or a
``<br>`` in a table cell through. So:

* raw HTML in the Markdown is rendered verbatim, and
  ``<script>alert(1)</script>`` goes out as a live ``<script>``;
* a ``javascript:`` link target is rendered as a live ``href``;
* ``<javascript:alert(1)>`` is a CommonMark autolink, which accepts any
  scheme, so it too goes out as a live ``href``.

Reading does not filter either: a body's ``javascript:`` link reads back as
a ``javascript:`` link. What reading does guarantee is that text a body
*displays* stays text: ``&lt;script&gt;`` reads back as ``\<script>``, and is
written back as the same ``&lt;script&gt;``.

A caller relaying Markdown it did not write must neutralise raw HTML and
executable link schemes before writing it. A sync between two ITSMs is one
such caller.

What survives a round trip
^^^^^^^^^^^^^^^^^^^^^^^^^^

**Markdown written and read back.** Paragraphs, ``*emphasis*`` and
``**strong**``, ATX headings, nested lists, numbered lists, block quotes,
fences with their language, links with titles, autolinks, raw ``<u>`` and
``<s>`` spans, accents and escaped literal text all come back as they were
written. Other spellings come back in mdformat's canonical form, and display
the same:

* ``_em_`` and ``__strong__`` as ``*em*`` and ``**strong**``;
* ``+`` and ``*`` bullets as ``-``, ``1)`` as ``1.``, and repeated ``1.``
  items numbered ``1.``, ``2.``, ``3.``;
* a setext heading as an ATX one, and ``***`` as ``---``;
* a table's delimiter row as ``| -- |``;
* a lone newline, or two trailing spaces, as a backslash hard break;
* a link target holding parentheses wrapped in ``<...>``;
* runs of blank lines as one, and a character reference such as ``&copy;``
  as the character.

A few things do not come back:

* text in angle brackets that is not a URL, ``use the <Enter> key``, is sent
  as a live unknown tag, and the browser and the reader both drop it;
* an e-mail autolink comes back as an inline ``mailto:`` link;
* a ``[`` or ``]`` in a link target comes back percent-encoded, as ``%5B``
  and ``%5D``;
* a no-break space or hard break at the end of a paragraph is dropped;
* a line holding only ``*`` is an empty list item in CommonMark, and reads
  back as nothing.

After that first cycle, a further one changes nothing more, with two
exceptions found with generated Markdown (2026-10-02, 23 of 4,500 bodies):
two adjacent lists with different bullets read as one loose list, then as
one tight list; and a fence whose info string holds a character reference,
such as ``&amp;amp;``, loses one level of it on each cycle.

**A body read, written back and read again.** This direction is held to
more. The aim is that what the Markdown displays is what GLPI displayed, and
that the Markdown is a fixed point from the first read. The converter's
tests check both, by comparing what the HTML and the rendered Markdown
display, on realistic and generated bodies. It is an aim, not a guarantee
for every body.

A few structures have no Markdown spelling. They keep their words and lose
only their shape:

* **a table nested in a table** has its grid flattened: each inner cell
  becomes text in the outer cell, spaced apart, with every word kept and in
  order. E-mail signatures and notification templates are often laid out
  so. A table inside a heading or a link is flattened the same way;
* **a table without a header row** gains an empty one, because GFM requires
  a header;
* a table cell holds one line, so the paragraphs inside a cell join, while a
  ``<br>`` in a cell is kept as a raw ``<br>``;
* a heading holds one line, so a ``<br>`` in a heading becomes a space;
* trailing spaces at the end of a ``<pre>`` are dropped;
* underline, highlight, insertion and strike are kept only as raw ``<u>``,
  ``<mark>``, ``<ins>`` and ``<s>``, so a renderer that drops raw HTML shows
  their text without the formatting;
* two code spans with nothing between them become one span, which shows the
  two backticks that joined them.

**Known holes.** These shapes lose words, or display other than GLPI did.
Each was found with synthetic input and reproduced on 2026-10-02:

* a table row with more cells than the table's first row loses the extra
  cells, with their words, at the first read;
* a ``|`` inside a ``<pre>``, a link target or a title in a table cell
  splits the row: the rest of the cell is lost or shows as Markdown source;
* a ``<caption>`` or ``<colgroup>`` directly inside a ``<table>``, with no
  ``<tbody>``, turns the table into lines of literal pipes;
* an image whose title holds a ``"`` is lost, and shows as its Markdown
  source;
* a list or an ``<hr>`` inside a table cell shows as ``-`` or ``---`` text;
* a heading followed by text in the same cell, or text sitting directly in
  a nested table after its rows, runs into the next word (``titresuite``);
* a table whose ``<td>`` and ``<tr>`` are never closed folds into one cell,
  keeping its words;
* a definition list (``<dl>``) reads as a ``term`` line and a
  ``: definition`` line, so its display gains the colon;
* bold, italic or struck text (``<b>``, ``<em>``, ``<s>`` and their
  synonyms) wrapped round blocks, other than a single paragraph, shows its
  markers or its tag as text, and a list, a table or a heading inside it as
  Markdown source; round a ``<pre>`` it leaves a fence open, so the rest of
  the body shows as code. 0.6.0 read these the same way.

Some shapes are not fixed points at the first read, and settle after one
more cycle. Adjacent lists read as one loose list, then as one tight list. A
definition list's newline becomes a hard break. Bold inside bold
(``<b><b>gras</b></b>``) reads as ``****gras****``, then as ``**gras**``. A
link or image title loses a backslash before punctuation. The caption,
colgroup and image-title shapes above settle too, on what they already lost.

.. _retry-behaviour:

Retry behaviour
~~~~~~~~~~~~~~~

Every v2 verb, every v1-session helper and OAuth token acquisition retry a
network fault (:class:`~glpi_python_client.GlpiTransportError`) or a server
error (5xx, :class:`~glpi_python_client.GlpiServerError`) before it reaches
you. Client errors (4xx) are never retried — they cannot succeed on a second
attempt. The two client settings below govern all of these calls alike,
token acquisition included; which errors are retried does not depend on them:

* ``max_retries`` — retries after the first attempt. The default ``2`` makes
  3 attempts in total; ``0`` disables retrying, so a failing call raises after
  exactly one request. Use ``0`` when your own code owns the retry policy: a
  retried write may already have been applied.
* ``retry_wait_seconds`` — fixed pause between two attempts (default 3
  seconds; ``None`` keeps it).

.. code-block:: python

   client = GlpiClient.from_env(max_retries=0)  # or GLPI_MAX_RETRIES=0

The counts below are those of the default setting (3 attempts).

OAuth token acquisition follows the same policy, with one
exception: refreshing an already-issued token does not raise directly on
a failed response. It logs a warning and falls through to a fresh token
acquisition, which carries its own independent retry decorator. The
refresh method's own retry decorator only retries a
network-level fault on the refresh request itself (a
:class:`~glpi_python_client.GlpiTransportError` raised before any
response is received) —
it does **not** retry a :class:`~glpi_python_client.GlpiServerError`
from the fall-through, since that failure is already being retried by
the nested acquisition call. A persistent 5xx encountered while
refreshing therefore costs, with the default setting, exactly 1 refresh
POST + up to 3 nested acquisition POSTs = 4 POST requests before
:class:`~glpi_python_client.GlpiServerError` reaches you. A rejected
credential (401/403) is not retried at either layer and fails after at
most 2 POST requests.

Search methods are deliberately tolerant: ``search_tickets`` and its
siblings return an empty list rather than raising when GLPI rejects the
query. Methods that fetch or mutate one specific record always raise.

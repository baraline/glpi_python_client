API Reference
=============

This reference documents the public package surface exported by
``glpi_python_client``. Internal implementation modules and
underscore-prefixed helpers are intentionally omitted.

.. currentmodule:: glpi_python_client

Clients
-------

The package exposes two clients with identical endpoint surfaces. The
asynchronous one is hand-written and the synchronous one is generated
from it, so neither wraps the other and the two cannot drift apart.

.. autoclass:: GlpiClient
   :members:
   :inherited-members:
   :show-inheritance:

.. autoclass:: AsyncGlpiClient
   :members:
   :inherited-members:
   :show-inheritance:

Exceptions
----------

Exceptions raised for a bad argument, an unexpected HTTP status, an
unusable response body, or content that cannot be converted derive from
:class:`GlpiError`. :class:`GlpiStatusError`, :class:`GlpiValidationError`
and :class:`GlpiProtocolError` also inherit :class:`ValueError` for
backwards compatibility with releases that raised bare ``ValueError``;
:class:`GlpiContentError` and :class:`GlpiTransportError` do not, because
nothing was passed in wrongly in either case.

Network-level faults (connection failures, DNS errors, timeouts) are
raised as :class:`GlpiTransportError`, or its :class:`GlpiTimeoutError`
subclass for a timeout, with the underlying transport exception attached
as ``__cause__``. Catching :class:`GlpiError` is therefore sufficient for
the library's failure surface -- you never need to import the HTTP
library. A handful of sites do still deliberately raise bare
``RuntimeError`` or ``TypeError`` instead
of a library type, so existing ``except RuntimeError`` / ``except
TypeError`` code keeps working. See :ref:`error-handling` in the user
guide for the full picture, including which methods raise which type.

.. autoexception:: GlpiError
   :members:
   :show-inheritance:

.. autoexception:: GlpiTransportError
   :members:
   :show-inheritance:

.. autoexception:: GlpiTimeoutError
   :members:
   :show-inheritance:

.. autoexception:: GlpiStatusError
   :members:
   :show-inheritance:

.. autoexception:: GlpiAuthError
   :members:
   :show-inheritance:

.. autoexception:: GlpiNotFoundError
   :members:
   :show-inheritance:

.. autoexception:: GlpiServerError
   :members:
   :show-inheritance:

.. autoexception:: GlpiValidationError
   :members:
   :show-inheritance:

.. autoexception:: GlpiProtocolError
   :members:
   :show-inheritance:

.. autoexception:: GlpiResponseBodyError
   :members:
   :show-inheritance:

.. autoexception:: GlpiContentError
   :members:
   :show-inheritance:

Rich-text content
-----------------

GLPI exchanges ticket, followup, task, solution and knowledge-base bodies
as HTML. The package's surface is Markdown in both directions, but the two
directions work differently, and the difference is visible.

A **write** model (``Post*``, ``Patch*``) takes Markdown in ``content`` and
renders it to HTML when the request is built. Nothing to think about.

A **read** model (``Get*``) keeps two views of the same body:

``content_html``
   what GLPI sent, verbatim. Also accepts the wire spelling ``content`` on
   construction.

``content``
   the same body as Markdown, converted on the first read and cached.
   :class:`GetKBArticle` has ``description`` / ``description_html`` as
   well.

Reading ``.content`` is what a caller wants and what earlier releases
returned, so no read-side code needs changing. What changed is *when* the
conversion happens, which buys two things: listing records costs nothing
per body, and a body that cannot be converted no longer stops the rest of
its page being read.

The Markdown is CommonMark with GFM tables, rendered by cmark-gfm. It
spells a body's text as literal text -- ``\_\_init\_\_``, ``\\\serveur``,
``\# pas un titre`` -- so that rendering it displays what GLPI displayed and
reading that back gives the same Markdown. That is the aim; the user guide
lists the shapes where it falls short. Underline, highlight and struck text
stay as raw ``<u>``, ``<mark>``, ``<ins>`` and ``<s>``. Neither direction
sanitises: raw HTML and ``javascript:`` links pass through. A write model
keeps the caller's Markdown as written, stripped at both ends, unless it
starts with ``<`` and holds an HTML element, and sends a lone surrogate as
U+FFFD. See :ref:`content-conversion`.

Very deeply nested HTML is the case worth knowing about.
``markdownify`` walks the document recursively and runs out of stack at
a few hundred levels of nesting. The converter attempts the conversion
and, if the walk does not fit, reads the body's text instead, a line per
block: the words survive, the structure does not. Any ``ValueError`` from
the conversion degrades the same way: markdownify raises one for a
``colspan`` or ``start`` it cannot read as a number. Anything else that
goes wrong in either direction raises :class:`GlpiContentError`.

Because the conversion is cached on first read, a read model should be
treated as immutable afterwards: assigning to ``content_html``, or
``model_copy(update={"content_html": ...})``, leaves the cached Markdown
in place. Rebuild through ``model_validate`` if you need to change it.

Aggregated Models
-----------------

.. autoclass:: GlpiTicketContext
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: TicketMarkdownOptions
   :members:
   :undoc-members:
   :show-inheritance:

Common Reference Models
-----------------------

.. autoclass:: IdRef
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: IdNameRef
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: IdNameCompletenameRef
   :members:
   :undoc-members:
   :show-inheritance:

Tickets
-------

.. autoclass:: GetTicket
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostTicket
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchTicket
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteTicket
   :members:
   :undoc-members:
   :show-inheritance:

Ticket Timeline — Followups
---------------------------

.. autoclass:: GetFollowup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostFollowup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchFollowup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteFollowup
   :members:
   :undoc-members:
   :show-inheritance:

Ticket Timeline — Tasks
-----------------------

.. autoclass:: GetTicketTask
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostTicketTask
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchTicketTask
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteTicketTask
   :members:
   :undoc-members:
   :show-inheritance:

Ticket Timeline — Solutions
---------------------------

Besides the CRUD methods, ``answer_ticket_solution`` accepts or refuses a
waiting solution through GLPI's legacy v1 approval form.

.. autoclass:: GetSolution
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostSolution
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchSolution
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteSolution
   :members:
   :undoc-members:
   :show-inheritance:

Ticket Timeline — Documents
---------------------------

.. autoclass:: GetTimelineDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostTimelineDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchTimelineDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteTimelineDocument
   :members:
   :undoc-members:
   :show-inheritance:

Ticket Team Members
-------------------

.. autoclass:: GetTeamMember
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostTeamMember
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchTeamMember
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteTeamMember
   :members:
   :undoc-members:
   :show-inheritance:

Pending reasons
---------------

Models for the GLPI pending-reason catalogue (v2) and a ticket's pending
reason item (legacy v1). The companion mixin methods are exposed on
:class:`GlpiClient` / :class:`AsyncGlpiClient` as ``list_pending_reasons``,
``iter_pending_reasons``, ``get_ticket_pending_reason``,
``set_ticket_pending_reason`` and ``clear_ticket_pending_reason``.

.. autoclass:: PendingReason
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PendingReasonItem
   :members:
   :undoc-members:
   :show-inheritance:

Documents
---------

.. autoclass:: GetDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GetDocumentItem
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: FollowupDocuments
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchDocument
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteDocument
   :members:
   :undoc-members:
   :show-inheritance:

Users
-----

.. autoclass:: GetUser
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostUser
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchUser
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteUser
   :members:
   :undoc-members:
   :show-inheritance:

Locations
---------

.. autoclass:: GetLocation
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostLocation
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchLocation
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteLocation
   :members:
   :undoc-members:
   :show-inheritance:

ITIL Categories
---------------

.. autoclass:: GetITILCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostITILCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchITILCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteITILCategory
   :members:
   :undoc-members:
   :show-inheritance:

Knowledge Base — Articles
-------------------------

.. autoclass:: GetKBArticle
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostKBArticle
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchKBArticle
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteKBArticle
   :members:
   :undoc-members:
   :show-inheritance:

Knowledge Base — Article Comments
---------------------------------

.. autoclass:: GetKBArticleComment
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostKBArticleComment
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchKBArticleComment
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteKBArticleComment
   :members:
   :undoc-members:
   :show-inheritance:

Knowledge Base — Article Revisions
----------------------------------

.. autoclass:: GetKBArticleRevision
   :members:
   :undoc-members:
   :show-inheritance:

Knowledge Base — Categories
---------------------------

.. autoclass:: GetKBCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostKBCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchKBCategory
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteKBCategory
   :members:
   :undoc-members:
   :show-inheritance:

Entities
--------

.. autoclass:: GetEntity
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostEntity
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchEntity
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteEntity
   :members:
   :undoc-members:
   :show-inheritance:

Groups
------

.. autoclass:: GetGroup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostGroup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchGroup
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteGroup
   :members:
   :undoc-members:
   :show-inheritance:

User authorizations
-------------------

.. autoclass:: UserAuthorization
   :members:
   :undoc-members:
   :show-inheritance:

Plugin: Fields (custom fields)
------------------------------

Schemas returned by the GLPI ``Fields`` plugin (legacy v1 REST endpoints).
The companion mixin methods are exposed on :class:`GlpiClient` /
:class:`AsyncGlpiClient` as ``list_plugin_fields_containers``,
``list_plugin_fields_fields``, ``list_item_plugin_field_rows``,
``create_item_plugin_field_row``, ``update_item_plugin_field_row``,
``get_ticket_custom_fields`` and ``set_ticket_custom_fields``.

.. autoclass:: GetPluginFieldsContainer
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GetPluginFieldsField
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GetPluginFieldsValueRow
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostPluginFieldsValueRow
   :members:
   :undoc-members:
   :show-inheritance:

Computers
---------

.. autoclass:: GetComputer
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostComputer
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchComputer
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteComputer
   :members:
   :undoc-members:
   :show-inheritance:

Computer Contract Links
-----------------------

.. autoclass:: GetContractItem
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostContractItem
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchContractItem
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteContractItem
   :members:
   :undoc-members:
   :show-inheritance:

Contracts
---------

.. autoclass:: GetContract
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostContract
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchContract
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteContract
   :members:
   :undoc-members:
   :show-inheritance:

Contract Costs
--------------

.. autoclass:: GetContractCost
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostContractCost
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchContractCost
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteContractCost
   :members:
   :undoc-members:
   :show-inheritance:

Contract Types
--------------

.. autoclass:: GetContractType
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PostContractType
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: PatchContractType
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: DeleteContractType
   :members:
   :undoc-members:
   :show-inheritance:

Enums
-----

.. autoclass:: GlpiEnum
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiTicketStatus
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiTicketType
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiPriority
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiTaskState
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiSolutionStatus
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiTimelinePosition
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiUserAuthType
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiGlobalValidation
   :members:
   :undoc-members:
   :show-inheritance:

.. autoclass:: GlpiContractRenewalType
   :members:
   :undoc-members:
   :show-inheritance:

Package Metadata
----------------

.. autodata:: __version__

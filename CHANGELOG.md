# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## 0.6.13 — 2026-11-30

Answering a waiting solution the way its requester does: accept it, or refuse
it with a reason.

### Added

- **`answer_ticket_solution(ticket_id, *, accepted, content)`** on both
  clients. It accepts or refuses a ticket's waiting solution through GLPI's
  approval form: one legacy v1 `POST ITILFollowup` with `add_close` or
  `add_reopen`. GLPI adds a public followup holding `content` (Markdown,
  rendered like any followup body) and records the answer on the solution;
  an acceptance closes the ticket and a refusal takes it out of *Solved*.
  It returns the followup id, and needs the v1 session (`RuntimeError`
  without one). The v2 routes cannot do this: patching a solution's status
  changes that field only.

## 0.6.12 — 2026-11-23

Pending reasons, a setting that turns the automatic retries off, a typed error
for a success response whose body is not JSON, and v1 session renewals that
run once under concurrency. Retries behave as before unless the new setting is
passed.

There is no 0.6.11 on PyPI: its release stopped before the upload because
the package still declared 0.6.10, and the tag name cannot be reused. This
release carries the same changes.

### Added

- **`list_pending_reasons`, `iter_pending_reasons`,
  `get_ticket_pending_reason`, `set_ticket_pending_reason` and
  `clear_ticket_pending_reason`** on both clients, from a new
  `PendingReasonMixin`. The catalogue is read from the v2
  `/Assistance/PendingReason` route; a ticket's pending-reason item goes
  through the legacy v1 API, because the v2 item schema omits the
  catalogue id and no v2 route writes an item. The three ticket methods
  need the v1 session and raise `RuntimeError` without one.
  `set_ticket_pending_reason` creates or updates the item after reading
  it and does not change the ticket status.
- **`PendingReason` and `PendingReasonItem`** read models, exported from
  the package root and from `glpi_python_client.models`.
- **`max_retries` and `retry_wait_seconds`** on both clients, on
  `GLPITokenManager` and `GLPIV1Session`, and as `GLPI_MAX_RETRIES` and
  `GLPI_RETRY_WAIT_SECONDS` for `from_env`. `max_retries` counts the retries
  after the first attempt: the default `2` keeps today's 3 attempts, `0`
  disables retrying, so a failing call raises after exactly one request.
  `retry_wait_seconds` is the pause between attempts (default 3 seconds). The
  setting applies to every retried call: the v2 verbs, the v1 session helpers
  and OAuth token acquisition. Which errors are retried (network faults and
  5xx) is unchanged.
- **`GlpiResponseBodyError`**, exported from the package root.

### Fixed

- **A success response whose body is not JSON now raises `GlpiProtocolError`
  instead of a bare `json.JSONDecodeError`.** A server or a proxy answering
  200 with an HTML page or a garbled body used to surface a `ValueError`
  that read like bad input. Every decode of a success body, on the v2
  transport, the v1 session and the OAuth token manager, now goes through
  one helper that raises the new `GlpiResponseBodyError` (a subclass of
  `GlpiProtocolError`) with `status_code`, `url`, `content_type`,
  `body_length` and a bounded `body_excerpt`, and chains the decode error as
  `__cause__`. The body is kept out of the message. It is not retried: a
  2xx means the request was processed. Empty answers on routes that accept
  them (204, `DELETE`, v1 calls without a payload) are unchanged; an empty
  200 on a route that must return JSON raises the same error. The lenient
  helpers `response_json_or_empty` and `response_json_mapping` keep an
  empty or whitespace-only body as empty but now raise the same error for a
  non-empty body that is not JSON; the new error is a `ValueError` subclass
  like the one it replaces, so existing `except ValueError` handlers still
  catch it.
- **Concurrent renewals of the legacy v1 session.** A client shared by
  concurrent tasks or threads renewed the v1 session once per request that
  found the token stale (every 15 minutes by default), on the first lazy
  `initSession`, and after a 401/403 rejection: each renewal killed the
  token and opened a session, so a second `killSession` answered 401 and
  one server-side session leaked per renewal. Every acquisition now takes a
  lock and re-checks under it whether the work is still needed, so waiters
  reuse the token the first renewal obtained and the session is killed and
  opened once.

## 0.6.10 — 2026-11-16

A minor addition: the GLPI v2 `/Dropdowns/ITILCategory` routes, so a caller
can find and create ITIL categories. Existing methods are unchanged.

### Added

- **`search_itil_categories`, `iter_search_itil_categories`,
  `get_itil_category`, `create_itil_category`, `update_itil_category` and
  `delete_itil_category`** on both clients, from a new `ITILCategoryMixin`
  and the `ITIL_CATEGORY_ENDPOINT` constant.
- **`skip_entity: bool = False`** on `search_itil_categories`,
  `iter_search_itil_categories` and `get_itil_category`: `True` omits the
  `GLPI-Entity`, `GLPI-Profile` and `GLPI-Entity-Recursive` headers so the
  call spans every entity the caller can see. The write methods always send
  them.
- **`GetITILCategory`, `PostITILCategory`, `PatchITILCategory` and
  `DeleteITILCategory`**, modelled on `components.schemas.ITILCategory`
  (entity, parent, code, templates, per-type visibility flags and
  timestamps), exported from the package root and from
  `glpi_python_client.models`.

## 0.6.9 — 2026-11-10

A fix for GLPI 12. GLPI 12.0.1 sends a ticket's `ola_ttr` and `ola_tto` as an
empty array, `[]`, when the ticket has no OLA. Its own v2.3 contract, like
GLPI 11, declares a nullable object there. `GetTicket` refused the array, so
every ticket read and every ticket search raised `ValidationError` against a
GLPI 12 server.

### Fixed

- **All six SLA and OLA references of `GetTicket`** (`sla_ttr`, `sla_tto`,
  `sla_level_ttr`, `ola_ttr`, `ola_tto`, `ola_level_ttr`) read an empty array as
  `None`. An object and `null` read as before. Nothing else changes.

## 0.6.8 — 2026-11-02

A minor addition: a way to write or clear a ticket's take-into-account stamp,
through the legacy v1 API. GLPI stamps the date on the first write by an
account allowed to take a ticket into account, so a connector that writes to a
ticket it has just created leaves a time-to-own of nearly zero. The v2 `Ticket`
schema exposes the date as read-only and ignores `_do_not_compute_takeintoaccount`.
Both helpers need `v1_base_url` / `v1_user_token` and raise `RuntimeError`
without them. Existing methods are unchanged.

### Added

- **`change_ticket_take_into_account(ticket_id, *, take_into_account_date,
  take_into_account_duration, do_not_compute=True, disable_notifications=True)`**
  on both clients. It writes the ticket's take-into-account date (an aware
  value is converted to `server_timezone`) and its duration in seconds. GLPI
  writes a null date whenever the duration is 0. `do_not_compute` sends
  `_do_not_compute_takeintoaccount` and `disable_notifications` sends
  `_disablenotif`; a `False` flag is left out of the request, because GLPI
  tests `_disablenotif` for presence. A refused write raises
  `GlpiProtocolError`.
- **`clear_ticket_take_into_account(ticket_id, *, do_not_compute=True,
  disable_notifications=True)`** on both clients: the change above with a null
  date and a 0 duration.

## 0.6.7 — 2026-10-30

A minor addition: group recursion and a user's profile/entity authorizations,
through the legacy v1 API. The GLPI v2 `Group` schema has no `is_recursive`
(a v2 create silently drops it) and v2 has no route for a user's
authorizations, so these helpers need `v1_base_url` / `v1_user_token` and
raise `RuntimeError` without them. Existing methods are unchanged.

### Added

- **`set_group_recursive(group_id, recursive=True)`** on both clients.
- **`list_user_authorizations`, `add_user_authorization`,
  `update_user_authorization` and `delete_user_authorization`** on both
  clients, over GLPI's `Profile_User` rows. `update_user_authorization` with
  neither `entity_id` nor `recursive` raises `GlpiValidationError` without a
  request.
- **`UserAuthorization`**, one authorization row (`id`, `user_id`,
  `profile_id`, `entity_id`, `is_recursive`, `is_dynamic`,
  `is_default_profile`), exported from the package root and from
  `glpi_python_client.models`.

### Changed

- A v1 write that GLPI answers with `false` for an item (a success status and
  a body such as `[{"7": false, "message": "..."}]`) raises
  `GlpiProtocolError` with the server's message. The new helpers do this; the
  existing v1 writes are unchanged.

## 0.6.6 — 2026-10-28

A minor addition: the GLPI v2 `/Administration/Group` routes, so a caller can
find and create groups. Existing methods are unchanged.

### Added

- **`search_groups`, `iter_search_groups`, `get_group`, `create_group`,
  `update_group` and `delete_group`** on both clients, from a new `GroupMixin`
  and the `GROUP_ENDPOINT` constant.
- **`skip_entity: bool = False`** on `search_groups` and `iter_search_groups`,
  as on `search_users`: `True` omits the `GLPI-Entity`, `GLPI-Profile` and
  `GLPI-Entity-Recursive` headers so the search spans every entity the caller
  can see. The other group methods always send them.
- **`GetGroup`, `PostGroup`, `PatchGroup` and `DeleteGroup`**, modelled on
  `components.schemas.Group` (parent, entity, the `maybe_*` / `may_contain_*`
  flags, LDAP fields and timestamps), exported from the package root and from
  `glpi_python_client.models`.

## 0.6.5 — 2026-10-14

A patch release that lets a caller find the Document behind an image GLPI left
as a raw `data:` URI. GLPI may keep a large pasted image in the stored body as
`<img id="..." src="data:image/png;base64,...">` instead of rewriting it into
a document link, while still creating its Document, whose tag equals the
image's `id`. Existing methods are unchanged.

### Added

- **`Link.image_id`**, a new last field of the `Link` the `rewrite_link`
  callback receives: for an `<img>`, the value of its `id` attribute (trimmed;
  `None` when absent or blank); always `None` for a link.
- **`GlpiContentConverter.data_image_ids(html)`** returns, in document order
  and without duplicates, the `id` of every `<img>` whose `src` is a `data:`
  URI, so a caller can tell whether it needs to read any Document at all. It
  does not decode the base64, and leaves out an image inside `<pre>`, `<code>`,
  `<kbd>` or `<samp>`, which the reader never offers to `rewrite_link`.
- **`GetDocument.tag`**, a read-only property: the Document's tag from
  `extra_payload`, or `None` when absent or not a non-empty string. GLPI sets a
  tag on the Documents it creates from an upload or an editor paste, images or
  not.

## 0.6.4 — 2026-10-12

A patch release that reads the documents GLPI links to a followup. GLPI's
editor links an image pasted into a followup to the followup and not to the
ticket, so the ticket-level listing never returned it. Existing methods are
unchanged.

### Added

- **`list_item_documents(itemtype, items_id)`** lists the v1 `Document_Item`
  links of one item as `GetDocumentItem` rows. It needs the v1 session
  (`v1_base_url` and `v1_user_token`) and raises `RuntimeError` without one.
  An invalid `itemtype` or id, a non-list answer, or a full page of 1000 rows
  or more raises `GlpiValidationError`; a partial list is never returned.
- **`GetDocumentItem`**, exported from the package root, models a link row:
  `id`, `documents_id`, `itemtype`, `items_id`, `entities_id`, the dates and
  `timeline_position`. Other keys stay in `extra_payload`.
- **`list_ticket_followup_documents(ticket_id, *, include_private=False)`**
  returns one `FollowupDocuments` (the followup and its `GetDocumentItem`
  links) per followup, in ascending followup id, empty ones included. Private
  followups, and followups with no `is_private` flag, are dropped by default;
  `include_private=True` keeps every followup.
- **`FollowupDocuments`**, exported from the package root.
- **`GlpiTimelinePosition.NO_TIMELINE`** (-1) is an alias of `INVALID`, so
  existing uses of `INVALID` are unaffected.
- The followup route was measured live. The primitive `list_item_documents`
  does not filter private followups; the convenience filters them by default.
  Tasks and solutions are not measured, and no helper walks them.

## 0.6.3 — 2026-10-08

A patch release of the converter's reading: a caller can recognise the
documents a body embeds or links and decide, link by link, what a read
writes. Without the new argument a read is unchanged, byte for byte; writing
is unchanged. `easyvista-python-client` 0.4.3 adds the same hook.

### Added

- **`from_transport(..., rewrite_link=callback)`.** The callback is called with
  a `Link` for each link and image the read meets outside code -- an image
  before the link around it, with that link's `enclosing_href` -- and its
  answer is written: `None` keeps the reader's output, a `str` is written as
  literal text, a `Link` replaces the target (an empty `href` drops a link and
  keeps its content, or writes an image as its text). The callback is held in
  a context variable, so concurrent reads each use their own. What it raises
  reaches the caller unchanged; a `ValueError` is not taken for markdownify's
  and answered with the text fallback.
- **`Link` and `RewriteLink`**, exported from `glpi_python_client.content`.
- **`GlpiContentConverter.document_id_of(url)`** returns the document id a URL
  to `front/document.send.php` names (relative, rooted or absolute, one
  `docid` in any position), and **`document_image(document_id, alt=...,
  itemtype=..., items_id=...)`** the Markdown of an embedded document image as
  GLPI's editor writes one -- the image inside a link to the same URL --
  spelled as the reader spells it. A `Link` whose URL names a document carries
  its `document_id`.

## 0.6.2 — 2026-10-07

A patch release of the converter's writing: a link written into GLPI opens in
a new window. Reading is unchanged. `easyvista-python-client` 0.4.2 makes the
same change, so the two converters still write the same HTML.

### Changed

- **Every link `to_transport` writes carries `target="_blank"
  rel="noopener noreferrer"`**, as a link written in GLPI's own editor carries
  `target="_blank"`. Without it a link opens in place of the page showing it.
  Write models render through the same function, so a followup, task,
  solution or ticket body written through them carries it too. Reading
  ignores both attributes, so `from_transport(to_transport(m))` is unchanged
  for every link.

## 0.6.1 — 2026-10-02

The reader now gives the same Markdown as `easyvista-python-client` 0.4.1,
whose converter is this package's 0.6.0 converter plus fifteen fixes and a
correction to one of them. This release ports those fixes and the
correction, with their tests. The two conversion modules now differ only in
names, error messages, docstrings and that package's optional-dependency
import guard. The converter's writing (`to_transport`) is unchanged; a
write model now sends a lone surrogate as U+FFFD.

### Fixed

- **Image alt text lost its escapes**: `a_b_c.png` read back as `abc.png`.
  Escapes and character references in alt text are kept.
- **A line opening with `~~~` became a code fence** that swallowed the rest
  of the body. It reads as `\~~~`.
- **A `!` right before a link turned the link into an image**
  (`Attention!` then a link). It reads as `\!`.
- **An image whose alt text starts with `^` stopped being an image** once
  rendered, since cmark-gfm never opens one on `![^`. The `^` is escaped.
- **`<<a@example.org>` became an autolink** behind an escaped `<`. The second
  `<` is escaped too.
- **A line break inside inline code showed as a literal backslash.**
  `<code>`, `<kbd>` and `<samp>` holding a `<br>` become one span per line;
  a `|` in `<kbd>` or `<samp>` in a table cell no longer splits the row.
- **A table inside a heading or a link showed its pipes as text**, and
  inside a link did not read back as itself. It is written as its cells'
  text, as a table inside a cell already was.
- **A block inside such a flattened table broke its holder's line.** It
  stays on that line.
- **Bold ending in punctuation at a flattened cell's edge came back as raw
  `<strong>`**, which read back as `**`. It stays Markdown bold.
- **Two `<center>` blocks ran together.** `<center>` is a block, as `<div>`
  is, except inside `<pre>`.
- **Underline, highlight and inserted text lost their formatting.** `<u>`,
  `<mark>` and `<ins>` are kept as raw tags, as `<s>` already was. Round a
  block (a table, a list, a heading, a quote, a code block, a rule or
  paragraphs) the tag is dropped and the blocks read as 0.6.0 read them.
  Markdown has no inline tag round blocks: `easyvista-python-client` 0.4.0,
  which kept it, showed a table as pipe text and a list or a heading as its
  Markdown source, and round a `<pre>` left a fence open to the end of the
  body. Inside a table cell or a heading, whose blocks are one line, the tag
  stays.
- **A long ordered list was quadratic to read**: 5,000 items took 3.1 s,
  and take 0.6 s now (CPython 3.12.3). An `<ol start>` such as `²` or `½`
  counts from 1, as a browser counts a start holding no digit, instead of
  failing the body.
- **A run of spaces or line breaks at the edge of bold, italic or a link was
  quadratic to read.** It is linear.
- **A `colspan` or `start` markdownify cannot read as a number raised
  `GlpiContentError`** from `.content` (`colspan="²"`, or 5,000 digits). The
  body degrades to its text instead, every word kept. Any other
  `ValueError` raised while converting takes the same path.
- **A lone surrogate in a write model's Markdown failed the whole write**
  with `GlpiContentError`: cmark-gfm renders UTF-8, which cannot encode
  one. Each lone surrogate is written as U+FFFD instead, as CommonMark
  replaces a NUL, and the rest of the body keeps its Markdown. Calling
  `GlpiContentConverter.to_transport` directly still raises, as
  `easyvista-python-client`'s converter does.
- **A run of unfinished tags at the end of a body was quadratic to read** on
  CPython before 3.11.14, 3.12.12 and 3.13.6 (CVE-2025-6069). Every `<`
  after the body's last `>` is read as text, so `x <a b` at the very end
  reads as `x \<a b` on every interpreter, where a patched one dropped it.

### Changed

- **`.content` changes once** for a body holding any shape above, so stored
  digests of such bodies change once.
- **Deeply nested HTML degrades to text sooner.** The reader spends one more
  stack frame per level: from a shallow stack, the deepest `<div>` document
  read with its structure went from about 490 levels to about 326 (CPython
  3.12.3 and 3.13.14, default recursion limit). `<blockquote>` stays at
  about 194. The words are kept either way.
- **Dependency bounds** are now those of `easyvista-python-client[content]`
  0.4.0, so the two packages resolve to the same libraries side by side:
  `markdown-it-py>=3.0,<4` (the alt-text fix relies on 3.x's `text_special`
  tokens, and `mdformat` 0.7.22 requires `<4` anyway),
  `markdownify>=1.2.3,<1.3` and `mdformat-tables>=1.0,<1.1`.
  `mdformat>=0.7.22,<0.8` is unchanged. The reader overrides private
  surfaces of `markdownify` and `mdformat`; `pyproject.toml` gives the
  reason for each bound.

### Documentation

- The user guide's rich-text section now says what each element becomes,
  that neither direction sanitises, what survives a round trip, and the
  known holes, all reproduced on 2026-10-02. Its claim that a read always
  displays the same and reads back as itself is now stated as the aim it
  is, as in the API reference and the module docstring.
- The deep-nesting note gives the measured depths, and that a read started
  within about 30 frames of the recursion limit can still raise.
- `GlpiContentError`'s docstring named python-markdown as the writer; it is
  cmark-gfm.
- The `glpi-ticket-timeline`, `glpi-ticket-workflow` and
  `glpi-knowledge-base` skills describe raw `<u>`, `<mark>`, `<ins>` and
  `<s>`, the write-model rule exactly, and the new depth.
- Corrected after review: a write model keeps the caller's Markdown
  stripped at both ends, not verbatim; the `glpi-knowledge-base` and
  `glpi-plugin-fields` skills no longer say a deep body never raises; any
  `ValueError` degrades to text, not only a `colspan` or `start`; a
  `start` counts as a browser counts it only when it holds no digit; and
  the CVE-2025-6069 note says that everything after a body's last `>`,
  an unterminated comment or a cut-short closing tag included, is shown.

### Tests

- `content/tests/test_fixes.py` pins each of the fifteen fixes; run against
  0.6.0, 36 of the 54 tests first ported fail on CPython 3.12.3 and 37 on
  3.13.14, the rest being controls and pins. Section 11 also pins the
  correction to fix 11 with 42 tests, 40 of which fail on
  `easyvista-python-client` 0.4.0's converter. Reverting any one fix alone fails at least
  one test of the content suite on both.
- `content/tests/test_properties.py` holds seeded generators to three
  properties: a body displays what its HTML displayed, is a fixed point,
  and keeps its words in order. Against 0.6.0 all 16 tests fail.
- `content/tests/test_cost.py` replaces the 20-second budgets on long bodies
  with growth tests, `time(4n) / time(n) < 8`, which a quadratic pass fails
  at a few thousand items.
- Four guards that no test caught are pinned, each by a test that fails
  without it: a second `<` before a space keeps one escape, a header cell
  escapes a `|` in `<kbd>` or `<samp>` and splits a line break in inline
  code, a table inside an `<a>` without `href` stays a table, and an ordered
  item numbered 10 or more indents its content by its bullet's width. A
  count pins that the walk finding blocks inside `<u>`, `<mark>` and `<ins>`
  checks each tag about once.
- The display oracle treats a flattened cell's edge as a word boundary, as a
  browser does, and reads `start` with `isdecimal`.

## 0.6.0 — 2026-10-01

### Changed (breaking)

- **Python 3.10 is no longer supported; 3.11 is the minimum.** The
  `typing-extensions` and `tomli` backports it needed are dropped.
- **Content conversion is rebuilt on three libraries: markdownify,
  mdformat and cmark-gfm.** `from_transport` reads GLPI's HTML with
  `markdownify`, and `mdformat` re-renders that Markdown from its syntax
  tree, so it keeps only the escapes CommonMark needs. `to_transport`
  renders through `cmark-gfm`, the GitHub reference implementation, in
  place of python-markdown. A thin layer of glue sits on top. Measured on
  346 real bodies sampled from a GLPI 11 instance:
  - 322 display the same after a round trip, against 299 before;
  - 344 read back as the same Markdown, against 240.

  Of 205 realistic caller-written Markdown documents, all 205 survive
  Markdown → HTML → Markdown with the same display.
- **Markdown is rendered as CommonMark with GFM tables.** A newline is a
  line break, as `nl2br` made it before. Raw HTML passes through.
  Differences you may see in Markdown you write:
  - a list or a table written straight after a line now starts a list or a
    table, where python-markdown wanted a blank line first;
  - lists nested by two or three spaces nest;
  - `1)` starts a numbered list;
  - `#Important`, with no space, is text rather than a heading;
  - `*a **b** c*` keeps its bold;
  - a backslash ending a line is a line break, so write `C:\Temp\` at the
    end of a line as `` `C:\Temp\` ``;
  - `<word>` is read as an HTML tag, so put a placeholder such as `<login>`
    in backticks.
- **`.content` is spelled as canonical CommonMark.** A line break reads
  back as `\` and a newline, a nested list is indented by its bullet's
  width, and a table comes back unpadded. Text that would otherwise read as
  syntax is escaped: `__init__` reads `\_\_init\_\_`, and a `* point` line
  reads `\* point`. Stored digests of `.content` change once.
- **A plain-text body is literal text on the read path.** A value with no
  HTML element used to come back verbatim and be rendered as Markdown. It is
  now read as GLPI displays it, its lines as lines.
  `GlpiContentConverter.from_transport` takes `plain_text_is_markdown`.
  `True` is what the write models' validator passes: caller-authored
  Markdown passes verbatim unless it starts with an HTML tag, so Markdown
  carrying an inline `<br>` or `<kbd>` stays Markdown.
- **Dependencies.**
  - Added: `cmarkgfm>=2025.10` (compiled wheels for CPython 3.11–3.14 on
    Linux, macOS and Windows), `mdformat>=0.7.22,<0.8`,
    `mdformat-tables>=1.0` and `markdown-it-py>=3.0`.
  - Dropped: `markdown`. python-markdown 3.11 had broken the previous
    reader.
  - Raised: `beautifulsoup4>=4.15`, which fixed the parser defect that
    dropped the text after a `<br />` in a body that also held a bare
    `<br>`. That removes the workaround.

### Fixed

- **Literal text came back as Markdown syntax.** These now read back as the
  text a user typed:
  - `\serveur\compta`, which had lost a backslash;
  - `__init__` and `______`, which had become bold;
  - a `-----` line under text, which had made a heading;
  - `* point` and `> merci` lines, which had become a list and a quote;
  - `[1]: https://...`, which had been consumed as a reference definition;
  - a `|` in a table cell, which had dropped the rest of the row.
- **A table nested in a table cell lost all its text.** That is the usual
  layout of an e-mail signature. The inner table is now written as its
  cells' text, its line breaks kept as `<br>`.
- **Nested lists flattened on the first write.** Nested items, the text
  after a nested list, and numbering, `start` included, survive.
- `<script>`, `<style>` and `<title>` bodies no longer leak into the text.
- A blank line inside a paragraph (`<br><br>`, or Outlook's
  `<br>&nbsp;<br>`) is kept.
- A label in bold right before a figure, as in `<b>Total:</b>12`, keeps its
  bold.
- A code fence keeps its language, and a `|` inside code in a table cell no
  longer splits the row.
- A long body converts in linear time, and a body nested deeper than the
  stack is read as its text instead of raising.

### Known limitations

- A Markdown table needs a header row and the same number of cells in every
  row. A header-less HTML table gains an empty header row, and a row that
  spans the table gains empty cells.
- Struck-through text is kept as raw `<s>`, since CommonMark has no
  strikethrough.
- Literal text that looks like syntax is sometimes escaped where
  CommonMark would not need it, for example `5\*3` or `x \<= y`. It
  displays as typed.

## 0.5.0 — 2026-09-08

### Fixed

- **Deeply nested HTML raised `RecursionError` while a model was being
  validated.** `markdownify` walks the parsed document recursively and
  spends about two CPython frames per nesting level, so roughly 494 levels
  exhausted the default 1000-frame limit — measured, and the same 494 for
  `<div>`, `<p>`, `<blockquote>` and `<table><tr><td>`, 495 for
  `<ul><li>`, which is what identifies the cost as per-level. An
  unclosed tag counts too: `html.parser` does not auto-close `<p>` or
  `<li>`, so `"<p>" * 5000` really is 5000 levels.

  Because the converter was wired as a Pydantic `BeforeValidator`, the
  failure landed inside `model_validate` — that is, inside `get_ticket` —
  as a bare builtin from a library whose whole error surface is supposed
  to derive from `GlpiError`.

  `from_transport` now *attempts* the conversion and answers the
  `RecursionError` by stripping the document to its text instead.
  **It degrades, it never truncates, and it does not raise for depth**:
  every character of prose the converting path would have produced also
  appears in the degraded rendering.

  Attempting it rather than predicting it is the whole design, and it
  replaced a fixed `MAX_HTML_DEPTH = 200` bound that was wrong in both
  directions. Too low, because the budget is not 1000 frames but whatever
  is left of the stack when the conversion starts, and that belongs to
  the caller — so the bound had to assume the worst and flattened every
  body between 200 and the real cliff of about 494. Measured, a
  300-level and a 400-level body now come back as **Markdown with their
  links, emphasis and lists intact** where they used to come back as
  plain text, with no error to notice and no way to ask for better. And
  too fragile, because predicting the depth meant reproducing the
  parser's idea of the tree: three rounds of adversarial review found
  seven ways for that estimate to land *under* the real depth, each of
  which sent a document to `markdownify` and into the very
  `RecursionError` the bound existed to prevent.

  Trying the conversion cannot be wrong about whether the conversion
  fits. `MAX_HTML_DEPTH` and the scan behind it are gone; the constant
  was introduced in this same unreleased cycle and never shipped.

  Two consequences worth knowing. The outcome now depends on the caller's
  remaining stack, so the same body can convert from one call site and
  degrade from a deeper one — nothing is lost either way, but a caller
  comparing two renderings of one body should know which knob moved it.
  And a body too deep to convert now pays the failed attempt before it
  degrades: measured, 2.0x to 2.6x the old cost at 600 and 5000 levels.
  Ordinary bodies got *faster*, at 0.87x to 0.90x, because the scan they
  used to pay for on every read is gone.

  A document `html.parser` refuses outright — `<![FOO[`, an unknown
  marked-section keyword, which `bs4` re-raises as
  `ParserRejectedMarkup` — takes the same degraded path, where it used
  to raise and give the caller none of their text.

  Both halves were fuzzed against the real parser over 15000 documents,
  with zero under-counts, zero over-counts and zero text losses. Getting
  there took several rules that are not the obvious ones:

  - A closing tag pops by name or is ignored — `bs4` pops nothing when no
    element of that name is open, so `"<div></p>" * 600` really is 600
    deep where a naive counter says 1.
  - An attribute value may contain `<` and `>`, so
    `'<div title="</div>">' * 600` also measured 0 against a real 600
    until the scan learned to skip quoted values.
  - A quote opens a value only as the first character after the `=`,
    which is the parser's own rule, so `<p title=don't>` carries the
    value `don't`. Reading that apostrophe as a quote printed the opening
    tag verbatim at the reader — and an apostrophe needs no malice to
    reach a French ticket body.
  - `tagfind_tolerant` runs a tag *name* to whitespace, `/` or `>`, so
    `<style=>` is an element named `style=` and never enters raw-text
    mode; a self-closed `<script/>` does not either, because
    `parse_starttag` enters it only on the branch that is not
    self-closing. Reading either as raw text swallowed the rest of the
    document: `"<style=>" + "<div>" * 600` measured 1 level against a
    real 601 and raised.
  - A declaration is text on neither path only when it is closed. A
    `<!weird` left unterminated at end of input is flushed as character
    data when the parser closes, so dropping it lost the tail of a body.
  - An unclosed tag counts, a childless node still occupies a level, and
    a bogus comment swallows the tags inside it.
  - The degraded path had to be measured against the converting path
    construct by construct rather than reasoned about. Three answers came
    back the opposite way round: a `<script>`/`<style>` body is *kept*
    (`markdownify`'s `strip=` removes an element's markup and still walks
    its children), so is a `CDATA` body, and so is the inside of any
    `<!`/`<?` construct the parser could not resolve.

  What the degraded rendering does not reproduce, none of it prose: link
  targets and image alt text, fenced-block and `<pre>` indentation,
  `&nbsp;`-padded alignment, and a processing instruction's `<?`/`>`
  delimiters, which survive as literal text.

  Character references are resolved by the parser's rule rather than by
  `html.unescape`, which implements HTML5's longest-known-*prefix* rule
  and would rewrite a pasted URL: `?a=1&copyright=2` becomes
  `?a=1©right=2` under `unescape` and is left alone by the parser. A
  semicolon-less reference resolves only when its whole name is known.

  The ceiling is 200 rather than 494 because the budget is not 1000
  frames, it is whatever is left of the stack when conversion starts, and
  that belongs to the caller. The package's own contribution is small,
  and since conversion moved to the attribute it no longer depends on how
  the record was fetched: measured, 5 frames below the caller when
  `.content` is read — the same 5 whether the model came from
  `model_validate` or from `client.get_ticket` — and 9 on the write path,
  where the renderer runs inside `model_dump`. What is not small is an
  application reading `.content` from inside a request handler or a
  recursive walk. Converting a 200-level document peaks at a measured 412
  frames, so it stays safe until the caller's own stack passes about
  588 — and no document a human wrote nests 200 elements deep.

  **`sys.setrecursionlimit` was considered and rejected.** It is
  process-global state belonging to the application, not to a library the
  application imported; and past what the C stack can hold it converts a
  catchable `RecursionError` into a hard interpreter crash — on Windows,
  an access violation with no traceback. It moves the cliff and makes
  falling off it worse. The prohibition is asserted by
  `testing/tests/test_raise_site_audit.py` rather than left as a comment
  for the next person to weigh up again.

- **Where a tag *ends* was read with start-tag rules, twice.** Both were
  unbounded depth under-counts, which is the one direction the ceiling
  exists to prevent, and both also deleted prose from the degraded path at
  any depth.

  `parse_endtag` falls back to `rawdata.find(">")`, so an end tag skips
  nothing — CPython's own comment concedes the case: "this is not 100%
  correct, since we might have things like `</tag attr=">">`". Reading one
  with attribute rules made `'</x a="><div>">' * 600` measure **0**
  against a real 600.

  `locatestarttagend_tolerant` reaches a quoted value only through an
  attribute *name*, and a name may itself begin with `=`. So in
  `<div ="<p><p>">` the parser reads the name `="<p` and ends the tag at
  the first `>`, where treating any `=` before a quote as a value
  indicator swallowed the rest: `'<div ="' + "<p>" * 600` measured **1**
  against a real 600.

  The attribute pattern is now a sequence of attributes rather than a run
  of permitted characters, and end tags have their own branch. The
  attribute name carries the parser's own "starts after a quote,
  whitespace or `/`" rule, which is load-bearing twice over: without it
  `<div ="` reads as a value, *and* the pattern backtracks
  catastrophically — a 400-byte `'<div a="' * 50` did not finish.

- **A body of nothing but `<div a="` cost O(n²).** 32 KB took 6.6 s. `re`
  restarts at every `<` where `html.parser` buffers an incomplete tag and
  never looks back. No `>` anywhere means no element anywhere, so that is
  now answered in constant time. The pattern's remaining non-linear
  shapes turned out to be exponential rather than quadratic, and are gone
  with the pattern itself — see the entry below.

- **The markup scan imitated `html.parser` instead of using it, and was
  wrong in five unbounded ways at once.** A third adversarial round found
  that the pattern reproducing the parser's dispatch disagreed with the
  parser on: a comment closing on `--\s*>` rather than only `-->`; `</
  script>` ending raw text; `<![IGNORE[` opening a marked section; `</ div
  foo>` being a bogus comment rather than an end tag; and `<a href=/>` —
  an ordinary root-relative link — leaving the element *open*, because the
  unquoted value swallows the `/`. Each made a document measure one level
  deep where the real tree was hundreds, so `'<a href=/>' * 494` cleared
  the ceiling and raised. Two further findings were cost: a run of
  whitespace inside a failing tag made the attribute pattern backtrack as
  `(a+)*`, and a 39-byte body took 20.8 s.

  The pattern is gone. Depth, void-tag canonicalisation and the degraded
  rendering now come from one pass of an `html.parser` subclass — the same
  parser `bs4` uses, so this cannot be wrong about the parser and is not a
  new dependency or a new risk. Every pathology `html.parser` has was
  already in the pipeline: measured on the shapes that made the pattern
  backtrack, the `markdownify` call costs what the scan costs, to within a
  few per cent.

  Three consequences beyond the five defects:

  - **A derailed scan silently reinstated the `<br>` data loss fixed
    below**, because the void-tag workaround read the same pattern.
    Measured, `"<p>one<br>two</p><script>x</ script><p>three<br
    />TAIL</p>"` lost `TAIL` outright, and `<img>` and `<hr>` lost their
    tails the same way.
  - **A document the parser rejects now degrades instead of raising.**
    `<![FOO[` makes `_markupbase` raise `AssertionError` on the
    interpreters where that keyword is unknown — 3.10 through 3.12.11 as
    measured, no longer 3.12.14 — and `bs4` re-raises it as
    `ParserRejectedMarkup`. Where it happens, the caller used to get a
    `GlpiContentError` and none of their text, and now gets their words.

  Note that `html.parser`'s reading of a *malformed* construct is not
  stable across CPython patch releases: the same three builds disagree
  about an unterminated `<script>`, a comment with no `-->` and an end
  tag carrying a quoted `>`. The scan tracks the parser rather than a
  snapshot of it, so the depth decision stays correct on every version,
  but the exact text a broken construct contributes to a degraded body is
  the interpreter's. Well-formed content is unaffected.
  - **A processing instruction no longer leaves `<?` and `>` in the
    degraded text.** The converting path prints the body alone, so this
    does too.

  Cost, end to end and on identical output: 0.77x to 1.52x of the previous
  implementation on realistic bodies. The exponential shapes are flat: 39
  bytes of the whitespace bomb went from 20.8 s to 0.12 ms, and 20 KB of
  it costs 0.67 ms. The depth scan those defects were found in has since
  been removed altogether — see the entry above — but the same parser now
  backs the void-tag rewrite and the degraded renderer, which inherited
  every one of the misreadings and the backtracking too.

  The one shape where `html.parser` is worse than linear is a document
  carrying no `>` at all, where `close()` advances a character at a time
  and rescans the tail: 32 KB costs it 13 s. That is answered in constant
  time by the guard already present for the pattern's own O(n²) on the
  same input, and is unreachable from `from_transport`, which needs a `>`
  to find an element at all.

  Re-fuzzed against a ground-truth walk of the tree `bs4` really builds,
  over an alphabet carrying every construct all three rounds raised —
  including the four whose absence is why the previous 10.5M-document
  corpus could not have found these: `-- >`, `</ script>`, `<![IGNORE[`
  and runs of whitespace and quotes inside a tag. **470000 documents, 0
  depth under-counts, 0 prose losses, 0 crashes**, plus 60000 hostile
  documents through `from_transport` with nothing but `GlpiError`
  escaping.

- **`GlpiContentError` did not survive the write path.** Outbound
  conversion runs in a `PlainSerializer`, and pydantic-core catches
  everything a serializer raises and re-raises `PydanticSerializationError`
  — a `ValueError`, not a `GlpiError`, with `__cause__` and `__context__`
  both `None`. So on every `create_*`/`update_*` carrying a body,
  `except GlpiError` did not fire and the underlying fault was
  unrecoverable. The fault is now stashed as it is raised and restored
  around `model_dump`, with its own `__cause__` intact; a serialisation
  failure that is *not* content becomes `GlpiValidationError` rather than
  being mislabelled.

- **One field spelled two ways shadowed itself in `model_dump`.** Pydantic
  consumes the first alias and `extra="allow"` files the rest as model
  extras — and an extra named after a field is emitted *instead of* that
  field, so the attribute reported one body and the object's own dump
  reported the other. The redundant spelling is now dropped before
  Pydantic resolves anything, and `content_html` is the first choice, so a
  dump carrying both round-trips back to the raw body.

  Worth knowing about the read models: `model_copy(update={"content": ...})`
  — the 0.4.x spelling — updates **nothing**, because `content` is now a
  `cached_property`. A caller redacting a body that way gets an object
  whose `.content` still holds the original. Rewrite `content_html`, or
  rebuild through `model_validate`.

- **A body that used both spellings of `<br>` lost everything after the
  second one.** `<p>line1<br>line2</p><p>para2<br />line4</p>` converted
  to `line1  \nline2\n\npara2` — `line4` silently gone, no error, on the
  ordinary conversion path.

  The cause is in `beautifulsoup4` (measured on 4.14.3), not in
  `markdownify`. Its `html.parser` builder auto-closes a bare `<br>` and
  records the name in `already_closed_empty_element` so a later `</br>`
  can be ignored as redundant; when no `</br>` arrives the entry just
  stays. The next `<br />` reaches the builder as `handle_startendtag`,
  opens a real element and closes it itself — and that close finds the
  stale entry, treats the element as already closed, and leaves it open,
  so every following sibling becomes a child of the `<br>`.
  `markdownify`'s `convert_br` ignores an element's children, and the
  text is gone. `get_text` walks children, which is why the tree looks
  intact.

  Note the paragraph in the example: the two spellings need not be near
  each other, since a name once recorded poisons the rest of the
  document. `<img>` and `<hr>` are the other two converters that discard
  children and lost text the same way.

  `from_transport` now writes self-closing void tags bare before
  converting, which removes the `handle_startendtag` path where the
  asymmetry lives. Both spellings already built the same node, so nothing
  else moves: measured over 4000 fuzzed documents of each spelling alone,
  not one output changed, and over 4000 mixing them, 102 recovered text
  and none lost any. Only names in the void set are touched, and only in
  real tag position — a `<div/>`, a `<br />` inside an attribute value, a
  comment or a `<script>` body are all left alone.

- **`GlpiModel` now recognises validation aliases when it captures unknown
  keys.** `_capture_unknown_fields` runs before Pydantic resolves aliases
  and compared incoming keys against field *names* only, so an aliased key
  was diverted into `extra_payload` before its field could see it — HTTP
  200, no warning, and the value silently `None`. Latent until this
  release, which introduces the package's first alias.

### Added

- **`GlpiContentError`** — a new `GlpiError` leaf for a rich-text body
  that could not be converted, in either direction, with the underlying
  fault attached as `__cause__`. Exported from the package root and
  documented in the API reference.

  Content conversion previously sat outside the taxonomy altogether: a
  parser fault escaped `except GlpiError` and reached the caller as a bare
  builtin. The depth ceiling above means no ordinary input gets here, so
  this is the backstop — including for the outbound direction, where
  `markdown` has its own cliff at around 500 levels of list indentation.

  Unlike `GlpiStatusError`, `GlpiValidationError` and `GlpiProtocolError`
  it does **not** inherit `ValueError`. Those three carry it for
  compatibility with releases that raised bare `ValueError` at the same
  sites; there was never a `ValueError` at a conversion site, and a parser
  exhausting the stack is not a value the caller got wrong. Same reasoning
  as `GlpiTransportError`.

- **`content_html` on the read models**, holding the wire value verbatim:
  `GetTicket`, `GetFollowup`, `GetTicketTask`, `GetSolution`,
  `GetKBArticleRevision`, and `GetKBArticle` (which also gains
  `description_html`).

### Changed (breaking)

- **Read models convert to Markdown on first access instead of during
  validation.** `content` is now a `functools.cached_property` over
  `content_html`:

  ```python
  ticket = client.get_ticket(42)
  ticket.content_html   # '<p>Printer is <strong>offline</strong></p>'
  ticket.content        # 'Printer is **offline**'  (converted here, once)
  ```

  **Callers that read `.content` need no change.** The field carries the
  validation alias `content`, so a GLPI payload and a hand-written
  `GetTicket(content=...)` both still populate it, and `.content` still
  returns Markdown. What changes is *when*.

  Two things follow. A caller who wants only `id` and `date_mod` no longer
  pays HTML-to-Markdown on every record of every page. And a body that
  cannot be converted no longer takes its page-mates with it:
  `TransportMixin._resource_list` builds every item of a page in one
  comprehension, so one unconvertible record used to make the whole page
  unreadable — the failure is now scoped to the record whose body is
  actually read.

  Write models (`Post*`, `Patch*`) are deliberately unchanged: they keep
  the plain `content` field and convert eagerly, so a caller's own
  Markdown is still checked where it was supplied, and there is no list
  path on a write model to make lazy.

  What does break: `content` is no longer in `GetTicket.model_fields`, and
  `GetTicket(...).model_dump()` emits `content_html` holding HTML where it
  used to emit `content` holding Markdown (`by_alias=True` gives a dump
  keyed the way GLPI keys it).

  One sharp edge comes with the cache. Assigning to `content_html` after
  `.content` has been read leaves the stale Markdown in place, and so does
  `model_copy(update={"content_html": ...})` — and neither equality,
  `repr` nor any `model_dump` reveals it. Treat a read model as immutable
  once validated, or rebuild it through `model_validate`.

## 0.4.3 — 2026-08-13

### Changed (breaking)

- **`server_timezone` is now a required client argument** (`GLPI_SERVER_TIMEZONE`
  for `from_env`). It takes an IANA zone name — `"Europe/Paris"` — or a
  `tzinfo`.

  GLPI 11 sends most timestamps with the correct historical offset, but not
  all of them. Measured against a live instance: 19 of the 20 datetime fields
  across every resource are offset-bearing, and `KBArticle.revisions[].date`
  is not. One response therefore carries both kinds, and comparing them raises
  `TypeError: can't compare offset-naive and offset-aware datetimes` — sorting
  an article's revision history against the article's own dates was enough to
  trigger it.

  There is deliberately **no default**. Every candidate is wrong somewhere:
  against a Europe/Paris instance, assuming UTC shifts the affected timestamps
  by one or two hours *and stops raising*, turning a loud failure into a quiet
  wrong answer. An IANA name is preferred over a fixed offset because a name
  follows DST — the same instance emits both `+01:00` and `+02:00`.

  An offset already on the wire always wins over the configured zone, and a
  model built outside the client (no validation context) keeps its naive values
  rather than being stamped with a guess.

  Adds `tzdata` as a dependency on Windows, which ships no system timezone
  database; without it `zoneinfo` resolves on Linux CI and raises on a
  developer machine.

- **`changed_since` no longer assumes UTC.** An aware `datetime` now needs the
  server's timezone and raises `GlpiValidationError` without it:

  ```python
  window = changed_since(last_run, tz=client.server_timezone)
  ```

  The bound this builds is compared against a naive server-local column, so
  converting the caller's moment to UTC asked the server for a different one.
  A 09:33 Paris timestamp became a `07:33` filter. East of UTC that only
  re-reads a few hours on every sweep; west of it the bound moves *forward*
  and modifications are skipped outright — four hours in New York, seven in
  Los Angeles — and the size of the drift changes at each DST transition, so
  a sync that looks correct in January starts losing rows in March.

  The offset is now spent converting the value onto the server's clock and
  then dropped, which is what the model serialiser already does on the way
  out; the two halves had diverged by exactly the offset. Missing `tz` is
  refused rather than defaulted for the same reason `server_timezone` has no
  default: every guess is wrong somewhere, and being wrong here returns a
  short result set rather than an error.

  A `date`, an ISO string, or a naive `datetime` is unaffected and needs no
  `tz` — a naive value already means the server's clock.

- **Search endpoints now raise on a 4xx instead of returning `[]`.** The seven
  `search_*` helpers passed no `failure_message` to `_resource_list`, which
  skipped the status check entirely, so a 400, 401, 403 or 404 came back as an
  empty list — indistinguishable from a filter that legitimately matched
  nothing. (5xx already raised.) It composed badly with the batch iterators:
  they stop on a page shorter than `batch_size`, so a 403 on the first page
  ended the walk having yielded nothing and the caller saw a *successful*
  empty result. This reverses decision D2 of the 0.4.0 error work, which chose
  tolerance deliberately; the silent-empty failure mode has proved worse than
  the exception. An empty list now means the server said the result set is
  empty. **Callers that relied on `[]` after a permission error must catch
  `GlpiStatusError`.**

### Added

- **`PatchTicket.status`** — ticket status is writable after all, typed
  `GlpiTicketStatus | None`:

  ```python
  client.update_ticket(ticket_id, PatchTicket(status=GlpiTicketStatus.PENDING))
  ```

  The field had been excluded on the grounds that GLPI "manages the ticket
  lifecycle through dedicated timeline routes", which is what the contract
  says: it publishes `Ticket.status.id` as `readOnly: true`. Measured against
  a live GLPI 11 instance, that is wrong — `PATCH` with `{"status": 5}`
  answers 200 and the ticket moves. Same failure mode as the `Major` priority
  level the contract omits: observed server behaviour wins.

  It is declared on `PatchTicket` and **not** on `PostTicket`, because the two
  routes genuinely differ — `POST` with a status answers 201 and creates a
  *New* ticket, dropping the field. A create argument for it would have done
  nothing. `status_id` is likewise ignored; `status` is the spelling that
  works.

  The annotation is the enum rather than `int` deliberately. GLPI validates
  nothing here: `{"status": 99}` answers 200 and stores it, after which the
  API reports `{"id": 99, "name": "99"}`, the web form displays the ticket as
  *New*, and the ticket vanishes from the ticket list while remaining open in
  the database — only the history records the change. A typo like `55` for
  `5` would lose a ticket in silence, so this model is the only validation on
  the path. `GetTicket.status` stays the permissive `IdNameRef`, since a
  strict enum on the read side would fail a whole search over one bad row.

- **`glpi_python_client.rsql`** — public date builders for the v2 filter
  grammar: `created_between`, `date_window` and `changed_since`, all exported
  from the package root. The end-of-day detail on a window's upper bound is
  easy to get wrong and impossible to notice, since GLPI answers a malformed
  filter by ignoring it and returning the whole table.

- **`find_user_by_email(email)`** — resolves a person by address. It scans,
  because GLPI exposes addresses as the nested array `User.emails` and the v2
  filter engine cannot join a nested array. Narrow it with `rsql_filter` and
  cache the id; do not hand-roll an RSQL e-mail filter.

- **`stream_document_content(document_id, chunk_size=...)`** — yields a
  document body in chunks instead of buffering it whole, as
  `download_document_content` does. Upload still buffers.

- **Batch iterators for the four resources that lacked one**:
  `iter_search_kb_articles`, `iter_search_kb_categories`,
  `iter_search_documents` and `iter_search_locations`.

### Fixed

- **Every `datetime` write raised `TypeError`.** `model_to_payload` dumped in
  Pydantic's python mode, so a request body reached `json.dumps` still holding
  a live `datetime`. The failure landed at the encoder — after the model had
  validated and outside any transport stub — which is why the suite never saw
  it. The dump now runs in JSON mode.

- **GLPI discards the offset on every datetime it is sent, so aware values
  were written as the wrong moment.** Measured against a live Europe/Paris
  instance: `2026-08-01T12:30:00` written bare, as `...Z`, and with `+02:00`,
  `+09:00`, `-08:00` and `+14:00` all store 12:30 Paris. The server reads the
  naive prefix, interprets it in its own timezone, and throws the rest away —
  with a 200. It does parse the offset first, since `+99:99` answers HTTP 500,
  which is the worst combination: a malformed offset crashes, a well-formed
  wrong one is silent. `12:30-08:00` is 21:30 in Paris and landed nine hours
  early.

  An aware `datetime` is now converted onto the server's clock and the offset
  dropped, via a serialisation context mirroring the validation context used
  on the inbound half. Naive values are untouched — they already mean the
  server's clock — and no context means no conversion, so a model dumped
  outside the client is unchanged. This is the second half of the
  `server_timezone` contract above; `mode="json"` alone would have shipped
  writes wrong by up to twelve hours.

- **`get_ticket_statistics` silently truncated at 200 tickets**, on an
  instance whose own docstring records 59,690. It issued one `search_tickets`
  call with no paging loop, so every statistic was computed over whichever
  200 tickets came back first and reported as if it covered the corpus. The
  two entity and one user name-resolution sites had the same shape. All four
  now page through `iter_search_*`.

- **`from_transport` silently deleted text.** The HTML path was taken whenever
  the content held both `<` and `>`, so `"use the <Enter> key"` became
  `"use the  key"` — an unknown tag's markup is dropped and its empty body
  kept, removing the word with nothing left to show it was ever there.
  `"cmd </dev/null > out"` and `"if x<y then z>0"` lost text the same way. The
  decision is now made on the element *name*.

- **Fenced code blocks, tables and prose punctuation were mangled.** Without
  the `fenced_code` extension a fence rendered as inline `<code>`, which the
  GLPI web UI shows as one run-on line and which a later read wrote back as
  inline code — so a pasted log degraded further on every edit. Without
  `tables`, a table rendered as literal pipes. Inbound, `markdownify` escaped
  underscores and asterisks, so `snake_case` came back as `snake\_case` and
  accumulated a backslash on every read-modify-write cycle.

- **`_MAX_DATETIME` was naive, so `to_markdown()` raised on a mixed-awareness
  timeline.** Sorting events padded absent timestamps with `datetime.max`,
  which cannot be compared against the offset-bearing values GLPI sends. The
  sort key now normalises both sides to UTC. The live probe confirmed the
  mixed population is real, not hypothetical.

- **`require_response_int` rejected create responses GLPI actually returns.**
  A numeric-string id, an id nested under a `data` envelope, and a create that
  reports only a `Location` header all raised a protocol error over a
  perfectly usable identifier. It now probes top-level keys, then the
  envelope, then the header.

- **`sort="date_mod desc"` — the library's own documented example — is HTTP
  400.** Found while running the wire-format probe. The accepted syntax is
  `field:direction`; a bare `date_mod` is accepted but sorts *ascending*, and
  `order=` is ignored entirely.

- **Three client construction examples had `server_timezone` inserted twice
  and misindented**, by the sweep that added it. A repeated keyword argument
  is a `SyntaxError`, so those examples could not be copied at all. Two older
  documentation defects surfaced alongside them: three lines of expected
  output stranded inside a `code-block:: python` (they belong to the example
  above), and an import indented four spaces inside a three-space block. A new
  test compiles all 77 Python snippets in the skills, the guide and the
  README.

## 0.4.0 – 0.4.2

These three releases were tagged without the changelog ever being
sectioned, so their notes accumulated under a single `Unreleased`
heading. They are grouped here rather than split retroactively.

### Fixed

- **The unit test suite was published inside the wheel and the sdist.** Both
  artefacts carried 56 test modules, so every install shipped the project's
  own tests into the consuming environment. `[tool.hatch.build] exclude` now
  drops `tests/` and `conftest.py`, taking the wheel from 180 entries to 126
  and the sdist from 204 to 150. Nothing a downstream consumer imports was
  removed: `glpi_python_client.testing` — the documented factories, fixtures
  and fake responses — still ships in full, and the package now imports
  cleanly in an environment with no `pytest` installed.

- **A `Major` priority ticket made the whole search fail.** GLPI's priority
  scale has six levels; the published contract advertises five, and
  `GlpiPriority` followed the contract. Since `GetTicket.priority` is typed
  with that enum and validation runs per record, a single escalated ticket
  anywhere in a result set raised `ValidationError` and took the entire
  query down with it — most likely to bite exactly the reporting queries
  that filter on high priority. `GlpiPriority.MAJOR = 6` is now defined.
  The five existing members keep their identifiers, so stored filters are
  unaffected. `urgency` and `impact` genuinely do stop at 5 and now accept a
  value GLPI will never send, which is harmless in the direction that
  matters.

- **The statistics layer sent GLPI v1 field names to the v2 API, which
  silently ignored them and returned unfiltered results.** v2 drops a
  `filter=` conjunct whose field it does not recognise, honours the rest,
  and answers 200/206 with no error — so the aggregations narrowed by date
  and looked plausible while ignoring the user and entity selection
  entirely. Measured against a live GLPI 11 instance,
  `get_user_activity` reported `tickets_as_technician == tickets_as_recipient
  == 963` — the window's *total* ticket count — for every user regardless of
  who they were. Corrected:
  - `entities_id==N` → `entity.id==N` (v2 types `entity` as an object).
  - `users_id_lastupdater==N` → `user_editor.id==N`.
  - `users_id_requester==N` (as `user_recipient_id`) → `user_recipient.id==N`,
    which is what that parameter's *name* has always meant. Note the v2
    `user_recipient` field is `users_id_recipient` — who *recorded* the
    ticket — not the requester link; the two are different people.
  - `users_id_assign` / `users_id_requester` (as `user_id`) have **no v2
    equivalent at all**: the v2 `team` array cannot be joined by the RSQL
    engine (the four contract-declared subfields answer HTTP 500 and every
    other spelling is silently ignored — 19 spellings were tested). These
    now resolve through the legacy v1 search engine, whose searchOption 5
    (`Technicien`) and 4 (`Demandeur`) map exactly onto the
    `glpi_tickets_users` link types, and which fails **loudly** (HTTP 400)
    on an unknown field instead of silently returning everything.
- **`rsql_any_filter` produced an unparenthesised OR group**, and RSQL binds
  `;` (AND) tighter than `,` (OR). `get_ticket_statistics(entity_name=...)`
  matching several entities emitted `date;e==1,e==2`, which the server reads
  as `(date AND e==1) OR e==2` — the date window stopped applying to every
  entity after the first. Measured live: 16,245 tickets returned where the
  correct answer was 1,552. OR groups are now wrapped in parentheses.
- **v2 ticket searches counted soft-deleted tickets.** The v2 search includes
  trashed tickets by default while v1 excludes them (59,690 live + 258
  trashed = 59,948), so every aggregation was inflated by the trash bin — for
  one user 92% of matches were deleted tickets. All v2 ticket queries in the
  statistics layer now pin `is_deleted==false`.
- Actor identifiers are validated before reaching the v1 search, which fails
  *open* rather than rejecting bad input: `equals 0` matched 20,905 tickets
  (a LEFT-JOIN-NULL "has no actor" match), an empty value matched the entire
  baseline, and a non-numeric value returned the same arbitrary 3 rows
  whatever the string. A non-positive or non-`int` id now raises
  `GlpiValidationError`.
- **The per-ticket task fan-out is replaced by one bulk sweep.** The v2 API
  publishes tasks only under `/Assistance/Ticket/{id}/Timeline/Task`, so
  aggregating N tickets cost N requests. The v1 `TicketTask` *collection*
  returns whole rows including `tickets_id`, paged 1000 at a time, so the
  same aggregate now costs one page per 1000 tasks created since the window
  opened. Measured live on a 120-ticket set: **120 requests / 11.7 s -> 2
  requests / 0.4 s**, with `ticket_count`, `task_count`, `total_duration`,
  `duration_by_ticket` and `duration_by_user` all byte-identical between the
  two paths. Below 25 tickets the per-ticket path is cheaper and is kept, so
  clients without a v1 session are unaffected.

  Note v1 `search/TicketTask` is *not* usable for this: its searchOptions
  expose the task id, content, category, date, privacy, technician, duration
  and state, but no parent ticket id, so results cannot be attributed back
  to a ticket. The plain collection endpoint is what carries `tickets_id`.

- `get_user_activity` walks the date window **once** for all users instead of
  twice per user. Combined with the corrected filters this took one user over
  90 days from **979 requests / 120 s to 9 requests / 5.1 s**, verified live.

  Actor-based statistics now require the legacy v1 session (`v1_base_url` +
  `v1_user_token`) and raise `RuntimeError` naming the missing options when
  it is absent, rather than returning a wrong number.

- `GLPITokenManager._refresh_access_token`'s retry decorator no longer
  retries a `GlpiServerError` from its fall-through to the nested
  `_acquire_token()` call. That nested call already carries its own
  independent 3-attempt retry decorator for `GlpiServerError`, so the
  outer decorator retrying it too meant a persistent 5xx during token
  refresh cost 3 (outer attempts) × (1 refresh POST + 3 nested acquire
  POSTs) = 12 POST requests and ~33s of `wait_fixed(3)` sleep, instead of
  the 3 attempts the retry configuration alone would suggest. The outer
  decorator now only retries `requests.RequestException` (a genuine
  network fault on the refresh POST itself), which is not covered by the
  nested call at all. A persistent 5xx now costs exactly 1 refresh POST +
  3 nested acquire POSTs = 4 POST requests. A persistent 401 (2 POSTs) and
  a network error on the refresh POST (3 POSTs) are unaffected.
- `AsyncGlpiClient.create_kb_article` / `update_kb_article` no longer
  silently drop `categories`. Both methods called the public
  `set_kb_article_categories` through `self` from inside a synchronous
  method body; `AsyncBridge.__init_subclass__` wraps every public sync
  method into a coroutine, so that call returned an un-awaited coroutine
  instead of performing the write. The article was created (or updated)
  successfully, a valid id was returned, and no exception was raised —
  the category assignment simply never happened. Fixed with hand-written
  async overrides in `_article_async.py` that strip `categories` from the
  v2 body, run the v2 write in a worker thread, and apply the category
  fallback through an awaited call.
- `AsyncGlpiClient.get_ticket_custom_fields` / `set_ticket_custom_fields`
  raised `TypeError: 'coroutine' object is not iterable` and were
  unusable. Same root cause as above: a sync method reaching a sibling
  public method through `self` received a coroutine instead of a result.
  Fixed with hand-written async overrides in `_fields_async.py`.
- The integration suite is runnable end-to-end again. Two defects, both in
  `integration_tests/` only (no library code involved):
  - `test_iter_search_tickets_multi_page` walked *every* matching ticket in
    batches of 3 with no upper bound — it was the only one of the suite's
    seven `iter_search` loops missing a `break`. Against a real instance
    (59,879 matching tickets) that is ~19,960 requests and several hours,
    which stalled the whole suite. It now stops after 3 pages and asserts
    that ids do not repeat across pages, which actually verifies that the
    `start` offset advances — the old unbounded loop asserted only
    `isinstance(collected, list)` and so could not have detected a stuck
    offset.
  - The three GLPI Fields plugin tests failed rather than skipped when the
    plugin is not installed. `_skip_when_no_v1` only checked that v1
    *credentials were configured*, never that the *plugin existed*; an
    absent plugin makes GLPI reject the `PluginFieldsContainer` itemtype
    with a 400 rather than return an empty list. A new `fields_containers`
    fixture skips on exactly that signature (400 +
    `ERROR_RESOURCE_NOT_FOUND_NOR_COMMONDBTM`) and re-raises anything else.
- `parse_optional_env_int` (environment/config parsing) and
  `StatisticsMixin._resolve_window` (the date-window helper behind
  `get_ticket_statistics` / `get_task_durations` / `get_user_activity`)
  no longer let a malformed value escape as a bare stdlib `ValueError`
  from `int()` / `date.fromisoformat()` (e.g. `GLPI_TIMEOUT=abc` or
  `get_ticket_statistics(start_date="2026-13-45")`). Both now raise
  `GlpiValidationError`, chaining the original error via `from` rather
  than swallowing it. Non-breaking: `GlpiValidationError` inherits
  `ValueError`, so `except ValueError` still catches it.

### Added

- `glpi_python_client/clients/tests/test_async_selfcall_guard.py`: a
  structural AST guard that fails the suite if any public method on
  `GlpiClient` transitively reaches another public method through a
  literal `self.name(...)` call (directly, or via a private helper)
  without a corresponding hand-written async override on
  `AsyncGlpiClient`. This prevents the same bug class — silent data loss
  or a `TypeError` at call time, depending on how the dropped coroutine is
  used — from being reintroduced by a future endpoint.
- A public exception hierarchy, exported from the package root:
  `GlpiError`, `GlpiTransportError`, `GlpiTimeoutError`, `GlpiStatusError`,
  `GlpiAuthError`, `GlpiNotFoundError`, `GlpiServerError`,
  `GlpiValidationError` and `GlpiProtocolError`. `GlpiStatusError` and its
  subclasses carry `.status_code`, `.url` and `.response_text`. A GLPI 404
  and a bad argument were previously both a bare `ValueError` and could not
  be told apart.
- `FakeResponse` (in the public `glpi_python_client.testing` module) gained
  a `url` attribute.
- A user-guide "Error handling" section documenting the exception
  hierarchy and the retry behaviour for both the transport layer and OAuth
  token acquisition/refresh.

### Changed

- **`AsyncGlpiClient` now performs real non-blocking I/O.** It was a facade
  that wrapped each synchronous method in `asyncio.to_thread`, so "async"
  meant "blocking call on a worker thread". It is now genuinely
  asynchronous, built on `httpx.AsyncClient`, with no thread pool and no
  executor. The `executor` constructor keyword is gone, as is
  `AsyncBridge`.
  - The two clients are now one codebase. `glpi_python_client/_async/` is
    hand-written and `glpi_python_client/_sync/` is generated from it by
    `unasync_build.py`, committed, and diffed in CI. Endpoint logic exists
    exactly once, so the two surfaces cannot drift.
  - This deletes the six hand-written async override modules the bridge
    forced into existence — including the 500-line `_statistics_async.py`,
    which duplicated the most intricate logic in the package with no test
    asserting the two copies agreed.
  - Aggregating helpers keep their concurrency through a shared `gather`
    helper that is `asyncio.gather` on the async surface and sequential
    evaluation on the generated one, written once at the call site.
  - **Public imports are unchanged**: `from glpi_python_client import
    GlpiClient, AsyncGlpiClient` still works. Code importing private
    module paths (`glpi_python_client.clients.*`, `glpi_python_client.auth.*`)
    must add the tree segment, e.g.
    `glpi_python_client._sync.clients.commons._transport`.
- **Breaking: the HTTP transport moved from `requests` to `httpx`.**
  `requests` and `urllib3` are no longer dependencies. The v2 transport, the
  legacy v1 session, and the OAuth token manager were swapped together in a
  single change because they share `_http.py`; splitting them would have left
  the shared code validated only by tests exercising the old transport.
  Behaviour is preserved, which took three deliberate corrections where the
  two libraries disagree and the difference is silent:
  - **Query parameters with a `None` value are dropped**, as `requests` did.
    `httpx` encodes them as a valueless `key=`, and GLPI treats an empty
    filter or search value as *match everything* — so the swap would have
    silently widened queries rather than leaving them unconstrained.
  - **`bytes` and `bool` parameter values keep their previous rendering**
    (`b"x"` → `x`, `True` → `True`). `httpx` would emit the Python repr
    `b'x'` and a lowercase `true`.
  - **Redirects are still followed.** `requests` follows them by default and
    `httpx` does not, so a followed redirect would have started surfacing as
    a bare 3xx response.
- **Breaking: network-level faults now raise `GlpiTransportError`** (or its
  `GlpiTimeoutError` subclass) instead of propagating the HTTP library's own
  exception. This completes the promise the previous release documented:
  catching `GlpiError` is now sufficient for the library's whole failure
  surface, and you never need to import the HTTP library. The originating
  exception is attached as `__cause__`. Code doing
  `except requests.RequestException` should now catch `GlpiTransportError`.
  Note it does *not* inherit `ValueError` — nothing was passed in wrongly and
  no value came back.
  - The retry predicates were retargeted onto this library-owned type in the
    same change. This is the failure mode that made the swap risky: the
    exception trees of the two libraries are completely disjoint, so a
    predicate left naming the old one stops matching and **every retry
    silently disappears** — no error, no warning, and a green test suite.
    Naming a type the library itself raises makes that impossible to
    reintroduce. A mutation test confirms the suite catches it: reverting the
    predicate fails 7 tests across all three transports.
- **Breaking:** a persistent 5xx now raises `GlpiServerError` instead of
  `tenacity.RetryError`. The retry decorators gained `reraise=True`. Code
  doing `except tenacity.RetryError` and digging out
  `.last_attempt.exception()` should now catch `GlpiServerError` directly.
- **Breaking:** unexpected HTTP statuses raise a `GlpiStatusError` subclass;
  rejected arguments and configuration raise `GlpiValidationError`; 2xx
  responses with an unusable body raise `GlpiProtocolError`. All three
  inherit `ValueError`, so existing `except ValueError` handlers keep
  working.
- **Breaking:** a non-2xx OAuth token response raises `GlpiAuthError` (401/403)
  or `GlpiServerError` (5xx). The token retry decorators had no `retry=`
  predicate and therefore retried every failure, including a rejected
  credential; a wrong `client_secret` cost 3 attempts and 6 seconds. OAuth
  4xx is now final, matching the rest of the library. OAuth 5xx is still
  retried.
- **Breaking:** the private `glpi_python_client.clients.commons._errors`
  module and its `remote_error_message` helper are removed. It had no
  library call sites, and `reraise=True` leaves it nothing to unwrap.

### Performance

- **`sniffio` is now a dependency, and the async client is ~2.6x faster at
  wide fan-out because of it.** `httpcore` decides whether it is running
  under asyncio or trio by probing for `sniffio` on every async request,
  falling back to `"asyncio"` when the import fails. Nothing in the
  dependency chain required it — `httpx` pulls in `anyio`, and `anyio` 4.14
  dropped `sniffio` — so a fresh install had no `sniffio`, and because
  Python never caches a failed import, every single request re-walked
  `sys.path` doing filesystem stats. Measured against a local server with
  50 ms latency, a fan-out of 128 took **3354 ms without `sniffio` and
  1304 ms with it**. `pip check` reports no broken requirements either way,
  which is why this went unnoticed: nothing declares the package, nothing
  imports it, and the only symptom is that every request is slower.

- **Bounding a wide fan-out is now a documented requirement, not a
  suggestion.** `httpcore` rescans its entire connection pool on every
  request assignment, calling `has_expired()` per connection — profiled at
  9040 such calls for a 64-request fan-out. The cost is quadratic in the
  width of the fan-out and it saturates the event loop, so server-observed
  concurrency *falls* as the fan-out widens. Raising `httpx.Limits` does not
  help. At a fan-out of 16 against a 50 ms server, an unbounded
  `gather` took 350 ms while the same work capped at 16 with an
  `asyncio.Semaphore` took 108 ms. See "Bounding concurrency" in the user
  guide. This is a property of `httpx` 0.28 / `httpcore` 1.0.9, which are
  the current releases; there is no version to upgrade to.

### Documentation

- **The documentation still described the deleted bridge**, in the places
  users actually read: the README, the user guide, the API reference, the
  package docstring, and two skills all said `AsyncGlpiClient` wraps each
  synchronous method into a coroutine dispatched to a worker thread via
  `asyncio.to_thread`. None of that has been true since the codegen
  rewrite. The worst of it was live API: the user guide's *Custom thread
  pools* section and step 8 of `glpi-client-setup` documented an
  `executor=` constructor argument that no longer exists, so anyone
  copying either example got a `TypeError`. That section is now
  *Bounding concurrency* and shows an `asyncio.Semaphore`, which is what
  actually bounds a fan-out now.
- **Fourteen docstring cross-references pointed at modules the rewrite had
  renamed or deleted** (`clients.async_client`, `clients.sync_client`,
  `custom._ticket_context_async`). Nothing caught them: Sphinx runs with
  `nitpicky` off, so an unresolvable target renders as plain text rather
  than failing the build, and these private modules are not autodoc'd in
  the first place. `tests/test_docstring_references.py` now resolves every
  qualified reference in the package against the live modules.
- **The generated sync tree documented itself in terms of the async one.**
  unasync repoints imports, where `_async` is its own NAME token, but a
  dotted path inside a docstring is a single string token and passes
  through untouched — so 47 cross-references in the shipped sync client
  pointed into `_async/`. The diff gate is blind to this for the same
  reason it is blind to a token collision: the omission is deterministic,
  so regeneration reproduces it and the diff stays clean. `unasync_build`
  now repoints the qualified prefix, and a test asserts the generated tree
  never names `_async` at all.
- `TicketContextMixin` claimed its five calls ran sequentially and that an
  async override fanned them out, contradicting both the code and its own
  method docstring. The development guide still described the deleted
  `_ticket_context_async.py` / `_statistics_async.py` and the retired
  `test_parity.py` / `test_async_selfcall_guard.py` suites.
- The `requests` intersphinx mapping is removed; it survived the transport
  swap and made every docs build fetch an inventory nothing referenced.

## Pre-0.4.0 notes

Kept for history. Written before the httpx and unasync rewrites, so the
status they describe is superseded by everything above — the transport is
no longer `requests`, and tolerant searches no longer swallow a 4xx.

### Unchanged (deliberately)

- Retry semantics: 5xx retried 3 times with a 3-second fixed wait, 4xx never
  retried.
- Tolerant search endpoints still return `[]` rather than raising on a 4xx.
- The `TypeError` sites in environment parsing and the `RuntimeError` sites
  for closed clients, missing v1 sessions and partial KB failures still
  raise those types. `GlpiValidationError` inherits `ValueError`, not
  `TypeError`, so converting them would break `except TypeError` callers.
- The transport is still `requests`. Network faults (connection reset, DNS,
  timeout) still surface as `requests` exceptions; they become
  `GlpiTransportError` / `GlpiTimeoutError` when the transport moves to
  httpx, with no change to the class names above.

### Notes

- Both fixed bugs shared one root cause: `AsyncBridge` wraps every public
  sync method into a coroutine, so a sync method body calling a sibling
  public method through `self` (rather than through a hand-written async
  override) silently receives a coroutine instead of the real return
  value.
- This is a documentation-only release note; **no version was released**
  from this branch. The next release is planned as 0.4.0, an httpx +
  unasync rewrite that removes `AsyncBridge` entirely, making this class
  of bug structurally impossible rather than merely guarded against.

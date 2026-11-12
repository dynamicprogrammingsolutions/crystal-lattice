# Discovery specification and URL contract

Author the maintained book-discovery specification that fixes the discovery
contract before implementation: read-status values and parameters, search
matching, page size and numbering, defaults, URL query encoding, and
invalid-value normalization.

Parent Task: tasks/20261029-books-discovery/000-main.md

Depends On: none

## Requirements checklist

- [ ] R1.1 — `docs/development/book-discovery.md` specifies the discovery contract: read-status values and their parameter encoding, search matching semantics (title OR author, case-insensitive, AND-combined with status), fixed page size, page numbering and bounds, default view, URL query-parameter contract including default omission, invalid/out-of-range URL normalization (D4), API parameter behavior including unfiltered compatibility, and list behavior after CRUD mutations under an active view.
- [ ] R1.2 — Target-only content carries a visible "Not implemented" marker so the page is not mistaken for current guidance.
- [ ] R1.3 — `docs/development/index.md` references the specification instead of stating that none exists.

## Supporting details

- `docs/development/index.md` currently reads "No book-discovery
  specification exists." — `docs/development/` is the anticipated location.
- AGENTS.md: use the smallest documentation structure that helps the intended
  reader; no placeholder pages; specifications may describe an intended target
  with a visible `Not implemented` marker; read
  `docs/development/documentation.md` before creating documentation (done in
  planning; it defers to the AGENTS.md rules).
- Decisions D1–D3 and D5 and open question D4 in
  tasks/20261029-books-discovery/000-main.md are the specification's substance.

## Execution plan

Status: Draft

Single specification page next to the development index it complements — no
new directory or layout. Content outline:

1. View state and defaults (all statuses, empty search, page 1).
2. URL contract: parameter names (`read`, `q`, `page`), value encoding,
   default omission, example URLs.
3. Server selection semantics: filter AND search, fixed page size (proposed
   10), page bounds, additive response metadata (`total` and page fields),
   unfiltered compatibility, malformed-parameter handling (D4 API half).
4. Client behavior: controls reflect the view, filter/search changes reset to
   page 1, back/forward traverses views, shared URLs normalize invalid values
   without adding history entries (D4 client half, D5 push vs replace).
5. Mutations under an active view: refresh with active parameters, page
   clamping, filtered results after mutations.
6. Status banner: visible "Not implemented" marker until 040 resolves it.

Implementation children (020, 030) keep the specification synchronized if
details shift during execution; 040 removes the target marker once behavior
and evidence exist.

### Implementation decisions and open questions

- Resolves D4 and the page-size value and empty-state copy left open in the
  parent; write the resolution into the specification, not as TODOs.
- No new documentation structure; a single page plus the index link is the
  smallest structure that serves readers.

### Documentation

- Deliverable is documentation itself; keep all new claims marked as
  target-only via the "Not implemented" marker per AGENTS.md.

### Task checklist

- [ ] Draft specification content covering outline items 1–5 and decisions D1–D5.
- [ ] Create `docs/development/book-discovery.md` with the "Not implemented" marker.
- [ ] Update `docs/development/index.md` to reference the specification.
- [ ] Verify links and markers render correctly.

### Requirement verification

- R1.1–R1.3: direct inspection of the created and updated files — the
  documents are the outcome, so inspection is the evidence at their boundary.
- Recommend human review of the finalized contract (especially D4 and page
  size) before 020/030 build on it.

### Additional implementation verification

- None beyond the checklist; no code changes in this task.

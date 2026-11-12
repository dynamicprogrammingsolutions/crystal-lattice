# Client: notes query parameters

Extend `NotesClient.list_notes()` with optional arguments matching the
implemented public API contract, preserving the no-argument call exactly.
The contract itself is owned and already implemented by the API subtask;
this subtask only consumes it.

Parent Task: tasks/20261105-notes-query-capability/000-main.md
Depends On: tasks/20261105-notes-query-capability/010-api-query-contract.md

## Requirements checklist

- [ ] R5 — `list_notes()` accepts optional keyword-only arguments `limit`,
      `offset`, `sort`, `q` matching the approved API contract; an argument
      left as `None` is omitted from the request entirely (no empty or
      default query parameters sent).
- [ ] R5 (preservation) — The no-argument call sends a bare `GET /notes/`
      with no query string and returns the parsed JSON body, identical to
      the current behavior.
- [ ] R9 (client piece) — `packages/notes_client/README.md` documents the
      new optional arguments and the preserved no-argument behavior, in the
      same change as the code.

## Supporting details

- `packages/notes_client/notes_client/client.py`: `NotesClient` takes a
  `transport` (an `httpx.Client` in production via `from_environment`,
  which reads `NOTES_API_URL`); `list_notes()` currently returns
  `self.transport.get("/notes/").json()`.
- The client's compatibility obligation is the method signature and the
  request it produces. Keyword-only arguments with `None` defaults keep
  every existing call site valid and make "omitted" unambiguous.
- Test harness (fact): `packages/notes_client/tests/conftest.py` injects a
  stub transport whose `get(self, path, **kwargs)` seam accepts keyword
  arguments, so `params=` flows through and can be asserted on. This is a
  component-level harness proving request construction only — it does not
  prove server acceptance (that is subtask 010's evidence) or the full
  production connection (subtask 030's decisive check). The stubs are
  supplementary and may not replace the 030 run.
- Package version is `0.1.0` with no changelog or release tooling in the
  repo; compatibility is preserved by behavior, not by release mechanics.

## Implementation plan

Status: Draft

Approach: build a parameters mapping from the non-`None` arguments and pass
it to the existing transport call. Keep the method synchronous and the
return shape unchanged (parsed JSON body).

1. Add keyword-only parameters to `list_notes(self, *, limit=None,
   offset=None, sort=None, q=None)`; construct `params` from the non-`None`
   values and call `self.transport.get("/notes/", params=params)` when any
   value is set, otherwise the existing bare call. Decide and keep one
   consistent form (always passing an empty-or-filled `params` mapping is
   acceptable only if the no-argument request is verified to carry no query
   string — prefer the conditional form to make preservation explicit).
2. Tests in `packages/notes_client/tests/test_client.py`, asserting on the
   captured request (path and `params`), not on stub-supplied response data:
   - each argument serialized under its contract name (`limit`, `offset`,
     `sort`, `q`);
   - a combination request carries exactly the supplied parameters;
   - `None` arguments appear nowhere in the request;
   - regression: the no-argument call requests `/notes/` with no parameters.
3. Update `packages/notes_client/README.md` with the new optional arguments
   and the preserved no-argument behavior.
4. Run the client suite; all existing tests must pass unchanged.

### Implementation decisions and open questions

Argument names mirror the API contract exactly (`limit`, `offset`, `sort`,
`q`) so callers translate one-to-one; this follows from the parent plan and
is not reopened here. No other open questions.

### Documentation

`packages/notes_client/README.md` updated in the same change; no new pages.

### Task checklist

- [ ] Keyword-only optional arguments added; omitted arguments send nothing
      (step 1)
- [ ] Request-construction tests including no-argument regression (step 2)
- [ ] Client README updated (step 3)
- [ ] Client suite green, including existing tests (step 4)

### Requirement verification

R5 maps to the request-construction tests in step 2 — they assert the exact
request at the client package's public boundary (method signature plus the
HTTP request it produces). R9's client piece is verified by inspection of
the README in the same change. Deliberately not covered here: server
acceptance of the serialized parameters (subtask 010's route evidence) and
the full CLI-to-service production connection (subtask 030's decisive run);
those boundaries are owned there and this subtask must not weaken them.

### Additional implementation verification

None beyond the suite run and README inspection; the risk unique to this
subtask (accidentally sending default query parameters on the no-argument
call) is directly covered by the regression test.

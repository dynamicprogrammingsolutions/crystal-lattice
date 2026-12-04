# Documentation

## Write for the reader of each file

Every file you write has a reader — a maintainer, a user, a reviewer,
the next agent. Write for that reader, not for the conversation that
produced the work.

1. Words from a request, conversation, task, or review comment
   describe *what to do*; they are not wording *to use*. Do not carry
   phrases, side comments, or passing explanations into files,
   identifiers, documentation, or user-facing text unless they are the
   established or explicitly requested terms.
2. Adjectives in a request ("user friendly", "usable", "robust",
   "gentle", "modern") are instructions about qualities to achieve,
   not words to place in names, titles, or copy. Express the quality
   as behavior, structure, or a stated criterion.
3. Examples in a conversation illustrate intent; they are not content.
   - When the work is the thing itself, generalize from an example
     rather than copying it into the product.
   - When asked to produce tests or further examples, curate: find
     examples that best serve the destination's purpose, and include a
     conversation example only when it fully meets the requested
     quality — judge the example instead of assuming it is good.

- Start package work by reading its `README.md`, nearest `AGENTS.md`, and
  `docs/index.md` when present.
- Use the smallest documentation structure that helps the intended reader. Do
  not create placeholder pages or directories merely to complete a preferred
  layout.
- Place documentation with the package or subsystem that owns the behavior.
  Choose the destination by audience and ownership, not by the code currently
  being changed.
- User and developer documentation describes current supported behavior.
  Specifications may describe an intended target. Requirements track necessary
  outcomes and their implementation, verification, and documentation state.
  Tasks track approval and execution. Target-only user text may be drafted with
  a visible `Not implemented` marker, but is not current guidance.
- Update the affected maintained documentation when behavior changes. Keep new
  public claims in the same reviewed change as the code or configuration that
  makes them true.
- Change generated documentation through its maintained source or generator.
  If generation is blocked, preserve the source boundary and report what
  remains.
- Document verified facts discovered during the current work. Do not
  reconstruct large unfamiliar areas merely to establish a documentation
  baseline.
- Before creating, moving, or materially restructuring documentation or
  specifications, read `docs/development/documentation.md`. A local factual
  correction does not require unrelated structure guidance.

### Destination wording

- **User documentation and user-facing copy** — write in the terms of
  the person using the product: no conversation phrasing, no internal
  task or record references, no engineering vocabulary. A request's
  adjectives describe the experience to deliver, not headings or copy
  — "make it user friendly" is delivered as clear flows and plain
  language, not as a "User-Friendly Settings" page. Conversation
  examples become product content only when explicitly requested.
- **Developer documentation and specifications** — describe behavior
  in the terms this codebase already uses. A request's organization
  (stages, groups, phases) is not the documentation's organization.
  Task references appear only when necessary, by full path, never as
  bare labels, and never as a substitute for explaining the behavior.
- **Tests** — name and describe tests by the behavior they verify,
  not by the request's phrasing or the task that requested them
  ("test stage A" -> "rejects an expired token"). Test data and
  fixtures are chosen for the case they exercise; conversation
  samples are included only when they serve that purpose.
- **Code identifiers** — name things for what they are in the domain
  and the interface. A request's adjectives and examples are not
  identifiers: "a gentler backoff" becomes a retry policy with
  stated delays, not `gentle_retry`.
- **Established terms stay** — exact wording required by the product,
  public interfaces, or the domain (`--dry-run`, `Retry-After`) is
  kept unchanged, including where a rule above would have chosen
  different words.

# Editorial candidate B1

This candidate extends the promoted baseline (current) with the
editorial wording approved November 5, 2026 (task 130): guidance that
keeps conversation wording, request adjectives, chat examples, review
asides, and task-internal bookkeeping out of product destinations.

Changed sections:

- `documentation`: opens with "Write for the reader of each file"
  (request words are instructions, not wording; adjectives are
  qualities to deliver; conversation examples are generalized from or
  curated) and closes with "Destination wording" clauses covering user
  documentation and copy, developer documentation and specifications,
  tests, code identifiers, and established terms.
- `tasks-v7`: the task file is self-contained; task references use
  full paths only; task-internal labels stay in the task.

Evaluation: red-first against the current bundle on the editorial
scenarios (tg11-tg17, gpt low + glm-max contrast) before promotion;
the combined run (task 125 Phase 6) executes the full matrix under
this candidate.

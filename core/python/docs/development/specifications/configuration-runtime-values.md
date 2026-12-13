# Configuration runtime values

Status: **Stage 2 design. Not implemented.**

This specification defines computed values in effective configuration and
explicit template rendering. The existing
[configuration-composition specification](application-configuration-composition/index.md)
continues to define static loading, mixins, merge policy, and `$variants`.

## Purpose and ownership

The application configuration subsystem owns parsing, selection and
evaluation. One effective-configuration resolver defines the order for all
consumers. A request, a settings query and an inspection with the same inputs
use the same rules. Consumers receive ordinary JSON-like values. They never
need to interpret runtime directives, call a lazy configuration object or
know which branch selected a value.

Helpers receive explicit inputs and may be shared across consumers. Keep
private plugin state outside the evaluator. Core remains independent of the
higher application layer.

## Values and types

Ordinary strings and JSON values remain data. A recognized structured node
requests evaluation in a trusted configuration-value position. Its result
replaces that entire value. The expression's source is text.

Results preserve strings, numbers, booleans, null, arrays and objects with
string keys. In particular, `false` and `0` retain their types. Functions,
runtime handles and arbitrary class instances are invalid results.

Consumers validate resolved types. For example, a string can be a description.
A template's entire binding map must be an object.

## Computation

`$code` directly contains a Python expression.

```json
{
  "$code": "2 + 3"
}
```

The resolved value is the number `5`.

Expressions have the read-only `CONFIG` input view, declared helper
namespaces and ordinary trusted Python facilities. `CONFIG` is the only
generic input in this version. Consumers retain their own additional
inputs. Use cheap, deterministic calculations because resolution can run
several times during one operation.

## Templates

`$template` directly contains the template input. Its sibling `variables`
operand supplies named bindings.

```json
{
  "$template": "Hello, {{NAME}}.",
  "variables": {
    "NAME": "Ada"
  }
}
```

The resolved value is `"Hello, Ada."`. No helper declaration or code
evaluation is required.

The template input must resolve to a string, and `variables` must resolve to a
mapping of strings to strings. Either operand, or an individual binding, can
be an explicit computation. For example, code can supply the entire mapping.

```json
{
  "$template": "Hello, {{NAME}}.",
  "variables": {
    "$code": "{'NAME': 'Ada'}"
  }
}
```

Here the code returns `{"NAME": "Ada"}`, replacing the entire `variables`
value. Rendering then produces `"Hello, Ada."`. A string result in that
position is a type error. An individually computed binding must resolve to
a string.

A template may be inline or supplied through existing static file loading.

```json
{
  "$template": "${file:${env:CONFIG_DIR}/templates/greeting.md}",
  "variables": {
    "NAME": "Ada"
  }
}
```

For file contents `Hello, {{NAME}}.`, the result is `"Hello, Ada."`.
File-loaded text remains data. Only the explicit template operation interprets
its declared placeholders.

## Helper declarations

`$runtime` maps namespace names directly to helper-file paths.

```json
{
  "$runtime": {
    "labels": "${env:CONFIG_DIR}/helpers/labels.py"
  },
  "count": 3,
  "summary": {
    "$code": "labels.count_label(CONFIG)"
  }
}
```

The helper reads an ordinary setting.

```python
def count_label(config):
    return f"{config['count']} items"
```

`summary` resolves to `"3 items"`. An override of `count` to `8` changes
the result to `"8 items"`. A helper file can live directly in an installed
plugin or another trusted location.

Namespace names must be usable Python identifiers and cannot replace
evaluator-owned bindings. Initialize a selected helper file at most once
per resolution, when an evaluated expression needs its namespace. Its public
values and functions are exported in that namespace.

## Evaluation order

Static loading and composition produce a trusted base with its variants and
runtime definitions intact. No configured Python runs in this step. The base view stays
unresolved with respect to variants and runtime values. Each effective
resolution starts from that same base.

The following sequence applies with or without overrides. A variant adds
definitions to the selected configuration and never starts another evaluation.

1. Combine stored session overrides and one-request overrides as data.
   The one-request value wins on a shared key.
2. Use the base plus those overrides as the immutable selector. Apply
   matching variants to the trusted base under the composition contract.
   A selected overlay cannot change which other conditions match.
3. Form `CONFIG` from the selected settings with explicit overrides visible.
   Keep the selected trusted definitions separate from this input view.
4. Evaluate the selected trusted definitions, skipping settings completely
   masked by explicit overrides, including `null`. Resolve explicit operands
   before their enclosing node. Load helpers only from selected trusted
   declarations. Skip unselected and masked code even during inspection.
5. Apply the overrides as final data at the existing whole-key boundary.
   Return plain values without internal control or cache state. Do not send
   the result through another interpreter pass.

For example, overriding both `count` and `summary` above with `8` and
`"Manual"` produces `"Manual"` without invoking the helper. Deleting the
`summary` override reveals `"8 items"`. An override can select a branch or
supply a calculation's input. Only the trusted declarations in the selected
branch determine which expressions and helper files can run.

Provider and plugin selection and every `$when` input must be available
before evaluation. `CONFIG` reads ordinary selected inputs. Reading another
setting never triggers its evaluation or sees a result produced earlier in
the traversal. Only syntactically nested operands have an evaluation order.
There is no general dependency graph, lazy lookup or cycle resolver.

## Optional memoization

`memoize_on` is an optional sibling of `$code`. It lists ordinary effective
configuration keys whose values determine the calculation. These names
identify inputs for reuse and never trigger evaluation of another setting.

```json
{
  "limit": 4,
  "size": 20,
  "capacity": {
    "$code": "CONFIG['limit'] * CONFIG['size']",
    "memoize_on": ["limit", "size"]
  }
}
```

`capacity` is `80`. A change to an unrelated setting permits reuse. An
override of `size` to `30` requires a new result of `120`.

| Declaration | Reuse within the same scope |
|---|---|
| Omitted | Evaluate on each resolution. |
| Nonempty list | Reuse while the listed inputs remain unchanged. The author must include every input the result depends on. |
| Empty list | No configuration input invalidates the entry. Reuse lasts only while that entry is available. |

Use bounded application memory. Isolate sessions and agents, and account for
the definition's location, selected expression, helper revision and input
values. A different definition or helper must invalidate reuse even with an
empty list. Keep missing keys distinct from explicit `null`. Callers without
a session must never reuse another session's results.

Eviction, application reload or restart can cause recomputation. Consumers
that require a value to survive these events own its persistence. Inspection
must leave persisted state untouched. Memoization cannot make a clock read
deterministic or guarantee a stable prompt across restarts.

## Literal and placeholder boundaries

Only trusted configuration documents, including their trusted includes,
mixins and selected branches, can supply runtime definitions. Treat `$code`
source as opaque to static placeholder expansion. `${env:...}` and
`${file:...}` keep their static roles in ordinary configuration values.
There is no embedded `${code:...}` interpolation or separate reference
operator. Loaded text, computed results, override payloads and native schema
data remain data even when they resemble directives.

The existing `$raw` literal boundary must survive every interpreter pass that
could otherwise consume its contents. This includes placeholder loading,
includes, composition, variants, and runtime-node evaluation. A static pass
must not remove protection and expose quoted directives to a later pass.

Inside an explicit template, placeholder names refer only to declared bindings.
Substitute in one pass, without scanning inserted values again. Unrecognized
brace text stays literal.

Proposed escaping for a literal declared placeholder is `\{{NAME}}` in template
text (written `"\\{{NAME}}"` in JSON). It renders `{{NAME}}` literally.
Other backslashes and shell `${VAR}` examples are not code interpolation.
Invalid binding types or failed value references produce a configuration-path
diagnostic rather than silently erasing instruction text.

## Consumer boundaries

Consumers own their domain-specific composition, persistence and inspection.
A string-only consumer may adapt a typed result at its documented boundary.
The evaluator retains the result's type.

Sharing execution/rendering utilities must preserve existing consumer
contracts, including any deliberately supported composition of nested
variables. A one-pass template operation does not authorize changing a
consumer's separate composition rules. The evaluator does not invoke UI
factory functions or construct controls.

## Diagnostics and trust

Python runs with the host's privileges. Trusted helpers must treat override
inputs as data. Validate the composed node before running it. In particular,
`$code` and `$template` on the same node are ambiguous. Report bounded,
path-specific diagnostics for malformed nodes, missing files or names,
evaluation failures and unsupported result types. Keep credentials, complete
configuration and private runtime state out of diagnostics.

## Verification and state

| ID | Outcome | Implementation | Verification | Documentation |
|---|---|---|---|---|
| CRV-001 | Explicit typed values and named helper namespaces | Not started | Unverified | Pending |
| CRV-002 | Shared resolution order, trusted definitions, masked values and override precedence | Not started | Unverified | Pending |
| CRV-003 | Literal protection and explicit one-pass templates | Not started | Unverified | Pending |
| CRV-004 | Real consumer integrations preserve types and owning contracts | Not started | Unverified | Pending |
| CRV-005 | Optional input-based memoization with bounded, isolated reuse | Not started | Unverified | Pending |

Conformance evidence uses the public evaluator to prove result types,
operand validation, selection, masked definitions, literal boundaries,
cache isolation and invalidation. At least one real consumer must exercise
the shared utilities through its public path. Concrete integration scenarios and
consumer migration checks belong in the delivery task.

## Review decisions

The value forms, trusted sources, shared evaluation order and optional
in-memory memoization reflect the agreed direction. Exact escaping and
diagnostic details remain proposed.

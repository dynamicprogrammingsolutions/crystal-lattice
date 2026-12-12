# Configuration runtime values

Status: **Proposed for Stage 2 review; not implemented.**

This specification defines request-time computed configuration values and
explicit template rendering. The existing
[configuration-composition specification](application-configuration-composition/index.md)
continues to define static loading, mixins, merge policy, and `$variants`.

## Purpose and ownership

The configuration subsystem owns parsing and evaluation. Consumers receive
resolved values and do not implement independent parsers for `$` directives.
The evaluator accepts effective configuration and explicitly supplied existing
context; it does not expose private plugin state.

The current instruction use case needs only configuration-derived facts.
Tools and configuration helpers call the same public pure functions. No
request-values registry, publication hook, or metadata bridge is introduced.
Core remains independent of the higher application layer when reusable
execution/rendering utilities are located.

## Proposed value forms

Ordinary strings and JSON values remain data. A recognized structured node
requests evaluation:

```json
{
  "$runtime": {
    "modules": {
      "instructions": {
        "file": "${env:CONFIG_DIR}/system_messages/helpers/instruction_runtime.py"
      }
    }
  },
  "instruction_values": {
    "$code": {
      "expression": "instructions.bash_instruction_values(CONFIG)"
    }
  },
  "description": {
    "$template": {
      "text": {
        "$code": {
          "expression": "CONFIG['bash_description_template']"
        }
      },
      "variables": {
        "$code": {
          "expression": "CONFIG['instruction_values']"
        }
      }
    }
  }
}
```

`$runtime.modules` declares named helper files. Names must be usable Python
identifiers and cannot replace evaluator-owned bindings. Files execute once
per evaluation scope and export their public helper values/functions in their
named namespaces.

`$code.expression` evaluates an expression with `CONFIG`, `CONTEXT`, named
helper namespaces, and normal trusted Python execution facilities. Expressions
may call file-backed functions; a second inline-statement language is not
required for the initial contract.

`$template` evaluates its `text` to a string and `variables` to a mapping of
string bindings. It performs one explicit rendering operation.

Expression results are JSON-like values, preserving booleans, numbers,
arrays, objects, and null. Consumers validate the types they support.
Functions, runtime handles, and arbitrary class instances are not config
results; helpers can explicitly convert them when appropriate.

Initially there is no embedded `${code:...}` string interpolation. Existing
`${env:...}` and `${file:...}` retain their documented static roles.

## Selection, dependencies, and lifetime

1. Apply static loading/composition, select variants from their immutable
   preview, and apply explicit overrides.
2. Resolve selected computed values for the consumer's evaluation scope.
3. Give resolved values to tool/schema and system-message composition.

Variant selectors and plugin/provider topology must be available before
runtime evaluation. Runtime nodes cannot determine those bootstrap fields or
fields used to select variants.

`CONFIG` is a read-only configuration view. Reading another computed setting
resolves that dependency in the same scope. Memoization prevents repeated
evaluation, and cycles report their configuration paths. A helper module
initialization cycle is diagnosed as well.

No unselected branch executes code or initializes its runtime modules.
Structural/syntax validation may identify invalid definitions before use;
that does not authorize evaluating them.

Evaluation scopes are separate for requests and inspection/UI queries.
Do not cache computed results across sessions by configuration hash. A caller
supplies the existing context available at its stage; unavailable late facts
cannot be fabricated or read from unrelated plugin internals.

## Literal and placeholder boundaries

Only recognized explicit configuration nodes execute. Module code bodies are
code, loaded text is text, and evaluated results are results; none is rescanned
as configuration directives. Native tool/schema data remains data.

The existing `$raw` literal boundary must survive every interpreter pass that
could otherwise consume its contents. This includes placeholder loading,
includes, composition, variants, and runtime-node evaluation. A static pass
must not remove protection and expose quoted directives to a later pass.

Inside an explicit template, placeholder names refer only to declared bindings;
they are not Python expressions or attribute traversal. Substitute in one pass,
without scanning inserted values again. Unrecognized brace text stays literal.

Proposed escaping for a literal declared placeholder is `\{{NAME}}` in template
text (written `"\\{{NAME}}"` in JSON). It renders `{{NAME}}` literally.
Other backslashes and shell `${VAR}` examples are not code interpolation.
Invalid binding types or failed value references produce a configuration-path
diagnostic rather than silently erasing instruction text.

## System-message integration

The existing system-message feature remains the owner of its template,
variables, model-change behavior, and compiled-message inspection. Reuse shared
execution primitives with its necessary string-value adapter; do not blindly
replace its current sequencing of declared nested variables with a new renderer.

Preserve real consumers such as TASKS, AGENTS, and Crystal Lattice access
guidance, including existing helper inputs and feature-owned UI contributions.
The generic evaluator does not call `get_ui_elements()` or construct UI controls.

## Diagnostics and trust

Configuration scripting is trusted Python, not a sandbox. Return bounded,
path-specific diagnostics for malformed nodes, missing files/names, evaluation
failures, cycles, and unsupported result types. Do not dump the complete config,
credentials, or private runtime state into diagnostics.

## Verification and state

| ID | Outcome | Implementation | Verification | Documentation |
|---|---|---|---|---|
| CRV-001 | Explicit typed values and named helper namespaces | Not started | Unverified | Pending |
| CRV-002 | Selected evaluation, dependency order, cycles, and scope isolation | Not started | Unverified | Pending |
| CRV-003 | Literal protection and explicit one-pass templates | Not started | Unverified | Pending |
| CRV-004 | Real system-message and tool-schema consumers preserve behavior | Not started | Unverified | Pending |

Decisive evidence uses the public evaluator plus real application consumers.
Test a computed policy through backend HTTP and the production frontend
adapter, compare inspection with the sent request, switch models, and verify
that literal code/braces and inserted bindings are not unexpectedly evaluated.
Include existing system-message helper/UI and nested-variable consumers.

## Review decisions

The recommended initial forms, string-only template bindings, backslash
escaping, selector restrictions, and error behavior above need approval before
implementation. They refine the approved direction; they are not current APIs.

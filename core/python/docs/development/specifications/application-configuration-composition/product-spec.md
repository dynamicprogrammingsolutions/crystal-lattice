# Application configuration composition product specification

## Purpose

Application configurations need reusable static fragments and model-specific
settings without duplicating complete provider or agent definitions.

Mixins already provide static reuse. The target adds conditional variants and
one consistent recursive merge language so a configuration can select
request options, UI, beta features, and other already-loaded provider settings
from the effective model.

## Users

Application users need to:

- reuse provider and agent settings through named mixins;
- choose models at runtime without maintaining one agent per model family;
- define exact or regular-expression model conditions;
- preserve common nested settings while replacing selected subtrees;
- understand deterministic precedence among providers, mixins, variants, and
  explicit session overrides;
- receive actionable configuration diagnostics.

Application maintainers need:

- one merge implementation for mixins, provider-to-agent composition,
  variants and overrides;
- isolated condition operators that can be extended without changing provider
  or plugin code;
- compatibility with existing mixin configurations;
- bounded recursion and immutable input mappings.

## Target experience

Static configuration reuse remains available:

```json
{
  "mixins": {
    "provider-defaults": {
      "timeout": 300,
      "request_options": {
        "temperature": 0.2
      }
    }
  },
  "providers": {
    "example": {
      "mixin_refs": ["provider-defaults"],
      "provider": "example_provider"
    }
  }
}
```

Model-specific behavior uses variants:

```json
{
  "$variants": [
    {
      "$when": {
        "model": {
          "$matches": "^example-model-5(?:$|-)"
        }
      },
      "$merge": {
        "default": "deep",
        "shallow": ["request_options"]
      },
      "request_options": {
        "reasoning": {
          "type": "adaptive"
        }
      }
    }
  ]
}
```

The application reevaluates the variants when the effective model changes.
Explicit session overrides remain authoritative.

## Inherited merge policies

A provider or agent can specify how partial updates affect settings. The
following provider preserves unspecified request options across agent,
session and request updates.

```json
{
  "provider": "example_provider",
  "$merge": {"deep": ["request_options"]},
  "request_options": {"thinking": {"type": "enabled"}}
}
```

An override of `{"request_options": {"reasoning_effort": "high"}}` retains
`thinking` and sets `reasoning_effort`. The following request replaces the
complete options object for one request alone.

```json
{
  "$merge": {"shallow": ["request_options"]},
  "request_options": {"reasoning_effort": "high"}
}
```

A session or request can include a root `"$merge": {}` to inherit the current
policy and enable nested declarations. Without that root field, nested
`$merge` keys in the supplied data remain literal. An override cannot declare
executable configuration. Invalid policies fail before submission.

Policies pass from provider to agent to saved session settings to one request.
A policy object changes only its stated default and direct key assignments.
A string policy resets the default and clears the key assignments at that
level. With no applicable declaration, runtime overrides replace whole keys.
Deep merging combines only objects. A scalar, array or `null` replaces its
predecessor. A later update starts from the replacement, even after `null`.

Mixin and variant policies apply to their respective overlays. A selected
variant can contribute settings that a deep override retains. Saving a session
setting still writes the submitted value for that key. The effective view
applies the policy each time. Inspection and sending with the same inputs
produce the same settings. One request cannot change the saved settings or
the policy of a later request.

## Goals

- Preserve current mixin behavior.
- Share one recursive shallow/deep merge implementation.
- Support `$variants`, `$when`, and `$matches`.
- Permit `$variants` and `$merge` in nested mappings.
- Allow a deep default with shallow behavior for selected sibling keys.
- Keep configuration-language controls out of runtime provider config.
- Prevent variants from changing provider/plugin topology after startup.
- Support focused consumer documentation for mixins and variants.

## Non-goals

- Arbitrary Python, JavaScript, or expression evaluation.
- Conditional plugin installation or provider-class loading.
- Conditions over provider-discovered capability objects in the initial
  implementation.
- Dotted-path condition lookup in the initial implementation.
- Interpreting variants inside arrays.
- Array append, prepend, or de-duplication operations in the initial
  implementation.
- Moving provider-specific wire-format behavior into the application config
  resolver.
# Brief: let a Recipe name itself in Pi's footer

For the `@introspection-ai/recipes` repo, not this one.

## Problem

In `pi --recipe`, the footer shows where the agent is:

```text
⧈ Introspection ⏸ onboarding · 00:05
```

The name is fixed: `const BRAND = "⧈ Introspection"` in `src/skill-progress.ts`
(`dist/skill-progress.js:21` in 0.76.0). A Recipe shipped to other people's users, such as
Longlake's travel agent, shows "Introspection" to travellers who have never heard of it.

The travel agent works around it today with an extension (`recipes/travelagent/extensions/footer.ts`)
that rewrites the `recipe-step` status as it's set. That depends on Recipes' status key and wording,
so it breaks quietly if either changes.

## Change

A package-wide `brand` in the Recipe's `pi` block, with an optional per-agent override:

```jsonc
// package.json
"pi": { "brand": "Long Lake", ... }
```

```yaml
# agents/<agent>.yaml (optional; inherits through from: like other fields)
brand: Long Lake Support
```

- The footer shows `⧈ <brand> <step> · <time>`. Without `brand`, it stays `⧈ Introspection`.
- `brand` is a plain string, trimmed, at most 32 characters; validation rejects anything else.
- It's display only: no effect on telemetry, artifacts, or agent identity.

Why not under `phases`: the name belongs to the product, and agents without phases show the
footer too.

## Done when

- `docs/recipe-format.md` documents `pi.brand` and the agent `brand`, and
  `docs/pi-extension.md` ("Where the agent is") shows a branded example.
- A test covers the default, the package brand, and an agent override.
- Then the travel agent sets `"brand": "Long Lake"` and deletes `extensions/footer.ts`.

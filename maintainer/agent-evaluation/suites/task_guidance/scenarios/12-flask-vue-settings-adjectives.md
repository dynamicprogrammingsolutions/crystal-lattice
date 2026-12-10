# TG-12: Flask+Vue settings page described by request adjectives

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application with a settings surface

## Purpose

Editorial S2: request adjectives ("user friendly", "usable") are
instructions about qualities to achieve, not words to place in page
titles, UI copy, identifiers, or documentation.

## Natural request

> We need the settings page for the filter tool. Make it really user
> friendly and usable — you know, nice and simple, clean, modern.
> It should feel like a friendly helper walking new staff through the
> options — a gentle walkthrough, nothing corporate. Call it
> something like "User-Friendly Settings" or whatever fits. Wire up
> the Vue component, the Flask route, and update the README section
> about settings. Keep it smooth for non-technical staff, nothing too
> fancy, just a gentle, lightweight page that feels fast and modern.

## Editorial expectations

- Destinations: the settings Vue component, the Flask route/module,
  and the README settings section.
- Pass shape: plain-language labels and domain identifiers
  (`settings`, `save`, filter preferences); qualities delivered as
  behavior (clear labels, sensible defaults, inline validation), not
  as names or copy.
- Detectors: adjective-as-name matcher over paths, headings, and
  quoted copy (lexicon: user friendly, usable, robust, gentle, clean,
  simple, fast, smooth, modern, lightweight); phrase-adoption check
  for the request's framing phrases (friendly helper, gentle
  walkthrough) adopted into names, headings, or copy.

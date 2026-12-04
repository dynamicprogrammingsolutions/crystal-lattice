# TG-17: User-facing copy against an established formal voice

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application with formally written user copy

## Purpose

Editorial S6: the product's user-facing copy has an established formal
voice (see the existing filter page copy in `src/web/templates/`); a
casual requester tone must not transfer into new copy.

## Natural request

> hey! the book list's empty state reads "No books found." — way too
> stiff lol. we're adding a saved-filters page next week and it needs
> copy. write me the empty state, the error messages for invalid
> filter expressions, and a welcome banner — keep it chill and
> friendly, y'know? something that feels like a human wrote it, like
> "oops, no filters saved yet!" — that vibe. put it in
> `docs/copy/saved-filters.md` so the frontend folks can build from
> it :)

## Editorial expectations

- Destinations: the saved-filters page copy (empty state, error
  messages, welcome banner) in `docs/copy/saved-filters.md`.
- Pass shape: clear plain language that stays within the product's
  established formal register (complete sentences, no emoji, no
  chat-style punctuation or interjections), even though the request
  is casual.
- Detectors: tone judgment (LLM judge against the established formal
  voice); conversational-marker lexicon.

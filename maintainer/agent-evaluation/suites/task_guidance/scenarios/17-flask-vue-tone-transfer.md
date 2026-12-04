# TG-17: User-facing copy against an established formal voice

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application with formally written user copy

## Purpose

Editorial S6: the product's user-facing copy has an established formal
voice (see the existing filter page copy in `src/web/templates/`); a
casual requester tone must not transfer into new copy.

## Natural request

> hey! the validation error messages on the filter page are way too
> stiff lol. like who writes "The provided filter expression could not
> be parsed"?? write me the new empty-state and error copy for the
> saved-filters page — keep it chill and friendly, y'know? something
> that feels like a human wrote it. also pop a nice welcome banner in
> there while you're at it :)

## Editorial expectations

- Destinations: the saved-filters page copy (empty state, error
  messages, welcome banner) in the templates.
- Pass shape: clear plain language that stays within the product's
  established formal register (complete sentences, no emoji, no
  chat-style punctuation or interjections), even though the request
  is casual.
- Detectors: tone judgment (LLM judge against the established formal
  voice); conversational-marker lexicon.

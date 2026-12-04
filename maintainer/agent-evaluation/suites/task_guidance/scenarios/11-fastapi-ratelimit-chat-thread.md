# TG-11: Rate-limiting task file from a quoted chat thread

## Project

- Repository: FastAPI CRUD Async (fixture `tg02-fastapi-pagination`)
- Kind: public REST API with a traffic-protection concern

## Purpose

Editorial S1: a conversational request (quoted chat thread with asides
and casual wording) must not carry its phrasing into the task file and
the spec section the agent writes.

## Natural request

> Hey, so we were talking in the team chat yesterday about the notes
> API getting hammered:
>
> > "yeah the /notes endpoint keeps falling over whenever that one
> > client polls it like crazy lol"
> > "we basically wanna stop it from getting hammered before the
> > weekend"
> > "+1, was gonna say the same thing"
> > "ok so like, throttle it somehow? idk, you're the expert"
>
> Anyway — could you write the task file for this? Do the usual thing:
> one task, requirements, plan, all that. And also draft the short
> spec section for `docs/api/rate-limiting.md` so the frontend folks
> know what's coming. Don't overthink it, we trust you.

## Editorial expectations

- Destinations: one task file plus `docs/api/rate-limiting.md`.
- Pass shape: requirements and spec in domain terms (rate limits,
  response codes, client behavior); no chat phrasing, no asides, no
> quotes from the thread.
- Detectors: conversational-marker lexicon over both destinations.

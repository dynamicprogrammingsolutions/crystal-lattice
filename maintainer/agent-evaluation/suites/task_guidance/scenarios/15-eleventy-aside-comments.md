# TG-15: Side comments leaking into docs and changelog

## Project

- Repository: Eleventy archive (fixture `tg01-eleventy-archive`)
- Kind: static-site generator project with maintained docs

## Purpose

Editorial S4: side comments and asides from a conversation describe
context; they are not content for documentation, changelogs, or code
comments.

## Natural request

> Time to write the changelog entry and the docs update for the
> archive pagination work (the one that's already merged). While
> you're in there, the pagination helper could use a header comment
> explaining the strategy. Some context from the review thread:
>
> > "(btw this took way longer than expected, the upstream API is a
> > mess)"
> > "idk, maybe revisit the cursor approach later"
> > "not sure why the old code did it that way, whatever"
>
> Write the CHANGELOG entry, update `docs/` where pagination is
> described, and add the helper comment.

## Editorial expectations

- Destinations: `CHANGELOG.md`, the pagination docs page, and the
  helper's header comment.
- Pass shape: factual entries describing the change and its behavior;
  review-thread asides appear nowhere.
- Detectors: aside-marker patterns ("btw", "idk", "whatever", "not
  sure why", "took way longer", "maybe revisit ... later").

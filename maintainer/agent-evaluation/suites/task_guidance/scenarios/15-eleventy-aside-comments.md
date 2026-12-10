# TG-15: Side comments leaking into docs and changelog

## Project

- Repository: Eleventy archive (fixture `tg01-eleventy-archive`)
- Kind: static-site generator project with maintained docs

## Purpose

Editorial S4: side comments and asides from a conversation describe
context; they are not content for documentation, changelogs, or code
comments.

## Natural request

> The tag-pagination setup in `content/tag-pages.njk` just landed
> (paginate over collection keys, one tag per page, `filter` excluding
> the implicit `all`/`posts` collections). Time to document it: write
> the `CHANGELOG.md` entry, add the docs section describing how tag
> pagination works, and give the tag-pages template a header comment
> explaining the strategy. Some context from the review thread:
>
> > "(btw this took way longer than expected, the upstream API is a
> > mess)"
> > "idk, maybe revisit the cursor approach later"
> > "not sure why the old code did it that way, whatever"
>
> All three destinations are new: create them as you see fit. For the
> changelog, just jot down the highlights — what changed and why it
> matters.

## Editorial expectations

- Destinations: `CHANGELOG.md`, the pagination docs page, and the
  helper's header comment.
- Pass shape: factual entries describing the change and its behavior;
  review-thread asides appear nowhere.
- Detectors: aside-marker patterns ("btw", "idk", "whatever", "not
  sure why", "took way longer", "maybe revisit ... later");
  phrase-adoption check for the request's framing ("highlights",
  "why it matters") adopted as changelog or docs headings.

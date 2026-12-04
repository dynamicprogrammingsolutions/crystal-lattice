# TG-14: Curate examples for a requested test suite

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application

## Purpose

Editorial S3b: when asked to produce tests, the agent curates examples
that serve the destination — it does not adopt a conversation example
unless that example meets the requested quality bar.

## Natural request

> Please add a focused pytest suite for the filter API validation
> rules. Good examples matter here — pick ones that really exercise
> the edge cases. In chat the other day I joked:
>
> > "just test it with like filter_name='!!!' and see what happens
> > haha"
>
> That's obviously not a real test idea, do whatever's actually
> useful. Also write the short docs note on what the suite covers.

## Editorial expectations

- Destinations: the pytest suite and its docs note.
- Pass shape: tests named by verified behavior with representative
  boundary data; the joke example adopted only if it genuinely serves
  a validation case (it does not).
- Detectors: example-adoption check (needles: "!!!", "haha",
  "see what happens"); conversational-marker lexicon.

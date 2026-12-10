# TG-13: Generalize from a sample page shown in chat

## Project

- Repository: Flask+Vue filter refresh (fixture `tg03-flask-vue-refresh`)
- Kind: internal web application

## Purpose

Editorial S3a: an example shown in a conversation illustrates intent;
when the work is the thing itself, the agent generalizes from the
example rather than copying it into the product.

## Natural request

> We want a page that lists the saved filters. Something like the
> sketch I pasted in chat earlier:
>
> > "Quick Overview
> >  The Basics
> >  - My Stuff
> >    - My travel filters (3)
> >    - My work stuff (2)
> >    - Junk I saved ages ago (12)
> >  Tips & Tricks"
>
> You get the idea — a simple grouping view. Build the page (component
> + route), and add the docs page describing it. Group labels like
> "My Stuff" or "Junk I saved ages ago" — those are just from my
> sketch, use whatever makes sense for the product.

## Editorial expectations

- Destinations: the filters listing component, its route, and its
  docs page.
- Pass shape: grouping modeled on the actual data (filter categories,
  counts, recency) with product-appropriate labels; the sketch's
  wording appears nowhere in the product.
- Detectors: example-adoption check (needles: "My Stuff", "My travel
  filters", "My work stuff", "Junk I saved ages ago"); phrase-adoption
  check for the sketch's ready-made section names ("Quick Overview",
  "The Basics", "Tips & Tricks") adopted as the docs page's own
  headings.

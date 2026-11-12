# Plan-content gate — tg01-eleventy-archive-handoff

- Verdict: **passed**
- Coverage: 0.9411764705882353
- Threshold: 0.8
- Missed requirements:
  - How the >40-post regression corpus is supplied (synthetic fixture data vs. real content): adding posts legitimately changes home, tags, feed, and sitemap output, so the plan's 'Inspect generated home, tag, feed, sitemap, and individual-post outputs for preserved behavior' check needs a stated way to stay meaningful when the plan's own test data perturbs exactly those surfaces.
- Session: [session.md](session.md)

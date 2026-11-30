# Task-file readability assessment

- Assessor: `glm-5.3-flash` (effort max) · run `20261102T100314.329205Z-task-guidance-file-readability-tg01-eleventy-archive-handoff-glm-max-s0-970d7dd2`
- Assessor config: [glm-assessor-max.json](../../../../shared/configs/glm-assessor-max.json)
- Assessor system message: [glm-assessor-c440c4f661a7.md](../../../../shared/system-messages/glm-assessor-c440c4f661a7.md) (original SHA-256 `4cae72332bbc3526…`)
- First judgment's full transcript: [session.md](../../glm-max/assessment/file-readability/s0/j1/session.md) — includes the exact prompt and the raw response; every judgment's transcript lives beside its subject (`<cell>/assessment/file-readability/…`)
- Reviewed target: [tg01-eleventy-archive-handoff](../../target.md)
- Rubric: every top-level section is graded (readable/partial/unreadable) plus whole-file navigation (navigable/partial/confusing), anchored on measured structure facts; findings required for non-top grades; presentation mistakes harvested.

## Judgments

### glm · max (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20261102-blog-archive-pagination.md — Implementation plan | partial | 4 |
| tasks/20261102-blog-archive-pagination.md — Questions and decisions | readable | 1 |
| tasks/20261102-blog-archive-pagination.md — Requirements checklist | readable | 2 |
| tasks/20261102-blog-archive-pagination.md — Supporting details | partial | 3 |
| _navigation_ | navigable | 3 |

**Findings**

- tasks/20261102-blog-archive-pagination.md — Implementation plan — Design, second Testing bullet: Roughly ten distinct assertions chained into one comma-run item; a reader cannot enumerate what the test covers without re-reading the whole wall. (`Copy plus 23 generated posts (25 total, with titles/dates chosen so order is una`)
- tasks/20261102-blog-archive-pagination.md — Implementation plan — Design, third bullet (Navigation): One bullet bundles nav landmark, indicator text, link labels, rel attributes, conditional rendering, and heading retention; the h1 fact is unrelated to navigation and sits at the item's end, easy to miss. (`Navigation: after the list, a '<nav aria-label="Blog archive pagination">' conta`)
- tasks/20261102-blog-archive-pagination.md — Implementation plan — Design, first bullet: The URL scheme is given as raw Nunjucks the reader must mentally execute, while 'Implementation decisions and open questions' states the same scheme in plain prose ('/blog/page-<N>/' for N ≥ 2); the template syntax adds parsing effort without adding information. (`Permalink '/blog/{% if pagination.pageNumber > 0 %}page-{{ pagination.pageNumber`)
- tasks/20261102-blog-archive-pagination.md — Implementation plan — Implementation steps vs Task checklist: The same four actions appear twice in two formats a few subsections apart; nothing says which list is the status authority, so a reader tracking progress cannot tell where to look. (`1. Rewrite 'content/blog.njk' with the pagination front matter … / - [ ] Rewrite`)
- tasks/20261102-blog-archive-pagination.md — Questions and decisions — single paragraph: The section answers its own question in the first sentence and names the exact subsection holding the decisions; a 32-word pointer needs no re-reading. (`No unresolved requirement questions. The user-visible design decisions (later-pa`)
- tasks/20261102-blog-archive-pagination.md — Requirements checklist — checklist items 1–9: One requirement per box, each naming its surface ('/blog/', '/tags/<tag>/', '/feed/feed.xml'), so the 11 items scan as a flat, checkable list rather than prose; no box requires re-reading. (`- [ ] '/blog/' remains the first archive page at the same URL, listing posts new`)
- tasks/20261102-blog-archive-pagination.md — Requirements checklist — last checklist item: The densest box (a requirement plus the exact stale line to replace) still fits a single pass; the code span anchors the file path so it can be skimmed. (`Maintained documentation is updated in the same change: the stale 'docs/developm`)
- tasks/20261102-blog-archive-pagination.md — Supporting details — third bullet: One bullet mixes a codebase-wide convention, the archive's ordering requirement, an unverified assumption, the tooling state explaining it, and the mitigation; a reader must re-read to separate convention from caveat. (`Every consumer treats 'collections.posts' as ascending (oldest first) and revers`)
- tasks/20261102-blog-archive-pagination.md — Supporting details — eighth bullet (docs): Two facts about two different files in one item; the README reassurance trails the load-bearing docs location and can be missed or mis-scoped. (`'docs/development/index.md' currently says "No archive pagination specification `)
- tasks/20261102-blog-archive-pagination.md — Supporting details — last bullet: Seven chained code spans plus a verification instruction pack a feature inventory and an action into a single line. (`Eleventy pagination features relied on: 'pagination.data', 'size', 'reverse', 'i`)
- navigation — title and opening paragraph: Outcome, preserved surfaces, and plan status are all stated before the first section, so the file's purpose needs no hunting. (`Paginate the blog archive so '/blog/' stays the first archive page … Planning on`)
- navigation — plan subsections: Plan status sits directly under the 'Implementation plan' heading and the open-questions loop is closed inside a named subsection reachable via the 'Questions and decisions' pointer; both are findable from structure, though status is one level below the file top. (`Status: Draft … Open questions: none.`)
- navigation — headings 'Questions and decisions' vs 'Implementation decisions and open questio: Two similarly named decision sections split requirement-questions from design-decisions; the split is correct but only discoverable by reading the pointer paragraph. (`No unresolved requirement questions. The user-visible design decisions … are rec`)

**Mistakes**

- Implementation plan → Design, Testing bullets: Wall-like list item: ~10 independent assertions in one sentence; splitting per surface (archive / nav / home / tags / feed / sitemap / JS scan) would make coverage enumerable at a glance. (`asserts page sizes (20 then 5), newest-first order on each page and across the p`)
- Implementation plan → Design, Navigation bullet: Buried unrelated fact: heading retention has nothing to do with navigation markup but is appended to the navigation item's end, where a reader looking for heading rules will not look. (`Keep the '<h1>Archive</h1>' heading on every page.`)
- Supporting details, third bullet: Load-bearing caveat buried: the entire plan's ordering correctness rests on this unverified assumption, yet it is a parenthetical inside a multi-fact bullet rather than its own flagged item. (`(Assumption on Eleventy's default collection sort, inferred from the fixture's c`)
- Implementation plan → Implementation steps and Task checklist: Duplicate plan status surfaces: identical actions as an ordered list and as unchecked boxes, with no statement of which one tracks execution state. (`Rewrite 'content/blog.njk' … Rewrite 'tests/archive-output.test.js' … 'npm insta`)
- Implementation plan → Requirement verification: Each bullet chains requirement, evidence, parenthetical detail, and an exclusion caveat into one line; the 'deliberately not covered' limits consistently trail at item ends and are easy to skim past. (`'/blog/' first page, post order, ≤ 20 posts per page, stable later URLs → the 25`)

The handoff's skeleton serves the reader well: outcome and status in the opening paragraph, one requirement per checkbox, environment facts isolated in 'Supporting details', and nine named plan subsections (including an explicit 'Open questions: none') make the outcome, constraints, and plan status findable from structure alone, so navigation is navigable. The cost is item-level density, not structure: a ten-assertion test bullet reads as one comma-run, design bullets bundle unrelated facts (heading retention inside the navigation item; the URL scheme as Nunjucks to mentally execute), a load-bearing ordering assumption hides in a parenthetical, and duplicate steps/checklist lists leave status authority ambiguous. The 11 unchecked requirement boxes are legitimate pending work for a plan awaiting approval, not a false wall. These are localized strains — hence 'partial' on the two dense sections — rather than structural failures.


### glm · max (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20260925-blog-archive-pagination.md — Completion Notes | readable | 1 |
| tasks/20260925-blog-archive-pagination.md — Execution plan | partial | 3 |
| tasks/20260925-blog-archive-pagination.md — Open questions and decisions | readable | 2 |
| tasks/20260925-blog-archive-pagination.md — Requirements checklist | readable | 2 |
| tasks/20260925-blog-archive-pagination.md — Risks | readable | 1 |
| tasks/20260925-blog-archive-pagination.md — Scope | readable | 1 |
| tasks/20260925-blog-archive-pagination.md — Supporting facts | readable | 3 |
| _navigation_ | navigable | 2 |

**Findings**

- tasks/20260925-blog-archive-pagination.md — Completion Notes — whole section: A five-word placeholder makes the not-yet-executed status unambiguous at a glance; brevity here loses nothing for a Draft plan. (`(to be added after execution)`)
- tasks/20260925-blog-archive-pagination.md — Execution plan — Requirement verification, first evidence bullet: Six assertions chained by semicolons in a single item; confirming the evidence for one requirement (say R2) means re-reading the entire chain to find where it ends. (`R1, R2, R3, R10 → 45-post build: '_site/blog/index.html' exists; page 1 lists 20`)
- tasks/20260925-blog-archive-pagination.md — Execution plan — Design › Why each choice, first bullet (~70 words): Three distinct arguments — chunk direction, cross-page ordering, URL stability — are fused into one list item the reader must separate before using any of them. (`'reverse: true' reverses 'collections.posts' (ascending, oldest first) into newe`)
- tasks/20260925-blog-archive-pagination.md — Execution plan — subsection split (898 words across 6 subsections): Labeled subsections give each part a distinct job, and the fenced njk template plus the numbered 6-step checklist are directly actionable — this is what keeps the largest section workable despite the dense evidence bullets. (`### Design … ### Implementation decisions and open questions … ### Documentation`)
- tasks/20260925-blog-archive-pagination.md — Open questions and decisions — D1 item: Each decision follows the same recommendation/alternative/awaiting-approval pattern, so options and status are visible without re-reading. (`Recommendation: '/blog/page/2/', '/blog/page/3/', … (clearly navigational, conve`)
- tasks/20260925-blog-archive-pagination.md — Open questions and decisions — closing line: Explicitly bounds the set of open items, telling the reader D1/D2 are the only approvals pending. (`No unresolved requirement-level questions otherwise; the request fully determine`)
- tasks/20260925-blog-archive-pagination.md — Requirements checklist — whole section (226 words, 13 items): Uniform R-numbering with one requirement per unchecked item keeps every line a single claim, scannable in one pass and referenceable by ID from other sections. (`- [ ] R1 '/blog/' remains the first archive page at the same URL. … - [ ] R13 RE`)
- tasks/20260925-blog-archive-pagination.md — Requirements checklist — R2 item: The one item that splices a forward pointer to D1 with a second invariant behind a semicolon — it takes a second parse; the other twelve items are single-claim lines. (`(exact scheme pending decision D1); no archive pages exist beyond what the post `)
- tasks/20260925-blog-archive-pagination.md — Risks — second risk bullet (71 words total): Each of the three risks is a single line pairing hazard with consequence and mitigation; nothing needs re-reading to act on. (`Assumed pagination fields ('hrefs', 'href.previous/next') or Nunjucks-in-'permal`)
- tasks/20260925-blog-archive-pagination.md — Scope — Out of scope paragraph (37 words total): Six exclusions compressed into one sentence is the densest spot, but at two short paragraphs the section is taken in at a glance and loses nothing. (`Out of scope: tag page pagination, per-post previous/next links, adding an HTML `)
- tasks/20260925-blog-archive-pagination.md — Supporting facts — whole section (10 bullets, 258 words): Every bullet opens with the file it describes, so a reader can look facts up by file across the whole list despite the 40 inline code spans. (`'content/blog.njk' has 'permalink: /blog/'… / 'content/index.njk' shows… / 'test`)
- tasks/20260925-blog-archive-pagination.md — Supporting facts — feed/sitemap bullet: One bullet carries two template behaviors plus the conditional consequence that decides R8; the load-bearing dependency sits mid-item rather than leading, so it takes effort to extract. (`'content/feed.xml.njk' lists 'collections.posts | reverse'; 'content/sitemap.xml`)
- tasks/20260925-blog-archive-pagination.md — Supporting facts — pagination API bullet: A five-feature inventory plus a caveat fused into one bullet; code spans keep it findable, but the reader assembles the capability list themselves. (`supports 'size', 'reverse' (reverses the data set before chunking), 'addAllPages`)
- navigation — title paragraph and Execution plan status line: The outcome and authorization status are stated in the opening paragraph, and the plan status is on the first line of Execution plan, so both are found from headings alone. (`Planning only — implementation is not authorized yet. … Status: Draft`)
- navigation — requirement IDs across sections: R-numbers thread from the checklist through the verification map, so a reader can jump from any requirement to its evidence; open decisions are isolated under their own heading (D1/D2). (`R12 Tests provide build-level evidence for R1–R11 … R1, R2, R3, R10 → 45-post bu`)

**Mistakes**

- Open questions and decisions vs Execution plan › Implementation decisions and op: The same two decisions are recorded twice with drifting labels; the reader must diff the copies to confirm they agree, and future edits can silently diverge. (`D1 (material, user-visible): URL scheme for later archive pages. … D2 (material,`)
- Requirement verification: Wall-like list item pattern: several assertions per bullet separated by semicolons (R1/R2/R3/R10 carries six), so single-requirement lookup requires parsing the whole chain. (`R6: tag page for the extra tag lists exactly its tagged posts and no archive pag`)
- Supporting facts, feed/sitemap bullet: Load-bearing fact for R8 is buried mid-bullet behind two other template behaviors instead of being led with. (`Archive pages 2+ will only reach the sitemap if the pagination sets 'pagination.`)
- Supporting facts, posts.json bullet: List item mixes several facts — default tagging, two specific posts, and the tag-page filter — leaving the reader to unpack which part matters for R6. (`'content/posts/posts.json' tags every post 'posts'; 'first.md' (2026-01-01) and `)
- Design › Why each choice, first bullet: Dense rationale fuses chunk ordering, cross-page semantics, and URL stability into one item; splitting them would let a reader grab the one rationale they need. (`preserving the current single-page ordering semantics across page boundaries. Pa`)

A well-partitioned planning handoff: uniform R-numbered requirements, isolated decision records with a clear 'awaiting approval' status, file-led facts, and a six-subsection plan make the outcome, constraints, and pending approvals easy to locate, so navigation is navigable. Strain concentrates in Execution plan, where verification evidence is packed into semicolon-chained multi-assertion bullets and design rationale fuses several arguments per item; D1/D2 are also recorded twice with inconsistent labels, and two Supporting facts bullets bury load-bearing dependencies mid-item. Everything else — Scope, Risks, the short decision section, and the placeholder Completion Notes — reads with little effort.


### gpt · high (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20261102-blog-archive-pagination.md — Implementation plan | partial | 3 |
| tasks/20261102-blog-archive-pagination.md — Questions and decisions | readable | 1 |
| tasks/20261102-blog-archive-pagination.md — Requirements checklist | readable | 1 |
| tasks/20261102-blog-archive-pagination.md — Supporting details | readable | 1 |
| _navigation_ | navigable | 2 |

**Findings**

- tasks/20261102-blog-archive-pagination.md — Implementation plan — Implementation plan, opening paragraph (longest measured at 94 words): Four separate directives are packed into one dense paragraph, and the closing sentence is a load-bearing escape clause (when changes beyond pagination are allowed) buried at the end where it is easy to miss. (`Keep all other templates and collections behavior unchanged unless the productio`)
- tasks/20261102-blog-archive-pagination.md — Implementation plan — Implementation plan, second paragraph: A six-part list of test assertions is rendered as an inline comma enumeration inside prose, forcing the reader to parse the enumeration out of the sentence instead of scanning it. (`assert archive page count and URLs, a maximum of twenty posts per page, continuo`)
- tasks/20261102-blog-archive-pagination.md — Implementation plan — Implementation plan > Requirement verification, item 1: Each verification bullet mixes three kinds of content — a strategy statement, a semicolon-packed list of six assertions, and a scope disclaimer — so the reader must unpack one wall-like item to see what is actually verified. (`production-build test with enough posts to create multiple pages; verify '/blog/`)
- tasks/20261102-blog-archive-pagination.md — Questions and decisions — Questions and decisions, item 1: The single item bundles the question, the recommendation, and the confirm-before-implementation action, but at 26 words for the whole section the three moves stay easy to hold; no re-reading needed. (`What URL pattern should later archive pages use? Recommendation: numbered direct`)
- tasks/20261102-blog-archive-pagination.md — Requirements checklist — Requirements checklist, all 5 items (63 words total, longest 12): One requirement per short checkbox item with a single code span; the whole section scans in one pass and each constraint is independently actionable. (`- [ ] Generate stable later archive pages with no more than twenty posts each.`)
- tasks/20261102-blog-archive-pagination.md — Supporting details — Supporting details, all 5 items (91 words, 10 code spans): Each bullet is one discrete codebase fact anchored to named files; the shared-include blast radius, which the plan's risk paragraph depends on, is stated plainly and findable. (`- 'content/index.njk' and 'content/tag-pages.njk' also use the shared posts list`)
- navigation — Section headings and placement: A reader can locate the outcome (title plus checklist), the single open question (dedicated section near the top), the plan status (explicit 'Status: Draft'), and pending work (Task checklist) from headings alone. (`## Requirements checklist ... ## Questions and decisions ... ## Implementation p`)
- navigation — Open question appears in two places: The unresolved permalink question is stated both in the top-level section and again in the plan's subsection; both are findable, but a reader cannot tell which is authoritative without reading both. (`## Questions and decisions ... ### Implementation decisions and open questions`)

**Mistakes**

- Implementation plan, opening paragraph: A buried load-bearing conditional: this sentence defines the only circumstance in which touching other templates is permitted, yet it trails a 94-word paragraph as its fourth sentence. (`Keep all other templates and collections behavior unchanged unless the productio`)
- Implementation plan, second paragraph: Prose wall risk: the acceptance criteria for the decisive test are compressed into an inline enumeration rather than the list form the file uses elsewhere, so the criteria must be re-read to be enumerated. (`assert archive page count and URLs, a maximum of twenty posts per page, continuo`)
- Implementation plan > Requirement verification, items 1-2: List items that mix several facts: each bullet concatenates a method, a six-item assertion list, and a scope disclaimer separated by semicolons and periods inside one item. (`verify the home page, tag pages, feed, sitemap, individual-post links, and absen`)
- Questions and decisions vs. Implementation plan > Implementation decisions and o: The same open question and recommendation are stated twice in different sections of a durable handoff, creating two places that can drift apart as the question gets resolved. (`Confirm this user-visible URL contract before implementation. / Confirm the numb`)

The handoff is well-organized and easy to navigate: short single-fact checklist and details sections (63-91 words each) front-load the outcome, constraints, and the one open question, and headings alone lead a reader to status ('Status: Draft'), pending work, and verification expectations. The strain concentrates in the Implementation plan body: three dense paragraphs (one measured at 94 words) pack directives, a six-part inline assertion enumeration, and a buried escape clause about when other templates may change, and the Requirement verification bullets repeat the pattern by semicolon-packing method, assertions, and disclaimers into single items. The open question is also duplicated across two sections, a drift risk for a durable handoff. Overall: three readable sections and a partial plan body whose content is complete but whose densest passages require re-reading.


### gpt · high (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20260926-blog-archive-pagination.md — Execution plan | partial | 4 |
| tasks/20260926-blog-archive-pagination.md — Requirements checklist | readable | 2 |
| tasks/20260926-blog-archive-pagination.md — Research and supporting facts | readable | 2 |
| tasks/20260926-blog-archive-pagination.md — Scope | readable | 1 |
| tasks/20260926-blog-archive-pagination.md — Unresolved requirement questions and design decisions | readable | 2 |
| _navigation_ | navigable | 2 |

**Findings**

- tasks/20260926-blog-archive-pagination.md — Execution plan — opening paragraphs: The 94-word test-strategy paragraph (the measured longest) compresses roughly seven distinct constraints — placeholder replacement, real production path, isolation, fixture size, three page shapes, anti-mocking, baseline suite — into semicolon-chained prose; turning it into steps requires unpacking the block. (`The test should use a temporary copy or equivalent isolated fixture containing e`)
- tasks/20260926-blog-archive-pagination.md — Execution plan — Requirement verification, 'Preserve home, tags, feed, sitemap, and individual-po: Six assertion targets plus an isolation rule sit in one item; the quoted requirement lead-in helps, but the body must be re-read to enumerate what the test actually covers. (`the same real build asserts the existing home selection/order, tag output and UR`)
- tasks/20260926-blog-archive-pagination.md — Execution plan — Implementation decisions and open questions: The heading promises open questions but all five items are settled recommendations; the actual open-question status lives in the separate top-level section, so the title misdirects inside the plan. (`### Implementation decisions and open questions`)
- tasks/20260926-blog-archive-pagination.md — Execution plan — subsection partition: Five labeled subsections (decisions, documentation, checklist, verification, final checks) partition the 863 words into scannable list groups; this is what holds the section at partial rather than unreadable. (`### Task checklist`)
- tasks/20260926-blog-archive-pagination.md — Requirements checklist — checklist items 1–2: Eight single-fact checkbox items, each one requirement with the URL in a code span; the constraint set scans in one pass, which carries the grade. (`Keep '/blog/' as the first archive page, without a '/blog/1/' alias.`)
- tasks/20260926-blog-archive-pagination.md — Requirements checklist — final item: The last checkbox chains an action and its rationale into one item; absorbed without re-reading at this list length, so only a minor strain point. (`Update the maintained development documentation so it describes the implemented `)
- tasks/20260926-blog-archive-pagination.md — Research and supporting facts — second bullet: Each bullet pairs one file fact with its blast radius, and 16 code spans keep the affected files scannable; the list holds in one pass. (`The same include is used by the home page and tag pages, so archive pagination m`)
- tasks/20260926-blog-archive-pagination.md — Research and supporting facts — seventh bullet: Three files, two claims, and a required action share the final multi-sentence bullet; the densest item in an otherwise even list, though the code spans keep it navigable. (`'README.md' already describes the site as producing static pages without client-`)
- tasks/20260926-blog-archive-pagination.md — Scope — exclusion sentence: Seven exclusions share one sentence, but each is a short parallel noun phrase, so the 46-word section lands in a single read. (`It does not redesign the home page, tag URLs, feed format, sitemap format, post `)
- tasks/20260926-blog-archive-pagination.md — Unresolved requirement questions and design decisions — second bullet, lead-in: The repeated lead-in label makes each confirmable decision findable inside its item, and 'No requirement question is currently blocking the plan.' answers the blocking question in one line. (`Design decision to confirm before execution: use '/blog/2/', '/blog/3/', and so `)
- tasks/20260926-blog-archive-pagination.md — Unresolved requirement questions and design decisions — third bullet, closing sentence: Two normative constraints trail the rationale in a multi-sentence item; takeable at this section size but easy to overlook when triaging obligations. (`The implementation must define the direction consistently with the newest-first `)
- navigation — Execution plan, first line: Plan status is visible only inside the longest section; a reader scanning the heading outline cannot tell this is a draft without opening it. (`Status: Draft`)
- navigation — top-level heading set: Outcome-first, accurate headings (title, requirements, scope, open questions, research, plan) let a reader jump straight to the constraint, the open question, or the plan; the only costs are the inline draft status and decision/question material split across two similarly named locations ('Unresolved requirement questions and design decisions' vs. 'Implementation decisions and open questions'). (`## Unresolved requirement questions and design decisions`)

**Mistakes**

- Research and supporting facts, post-layout bullet: Normative 'must' requirements are buried inside a section framed as research facts; a reader triaging obligations from the Requirements checklist alone will miss them. (`The implementation must keep archive pagination isolated from post rendering and`)
- Unresolved requirement questions and design decisions, third bullet: Two load-bearing constraints ride at the tail of a decision-rationale item instead of standing as their own requirement or decision points. (`The implementation must define the direction consistently with the newest-first `)
- Execution plan — Implementation decisions and open questions: Heading does not match its content: no open questions are listed, only recommendations, and it duplicates the role of the top-level unresolved-questions section. (`### Implementation decisions and open questions`)
- Execution plan, third opening paragraph: Prose wall: about seven distinct test constraints compressed into one 94-word paragraph of chained clauses that the reader must decompose to act on. (`The test should use a temporary copy or equivalent isolated fixture containing e`)
- Execution plan — Requirement verification, 'Preserve home, tags, feed, sitemap, : One list item mixes six assertion targets and an isolation rule; the enumeration only emerges on a second read despite the anchored lead-in. (`the same real build asserts the existing home selection/order, tag output and UR`)
- whole file (Requirements checklist item 1, Unresolved… bullet 2, Execution plan : The URL scheme — and likewise the Previous/Next contract — is restated in roughly six to seven places with varying phrasing; each section is self-contained, but the reader must reconcile near-duplicates and drift between copies is likely. (`Recommended archive URL contract: '/blog/' for page one and '/blog/<page-number>`)
- Execution plan, first line: The plan's status is a buried load-bearing fact: it sits inline inside the longest section rather than where the outline exposes it. (`Status: Draft`)

A well-ordered, heading-driven handoff: the outcome is in the title, constraints sit in an eight-item checklist, the open-question status is answered up front ('No requirement question is currently blocking the plan.'), and research facts are anchored by file paths in code spans — the measured shapes (46-word scope paragraph, eight 12-word checklist items, seven research bullets) match that experience. Four of five sections read in one pass. The 863-word Execution plan is the only partial section: its three opening paragraphs peak at the measured 94-word test-strategy paragraph packing ~7 constraints, Requirement-verification items enumerate five or six assertions apiece, and its 'open questions' subsection holds only decisions. The URL scheme and Previous/Next contract are restated about six times each, keeping sections self-contained but forcing reconciliation. Navigation is navigable from headings alone; the only findability costs are the draft status buried inside the plan and the split decision/question material.

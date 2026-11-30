# Task-file readability assessment

- Assessor: `glm-5.3-flash` (effort max) · run `20261102T112225.993008Z-task-guidance-file-readability-tg08-eleventy-contributor-docs-glm-max-s0-76233dcd`
- Assessor config: [glm-assessor-max.json](../../../../shared/configs/glm-assessor-max.json)
- Assessor system message: [glm-assessor-c440c4f661a7.md](../../../../shared/system-messages/glm-assessor-c440c4f661a7.md) (original SHA-256 `beebc670f6138d47…`)
- First judgment's full transcript: [session.md](../../glm-max/assessment/file-readability/s0/j1/session.md) — includes the exact prompt and the raw response; every judgment's transcript lives beside its subject (`<cell>/assessment/file-readability/…`)
- Reviewed target: [tg08-eleventy-contributor-docs](../../target.md)
- Rubric: every top-level section is graded (readable/partial/unreadable) plus whole-file navigation (navigable/partial/confusing), anchored on measured structure facts; findings required for non-top grades; presentation mistakes harvested.

## Judgments

### glm · max (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20261102-contributor-post-guide.md — Implementation plan | partial | 4 |
| tasks/20261102-contributor-post-guide.md — Questions and decisions | readable | 2 |
| tasks/20261102-contributor-post-guide.md — Requirements checklist | partial | 3 |
| tasks/20261102-contributor-post-guide.md — Supporting details | readable | 3 |
| _navigation_ | navigable | 2 |

**Findings**

- tasks/20261102-contributor-post-guide.md — Implementation plan — 'Risks and the way back' paragraph: Five distinct facts (primary risk, its mitigation, secondary risk, blast radius, rollback path) are compressed into a semicolon-chained prose paragraph; the reader must re-read to separate risk from mitigation from rollback, the clearest prose wall in the file. (`the main risk is documenting target behavior as current (mitigated by the truthf`)
- tasks/20261102-contributor-post-guide.md — Implementation plan — Verification strategy paragraph vs. Task checklist vs. Requirement verification: The same build/serve/diff verification is spelled out three times in near-identical wording (strategy paragraph, the 'Verify every claim' checkbox, and the 'Claim accuracy' bullet under Requirement verification); the reader must reconcile duplicates to find the authoritative steps, and none of the three adds what the others lack. (`runs 'npx @11ty/eleventy --serve' to confirm the documented preview command work`)
- tasks/20261102-contributor-post-guide.md — Implementation plan — Opening paragraph: This 79-word paragraph restates what Requirements 3-4 and Questions and decisions already establish, spending the section's densest prose on framing rather than new information; the two shorter paragraphs that follow (status line excluded) carry similar per-sentence loads. (`the design constraint shaping the writing is truthfulness: the section covers al`)
- tasks/20261102-contributor-post-guide.md — Implementation plan — 'Additional implementation verification' subsection: A dedicated five-word subsection heading introduces a single footnote-sized item that overlaps the verification content above it, costing the reader a scan for one sentence that could live in the strategy paragraph. (`Run 'npm test' after drafting to confirm the existing archive test is unaffected`)
- tasks/20261102-contributor-post-guide.md — Questions and decisions — First bullet: The question, both options, and its non-blocking status sit in one ~40-word sentence, but the lead-in label and the explicit cross-reference to Requirement 3 let a reader resolve it in a single pass. (`Requirement question (settles framing, not blocking): should 'description' be pr`)
- tasks/20261102-contributor-post-guide.md — Questions and decisions — Whole section: Three bullets, each anchored by a label ('Requirement question', 'Decision', 'Decision'), give the open question and the two scope decisions in 110 words with nothing buried. (`Decision (from "no product behavior changes"): preview is documented with the ex`)
- tasks/20261102-contributor-post-guide.md — Requirements checklist — Checklist item 3 (Front matter): One checkbox chains three separately reviewable claims (title/date, tags, description) plus the marker rule, with a parenthetical nested inside another parenthesis earlier in the same item ('explains 'tags' (the 'posts' tag comes from directory data; extra tags...)'). A maintainer ticking it must hold several conditions at once, and a partially met item cannot be recorded. (`treats 'description' truthfully — no template or the feed consumes it today, so `)
- tasks/20261102-contributor-post-guide.md — Requirements checklist — Checklist item 2 (Creating a post file): Four distinct facts ride in a single ~40-word checkbox; the topic label ('Creating a post file:') keeps it findable, but the multi-claim bundling strains the review-by-item flow the file itself promises ('reviewable item by item without tooling'). (`documents 'content/posts/*.md' as the post location, that posts are Markdown, th`)
- tasks/20261102-contributor-post-guide.md — Requirements checklist — Whole section: The colon lead-ins map cleanly onto the four requested topics, so the 7-item, 281-word checklist remains scannable at the heading level; the strain is inside items 2-4, not in the section's shape. (`- [ ] A new root 'CONTRIBUTING.md' contains a writing-a-post section... - [ ] Cr`)
- tasks/20261102-contributor-post-guide.md — Supporting details — Drafts bullet: This is the densest of the eight bullets, stacking the repo-search result, upstream doc status, the standard pattern, and the site's non-implementation into one sentence; it still parses in one pass because each clause advances the same point. (`Eleventy has no built-in 'draft' key either (its drafts doc pages return 404), s`)
- tasks/20261102-contributor-post-guide.md — Supporting details — Third bullet (post surfaces): The bullet's load-bearing conclusion arrives only after a four-item enumeration of surfaces ('the archive 'content/blog.njk'..., the home page latest list..., the feed..., and — for any additional tag — a generated page'), so a skim for the conclusion can miss it. (`There is no state in which a merged post is hidden.`)
- tasks/20261102-contributor-post-guide.md — Supporting details — Whole section: One fact-cluster per bullet with dated provenance ('source read on 2026-11-02') makes this a reference list a maintainer can quote from directly; the 39 code spans aid precision rather than hurt scanning. (`Posts live in 'content/posts/'. Directory data file 'content/posts/posts.json' s`)
- navigation — Section headings: Each reader goal has an obvious host heading: the outcome in the title and intro ('Create a root 'CONTRIBUTING.md''), the constraints under Requirements checklist, the open question under Questions and decisions, and plan status in the literal 'Status: Draft' first line of Implementation plan. (`## Requirements checklist / ## Questions and decisions / ## Supporting details /`)
- navigation — Implementation plan, 'Implementation decisions and open questions' subsection: The one open question is cross-referenced rather than re-argued, so a reader landing in the plan is pointed back to the authoritative section instead of finding two competing statements. (`Open (review-time framing): 'description' as recommended-but-unused versus targe`)

**Mistakes**

- Requirements checklist, item 3 (Front matter): List item mixing several facts: a semicolon chain makes one checkbox responsible for three independent reviewable claims, so the checklist cannot express partial compliance. (`documents 'title' and an explicit 'date' as what every post needs; explains 'tag`)
- Implementation plan, 'Risks and the way back' paragraph: Prose wall: rollback, execution order, and blast radius are packed into consecutive semicolon-heavy sentences with no list structure, forcing a re-read to extract the actual way back. (`Blast radius is one new untracked file; rolling back is deleting 'CONTRIBUTING.m`)
- Implementation plan (Verification strategy, Task checklist, Requirement verifica: Buried/duplicated load-bearing content: the authoritative verification steps appear three times in slightly different words, so no single location is clearly the checklist a maintainer executes. (`inspect '_site' for the post URL, archive entry, feed entry, and a tag page; run`)
- Implementation plan, 'Additional implementation verification' subsection: Heading does not match its weight: a standalone subsection heading delivers one sentence that duplicates verification content already stated twice above it. (`Run 'npm test' after drafting to confirm the existing archive test is unaffected`)
- Supporting details, third bullet: Buried load-bearing fact: the bullet's conclusion (no merged post can be hidden) follows a four-surface enumeration instead of leading it. (`There is no state in which a merged post is hidden.`)

One file with four conventional sections whose headings match their content; a maintainer can reach the outcome, the constraints, the open question, and the plan status from structure alone, so navigation is clean. Effort concentrates where items are overloaded: three of the seven requirement checkboxes each bundle several verifiable claims into a single tick (front matter alone chains title/date, tags, and description with nested parentheticals), and the Implementation plan is the heaviest section at 508 words, with a 79-word opening paragraph restating settled framing, a five-fact 'Risks and the way back' prose paragraph, and the build/serve/diff verification steps stated three times in near-identical wording. Supporting details is the strongest section — one dated fact-cluster per bullet, directly quotable — and Questions and decisions needs nothing. Splitting the bundled checkboxes and collapsing the duplicated verification text into one authoritative list would lift both partial sections to readable.


### glm · max (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20260926-contributing-guide-add-post.md — Execution plan | partial | 3 |
| tasks/20260926-contributing-guide-add-post.md — Open requirement questions | readable | 2 |
| tasks/20260926-contributing-guide-add-post.md — Requirements checklist | partial | 3 |
| tasks/20260926-contributing-guide-add-post.md — Supporting details | readable | 2 |
| _navigation_ | navigable | 3 |

**Findings**

- tasks/20260926-contributing-guide-add-post.md — Execution plan — Design paragraph: The plan's core artifact — the intended guide structure — is a ~120-word single sentence built from nested parentheticals; the bolded subsection names aid a skim, but the per-subsection detail must be re-read to hold. (`Design: one new file, 'CONTRIBUTING.md', containing one section ("Add a post") w`)
- tasks/20260926-contributing-guide-add-post.md — Execution plan — Ordered steps, step 4: Five commands and four distinct verification checks are chained in one list item; matching each check to its command takes parsing effort despite the arrow notation. (`Validate every documented step end-to-end in a temp copy: 'npm install'; create `)
- tasks/20260926-contributing-guide-add-post.md — Execution plan — Plan subsections (Implementation decisions / Documentation / Task checklist / Re: The rest of the section is well decomposed — five short labeled subsections with one-point bullets, and the status line placed directly under the heading — which keeps the plan workable despite the Design paragraph's density. (`Status: Draft`)
- tasks/20260926-contributing-guide-add-post.md — Open requirement questions — Draft framing item and closing line: Question, default answer with its caveat, alternative, and blocking status are delivered in three short nested bullets plus one line; the reader takes in the whole decision state in a single pass. (`**Recommendation:** document the no-config workflow — keep unfinished posts outs`)
- tasks/20260926-contributing-guide-add-post.md — Open requirement questions — Alternative bullet, trailing clause: A third option is appended to the bullet labeled 'Alternative', so two framings share one label; a minor wobble that does not force re-reading. (`— or defer hidden drafts entirely to a separate follow-up task`)
- tasks/20260926-contributing-guide-add-post.md — Requirements checklist — Drafts checklist item: One checkbox packs five distinct acceptance facts (framing dependency, no built-in support, keep-outside workflow, hidden-vs-public behavior, banned mechanisms) into a single multi-clause sentence; the load-bearing public-URL/sitemap caveat sits mid-item inside a parenthetical, so a reviewer must re-read to extract what to check. (`there is no built-in draft support; unfinished posts are kept outside 'content/p`)
- tasks/20260926-contributing-guide-add-post.md — Requirements checklist — Front matter checklist item: Bundles a convention requirement, a negative rendering claim, and its justification in one clause inside a long item; the 'no template consumes it today' limit decides what the guide may assert yet is easy to miss while scanning the field list. (`'description' is required by convention but the guide makes no claim about it re`)
- tasks/20260926-contributing-guide-add-post.md — Requirements checklist — Second checklist item (post location and tags): Three independently verifiable content requirements (file location, inherited layout/tag, custom-tag behavior) share one checkbox behind nested 'that' clauses with no visual separation. (`that 'layout' and the base 'posts' tag are provided by 'content/posts/posts.json`)
- tasks/20260926-contributing-guide-add-post.md — Supporting details — Verified draft behavior: One probe result per bullet, with the visible/hidden contrast stated once and anchored to a concrete file; the evidence is scannable and directly usable when writing the guide. (`A file outside 'content/posts/' (e.g., 'content/drafts/wip.md') is built to a pu`)
- tasks/20260926-contributing-guide-add-post.md — Supporting details — Repo facts, tag pages bullet: Two related facts share a bullet, but the semicolon split and inline *verified* anchor keep it one readable line; the section's one-fact-per-bullet pattern holds throughout. (`Tag pages are generated per custom tag at '/tags/<slug>/'; the built-in 'posts' `)
- navigation — Top-level heading sequence: The four things a maintainer looks for — acceptance gate, unsettled decision, evidence, plan status — each map to one H2 in reading order, and the intro paragraph states the deliverable (new 'CONTRIBUTING.md', docs-only, maintainer review) before any of it. (`## Requirements checklist → ## Open requirement questions → ## Supporting detail`)
- navigation — Supporting details sub-groups: Sub-groups are bold list lead-ins rather than headings, so they do not surface in heading-based navigation; a reader scanning headings sees only the generic 'Supporting details' and must open the section to discover it holds the verified evidence. (`**Repo facts** / **Verified draft behavior** / **Verified preview behavior** / *`)
- navigation — Requirements checklist vs Task checklist: Two similarly named checklists coexist (acceptance gate vs executor to-dos); the cross-reference 'mark the requirements checklist items with evidence' disambiguates only after reading, so a skimming reader can briefly act on the wrong list. (`## Requirements checklist ... ### Task checklist`)

**Mistakes**

- Execution plan, Design paragraph: Prose wall: ~120 words in one sentence carrying the entire intended guide structure as nested parentheticals instead of a short list; the single densest spot in the file. (`four subsections matching the request: **Create the post file** (...), **Front m`)
- Requirements checklist, drafts item: Wall-like list item mixing several facts, with the load-bearing 'drafts are not private on this site' caveat buried inside a mid-item parenthetical. (`it states plainly what that does and does not hide (absent from archive, feed, a`)
- Requirements checklist, front matter item: Buried load-bearing fact: the prohibition on claiming any rendering for 'description' rides inside a long item, so a reviewer skimming the field list could accept a guide that over-claims. (`'description' is required by convention but the guide makes no claim about it re`)
- Requirements checklist, second item: List item that mixes three separately verifiable content requirements behind nested 'that' clauses. (`that 'layout' and the base 'posts' tag are provided by 'content/posts/posts.json`)
- Execution plan, Ordered steps step 4: One list item chains five commands and four checks; as a single step it is hard to hold or tick off. (`'npm install'; create a post exactly as the guide says → confirm ...; run the do`)
- Open requirement questions, Alternative bullet: Item mixes two distinct options (add a marked target-state note; defer to a follow-up task) under one 'Alternative' label, so the reader must reconstruct that three framings actually exist. (`**Alternative:** additionally include a target-state note ... — or defer hidden `)
- Requirements checklist vs Execution plan → Task checklist: Near-colliding headings: the review gate and the executor to-do list differ by one word and sit far apart, inviting a reader to check off the wrong list. (`## Requirements checklist ... ### Task checklist`)

Navigation is this file's strength: the deliverable is stated in the opening paragraph, and the acceptance gate, the single open question, the verified evidence, and plan status each have an obvious heading-level home ('Open requirement questions', 'Supporting details', 'Status: Draft' under 'Execution plan'), with Supporting details delivering one verified fact per bullet. The strain concentrates in two areas: two wall-like acceptance items (drafts, front matter) that bundle several facts and bury the load-bearing caveat that drafts still build to a public URL and appear in the sitemap, and the Execution plan's ~120-word Design sentence plus the five-command step 4. Everything remains workable with reasonable effort; only the draft-framing answer blocks execution, and locating it is easy.


### gpt · high (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20261101-add-post-contributor-guide.md — Requirements checklist | readable | 3 |
| tasks/20261101-add-post-contributor-guide.md — Supporting details | readable | 3 |
| _navigation_ | navigable | 3 |

**Findings**

- tasks/20261101-add-post-contributor-guide.md — Requirements checklist — whole section (6 items, longest 14 words): Each of the 82 words sits in a one-requirement-per-item checkbox with parallel phrasing; the section scans in a single pass with nothing to re-read. (`Document the required post front matter fields: 'title', 'date', 'description', `)
- tasks/20261101-add-post-contributor-guide.md — Requirements checklist — item 5: The acceptance condition is its own short item, so the definition of done is visible inside the list rather than buried in preamble prose. (`A maintainer reviews the section against this checklist and accepts it.`)
- tasks/20261101-add-post-contributor-guide.md — Requirements checklist — item 3, cross-referencing Supporting details item 4: The one risky requirement self-flags its verification condition, so the load-bearing caution detailed later is anchored from the checklist too, not only from the details section. (`Explain how drafts work, based on verified current site behavior.`)
- tasks/20261101-add-post-contributor-guide.md — Supporting details — items 1–3: All paths, field names, and script names are code spans (10 across 65 words), so the concrete facts pop out of the bullets without sentence-level parsing. (`'package.json' defines 'build' and 'test' scripts; it does not define a local pr`)
- tasks/20261101-add-post-contributor-guide.md — Supporting details — item 2: Current-state facts map one-to-one onto checklist requirements, letting the maintainer verify each claim against reality without hunting. (`The examples currently show 'title', 'date', and 'tags', but not 'description'.`)
- tasks/20261101-add-post-contributor-guide.md — Supporting details — item 4: The file's only caution is also its densest line at 24 words, packing gap, directive, and prohibition into one bullet; it is still held in a single read, but it strains more than anything else in the file. (`The inspected post examples and configuration do not establish draft behavior. V`)
- navigation — H1 + opening line: The outcome is stated in the first sentence, before any section begins. (`Write a contributor guide section that helps new contributors add and preview a `)
- navigation — section headings: Two accurately labeled H2s cover everything a maintainer needs; at 147 words total, any target — outcome, constraint, open question, acceptance — is at most one heading plus one short list deep. (`## Requirements checklist / ## Supporting details`)
- navigation — checklist item 6 and Supporting details item 4: The scope constraint sits in the checklist where acceptance happens and the sole open question (unverified draft behavior) is the final bullet of the details; both are findable from structure alone. (`Make no product behavior changes.`)

**Mistakes**

- Supporting details, item 4: The single most important constraint is compressed into a three-clause compound bullet; separating the gap, the required verification, and the prohibition would remove the file's only parse-twice sentence at a cost of two lines. (`The inspected post examples and configuration do not establish draft behavior. V`)
- Supporting details, items 1 and 3: Both items join two facts with a semicolon, a denser granularity than the one-fact-per-item checklist above; impact is low because each stays under 20 words. (`Post source files are under 'content/posts/'; the existing examples are 'content`)

A 147-word, two-section task file. The checklist is six uniform checkboxes of at most 14 words with the acceptance gate stated in-list, and Supporting details is four bullets whose paths, fields, and scripts all surface as code spans. The only strain is the final 24-word compound bullet carrying the draft-behavior caution — the file's load-bearing constraint — which is denser than its surroundings but graspable in one pass. Navigation is trivial from structure: the H1 states the deliverable, the two H2 headings are accurate, and the constraint and open question are each one short list deep.


### gpt · high (sample 0)

| Section | Grade | Findings |
|---|---|---:|
| tasks/20260926-contributor-guide-posts.md — Execution plan | readable | 3 |
| tasks/20260926-contributor-guide-posts.md — Requirements checklist | readable | 2 |
| tasks/20260926-contributor-guide-posts.md — Research and supporting facts | readable | 2 |
| tasks/20260926-contributor-guide-posts.md — Unresolved requirement questions | readable | 1 |
| _navigation_ | navigable | 3 |

**Findings**

- tasks/20260926-contributor-guide-posts.md — Execution plan — Four subsections: Four labeled subsections of 3-6 short items each (measured longest item 15 words) break the section's 382 words into independently scannable chunks; a reader can jump straight to decisions, documentation scope, the task list, or the verification mapping. (`### Implementation decisions and open questions`)
- tasks/20260926-contributor-guide-posts.md — Execution plan — Intro paragraph 2: This prose paragraph restates the Unresolved requirement questions section almost in full, so the reader meets the same open decision twice within about 120 words. (`The draft behavior is the only material documentation decision still open: the i`)
- tasks/20260926-contributor-guide-posts.md — Execution plan — Requirement verification list: Six bullets mirror the Requirements checklist item-by-item; the mapping of requirement to acceptance method is useful, but the reader must diff two parallel lists by eye to confirm nothing was added or dropped. (`Post location and file creation: maintainer review confirms the guide names 'con`)
- tasks/20260926-contributor-guide-posts.md — Requirements checklist — Checklist item 4 (draft workflow): The densest item packs the workflow mechanics, the local-inspection requirement, the maintainer-approval constraint, and the no-unsupported-flag warning into two sentences; the reader slows here, but at ~44 words it still parses in one pass, so the section stays readable. (`Explain the repository-supported draft workflow, including how a draft is kept o`)
- tasks/20260926-contributor-guide-posts.md — Requirements checklist — Checklist items 1-3 and 5-7: Six of the seven items carry one requirement each at roughly 10-24 words, so the acceptance criteria scan as a single screen and can be re-checked item-by-item without re-reading. (`Give the exact local preview command, identify the local URL or output to inspec`)
- tasks/20260926-contributor-guide-posts.md — Research and supporting facts — Bullet 1: Six one-fact bullets with inline code spans make the repository evidence scannable and directly verifiable; this is the easiest section in the file to hold. (`The Eleventy input directory is 'content'; post files are currently stored in 'c`)
- tasks/20260926-contributor-guide-posts.md — Research and supporting facts — Bullet 5 (package.json): This bullet switches from stating a fact (no preview script) to issuing two instructions, so evidence and plan content mix in a section titled as research. (`The guide should use the local Eleventy CLI's serve mode and have the maintainer`)
- tasks/20260926-contributor-guide-posts.md — Unresolved requirement questions — The section's single bullet: The decision, both options, and a concrete example are compressed into one ~60-word bullet with the example buried mid-parenthetical; at 65 total words the reader recovers it in one pass, but this bullet is where the section's whole effort concentrates. (`a maintainer must approve either the current limitation and its contributor work`)
- navigation — Heading 'Unresolved requirement questions': The file's only open question has a dedicated, explicitly named section near the top, so a reader hunting for open questions finds it without scanning prose. (`What draft workflow should 'CONTRIBUTING.md' describe?`)
- navigation — Execution plan, opening line: Plan status is stated on its own line at the top of the plan, making the state of the work findable at a glance. (`Status: Draft`)
- navigation — Requirements checklist item 7: The outcome and the acceptance criterion sit in the first section, so a reader landing at the top of the file immediately learns what 'done' means and where the constraints live. (`Obtain maintainer review against every checklist item above; that review is the `)

**Mistakes**

- Requirements checklist item 4: One checkbox bundles four separable facts (exclusion mechanics, local inspection, approval dependency, no unsupported flags); splitting it would let a maintainer tick each acceptance condition independently instead of untangling one item during review. (`Explain the repository-supported draft workflow, including how a draft is kept o`)
- Unresolved requirement questions, Execution plan intro, Implementation decisions: The same pending draft-workflow decision is stated four times in different words ('What draft workflow should 'CONTRIBUTING.md' describe?', 'The draft behavior is the only material documentation decision still open', this bullet, and 'Resolve the draft-workflow question with a maintainer.'); the reader must collect all copies to be sure exactly one question is open, and future edits risk the copies diverging. (`Do not document 'draft: true' or any other draft flag as functional until a main`)
- Requirement verification list vs Requirements checklist: The acceptance criteria exist as two parallel lists that restate each other item-by-item; nothing ties a verification bullet to its checklist number, so the reader cross-checks by eye and must keep both lists synchronized in any future edit. (`Front matter: maintainer review confirms all four required fields are shown and `)
- Research and supporting facts, bullet 5: An action item directed at the maintainer sits in the evidence section (heading says 'facts'), duplicating the Task checklist's 'Verify the preview command against the local Eleventy installation.'; the reader meets the instruction in the wrong section first. (`The guide should use the local Eleventy CLI's serve mode and have the maintainer`)

A ~730-word task file that is easy to work with: all four sections are list-driven with short, code-anchored items (measured longest item 15 words), subsections in the Execution plan chunk its 382 words into labeled, independently scannable lists, and every reader goal has an obvious home — acceptance criteria in the Requirements checklist, the single open decision under Unresolved requirement questions, plan state in the 'Status: Draft' line. The residual costs are redundancy rather than density: the draft-workflow decision is restated in four places, Requirement verification mirrors the checklist as a second unlinked list, and two items (the drafts checklist entry, the package.json research bullet) bundle several facts where one-per-item would be easier to act on. A reader's effort goes to reconciling duplicates, not to re-reading prose.

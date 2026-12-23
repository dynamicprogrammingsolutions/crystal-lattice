# Markdown rendering

Render user and assistant content as Markdown in the shared UI, with code
highlighting, tables, and math. Let each shell choose the packages and the
parameters. Open file references where the host has an editor.

## Requirements checklist

Approved on 2026-12-15. All are new scope.

- [ ] User and assistant content renders as Markdown: paragraphs, emphasis,
  lists and task lists, quotations, headings, tables, links, inline code, and
  fenced code blocks with their language. (`WUI-012`, `WUI-033`)
- [ ] A message that is still arriving renders as it arrives, and settles
  once its Markdown is complete. (`WUI-034`)
- [ ] A code block is highlighted by its language, shows the language, and
  can be copied. Code blocks use a fixed-width font. (`WUI-035`, `WUI-030`)
- [ ] LaTeX math renders, inline and in display blocks. (`WUI-036`)
- [ ] Content is never executed. Raw HTML in a message shows as text, and a
  link opens only when the user activates it. (`WUI-037`)
- [ ] The user can switch a message between its rendered form and its source
  text. (`WUI-038`)
- [ ] Where the host has an editor, a file reference in a message opens the
  file: a relative path, an absolute path, and a position after the path. A
  file name in inline code is a reference too when the host can find the
  file. (`WUI-039`)
- [ ] In VS Code, a repository-relative path is resolved against the
  workspace, a position places the cursor, and a file name in inline code
  opens when the file is found, or offers a choice. By default only files
  inside the workspace open. (`WUI-313`)
- [ ] Markdown renders the same way in every shell. Which packages render
  it, and with what parameters, is each shell's choice. (`WUI-043`)
- [ ] Markdown headings follow the named heading scales. (`WUI-042`)

Parent Task: `tasks/20261211-crystal-lattice-web-ui/000-main.md`

Depends On: `tasks/20261211-crystal-lattice-web-ui/010-web-ui-foundations.md`
(the shared UI and its adapter contract),
`tasks/20261211-crystal-lattice-web-ui/030-vscode-shell.md` (the VS Code
bridge, which carries the opener of file references, and the text roles)

## Supporting details

**Reference behavior**

- **Fact:** The React Native applications already render Markdown and keep
  their choices in one place:
  `packages/frontend-rn-components/src/markdownDisplayPreferences.tsx`. A
  base font size of 14 to 17, a normal or small heading size, a Markdown
  renderer id, and a code block renderer id. A table gives the Markdown body
  and the six headings for each base and heading size.
- **Decision (2026-12-15):** The web-based UI adopts the same vocabulary.
  Heading scales are named sets of six multiples of the `content` base.

**The choice of packages**

- **Decision (2026-12-15):** react-markdown with remark-gfm, KaTeX for math
  through remark-math and rehype-katex, and highlight.js through
  rehype-highlight with a chosen list of languages. A shell may choose
  others.
- **Fact (2026-12-15, measured by bundling each stack, minified and
  gzipped):**

  | Stack | Size |
  | --- | --- |
  | react-markdown and remark-gfm | 50 KB |
  | plus remark-math and rehype-katex | 80 KB, and KaTeX adds 24 KB of CSS and 254 KB of fonts in 20 files |
  | plus highlight.js with its common set of languages | 39 KB |
  | highlight.js with 12 languages only, without the Markdown stack | 24 KB |
  | markdown-it alone | 41 KB |
  | marked alone | 18 KB |
  | streamdown, which is built on remark and includes math and highlighting | 185 KB |
  | shiki core alone, without its engine, grammars, and themes | 37 KB |
  | the page of the VS Code shell today | 119 KB |

  Shiki with an engine, grammars, and a theme was not measured.
- **Fact:** react-markdown renders to React elements and never to raw HTML.
  Links are sanitized by default. markdown-it and marked produce HTML
  strings. VS Code's own Markdown preview is built on markdown-it.
- **Fact:** KaTeX renders synchronously and needs its stylesheet and fonts.
  The page policy of the VS Code shell admits the extension's own fonts, so
  the fonts ship with the page. No package may load anything from a network.
- **Fact (2026-12-15):** The lowest current versions of the candidates
  declare Node 20 or none, except those that declare Node 22.

**File references**

- **Decision (2026-12-15):** A reference is recognized in the target of a
  link and in inline code. It is a repository-relative path, an absolute
  path, a path under the home directory, or a file name. A position may
  follow: `path:line` or `path:line:column`.
- **Decision (2026-12-15):** A file name in backticks is a reference only
  when it looks like a file and the host can find it. A bare name opens when
  it is unique in the workspace; several matches offer a choice. This keeps
  phrases such as `npm install` from becoming links.
- **Decision (2026-12-15):** By default only files inside the workspace
  open, because a message can contain anything.
- **Fact:** VS Code opens a file at a position with
  `vscode.window.showTextDocument` and a selection, and finds files by name
  with `vscode.workspace.findFiles`. Both run in the extension host, so the
  page needs one more host call.

**Constraints**

- The real-backend harness starts a server whose provider streams a fixed
  text. **Assumption (verify in step 1):** that text can carry Markdown, or
  the provider can be given one, so that a real server sends Markdown in the
  tests.
- The end-to-end test of the Electron shell asserts the exact text of a
  sent message. With Markdown, the text sits inside a paragraph. The
  assertion changes with the rendering.
- The shared UI's colors have no roles for syntax yet. Highlighting needs
  them, and they follow the same rule as every role: added to the set, not
  to components.

## Implementation Notes

### Steps 1 to 7 (2026-12-18)

Steps 1 to 7 are done. The documents (step 8) and the verification on the
final sources (step 9) wait for the first look.

**Fact: the risk of the plan is resolved.** The deterministic provider echoes
what it was sent (`SYS=… | USER=…`), so a user message written in Markdown
makes a real server send Markdown back, in chunks as it streams. The
provider was not changed. The reply puts the user's text after `USER=` on
the same line, so the Markdown of a test message starts on the next line.

**The boundary.** `src/markdown/` in the shared UI: the contract (`types.ts`),
the provider and the content component, the default renderer, the parts
(code block, file-reference link), the recognition of references, the
streaming step, the styles, and KaTeX's stylesheet with its fonts.

- `PlatformAdapters` takes three optional members: `markdown`, the renderer,
  `openFileReference`, and `copyText`. A shell that gives no renderer gets the
  default one. All three shells now state the default renderer explicitly.
- The default renderer is react-markdown with remark-gfm, remark-math and
  rehype-katex, and rehype-highlight with its common language set and no
  guessing. It renders to elements and never to raw HTML.
- What the parts may ask of the platform comes from the page's
  `MarkdownProvider`, not from the renderer. **Deviation from the first
  draft:** the renderer had an environment of its own, and a test that gave
  the two different ones showed the duplication. The renderer's option is
  gone.

**Step 2 without new color roles.** Highlighted tokens take their colors from
the roles that exist (`primary`, `success`, `warning`, `notification`,
`danger`, `text-muted`). The plan said "add syntax color roles"; the portable
specification lists the color roles as the same in every frontend, so new
ones would have reached the React Native theme too. **Deviation, reported.**

**Math.** The stylesheet of KaTeX offers each font in three formats. A
script, `npm run prepare:katex`, writes `src/markdown/katex.css` with the
`woff2` fonts only and copies the twenty files (296 KB) next to it, so that
the stylesheet does not depend on where the package is installed. A test
keeps the file honest. **Fact:** the parser treats `$$…$$` as a display block
only with its fences on lines of their own; on one line it is inline math.
The renderer puts the one-line form into the block form first, outside code
blocks.

**Streaming.** The content component defers the text to React and tells the
renderer that the message is arriving; the renderer closes what is
incomplete. **Fact:** a code fence with no closing fence is already a code
block by the rules of Markdown, streaming or not, so it needs no closing;
the closing that matters is a bold mark's, and it has to land where its
paragraph ends, not at the end of the text. The first version appended at
the end and a test showed it did nothing for an earlier paragraph. A second
closing in the content component was removed: two owners let a break of the
renderer's pass the tests.

**File references.** Recognition is shared (`references.ts`), as pure
functions: a path with a directory part is taken as written; a bare name
counts only with an extension that marks a file, so `example.com` and
`npm install` stay text. A position is `path:42`, `path:42:7`, or
`path#L42`. The opening is the platform's. VS Code: `src/fileReference.ts`,
apart from the calls to VS Code and tested with a host of the test's own.
Relative paths resolve against each folder of the workspace; a bare name is
looked for in the files of the workspace, without `node_modules`, and several
matches offer a choice; an absolute path opens only inside the workspace.
The page asks with the host call `reference.open`, and the clipboard with
`clipboard.write`. Web and Electron offer no opener, so a reference is text
there.

**Sizes, measured.** The page of the VS Code shell grew from 381 KB (119 KB
gzipped) to 1,095 KB (328 KB gzipped), with 256 KB of fonts in 19 files; the
VSIX from 144 KB to 628 KB.

**Open item for step 9.** The web shell's build now warns that its main
chunk is over 500 KB, which it did not before. Splitting the Markdown
libraries into chunks of their own would remove the warning without changing
what loads; the limit could also be raised. Not done; to decide at the look.

**Breaks, each one alone.** Caught: one-line display math not normalized; a
web link that also opens in the page; a declined choice reported; a
backticked file name never a link; highlighting dropped; math dropped; the
source toggle changing nothing; a file outside the workspace opening; a
position passed on unchecked; incomplete Markdown not closed; the renderer
not told that the message arrives.

**Verification on these sources.** Shared UI: 126 tests, types, lint,
format, and the 3 real-backend tests, one of which has a real server send
Markdown. VS Code shell: 45 unit tests, types, lint, format, the 3
end-to-end tests from the sources and against the VSIX installed into a
fresh profile. Electron shell: types, lint, format, 4 unit tests, 2
end-to-end tests on the build. Web shell: types, lint, format, build.


### Fixes after the first look (2026-12-19)

*The link element and the recognition of file references described below were
rebuilt the same day on React's own mechanisms; see the next section for what
stands.*

Three things the look found, done at once with the shared code.

**A link can be shown, copied, and opened.** A platform now says how: the
adapters list the ways a web link can open (`linkOpeners`), in their
preferred order, and give the icon of the element beside a link
(`linkIcon`). The element is shared: the text of the link opens it the first
way; hovering shows where it leads; the icon beside it opens a popover with
the whole address (one press selects it, to copy by hand), a copy button,
and one button per way. A right click gives a menu with the same choices.

- **Fact:** a right click in a VS Code webview gets the workbench's menu of
  cut, copy, and paste, which copies the selected text, not the link. The
  frame's handler gives way to a page handler that cancels the event ("extension
  code has already handled this event"), so the page's menu replaces it.
- VS Code follows its own conventions: the codicon `link-external` beside
  the link (from `@vscode/codicons`, loaded into the page), and two ways:
  "Open" in the system browser, and "Open in VS Code" through the built-in
  command `simpleBrowser.show`, which shows a tab named after the address.
  The host call `openInEditor` takes only a web address.
- Web and Electron list nothing, so they get one way, "Open", from
  `openExternalUrl`. **Open:** "Open in editor" on the desktop shell awaits
  a place in that application where a page can be shown; it is one entry
  in the list once there is.

**Lists have their markers.** **Fact:** the base stylesheet (Tailwind's)
removes the markers of lists; a rendered list had none. The Markdown
stylesheet gives them back, and a task list keeps a box instead of a
marker. A test reads the stylesheet; the end-to-end test reads the computed
marker in the real page.

**The way to the source is a row below the message**, not over it, until
the bar of actions of a message exists.

**Breaks, each one alone.** Caught: a click opening the last way instead of
the first; a link with no element and no menu; a menu that does not copy;
lists without markers; the way to the source over the message again; a page
that is not a web address shown inside VS Code; VS Code listing the browser
inside first.

**Verification on these sources.** Shared UI: 134 tests, types, lint,
format. VS Code shell: 47 unit tests, types, lint, format; the 3 end-to-end
tests from the sources and against the VSIX installed into a fresh profile;
the first of them covers the icon, the popover, the copy, the menu, the
markers, and the page shown inside VS Code on the test's own server.
Electron shell: 2 end-to-end tests on the build. Web shell: types, lint,
build. The VSIX is 721 KB.

**For the documents (step 8).** The specification needs a requirement for
showing, copying, and opening a link, and the rows numbered WUI-008 and
WUI-009 appear twice in the web UI specification (once for connections,
once for pages and popovers, a slip of the earlier spec change): the pages
and popovers rows should be WUI-031 and WUI-032, as their FUI numbers.

### Rebuilt on React's own mechanisms (2026-12-19)

After the direction above, the Markdown layer was rebuilt. What stands:

**Shared package.** Components, each with its props, and nothing central.

- `Link`: the element of a link in a message. Props: the text it leads to,
  a list of actions in their order, an icon, how the text looks, a line of
  detail for the popover, a word on what became of an action. A click does
  the first action that opens; the icon and a right click give all of them.
  It does not know what a web address or a file is.
- `createDefaultMarkdownRenderer(options)`: the default renderer, adjusted
  by options that belong to it: the pattern for a path in prose, the pattern
  for a file name alone, the way to the clipboard, a way to show a web link
  and a file reference with the shell's element, and the Markdown library's
  own `components` for replacing a part of the rendering outright.
- `MarkdownContent`, which takes a renderer as a prop.
- `parseFileReference` only parses: the path, and a position after it. What
  counts as a file name alone is the shell's pattern, an argument.
- The app takes `components`, a map of the components a shell replaces by
  name (`Layout`, `Markdown`). It replaced the `layout` prop. A component
  reads the map through `useUiComponents`.
- `PlatformAdapters` is back to two services the UI needs to function:
  storage and the way to a server. The link-related members are gone, and
  so are `MarkdownEnvironment`, `LinkOpener`, `FileReferenceRules`, and the
  Markdown context.

**Shells.** Each composes its Markdown in one file and passes it at its
entry point.

- VS Code: `webview/linkRules.ts` (the patterns, with the lists of
  extensions and known file names), `webview/hostActions.ts` (what the host
  does: browser, the browser inside VS Code, clipboard, open a file), and
  `webview/markdown.tsx` (the renderer with the shared element, and the two
  lists of actions). The way a click opens comes first in a list; the copy
  is last.
- Web and Electron: `markdown.tsx` with a web link's two actions. A file
  reference is text there, as before: no editor.
- When a file does not open in VS Code, the host says so with one of its own
  notifications; the page adds no word.

**Fact.** The Markdown pipeline takes a plugin as a maker with its settings
(`[maker, settings]`), not as the made step. A made step handed to it is
called as a maker, with nothing, and fails.

**Verified.** Shared UI: 126 tests, the 3 real-backend tests, types, lint,
format. VS Code: 72 unit tests, the 3 end-to-end tests from the sources and
against the VSIX installed into a fresh profile. Electron: 3 unit tests,
2 end-to-end tests on the build. Web: types, lint, build. Eight breaks, each
one alone, were caught: a shell's prose pattern dropped, its copy first, a
position dropped by the host, a known file name forgotten, a phrase taken
for a path, a replaced Markdown ignored by the app, a click running the last
way that opens, and a link without a menu.

### Direction set by the user (2026-12-19): no contract for each customizable thing

After the first look, the user set the line between the shared package and
the shells for Markdown and links:

- **Shared:** the component that shows a link, and the code that renders it
  where it belongs in Markdown.
- **Shell:** what becomes a link (the pattern), which actions are shown, and
  what each action does. A shell can also replace the Markdown renderer and
  the link component as a whole.
- **Decision (2026-12-19):** there is no interface between a shell and the
  UI for each thing a shell may customize. The mechanism is React's own:
  props for what one component needs, a map of replacement components at
  the root (as the layout is replaced), and context for settings and state.
  If the Markdown or the link component is replaced, nothing built around
  it has to be replaced with it.

**What this reverses.** The first Markdown work had put the patterns of a
file reference in the shared package, and then, for the link element, a
growing environment (`linkOpeners`, `linkIcon`, `fileReferenceIcon`,
`copyText`, `openFileReference`, `FileReferenceRules`). A proposal of a
`MarkdownLinks` contract on top of those was withdrawn for the same reason.

### The look (2026-12-19), and two things after it

**The user's look, 2026-12-19:** "Mostly good and I would accept as it is."
One low-priority observation: a table wrapped its narrow columns too early
(one letter of `Paths` to a line; `adjustments` cut in two).

**Fact, measured in the real narrow view (297 pixels).** The cells inherited
`overflow-wrap: anywhere`, the rule that keeps a long path from running off
the page. That rule also tells the engine that any character is a place to
break when it works out how narrow a column may go, so a column could shrink
below its longest word: `Paths` had 28 pixels, `Commit` 53.

**What was tried and not kept.** A width per column taken from its content
(never less than its longest word, up to 28 characters for long text), with
the fixed table layout. The columns were comfortable and the rows half as
tall, but in the narrow view the table became 518 pixels in 265, and the
column with the text was off-screen until the user scrolled sideways. In a
panel this narrow that is worse than the wrapping it replaced. Taken out.

**Decision (2026-12-19, mine, reported):** in a cell a word is one unit
(`overflow-wrap: break-word`, `word-break: normal`), a header stays on one
line, and the rest of the page keeps breaking anywhere. The column with the
long text gets what the others leave; a table scrolls only when even its
longest words do not fit. Measured: narrow, 304 pixels in 293 (it scrolls by
11), columns 26, 115, 107, and 55, every header one line; wide, 778 of 778,
the text column 492, a row three and a half lines.

**A missing test, found and added.** When the link moved into a shell's own
file, the Electron test that opened a link through the adapters was removed
and not replaced, and the end-to-end test only listed the bridge's method.
Now the Electron end-to-end test sends a link, clicks it, and finds the
address in the call the application process makes to open a browser; that
one call is replaced in the process for the rest of the run, so the test
touches nothing outside the application. This closes what `020` deferred
("opening a web link is deferred until the UI shows a link") in its
documents, which are still to be written.

**Verified after the look.** Shared UI: 127 tests. VS Code: the 3 end-to-end
tests, one of which now finds every header of a table with a long cell on
one line. Electron: 3 unit tests and the 2 end-to-end tests, one of which
opens a link.

**Committed on 2026-12-19:** everything up to the look, in four commits
(`04e49d1a1` the shared UI, `e0b9edbc5` VS Code, `7f34746a6` the other
shells, `2f193c52e` the tasks). The two changes of this section are not
committed yet.

**Still open here:** steps 8 and 9, the documents and the verification on
the final sources; the look's acceptance is given, so they can be written.
Also open: the web build warns that its main chunk is over 500 KB (decide:
split the Markdown libraries into chunks, or raise the limit); and the rows
WUI-008 and WUI-009 are numbered twice in the web UI specification.

### Documents, started (2026-12-19)

**Done, not committed:** the web UI specification. Its 64 rows are all
`Implemented`, each with its evidence. The rows numbered twice are now
`WUI-031` (pages) and `WUI-032` (popovers); the connection rows keep `008`
and `009`. `WUI-021` says popover. A new row, `WUI-044`, and its portable
counterpart `FUI-044`, state what a link can do (shown, copied, opened the
ways the platform offers). The technical specification states the adapter
contract as it is (two members), replaces "Decided adjustments, not
implemented" with what was built, and adds the rule for tables. The
overview's status is current. The READMEs and the agent notes of the shared
UI and of the VS Code package describe the text roles, Markdown and links,
the files to change in VS Code, and the rule that the end-to-end command
builds first.

**Still to write:** the pointers in the README and the agent notes of the
root; the VS Code bullets further down in the overview of the web UI
specification; a line for `FUI-044` in the portable overview; a note in the
Electron and web shells about their Markdown composition; the close-out of
`020` for the link; the ticks of the steps of this task and of `030`, with
their completion notes; and the verification on the final sources, recorded.

**Decision pending:** the web build warns that its main chunk is over 500
KB. Recommended: split the Markdown libraries into chunks of their own.

### The user's own table styles, and the font of Markdown (2026-12-20)

**The table (the user's decision, 2026-12-20):** the user edited
`src/markdown/markdown.css` and reports "the current combination is good".
What stands: a cell has `overflow-wrap: break-word` and nothing else; headers
may wrap; the page keeps `overflow-wrap: anywhere`. The tests follow it: the
stylesheet test asks for the cell rule only, and the real-page check states
what still holds, that a header wraps only at its spaces, measured on each
header's own text (the cells of a row share the row's height).

**The font family (the user's finding, 2026-12-20):** Markdown inherited the
code family, because both Markdown containers set it (`MessageBubble.tsx`,
the user's bubble and the assistant's article). Removed there, as asked: no
override; the code family is set only on code, on a message shown as plain
text, and on the Markdown source. The end-to-end check compares computed
families against computed (a probe element for each setting), since the
engine spells a family its own way. `WUI-312` and the technical specification
say the rule.

**A slip of mine, repaired:** an edit of the end-to-end file cut a stretch of
146 lines with it. Restored from the committed file, with the day's change
inside it (the second table) applied again; the whole suite passes.

### 2026-12-21: the documents completed, and the verification on the final sources

**Documents.** The Web and the Electron shells' READMEs say in one sentence
each how their Markdown is composed: the shared UI's default renderer, a link
opened through the platform, and no editor, so a file reference is plain
text. The root README says that content is Markdown and that a file reference
opens in VS Code. The shared UI's README no longer says in its introduction
that content is plain text. The portable overview names its two requirements
under Connection (`FUI-045`) and Message rendering (`FUI-044`). The rows of
the application's specification and the technical specification's sections on
Markdown and on the adjustments after the first looks were already updated on
2026-12-20; no row is marked not implemented.

**Verification on the final sources**, after the merge of `develop`:

| Check | Result |
| --- | --- |
| Shared UI unit tests (`npm run ui:test`) | 134 passed |
| Shared UI lint, format, type check | pass |
| Web shell lint, format, type check, build | pass |
| Electron unit tests | 3 passed |
| Electron lint, format, type check | pass |
| Electron end-to-end tests, on the build output | 2 passed |
| VS Code unit tests | 87 passed |
| VS Code lint, format, type check | pass |
| Frontend SDK tests | 464 passed |
| VS Code end-to-end tests, on the build output | 4 of 5 passed. The live-development-server test did not open the view within its 44 seconds; run alone on the same build it passed in 7 seconds. The known timing flake, noted in `036` |
| Documentation site build | pass; 14 warnings, the same count as on 2026-12-15 |

Not run again for this record: the packaged Electron application and the
packaged VSIX, both older than the merged sources; the documentation site's
own tests; and the manual checks, which are yours.

**What remains is yours:** checkpoint 2, the first look at real replies in
the three shells; checkpoint 3, the review of the rows and the READMEs;
checkpoint 4, the acceptance. The Completion Notes are written after them.

## Execution plan

Status: Approved

Approved on 2026-12-15, with all of the recommended decisions.

### Design

**The contract.** The shared UI defines what Markdown looks like and how it
behaves, and each shell supplies the renderer:

```ts
// packages/frontend-web-ui
interface MarkdownRenderer {
  /** Renders Markdown to elements. `streaming` is true while the message arrives. */
  render(source: string, context: { streaming: boolean }): ReactNode;
}

interface PlatformAdapters {
  // storage, openExternalUrl, createDirectBackend as today
  readonly markdown: MarkdownRenderer;
  /** Opens a file reference where the host has an editor. Absent where it has none. */
  readonly openFileReference?: (reference: FileReference) => Promise<OpenResult>;
}
```

- `MarkdownContent` is the component the message renderers use.
- The look lives in the shared UI: `CodeBlock` (language label, copy button,
  highlighting), the table, math, and links. Every renderer uses these
  parts, so the result looks the same whichever packages render it.
- Text sizes come from the `markdown` roles and the heading scale. The roles
  arrive with the adjustment plan of 030.

**The default renderer.** The shared UI package depends on the recommended
stack and exports `createDefaultMarkdownRenderer(options)`. The options are
the parameters a shell chooses: the list of languages, whether math is on,
the highlighter, and the link handler. The Web and Electron adapters use it
with its defaults. The VS Code adapter passes its file-reference opener.

**Streaming.** The message is parsed again as its text grows, at most once
per animation frame. A short step closes what is still open in incomplete
Markdown, an unclosed code fence or an unmatched emphasis mark, so the user
does not see raw markup while a reply arrives. Table-driven tests feed the
prefixes of streamed messages.

**Safety.** Raw HTML is never rendered. Link targets pass the renderer's
sanitizing, and then the shared link part, which opens `http`, `https`, and
`mailto` through the platform, and gives anything else to the
file-reference recognition. Nothing in a message runs a script.

**The source view.** A message has an action that switches it between its
rendered form and its source text. The rendered form is the default.

**File references.** `references.ts` in the shared UI recognizes references
as pure functions, with table-driven tests. What happens next is the
platform's:

- VS Code: a host call `openReference`. The extension host resolves a
  relative path against the workspace folders, places the cursor when a
  position is given, finds a bare name with `findFiles`, offers a choice
  when several match, and refuses a file outside the workspace by default.
  It is answered with what happened, so the page can say so.
- Web and Electron: no editor, so a reference is plain text.

### Steps

- [x] 1. Add the contract and the default renderer with remark-gfm; the
  shared table, link, and code block parts; a real server that sends
  Markdown in the real-backend tests; update the assertion of the Electron
  end-to-end test.
- [x] 2. Add syntax color roles, code highlighting, the language label, and
  the copy button.
- [x] 3. Add math, with the stylesheet and the fonts shipped by the page;
  check the page policy of the VS Code shell.
- [x] 4. Add the streaming step and the source view.
- [x] 5. Recognize file references in the shared UI; add the VS Code opener
  and its host call.
- [x] 6. Give each shell its renderer and parameters: Web and Electron with
  the defaults, VS Code with the opener.
- [x] 7. Extend the end-to-end tests: Markdown, math, a table, and a
  highlighted code block in the real view, and a file reference that opens
  the file in VS Code.
- [x] 8. Update the specifications and the documents: the rows that change
  state, the technical specification's design of Markdown, the portable
  facts, and the READMEs.
- [x] 9. Run the verification on the final sources and record it.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the items below | Waits |
| 2. First look | After step 7 | Look at real replies from your own agents in all three shells: lists, tables, code, math, links, and the streaming; in a light and a dark theme | Due since 2026-12-21 |
| 3. Specification review | After step 8 | Review the rows, the technical specification's design, and the READMEs | Due since 2026-12-21 |
| 4. Completion acceptance | After checkpoint 2 | Accept the Markdown rendering as complete | After checkpoint 2 |
| On demand | Any step | Answer a question I raise: a change to shared code outside this plan, a change outside the planned locations, or a finding that contradicts an approved decision | Waits |

### Implementation decisions and open questions

- **Where the packages live (decide).** Recommended: the shared UI package
  depends on the default stack, so each shell ships it once. The alternative
  is a package of its own, which pays off when shells choose different
  renderers.
- **Languages for highlighting (decide).** Recommended: highlight.js's
  common set, about forty languages, for 39 KB gzipped. The alternative is a
  short list of about twelve, for 24 KB, and plain text for the rest.
- **Incomplete Markdown while streaming (decide).** Recommended: the short
  closing step described above. The alternative is streamdown, which has it
  built in and costs 185 KB gzipped with its defaults.
- **Shiki (decide).** Recommended: not now. It highlights with the editor's
  own grammars, and can replace highlight.js in one shell later through the
  same options.
- **A setting for the heading scale (decide).** Recommended: not in this
  task. The normal scale is the default, the flatter one exists, and a
  setting is a small addition once headings render.
- **Excluded:** diagrams (Mermaid), MathJax, and rendering raw HTML.
- **Risk:** whether the deterministic provider of the real-backend harness
  can send Markdown. Checked in step 1; if it cannot, the test server gets a
  variant that can.

### Documentation

- Updated: the message rendering rows of the web UI specification, the
  portable specification's facts about file references, and the technical
  specification, whose section "Decided adjustments, not implemented" then
  describes what exists.
- Updated: the README of the shared UI package, for Markdown; the README of
  the VS Code shell, for file references; the READMEs of the Web and the
  Electron shells, in one sentence each.
- Updated: the root README, in one sentence.

### Task checklist

- [x] Human checkpoint 1 passed: plan approved by you (2026-12-15)
- [x] Contract, default renderer, shared parts, and a real server that sends Markdown
- [x] Code highlighting, language label, and copy button
- [x] Math
- [x] Streaming and the source view
- [x] File references recognized; VS Code opener
- [x] Each shell has its renderer and parameters
- [x] End-to-end tests extended
- [x] Specifications and documents updated
- [x] Verification on the final sources run and recorded
- [ ] Human checkpoint 2 passed: first look
- [ ] Human checkpoint 3 passed: specification reviewed by you
- [ ] Human checkpoint 4 passed: completion accepted by you

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| Markdown renders, with highlighting, math, tables, and the rest | Component tests with the real renderer, one per construct. A real-backend test: the production UI over the public HTTP API, with a server that sends Markdown. The end-to-end tests in the real Electron application and the real VS Code view |
| A streaming message renders as it arrives and settles | Table-driven unit tests feed the prefixes of streamed messages and find no raw markup. The real-backend test reads the message while it streams |
| Content is never executed | A unit test renders a message with raw HTML and a `javascript:` link: the HTML shows as text, and nothing runs. A component test checks that the link does not open |
| The source view | A component test switches a message and reads its source |
| A file reference opens where the host has an editor | Table-driven tests of the recognition. In VS Code, the end-to-end test sends a message with a reference to a file of the test workspace, activates it, and finds the file open in an editor |
| Only files inside the workspace open | The VS Code end-to-end test activates a reference outside the workspace and finds it not opened, with the reason shown |
| The same rendering in every shell; the packages are each shell's choice | The Web and the Electron shells use the default renderer and pass the same component tests. The VS Code shell passes its opener and differs in nothing else. Inspection of the three adapters |

### Additional implementation verification

- The page policy of the VS Code shell still admits no network connection
  with the fonts and the styles of math in the page.
- A long message, about a hundred kilobytes, renders within a frame budget
  while it streams.

**How to pass them.** All are due since 2026-12-21. Answer each with
"passed", or with what has to change first.

1. **First look.** A server first, in a folder of yours:
   `.venv/bin/crystal-lattice --server --host 127.0.0.1 --config ~/.crystal/config.test-minimal.json`
   from the worktree root (the first start in a new home takes a few
   minutes). Then the Web shell with `npm run web:dev`, then connect to the server; the Electron shell with `npm run electron:dev`; the VS Code shell as written in `030`.
   In each, ask your agents for a reply with a list, a table, a code
   block, a formula, and a link, and watch it stream. Click a link. In VS
   Code, click a file reference of the workspace. See each in a light and
   in a dark theme.
2. **Specification review.** In
   `packages/frontend-web-ui/docs/development/specifications/frontend-ui/`:
   the rows under "## Message rendering" of `requirements.md`, and in `technical-spec.md`
   the sections "Message rendering", "Adjustments after the first looks". The READMEs: the
   "Markdown and links" section of the shared UI's, the parts on Markdown
   and file references of the VS Code shell's, and the one sentence in the
   READMEs of the Web and the Electron shells.
3. **Completion acceptance.** Say "accepted" when the two above passed.


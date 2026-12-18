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

- [ ] 1. Add the contract and the default renderer with remark-gfm; the
  shared table, link, and code block parts; a real server that sends
  Markdown in the real-backend tests; update the assertion of the Electron
  end-to-end test.
- [ ] 2. Add syntax color roles, code highlighting, the language label, and
  the copy button.
- [ ] 3. Add math, with the stylesheet and the fonts shipped by the page;
  check the page policy of the VS Code shell.
- [ ] 4. Add the streaming step and the source view.
- [ ] 5. Recognize file references in the shared UI; add the VS Code opener
  and its host call.
- [ ] 6. Give each shell its renderer and parameters: Web and Electron with
  the defaults, VS Code with the opener.
- [ ] 7. Extend the end-to-end tests: Markdown, math, a table, and a
  highlighted code block in the real view, and a file reference that opens
  the file in VS Code.
- [ ] 8. Update the specifications and the documents: the rows that change
  state, the technical specification's design of Markdown, the portable
  facts, and the READMEs.
- [ ] 9. Run the verification on the final sources and record it.

**Human checkpoints**

| Checkpoint | When | What you do | Execution |
| --- | --- | --- | --- |
| 1. Plan approval | Before step 1 | Approve this plan and decide the items below | Waits |
| 2. First look | After step 7 | Look at real replies from your own agents in all three shells: lists, tables, code, math, links, and the streaming; in a light and a dark theme | Waits |
| 3. Specification review | After step 8 | Review the rows, the technical specification's design, and the READMEs | Waits |
| 4. Completion acceptance | After checkpoint 2 | Accept the Markdown rendering as complete | Ends |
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
- [ ] Contract, default renderer, shared parts, and a real server that sends Markdown
- [ ] Code highlighting, language label, and copy button
- [ ] Math
- [ ] Streaming and the source view
- [ ] File references recognized; VS Code opener
- [ ] Each shell has its renderer and parameters
- [ ] End-to-end tests extended
- [ ] Specifications and documents updated
- [ ] Verification on the final sources run and recorded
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

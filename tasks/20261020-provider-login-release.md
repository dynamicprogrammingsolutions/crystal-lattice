# Release Provider Login Updates

Verify and release the merged provider-login work across physical iOS,
internal TestFlight, the cross-platform CLI, and the public macOS desktop
download while preserving the separate website history on `main`.

## Requirements checklist

- [x] Merge `main` into `develop` before release verification, preserving all
  unrelated local changes and the website work already committed on `main`.
- [x] Perform release verification from the existing `develop` worktree; do
  not create another worktree for this release.
- [x] Build and install the current iOS app on the paired physical device, then
  verify Codex and Anthropic login plus representative request, reconnect, and
  citation behavior.
- [x] Build a signed, notarized, stapled universal macOS DMG, install it from
  the package, and verify the production app without Metro.
- [x] Build and upload the same reviewed iOS source to internal TestFlight from
  the local Mac, install it through TestFlight, and complete the agreed smoke
  test.
- [ ] Commit the final provider-auth UI/terminal follow-up and review a
  replacement internal TestFlight candidate before requesting the
  `develop`-to-`main` approval.
- [ ] Do not merge `develop` into `main` until the user reviews the local and
  TestFlight evidence and gives explicit confirmation.
- [ ] After confirmation, merge and push `main` without losing its website
  history or including unrelated local files.
- [ ] Build and smoke-test the Darwin ARM64 CLI archive locally, then publish
  the complete official cross-platform CLI release through the maintained
  tag-triggered GitHub workflow and verify public installers/downloads.
- [ ] Publish the macOS release through the maintained GitHub candidate and
  candidate-publication workflow, then verify the public DMG and checksum.
- [ ] Do not add or use partial local public-publication paths for CLI or
  macOS; local artifacts are verification candidates and official publication
  retains the maintained GitHub provenance and credential boundaries.
- [ ] Keep release credentials in ignored owner-only files or secure
  environment values and prevent keys, tokens, passwords, profiles, and
  signing material from entering Git, logs, task evidence, or chat.

## Open requirement questions

The following release values are proposed for approval with this Draft:

1. TestFlight “What to Test”:
   `Internal verification of provider login updates. Test Codex device-code
   and browser login, Anthropic browser login, app switching during
   authentication, ordinary requests, reconnect/reload, and Anthropic server
   web-search citations. Connect to an existing Crystal Lattice backend using
   the normal connection flow.`
2. CLI version `0.2.5`, following the currently published and source-declared
   `0.2.4`.
3. macOS marketing version `0.9.0`, build `5`. The current public release is
   `0.9.0` build `4`, and the owner-only desktop Fastlane configuration already
   selects build `5`.
4. Use the exact smoke matrices defined under the execution plan. No
   unresolved release-value question remains if the user approves this Draft.

## Scope and boundaries

- This task coordinates release operations. It does not reopen the provider
  OAuth, browser-auth, native-search, CLI distribution, TestFlight, or macOS
  distribution implementations.
- `main` may be merged into `develop` before the approval gate.
- The reverse merge, push to `main`, release tag creation, TestFlight upload,
  GitHub release dispatch, and public download publication are external
  mutations and occur only at their explicit approved checkpoints.
- Android browser authentication, provider auth notifications, global
  attention, and optional Anthropic transport follow-ups remain outside this
  release task.
- Implementation and verification of the approved follow-ups are tracked in
  `tasks/20261016-provider-login-experience/040-local-provider-authentication.md`
  and
  `tasks/20261016-provider-login-experience/050-claude-tool-capability-defaults.md`.
  This release task owns only their impact on candidate review and publication.
  Local provider settings physical-device acceptance was confirmed on
  December 1, 2026. The Claude tool-default task was closed on December 2,
  2026 without requiring a separate packaged-CLI acceptance run. The
  refreshed internal TestFlight review remains pending.

## Supporting details

- `main` is checked out in
  `/Users/ferenci84/Dev/Mine/ai-agent-platform-main` and contains the current
  website/deployment history.
- `develop` is checked out in
  `/Users/ferenci84/Dev/Mine/ai-agent-platform` and contains the merged
  provider-login changes.
- The mobile package has maintained local Fastlane lanes for verification,
  signed IPA creation, and internal TestFlight upload.
- The desktop package has maintained local lanes for verification, unsigned
  universal archives, and signed/notarized/stapled review DMGs.
- The CLI official release requires a clean pushed `main`, creates a version
  tag, and publishes the complete supported platform matrix plus CDN assets.
- A local Darwin ARM64 CLI archive is straightforward to build and smoke-test,
  but locally publishing only that platform would violate the complete
  release contract.
- A local desktop CDN publisher exists, but the official two-stage GitHub
  candidate path provides stronger artifact provenance and short-lived AWS
  credentials. This release keeps that official path.
- Required local Apple signing identities and profiles are installed. Local
  desktop Fastlane configuration is present, owner-only, and contains the
  required App Store Connect key path and read-only signing-repository
  settings. The key file is owner-only and signing-repository read access
  succeeds. The mobile Fastlane `.env` is absent; create it owner-only by
  mapping the same local credentials to the mobile variable names without
  printing or copying secret values into logs, task evidence, chat, or Git.

## Execution plan

Status: Approved

Use the existing `develop` worktree for preparation and local verification.
Do not create another worktree. Preserve its unrelated tracked and untracked
changes throughout the release.

First merge current `main` into `develop`, because website/deployment commits
on `main` are not yet present on `develop`. Temporarily preserve only files
that block the merge, perform the merge, and restore those files exactly.
Record the resulting source commit used by local verification.

Run the local mobile release-verification lane, prepare the embedded Python
runtime and CocoaPods, and build the development-signed physical-device app.
Ask for the user's `ready` response immediately before installation. Verify
the full local iOS matrix:

1. install, launch, and connect through the normal production UI;
2. complete Codex device-code login and one ordinary request;
3. complete Codex browser login and one ordinary request;
4. complete Anthropic browser login, including switching to another app and
   returning during authentication, then send one ordinary request;
5. run Anthropic-native server web search and confirm a visible citation; and
6. restart/reconnect, reopen the same session, and complete a provider-native
   follow-up without an unnecessary new search.

Configure owner-only ignored Fastlane settings for desktop signing and Apple
notarization. Run desktop release verification and, if useful, the unsigned
universal archive before creating the signed candidate. Build one explicit
version/build universal DMG, verify both architectures, Developer ID signing,
notarization acceptance, stapling, Gatekeeper, checksum, and metadata, then
give the DMG to the user for installation and production-app testing without
Metro. Verify the installed-DMG matrix:

1. mount the DMG, copy the app to `/Applications`, and launch without Metro;
2. connect through the ordinary connection editor;
3. complete desktop Codex browser login and one ordinary request;
4. complete Anthropic default-system-browser login and one ordinary request;
5. run Anthropic-native server web search and confirm citation rendering; and
6. quit/relaunch, reconnect, reopen the session, and complete a follow-up.

After both local applications pass, run the local Fastlane TestFlight lane
from the same reviewed source. Let the lane choose a collision-free build
number unless an explicit override is approved. Wait for processing, confirm
internal availability, have the user install through TestFlight, and run the
compact device smoke matrix:

1. install from TestFlight, launch, and connect through the normal UI;
2. complete one Codex browser login and ordinary response;
3. complete Anthropic browser login from a clean dedicated credential target,
   switch away and return once during authentication, and receive one ordinary
   response;
4. run Anthropic-native server web search and confirm a visible citation; and
5. restart the TestFlight app, reopen the same session, and complete a
   provider-native follow-up without an unnecessary new search.

Record only safe version/build/status evidence.

Build 15 is already accepted for the earlier scope. Both approved follow-up
tasks are complete. Before release review, commit the final provider-auth
mode, `/logout`, and terminal-completion change, then review a new internal
TestFlight candidate at the existing upload approval checkpoint. Include the
Local provider settings login and keyboard smoke in the new candidate. The
iOS changes alone do not require replacing the accepted desktop review DMG;
the official macOS candidate still follows the existing workflow.

Present all local and TestFlight evidence and request explicit approval before
merging `develop` into `main`. After approval, merge in the separate clean
`main` worktree, verify the combined history and focused affected suites, and
push `main`.

Prepare the CLI release on pushed `main`: choose and commit the patch version,
run release plan and local gate, build and smoke-test the local Darwin ARM64
archive, then create/push the official tag and watch the complete GitHub
matrix. Run the public installer/download smoke checks after publication.
Do not publish a Darwin-only local release.

Finally start the official macOS build-only candidate from `main` with the
approved build number. Compare its source commit, version/build, checksum,
architectures, signing, and notarization metadata to the locally tested
candidate. Publish that exact candidate by successful run ID and verify the
public DMG, checksum, metadata, and CDN marker. Do not use the local AWS
publisher for this release.

### Implementation decisions and open questions

- Decision: no new release worktree is created.
- Decision: local iOS device installation precedes TestFlight upload.
- Decision: local TestFlight upload is used; GitHub Actions is not used for
  the iOS upload.
- Decision: local macOS output is a signed/notarized installable review DMG.
- Decision: local Darwin ARM64 CLI build/smoke is included, but local CLI
  publication is excluded.
- Decision: public macOS publication uses the official GitHub candidate path,
  not local AWS credentials.
- Decision: `develop` to `main` remains an explicit human approval gate.
- Proposed for approval: use the recorded TestFlight text, CLI `0.2.5`, macOS
  `0.9.0` build `5`, and the exact local iOS, installed-DMG, and TestFlight
  smoke matrices above.

### Documentation

- Record release execution evidence and deviations in this task.
- Update package release runbooks only if execution discovers a repeatable
  correction not already documented.
- Do not add transient credentials, full Apple responses, private signing
  repository details, or personal tester identities to task evidence.

### Task checklist

- [x] Merge `main` into `develop` and preserve unrelated worktree changes.
- [x] Confirm secure local Fastlane credential readiness.
- [x] Run local iOS verification, build, installation, and physical-device
  smoke tests.
- [x] Build, verify, install, and smoke-test the local signed macOS DMG.
- [x] Upload locally to internal TestFlight, wait for processing, install, and
  complete the compact device smoke test.
- [ ] Commit the provider-auth UI/terminal follow-up and repeat the focused
  TestFlight acceptance on the refreshed iOS candidate.
- [ ] Present evidence and obtain explicit `develop` to `main` approval.
- [ ] Merge, verify, and push `main`.
- [ ] Select, commit, and push the CLI patch version.
- [ ] Run CLI plan/gate plus local Darwin ARM64 build and archive smoke.
- [ ] Trigger, monitor, and smoke-test the official cross-platform CLI release.
- [ ] Trigger and review the official macOS build-only candidate.
- [ ] Publish the reviewed macOS candidate and verify public downloads.
- [ ] Record completion evidence, deviations, and any unresolved release
  blockers.

### Requirement verification

- Branch preservation: inspect the merge graph and worktree diffs before and
  after each branch operation; website commits remain reachable and unrelated
  local files remain uncommitted.
- iOS local verification: the signed app installs on the paired physical
  device and the user confirms the agreed production flows.
- macOS local verification: the DMG signature, notarization, stapling,
  Gatekeeper, architecture, checksum, installation, launch, and production
  flows all pass.
- TestFlight: App Store Connect reports the selected version/build as
  processed and internally available, and the physical device installs and
  passes the compact smoke matrix through TestFlight.
- CLI: local Darwin ARM64 archive smoke passes, the official workflow publishes
  every supported platform artifact from the approved `main` commit, and
  public installer/download smoke passes.
- macOS publication: the public candidate has the approved source
  commit/version/build/checksum and passes download verification without being
  rebuilt during publication.

### Additional implementation verification

- Confirm local Apple release files are ignored and owner-readable.
- Confirm no release command stages or commits unrelated `develop` changes.
- Confirm TestFlight remains internal-only and does not notify external
  testers or submit Beta App Review.
- Confirm temporary signing keychains and key files are cleaned up.
- Confirm failed or superseded artifacts are not published and immutable
  public release objects are not overwritten.

## Implementation Notes

- 2026-10-20: Execution began after explicit approval. The unrelated tracked
  edits to `AGENTS.md` and the provider-login task files were temporarily
  stashed, `main` was merged into `develop` as `7402a03b`, and those edits were
  restored without conflict. The untracked notification proof databases and
  this release task remained in place. `main` at `88d1ce24` is now an ancestor
  of `develop`, preserving its website/deployment history. No reverse merge,
  push, build, installation, upload, tag, workflow dispatch, release, or public
  publication occurred in this step.
- 2026-10-20: Desktop Fastlane settings, the App Store Connect key path, and
  signing-repository read access were validated without exposing secret values.
  The missing ignored mobile Fastlane `.env` was derived from the same local
  credentials with mobile-specific identifiers, set to owner-only mode, and
  confirmed ignored by Git. The referenced key file is owner-only. No signing,
  archive, upload, or Apple API mutation occurred during credential readiness.
- 2026-10-20: The maintained iOS release-verification lane passed: five build
  number assertions, embedded application import/action smoke, TypeScript, and
  68 Jest suites with 372 tests. Existing SafeAreaView and test `act(...)`
  console warnings did not fail the lane. A Release physical-device app was
  then built with bundled JavaScript and the embedded Python runtime, signed
  with the Apple Development identity and team provisioning profile. Strict
  deep signature verification passed for bundle
  `com.dynamicprogrammingsolutions.crystallatticecontrolrn`, version `0.10.0`
  build `1`. An ignored isolated current-source backend was prepared at
  `http://192.168.1.82:8767` with dedicated Codex and Anthropic credential and
  session paths; both auth action sets are available. The paired iPhone was
  initially unavailable. After the user's `ready` checkpoint it became
  available and paired; the signed Release app was installed successfully and
  launched by bundle identifier. All human smoke rows remain pending user
  confirmation.
- 2026-10-20: Physical-device acceptance reached the isolated backend after a
  transient test-backend process exit was corrected by running it as a
  persisted detached service. Anthropic integrated browser login completed,
  the credential was saved owner-only, model discovery succeeded, and one
  ordinary Anthropic request returned successfully. Acceptance then exposed
  two release blockers and paused before native-search, reconnect, macOS, or
  TestFlight work:
  1. Anthropic contributes both the production `session_browser_auth` element
     and a generic `session_action` method chooser. Choosing `browser` from the
     generic action starts the backend-owned same-host browser flow, which
     cannot complete through a remote iOS frontend and duplicates the correct
     integrated-browser action.
  2. Creating an unauthenticated `codex-openai` session returns HTTP 400. The
     create-time prompt-cache lifecycle action updates only session metadata,
     but the generic session-action result path performs full request
     initialization while rebuilding unchanged native history. ChatGPT mode
     therefore demands credentials before the empty session containing the
     login UI can exist. Direct traceback and public HTTP reproduction confirm
     this path. Product correction is awaiting explicit approval because it
     changes previously completed authentication/core behavior.
- 2026-10-20: Both acceptance blockers were corrected and committed
  separately. Commit `0d98b4e1` makes session-action transcript rebuilding use
  the existing non-request initialization path; logged-out ChatGPT session
  creation now succeeds with its generated prompt-cache key while request-time
  authentication remains strict. Core lifecycle, prompt-cache integration, and
  native-compaction regression suites passed. Commit `bbe222da` removes the
  duplicate generic Anthropic session login chooser while preserving the
  integrated browser element, terminal command, slash command, callbacks, and
  lifecycle actions; all 93 Anthropic plugin tests and the application terminal
  lifecycle integration passed. The isolated backend was restarted from these
  commits, public `POST /sessions` for `codex-openai` returned HTTP 200, and the
  Anthropic session schema exposes only `anthropic_browser_login` as a visible
  login entry. The machine's current LAN address changed from `192.168.1.82` to
  `192.168.8.10`; the restarted backend is verified at
  `http://192.168.8.10:8767`.
- 2026-11-07: Physical-device acceptance exposed a model-picker refresh issue
  after ChatGPT login. Commit `152065c5` removes the unnecessary credential
  gate from the bundled/public ChatGPT model catalogs while preserving
  request-time authentication and the authenticated `/models` last-resort
  fallback. Commit `961749f0` clears the application model-discovery cache on
  successful ChatGPT login/logout and returns the existing session reload UI
  effect so frontends refetch authentication-dependent schemas. Commit
  `ca4d06ca` changes only the user-facing `codex-openai` default from the
  retired `gpt-5.4-mini` to the maintained `gpt-5.6-sol`; cloud-script and
  OpenRouter profiles remain unchanged. Provider discovery tests passed
  (`106`), ChatGPT auth plugin tests passed (`35`), focused cache tests passed
  (`3`), and the focused default-config assertion passed. The broad
  default-config integration was also attempted but remains blocked before the
  changed assertion by an unrelated existing `main_search` schema expectation.
- 2026-11-07: The isolated acceptance backend was restarted from
  `ca4d06ca` with the dedicated `codex-openai` default updated to
  `gpt-5.6-sol`. A fresh public-HTTP session exposed all 12 ChatGPT model
  options immediately and the temporary verification sessions were deleted.
  The local macOS review lane then produced Crystal Lattice Desktop `0.9.0`
  build `5` from commit `ca4d06ca59d36f6fe570984dd2b85831d019e2e1`.
  Verification passed 51 Jest suites/225 tests, TypeScript, universal archive
  checks, Developer ID signing, Apple notarization (`Accepted`), stapling, and
  Gatekeeper. A separate read-only mount of the actual DMG confirmed version
  `0.9.0` build `5`, both `arm64` and `x86_64`, valid deep signatures,
  notarized Gatekeeper acceptance, a valid staple, and SHA-256
  `4d9fcc99637c934e4602be3792d7491bca4569365dd6aa2af6070cdb60adaf10`.
  The local review metadata correctly records the preserved dirty worktree;
  the later public candidate still requires clean source. Installation and
  human production-app smoke remain pending.
- 2026-11-08: Installing the local desktop candidate exposed an immediate
  AppKit crash when the integrated Anthropic browser action opened its status
  surface. Three crash reports showed main-thread window-animation failures,
  including `-[_NSWindowTransformAnimation dealloc]`, and the backend received
  no login-start request, proving the failure occurred before OAuth or default
  browser presentation. The desktop browser-auth status surface was changed
  from React Native `Modal` to the existing native
  `DesktopWindowManager.openReactWindow` host. The shared controller,
  provider contract, localhost receiver, callback forwarding, and
  `NSWorkspace` default-browser path are unchanged. System window close now
  cancels an active flow or dismisses a terminal one. TypeScript passed, all
  51 desktop Jest suites passed with 226 tests, focused browser-auth tests
  passed with 7 tests, and the native localhost receiver XCUITest passed.
  The first notarization attempt then stalled before upload because two stale
  DiskImages attachments still held the replacement DMG. After terminating
  only the blocked local submitters and detaching those review volumes, the
  DMG passed `hdiutil verify` and uploaded as notarization submission
  `cbdd4073-2b92-4c9d-862e-c9d89b721a49`. Apple accepted it; stapling,
  staple validation, deep signature verification, Gatekeeper assessment,
  universal-architecture verification, and verification of the app mounted
  from the DMG all passed. The finalized DMG SHA-256 is
  `828aca7d150fe44379defa47f9742d47fa3ce4efcda859d20f6a2fba3ca2b37a`.
  Installation and human browser-login acceptance remain pending.
- 2026-11-12: Human acceptance of the notarized desktop candidate exposed two
  related races. The provider callback reached the backend repeatedly within
  milliseconds and the latest Anthropic attempt became `canceled` even though
  the browser authorization succeeded. The desktop app also produced another
  `_NSWindowTransformAnimation dealloc` crash while transitioning from the
  Session actions popover. The shared frontend controller now serializes
  callback consumption, forwarding, and reconnect reconciliation, while the
  desktop provider emits connection availability only on transitions. The
  native window manager retains the closing actions popover until
  `popoverDidClose` and defers the status window until that animation
  completes. The frontend SDK suite passed with 431 tests, the desktop suite
  passed with 226 tests, TypeScript passed, and two focused macOS XCUITests
  passed, including the production popover-to-status-window path. A rebuilt
  notarized candidate and repeated human Anthropic browser-login acceptance
  remain pending.
- 2026-11-12: The focused correction was committed as `cdb21b97`
  (`Stabilize desktop browser login`). The previous review DMG was fully
  detached before rebuilding, so notarization uploaded normally and Apple
  accepted submission `25f7400a-78ba-454e-a90c-9e34091144bd`. Fastlane and an
  independent mounted-DMG check verified version `0.9.0` build `5`, both
  `arm64` and `x86_64`, stapling, deep signatures, Gatekeeper acceptance, and
  source commit `cdb21b9779c0f1111314449652936ca95f4fd400`. The finalized
  SHA-256 is
  `975b616ac248fe1eb6fe87eb8dc4cb4156b7dac6b57bbb1c2ba18db6b9864fff`.
  Replacement installation and repeated human Anthropic browser-login
  acceptance remain pending.
- 2026-11-12: The user installed the `cdb21b97` candidate and confirmed the
  Anthropic default-browser login completed successfully. Backend evidence
  shows exactly one callback submission, an `authenticated` terminal attempt,
  and updated credentials. The only crash report created during replacement
  belongs to the previous candidate process as it exited: its arm64 binary UUID
  is `C15605E2-C5A4-30E0-8B8E-0FB4B457AFA2`, while the installed fixed
  candidate is `BB6F66FA-5AEC-3A9A-99DC-8FCCD1365E0C`. No crash report belongs
  to the fixed candidate. The remaining local macOS acceptance can be covered
  by one web-search request with a visible citation followed by relaunch and a
  same-session follow-up.
- 2026-11-12: The release record through the successful browser-login
  acceptance was committed as `21b92d2b`. The user then completed a real
  Anthropic server-web-search request and exposed an existing desktop/mobile
  inconsistency: the response contained normalized `url_citations` and
  `web_search_sources`, and mobile rendered them, but the desktop assistant
  bubble did not. Desktop now uses the mobile presentation: citations are
  immediately visible with title, URL, and excerpt; the broader consulted
  source list is collapsed and expandable; and links open in the default
  browser. A focused component regression, the complete desktop Jest suite
  (52 suites/227 tests), TypeScript, focused ESLint, and `git diff --check`
  passed. The existing external Claude web-search/fetch tools and Anthropic
  server tools intentionally coexist, so disabling the external tools remains
  the deterministic way to force a native-server-search acceptance request.
  The correction was committed as `45965c68` (`Show desktop citations`).
  A replacement signed/notarized DMG was built from that commit as desktop
  version `0.9.0` build `5`. Apple accepted notarization submission
  `57e20ef1-029f-419d-ae76-72b3323aee35`; stapling, DMG integrity, mounted-app
  deep signature, Gatekeeper, and the universal `arm64`/`x86_64` binary all
  passed. Its SHA-256 is
  `c78a09761b2d04bad7dea834a5c77768b394039ccd9a8c1e6af20a8599c04963`.
  Replacement installation and human citation rendering remain pending.
- 2026-11-12: The maintained local `fastlane ios beta` lane started from the
  reviewed mobile source at `21b92d2b`. Verification passed and the signed
  App Store archive exported successfully as marketing version `0.10.0`, build
  `15`. App Store Connect accepted the upload, completed processing, and
  Fastlane set the approved internal-testing changelog.
- 2026-11-13: The user installed and exercised the replacement notarized
  desktop candidate and internal TestFlight build 15. The corrected desktop
  citation presentation worked as intended, including visible citations and
  the expandable source list. The production desktop and TestFlight provider
  login, ordinary request, reconnect/relaunch, and native Anthropic search
  behavior were accepted as working well. Local iOS, installed-DMG, and
  internal TestFlight verification are therefore complete. The explicit
  `develop`-to-`main` approval gate and all public CLI/macOS publication steps
  remain pending.
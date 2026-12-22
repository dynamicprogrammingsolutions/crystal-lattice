# Connection modes of the desktop shell

Every connection type works well in the desktop app, and each is provided by
the app shell, not by the web view: a direct address, discovery of servers
on the local network, and the bridge.

Parent Task: tasks/20261211-crystal-lattice-web-ui/000-main.md
Depends On: tasks/20261211-crystal-lattice-web-ui/040-web-connections-and-delivery.md (bridge login, for the bridge type)

## Requirements checklist

- [ ] R1. From the app shell. Each connection type is implemented in the
  desktop app's main process and handed to the page through the platform
  adapters; the web view asks for nothing itself that the shell can do.
- [ ] R2. A direct address works as in the other shells.
- [ ] R3. Servers on the local network are discovered by name, through
  multicast DNS, the way the mobile apps discover them, and connecting to a
  discovered server is one step.
- [ ] R4. The bridge is a connection type of the app, with its sign-in
  (`040`).
- [ ] R5. Proven from the app itself: an end-to-end test that discovers a
  server advertised by the test, connects to it, and lists its sessions; and
  the documentation of the desktop app.

## Open questions

- **Q1 (design): the implementation of multicast DNS in the main process.** A
  dependency of the desktop app; to be chosen with the first step (the
  candidates are the Node libraries that implement it without native code,
  or a thin wrapper of the system's `dns_sd`).
- **Q2 (requirement): the app's own list of connection types.** All three,
  always visible, or shown progressively? Recommended: all three, the last
  used first.

## Supporting details

**Facts (2026-12-21)**

- The server advertises an `_http._tcp` service by name and port
  (`application/python/agent_terminal_app/bonjour.py`), with a `txtvers`
  record.
- The shared platform adapters have two members today, `storage` and
  `createDirectBackend`. Discovery needs a third, or a service the shell
  pushes to the page.
- A plain web page cannot discover local servers (the spike of `040`,
  2026-12-21); this is why the modes live in the shell.

## Execution plan

Status: Draft

Not approved. Written when its turn comes: the choice of Q1, the adapter
surface, the steps, and the evidence for R5.

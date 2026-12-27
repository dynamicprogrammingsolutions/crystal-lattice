# Distribution and first run: requirements and evidence

Each requirement names the task that owns it and where its wording and
evidence live in full.

| Id | Requirement | Owner | State | Evidence |
|---|---|---|---|---|
| DFR-101 | Three forms on every supported system and architecture | 010, INS-101 | In progress | Built and checked: macOS, Linux ARM64, the Windows ARM64 installer of the tool. Windows installers of the application and Linux x64: pending |
| DFR-102 | One stable place for the tool, with a `current` link | 010, INS-102 | Implemented | The application's real-tool test installs a released archive behind the link on each system |
| DFR-103 | Upgrade keeps the settings; removal keeps them and leaves services running | 010, INS-103 | Partly verified | Mac and Linux checks pass (settings kept); the Windows check, which includes a running service, is written and not run |
| DFR-104 | Signed installers and application | 010, INS-104 | Target | Waits for the Azure Artifact Signing account (Q-13); the macOS signing variables are read by the release workflow |
| DFR-105 | Every package is built locally with one command | 010, INS-107 | Implemented | `scripts/build.py`; verified for macOS, Linux ARM64, and the Windows tool installer; Windows ARM64 application in progress |
| DFR-106 | Every built package is checked on its system | 010, INS-108 | Implemented where packages exist | `scripts/package-checks/`: macOS 0 failures, Linux ARM64 0 failures; Windows pending |
| DFR-107 | The first run of the application leads to a running workspace | 010, APP-101…104, ACC-101 | Checkpoints 1 to 3 done on macOS; acceptance pending | The user's walkthroughs; window and real-tool tests |
| DFR-108 | A start is visible while it lasts | 010 STA-101…105 (implemented), 020 TRM-101…103 (target) | Partly | Service status document and the shared lifecycle test's slow-start case |
| DFR-109 | Package-manager channels | 030, PKG-101…106 | Target | Open questions Q-30-1 to Q-30-3 |
| DFR-110 | The PyPI contract | 040, PYP-101…103 | Target | Open questions Q-2 and Q-40-1 |

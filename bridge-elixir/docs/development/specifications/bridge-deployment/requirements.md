# Bridge deployment requirements

## Identity deployment

BRG-024B covers the deployment portion of BRG-024. [BRG-024A](../../../../../docs/development/specifications/bridge-account-authentication/requirements.md#managed-issuer)
owns the issuer policy and provider experience. Completing one does not verify
the other. The [portal target](../../../../../bridge-admin/docs/development/specifications/administration/requirements.md) adds a separate service
and has no bearing on the original four-service capacity result.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-024B | Supply a reproducible Authentik-backed bridge deployment over HTTPS/WSS with the managed application, invitation and group policy, source templates, configurable token lifetime, backup, restore and key rotation. Retain the independent bridge and issuer without requiring a Crystal grant service. | Implemented | Automated deployment, isolated recovery and rotation | Documented | Pinned Compose, AWS secure EC2, combined EC2 and Fargate wiring verified through templates and scripts. Public hosted browser and proxy checks cover combined EC2 and generated and custom secure Fargate origins across restart. Backup and rollback guidance exists. The hosted portal test restored an archive to a separate database and matched five user IDs. Rollback and upgrade retained identity and a pending invitation. A disposable Authentik deployment verified key replacement and rollback. The Elixir discovery test verified overlap and retirement with a multi-key issuer. |

## Deployment profiles

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-026 | The recommended EC2 installation deploys Authentik, PostgreSQL and the bridge together on one instance with a selectable instance type, while retaining the existing two-host deployment interfaces and defaults. The single-host deployment preserves public login, account isolation and persisted credentials across restart. | Implemented | Automated | Documented | Fresh `t3.small` AWS single-host deployment; real public Chromium/CLI/SDK login, account isolation, 2 MiB upload/concurrent downloads, whole-instance reboot, OOM-free memory checkpoints and complete cleanup. Original hosted-auth consumer also passed. |
| BRG-027 | An operator can sync committed bridge source and redeploy its service in a prepared remote Compose project, using configured SSH/project/private file paths while preserving identity data and unrelated services. A separate npm target updates the managed Authentik blueprints using the same checkout settings without restarting services. One-time edge/host setup remains separate. | Implemented | Automated real SSH/rsync/Compose, issuer and SDK checks | Documented | Local ownership/private-path/build regressions, blueprint isolation, backup and repeated updates with browser login. Existing bridge coverage includes real public browser/terminal login, saved-credential CLI registration, SDK account isolation, large-body/concurrent transfer, and refresh after project-only restart. Native UI acceptance remains separate. After an earlier exit 255, the isolated December 20 run passed initial deployment, redeployment and the issuer update over SSH with unchanged issuer and database containers. Teardown was verified. |

See [deployment acceptance](testing-strategy.md) for the topology and scope of
the checks. Infrastructure success does not establish physical-device UX.

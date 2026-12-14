# Hosted administration requirements

The [portal target](product-spec.md) builds on the deployed
[identity baseline](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#identity-deployment).
Its [acceptance check](testing-strategy.md) requires the hosted experience.
Manual Authentik operations and four-service deployments cannot establish it.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-028 | A restricted administrator signs into a hosted Crystal Lattice portal at its own primary address. Everyday administration requires neither a local tool nor Authentik superuser access. Ordinary bridge users cannot administer it. | Not started | Unverified | Pending | — |
| BRG-029 | An administrator can invite a recipient by email and manage expiring single-use links, including copying, resending and withdrawing unused invitations. Intended recipients complete enrollment with bridge access and see deployment-specific getting-started instructions. | Not started | Unverified | Pending | — |
| BRG-030 | Open registration records a request without bridge access, shows a pending confirmation and alerts reviewers. Administrators can approve or decline. Approved applicants receive instructions. Closed registration prevents uninvited admission. | Not started | Unverified | Pending | — |
| BRG-031 | The portal shows account and bridge-access state separately and enables or disables bridge access for the intended identity while preserving unrelated membership, normal client login and the existing authorization lifetime. | Not started | Unverified | Pending | — |
| BRG-032 | Authentik handles outbound mail for invitations, verification, administrator review and approval. Mail credentials stay private to identity services. Delivery problems do not lose requests or change authorization. | Not started | Unverified | Pending | — |

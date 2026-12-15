# Hosted administration requirements

The [portal target](product-spec.md) builds on the deployed
[identity baseline](../../../../../bridge-elixir/docs/development/specifications/bridge-deployment/requirements.md#identity-deployment).
Its [acceptance check](testing-strategy.md) requires the hosted experience.
Manual Authentik operations and four-service deployments cannot establish it.

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| BRG-028 | A restricted administrator signs into a hosted Crystal Lattice portal at its own primary address. Everyday administration requires neither a local tool nor Authentik superuser access. Ordinary bridge users cannot administer it. | Partial | Partial | Partial | Local HTTPS release passed operator login, live removal, ordinary user denial, CSRF, command scope and logout. Hosted acceptance remains open. |
| BRG-029 | An administrator can invite a recipient by email and manage expiring single-use links, including copying, resending and withdrawing unused invitations. Intended recipients complete enrollment with bridge access and see deployment-specific getting-started instructions. | Partial | Partial | Partial | The portal issued, copied, resent and withdrew invitations. Verification, replay rejection, interruption, reissue and owner-only SDK access passed locally. |
| BRG-030 | Open registration records a request without bridge access, shows a pending confirmation and alerts reviewers. Administrators can approve or decline. Approved applicants receive instructions. Closed registration prevents uninvited admission. | Partial | Partial | Partial | Verified pending registration, reviewer and applicant mail, competing decisions, grant on approval, denial on decline and closed registration passed locally. |
| BRG-031 | The portal shows account and bridge-access state separately and enables or disables bridge access for the intended identity while preserving unrelated membership, normal client login and the existing authorization lifetime. | Partial | Partial | Partial | Portal changes preserved unrelated groups and account activity. Removal denied renewal while another user could refresh. The existing bearer received HTTP 401 after its actual expiry plus skew. |
| BRG-032 | Authentik handles outbound mail for invitations, verification, administrator review and approval. Mail credentials stay private to identity services. Delivery problems do not lose requests or change authorization. | Partial | Partial | Partial | Mailpit received invitations, verification, reviewer alerts and approvals. SMTP interruption and resend passed. Live delivery remains open. |

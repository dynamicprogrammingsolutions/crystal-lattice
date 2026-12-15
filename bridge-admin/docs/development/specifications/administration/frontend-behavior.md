# Administration frontend behavior

**Target experience · Partially implemented.** See [delivery status](requirements.md).

The portal has its own React application,
components and styling. Crystal Lattice Web serves as a technology reference.
Visual parity is optional. The [product specification](product-spec.md) defines
what each action means and the [technical design](technical-spec.md) defines
which checks the backend owns.

## Entry and navigation

Identify the deployment and the signed-in operator. Offer **Invite**, **Pending
requests** and **Users** after sign-in. Show the sign-in action while signed
out. A person without the administrator role must never see a directory,
invitation details or pending requests, including during initial loading.

A reviewer following an email link signs in through Authentik and returns to
the selected request. Opening a link or refreshing a page never applies a
decision. If another reviewer has acted, refresh the displayed state before
offering further actions. Clear sensitive views on logout or session loss.
Restoring a previous browser tab requires a current authorized session before
showing protected data again.

## Forms and feedback

| View | Interaction and outcome |
|---|---|
| Invite | Start with the email field and configured expiry. Make sending and copying distinct actions. Display the expiration time and distinguish a saved invitation from the status of its email. |
| Pending requests | Identify the verified applicant before approval or decline. Show the current review state and prevent repeat submission while a decision is in progress. |
| Users | Distinguish account activity from bridge membership. Identify the selected person and explain the scope and timing of disabling access before confirmation. |

Keep validation messages beside the relevant field. Preserve usable input on
correctable errors. Show a loading indicator, a genuine empty state and a
failed load distinctly. If a submission times out, reconcile it with Phoenix
before offering a retry. A mail retry cannot repeat a membership change.
Display copy confirmation only after the clipboard operation succeeds.
Keep revealed invitation URLs out of browser history and persistent storage.

## Enrollment completion

Standalone enrollment ends on the public welcome or request-received page.
Show the configured bridge address, applicable pairing guidance and onboarding
links on the welcome page. The pending page explains administrator review.
Both pages work when opened directly on a phone without an administrator
session. Neither page reads the protected directory or decides access.
Ordinary app-initiated sign-in keeps the original application callback.

## Layout and accessibility

On narrow screens keep each action beside its target and allow long addresses
to wrap. Preserve visible labels, keyboard navigation, focus after dialogs,
readable errors and announced progress or completion. Use text as well as color
for access and delivery status. Component tests cover these states independently
of the end-to-end enrollment checks.

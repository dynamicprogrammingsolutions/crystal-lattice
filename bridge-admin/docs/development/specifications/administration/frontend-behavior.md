# Administration frontend behavior

See [requirements and acceptance evidence](requirements.md).

The portal has its own React application,
components and styling. Crystal Lattice Web serves as a technology reference.
Visual parity is optional. The [product specification](product-spec.md) defines
what each action means and the [technical design](technical-spec.md) defines
which checks the backend owns.

## Entry and navigation

Use a common left sidebar and a top-left drawer on phones for both workspaces.
Members open **Overview** at `/portal`, **Getting started** at
`/portal/getting-started` and **Account** at `/portal/account`. Preserve the
requested page through login. Show a copy action next to each command and
the configuration snippet. The public landing page keeps its own layout.

Identify the deployment and the signed-in operator. Offer **Requests**, **Users** and
**Invitations** in administration. Show the sign-in action while signed
out. A person without the administrator role must never see a directory,
invitation details or pending requests, including during initial loading.

Sign-in from the landing page opens **My account**. Opening `/admin` selects
**Invitations**. A direct visit to `/admin/requests`, `/admin/users` or
`/admin/invitations` preserves the section across sign-in and reload.
Browser history stores only section and opaque selection references. A member
visiting an operator route sees their account and cannot read the directory.
Each list has a search field.
Select a row to open its details in place of the list. Only **Users** and
**Invitations** lists offer **Invite user**, which opens a separate form.
Back and Cancel restore the originating list with its search and sort.
Keep addresses and invitation URLs out of navigation state.

A reviewer following an email link signs in through Authentik and returns to
the selected request. Opening a link or refreshing a page never applies a
decision. If another reviewer has acted, refresh the displayed state before
offering further actions. Clear sensitive views on logout or session loss.
Restoring a previous browser tab requires a current authorized session before
showing protected data again.

## Forms and feedback

| View | Interaction and outcome |
|---|---|
| Invite | Default to **Email** and allow **Username**. **Create invitation** opens the saved details with a selectable private link, expiry and **Copy link**. Only email invitations offer **Send email**. Either action remains available after the other. Keep the link selectable when clipboard access fails. |
| Requests | Identify the verified applicant before approval or decline. Show the current review state and prevent repeat submission while a decision is in progress. |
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

Keep the desktop sidebar visible, with the bridge address above navigation
and the operator and sign-out control at the bottom. Align the breadcrumb,
headings, lists, Back controls, forms and detail panels to one left edge.
Give forms and details a narrower maximum width than the directory.
On phones, the top-left menu button opens the same sidebar as a modal drawer.
Close it on selection, Escape, the close button or an outside tap. Allow
long addresses to wrap. Preserve visible labels, keyboard navigation, focus after dialogs,
readable errors and announced progress or completion. Use text as well as color
for access and delivery status. Component tests cover these states independently
of the end-to-end enrollment checks.

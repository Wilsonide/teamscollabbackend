Invite link clicked
↓
GET /team-invites/preview
↓
existing? ──► login ──► accept/existing
new? ──► signup ──► accept/new

if (data.is_existing_user) {
redirect("/login?invite=token");
} else {
redirect("/signup?invite=token");
}

FLOW 1: ADMIN CREATES INVITE
Backend

Admin clicks “Invite member”

Frontend calls:

POST /teams/{team_id}/invites

Backend:

generates raw token

hashes it

stores hashed token

returns raw token ONCE

Backend builds invite link:

https://app.yourapp.com/team-invite?token=abc123

Email is sent

📌 Important

Raw token is never stored

Hash is used for DB lookup

Frontend

Admin is done. Everything else is user-driven.

🔍 FLOW 2: INVITEE CLICKS EMAIL LINK

User clicks:

https://app.yourapp.com/team-invite?token=abc123

Frontend now owns the experience.

👀 STEP 1: INVITE PREVIEW (VERY IMPORTANT)

Frontend immediately calls:

GET /team-invites/preview?token=abc123

Backend does:

Hash token

Load invite

Validate:

exists

not used

not expired

Return:

{
"team_name": "Backend Guild",
"invitee_email": "john@example.com",
"expires_at": "...",
"is_existing_user": true | false
}

📌 This endpoint decides the UX path

🔀 BRANCH 1: EXISTING USER FLOW
Condition
is_existing_user === true

Frontend UX

Show:

“You’ve been invited to join Backend Guild”

Ask user to log in

After login → auto-accept

Backend acceptance

Frontend calls:

POST /team-invites/accept/existing
Authorization: Bearer <access_token>

Payload:

{ "token": "abc123" }

Backend:

Locks invite row

Validates token

Checks user isn’t already a member

Creates TeamMember

Marks invite as used

Commits

✅ User is now part of team

Frontend after success

Redirect to:

/teams/{team_id}

Show success toast

🔀 BRANCH 2: NEW USER FLOW
Condition
is_existing_user === false

Frontend UX

Show:

“Join Backend Guild”

Show signup form

Email field is:

pre-filled

disabled (cannot change)

Signup + invite acceptance (combined)

Frontend submits:

POST /team-invites/accept/new

Payload:

{
"token": "abc123",
"email": "john@example.com",
"username": "john",
"password": "••••"
}

Backend:

Locks invite row

Validates token + email match

Creates user

Creates team membership

Marks invite used

Commits

📌 No separate signup endpoint
📌 Invite is the authority

Frontend after success

Auto-login (or redirect to login)

Redirect to team page





Your pitch ✅

“Meet less. Decide faster. Never forget what was agreed.”

Or:

“Every meeting turns into clear decisions and action items — automatically.”
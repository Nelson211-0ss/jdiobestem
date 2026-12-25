# Running the dashboard from Claude

A member of staff can connect Claude to the dashboard and ask it to look things
up or make changes. Claude acts as that person: their role, their country and
every form's own checks apply, because each tool is one of the dashboard's own
API routes, called inside the server.

It speaks MCP over HTTPS at `/mcp` and signs in with OAuth 2.1. Code: `connector/`.

## Connecting

1. In Claude: **Settings**, **Connectors**, **Add custom connector**. Paste the
   address shown on the dashboard's **Claude** page. Leave the OAuth fields empty.
2. Press **Connect**. The dashboard opens (sign in if asked), says what Claude
   will see, and asks for your password.
3. Leave **Let it make changes as me** unticked for a read-only connection.

A connection lasts up to 90 days. It ends at once when you press **Disconnect**
on the Claude page, remove the connector in Claude, change your password, are
signed out everywhere, or lose dashboard access.

## What Claude can do

`connector/tools.py` builds the tools from the API's router: list, open, add,
change and delete for each kind of record, plus the overview, search, finances,
newsletters, CSV export and staff access. People are offered only the tools
their role allows.

| Marked | What happens | Which |
|---|---|---|
| (nothing) | Runs | Inbox, students, bursaries, schools, mentoring, projects, grants, documents, offices |
| `DESTRUCTIVE` | Needs a yes in the chat | Every delete, revoking access, signing somebody out |
| `MONEY RECORD` | Needs a yes in the chat | Expenses, invoices, salaries, donations, bursary payments, exchange rates |
| `PUBLIC WEBSITE` | Needs a yes in the chat | News, team, magazine, figures, programme pages, page wording, open positions, and anything being published |
| `SENDS EMAIL` | Needs a yes in the chat | Newsletters and newsletter tests |
| `NEEDS APPROVAL` | Files a request | New staff accounts, changed or restored access, school payment details, a student's pay code |

"A yes in the chat" is `confirm=true`: without it the tool only says what it
would do. That depends on Claude asking. Approval does not: a request waits on
the dashboard's **Claude** page for up to 48 hours, for the person who connected
Claude or a superuser. Approving runs it once, as the person approving.
`connector/auth.py` refuses these routes to Claude a second time, whatever the
tools say.

Not offered: setting passwords, uploading files, PDF exports, and the Stripe
import, which runs in the website rather than here.

## Keeping track

- Every change Claude makes, asks for or is refused is on the **Claude** page
  (`ToolCall`), written before it runs. If it cannot be written, it does not run.
- The activity log marks those entries as done through Claude.
- A superuser can make every connection read-only with one button.
- Reading is not logged. Claude sees what the person can see, which includes
  records about children, so connect only accounts that should be used this way.

## Settings

| | |
|---|---|
| `CONNECTOR_BASE_URL` | Optional. This API's public origin. Empty, it is the name the API was reached by, limited to `DJANGO_ALLOWED_HOSTS`. If that list allows `*`, the connector answers 503 until this is set. |
| `CONNECTOR_DASHBOARD_URL` | Optional. Where the dashboard is. Defaults to `SITE_ORIGIN`, which has to be the website's real `https` origin. |
| `CONNECTOR_REDIRECT_URIS` | Extra return addresses, for testing with another app. Leave empty in production. |

None are needed on a server where `SITE_ORIGIN` is right. If the API moves to another
name, everybody connects again.

## Adding a kind of record

Registering a ViewSet in `api/urls.py` is enough for its tools to exist. Give it
a name in `RESOURCES` in `connector/tools.py`, and say there if it holds money,
shows on the website, or should wait for approval. A test fails until it is named.

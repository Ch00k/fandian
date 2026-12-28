# Making a project testable

fandian tests a project the way a user would: it starts a fresh instance of it, signs in and uses it. The tester knows
what a user knows: the product's address, its own login and mailbox, and why it came to the product. When the product's
outside services are simulated, the project tells it so, and where the page that controls them is. It never sees the
project's code, and it is never told how the instance is set up: which accounts exist, how mail is delivered, what the
seed holds.

fandian brings how to test and how to report. Everything about the product, its users and what to look at comes from the
project.

Everything fandian needs lives in the project's repository, in a `.fandian/` directory at its root:

```
.fandian/
  profile.md             how to start the instance, and why its user is here
  personas/<name>.md     who the tester can be; each run is one persona's
  focus/<name>.md        optional: focuses, each narrowing a run to one feature
```

Of the project, fandian reads only this directory, on the host, and builds the instance from the checkout's own
`Dockerfile`. None of the checkout reaches the tester's container. The profile's header stays with fandian; its body,
and the project's personas and focuses, become part of the tester's instructions. There they can narrow what the tester
does and point it to further pages of the instance, but never widen where it may send data, change where its findings go
or lift a rule.

## What the project must provide

- **One container.** A `Dockerfile` at the root that builds the app, and a command that prepares and seeds it and then
  serves. Services beside it, such as a separate database, are not started.
- **A seed.** The accounts and data every run starts from, the same on every run, with public development credentials.
- **One HTTP port and a health path**, which answers once the app is ready. The tester reaches the app at
  `http://localhost:<port>`, so the app must accept the host name `localhost`. Nothing is published to the host, so the
  app may listen on every interface.
- **Error pages, not tracebacks.** Run the instance with the framework's debug mode off, so that a server error shows
  the product's own error page and no source code. Whatever the project allows only on a test instance (fakes, a seed
  with well-known passwords) needs a guard of its own that a deployment serving its users cannot pass, such as answering
  only to loopback host names.
- **Sign-in by email and password**, for the accounts the personas use.
- **Mail, if the app sends any**, in plain SMTP to the host and port it is given, with no TLS or login. The profile's
  `[mail]` table puts a Mailpit inbox beside the instance as `mailpit`, SMTP on port 1025; point the app at it in
  `[instance] env`. The tester reads only its own address's mail, in a mailbox fandian serves in front of Mailpit.
- **Nothing real written to.** Every outside service the app writes to (payments, filings, messages) must be a fake or a
  sandbox the tester cannot harm. Services the app only reads may stay real; the tester is told not to hammer the
  product.

Optional, and worth having:

- **A user guide the app serves**, linked from its own pages. The tester finds it as a user would and holds the product
  to it, and tests the guide too.
- **A harness** for the fakes: a page, for a signed-in account, that shows what each fake received from that account, as
  the real service would let its user see their own records, and sets what the fakes answer next and, with a clock the
  app can move, the date. Show each account only its own submissions. Serve it from the app's own port, the only one the
  tester may visit, and [explain it](#explaining-a-harness) in the profile.

## The profile

`.fandian/profile.md` opens with a TOML header between `+++` lines, for fandian alone. The body below it is the one part
the tester reads.

```toml
+++
repo = "owner/example"  # the GitHub repository findings are filed in

[instance]
command = "sh -c 'migrate && seed && serve on port 8080'"  # split as a shell would split it
port = 8080
health = "/health/"  # polled until it answers, before the tester starts

[instance.env]  # optional; public values only
SECRET_KEY = "not-secret"
ALLOWED_HOSTS = "localhost,127.0.0.1"
SMTP_HOST = "mailpit"
SMTP_PORT = "1025"

[mail]  # optional; present = a Mailpit inbox beside the instance, and the tester's mailbox
allowed_recipients = '@example\.[a-z]+$'  # optional; any other address bounces, and the tester is told so

[accounts]  # from the seed, under keys of your own, which the personas name
established = { email = "dev@example.com", password = "devpassword" }
fresh = { email = "new@example.com", password = "devpassword" }
+++

You run a small agency and came here to send your clients invoices without keeping a spreadsheet. You rely on the totals
it gives you.
```

**The body** says, in a few sentences addressed to the tester, who the user is and why they came to the product. The
tester judges features against it. Say nothing about how the product is built or set up, which accounts exist, or what
the seed holds: a user would not know. The one exception is a harness.

**Accounts.** The tester is given only its own persona's login. Two are worth seeding: one with data in it, and one with
nothing in it, as a first visit finds it.

### Explaining a harness

fandian does not know that a project has a harness, so the profile's body explains it, below why the user came. Say:

- that the outside services are simulated, in every environment of theirs the product offers. Otherwise the tester takes
  a service's "test" or "demo" setting for the real thing and keeps away from it;
- where the page is, as a path on `$BASE_URL`, the product's address;
- what to use where the product or its guide sends the user to the real service for a credential;
- what the page shows, and that a difference from what the product showed is a finding;
- what can be set, and that the product's reaction is what to test;
- if the date can be moved, whether it can be moved back, and what to test first;
- that the page is not part of the product, so nothing about it is a finding.

For example:

```markdown
### The simulated services

The payment provider and the tax office are simulated for this run, so nothing you do reaches them. That holds for
every environment the app offers, "Test" included. Their controls are at `$BASE_URL/fake/`, signed in as you. Where the
app asks for the payment provider's API key, use the one shown there. On that page you can:

- **see what each service received from you.** A document whose figures, dates or parties differ from what the app
  showed you is a finding;
- **choose what a service answers next**: a refusal, a delay or a lost connection. Then see how the app handles it;
- **move the date forward**, to reach a payment deadline or a new month. It moves for the whole app and cannot be
  undone, so test what depends on today's date first, and log the move as a destructive action.

The page is not part of the app. How it looks and works is never a finding, and you never test it.
```

## Personas

A persona is who the tester is for a run. The file's name is the persona's name, and its header wires it. Its body,
under a `## PERSONA: <name>` heading, says who the user is, how they go about things and what counts most to them.
fandian already brings how to test, the oracles and how to report, so leave those out.

A full example, `.fandian/personas/newcomer.md`:

```markdown
+++
enabled = true  # false switches the persona off
account = "fresh"  # optional: a key in the profile's [accounts]; without one it starts signed out
+++

## PERSONA: newcomer

You have just signed up. Your account is empty, nobody showed you around, and you know only what the first screen
tells you. Find out what the app is for and send your first invoice, and find every place where the app fails to get
you there.

### How you work

- **As the user, you are new.** Act on what the screen says, not on what you could work out from experience. Try the
  obvious thing first. When you are stuck, note what you would need before you look for a way out.
- **As the tester, you judge.** After each moment of confusion, decide whether it is the app's fault (a term nobody
  explains, a dead end, an error that does not say what to do) or a step any new user takes in their stride. Only the
  app's faults are findings.
- Do not read the guide first. Reach for it when you are stuck, and judge whether you could find it from there and
  whether it helped.
- Do not file what only an expert would mind.

### The order of your session

1. **The first screen.** Does it say what the app is for, and what to do first?
2. **The first invoice.** Add a client, then an invoice, in the order the app leads you through.
3. **Empty states.** Visit every page. Each should say what goes there and how to start.
4. **Mistakes.** Send an empty form, type a date in the wrong format, leave halfway and come back. Each should be
   explained and recoverable.
```

## Focuses

A focus narrows a run to one feature and is its whole mission. Its header names the personas it is written for, and its
body comes under a `## FOCUS: <feature>` heading. Write it from what the product and its guide say about the feature,
never from its code: the user's goal and where to start.

```markdown
+++
personas = ["newcomer"]
+++

## FOCUS: invoice search

You have sent your first invoices and want to find one of them again: you remember the client's name and roughly what you
billed them. Send a few to two or three clients first, then start from the list of invoices.
```

`--focus` takes one of two things:

- **a name**, such as `--focus search`, for the project's own `.fandian/focus/search.md`;
- **a path ending in `.md`**, such as `--focus /tmp/search.md`, for a file anywhere in the same format.

Either way the file's name without `.md` names the focus, in the `focus:search` label and the run directory. It takes 1
to 44 lowercase letters, digits and hyphens.

## Running it

```
fand run ~/projects/example newcomer --check
fand run ~/projects/example newcomer --focus search --charter
fand run https://github.com/owner/example newcomer
fand run ~/projects/example newcomer --local --json
```

The last is a local run: it uses no GitHub and prints the findings as JSON ([README.md](../README.md#local-runs)). Any
other run files them, so the repository named by `repo` needs a GitHub token in fandian's `.env`, under
`FANDIAN_GITHUB_TOKEN_<OWNER>_<REPO>`: the repository in upper case with every other character `_`.

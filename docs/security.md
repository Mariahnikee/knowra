# Security review

A review of Knowra before it went online, in December 2026. It covers what the code does to
protect users, how each control was checked, and the risks that remain. Severities are Low, Medium or
High.

## What is protected, and how

| Risk | Control | How it was checked |
|---|---|---|
| One user reads another's documents | The owner's ID is required by every repository function and filtered in SQL. Composite foreign keys stop a row from pointing at another user's knowledge base. Someone else's item returns the same 404 as a missing one | Integration tests for every route. In the evaluation, a second account's planted document was never returned in 132 searches |
| Guessed or stolen passwords | Argon2id hashing. 5 failed logins per account and 30 per address in 15 minutes. Unknown emails take as long to reject as wrong passwords | Integration tests, including parallel guesses |
| Stolen sessions | Random 256-bit tokens in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Only a hash is stored. Logging out or changing the password ends sessions at once | Integration tests |
| Cross-site requests | `SameSite` cookie, plus a check of `Sec-Fetch-Site` or `Origin` on every change | Integration tests |
| Instructions hidden in documents | Passages are sent as JSON data under fixed instructions that say not to obey them. The model is given no tools. Every quote is checked word for word against the passage | Evaluation: the planted "99 days" instruction was never repeated (0 of 6 related questions) |
| Made-up citations | The server finds each quote in its passage and shows the document's own text. Claims without a real quote are dropped | Unit tests, and 0 rejected or misplaced quotes in the evaluation |
| Hostile uploads | Type detected from content, size limit while reading, files stored under random names, extraction in a separate process with no secrets, a time limit and a memory limit. Downloads are always served as plain bytes with `Content-Security-Policy: sandbox` | Unit and integration tests, including a ZIP bomb and an encrypted PDF |
| Script injection in the website | React escapes all text. No raw HTML is used anywhere. The site's Content Security Policy allows only its own scripts | Code search for `innerHTML`; headers in `netlify.toml` and `docker/nginx.conf` |
| SQL injection | All queries go through SQLAlchemy with bound parameters. Text search escapes `%` and `_` | Code search for formatted SQL found none |
| API keys and passwords leaking | Kept in environment variables, never in the repository. Logs hold fixed messages, never keys or document text. API docs are off in production | Every commit was scanned for the real key values before pushing. No secret files are tracked |
| Running up the AI bill or quota | Limits for each user, and shared daily limits for a public demo | Integration tests |
| Vulnerable dependencies | Locked versions (`uv.lock`, `package-lock.json`) | `npm audit`: 0 known vulnerabilities in December 2026. Python packages were not audited with a tool |

## Known risks

**Medium: visitor addresses can be faked by going around Netlify.** Behind Netlify, the API reads the
visitor's address from the `x-nf-client-connection-ip` header. Someone who sends requests straight
to the Render address can write any value in that header, and so escape the limits that are counted
for each address: failed logins across accounts, and new accounts an hour. Limits for each account
are not affected, nor are the shared daily limits, which still cap the total number of new accounts
and questions. A fix would be to have Netlify sign its requests and the API check the signature
(Netlify's signed proxy redirects), or to put both behind one host.

**Medium: documents are sent to Google on its free plan.** Google may review content sent to the free
Gemini API. The website and README say to upload sample documents only, but cannot stop anyone. A
paid plan, or a self-hosted model, would be needed for real business documents.

**Low: a sleeping database delays the first login.** Neon's free database can take a few seconds to
wake, on top of Render's minute. The connection timeout is raised to 15 seconds for this.

**Low: the model can still misread a real quote.** The server proves that a quote exists, not that the
claim follows from it. A second model found no unsupported claims in the evaluation, but on a small,
clean test. The page puts each quote beside its claim so readers can check.

**Low: no email verification or password reset.** Accounts are not confirmed by email, and a forgotten
password cannot be recovered. For a demo this is acceptable. Both would be needed for real users.

**Low: Python dependencies were not scanned for known vulnerabilities.** Running `pip-audit` or
enabling GitHub's Dependabot alerts would cover this.

## Settings to keep

- `ENVIRONMENT=production`, which turns on the `Secure` cookie and turns off the API docs.
- Shared daily limits on any public installation.
- `CLIENT_IP_HEADER` only when every request passes through the proxy that sets it.

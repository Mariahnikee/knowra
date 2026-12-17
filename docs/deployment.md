# Deployment

Two ways to run Knowra: Docker Compose on your own machine or server, or free hosting on three
services. Both run the same code.

## Free hosting

```text
Browser ──► Netlify (website) ──/api──► Render (API + worker thread) ──► Neon (PostgreSQL + pgvector)
                                                 │
                                                 └──► Google Gemini (search and answers)
```

| Service | What it runs | Free plan, as checked in December 2026 |
|---|---|---|
| Netlify | The website, and a proxy for `/api` | 300 credits a month, about 15 per deploy. Proxied requests time out after 26 seconds |
| Render | The API, with the worker in a thread | 512 MB memory, 0.1 CPU. Sleeps after 15 minutes without visitors and takes about a minute to wake. Its disk is wiped on every restart |
| Neon | PostgreSQL 18 with pgvector | 1 GB storage. Sleeps after 5 minutes and wakes in a few seconds |
| Gemini | Embeddings and answers | Free daily limits. Google may review what is sent, so use sample documents only |

Free plans change. Check each service's pricing page before relying on these figures.

### What is different from Docker

The settings in [`render.yaml`](../render.yaml) adapt Knowra to the free plans:

- **Uploads are stored in PostgreSQL** (`STORAGE_BACKEND=database`), because Render's disk does not
  last. The 5 MB upload limit keeps this well inside Neon's 1 GB.
- **The worker runs inside the API** (`RUN_WORKER_IN_API=true`), because Render has no free worker.
  It only runs while the API is awake, so a document uploaded just before Render sleeps finishes on
  the next visit. Its job lease makes that safe.
- **Answers must finish within Netlify's 26 seconds.** The API gives up on Gemini after 8 seconds for a
  search and 15 for an answer, and says so itself. A follow-up question makes two searches, so in the
  rare worst case Netlify can still time out first.
- **The website waits for a sleeping API.** While Render starts, requests fail with a gateway error.
  The website shows "Starting the server" and tries again every 3 seconds for about 75 seconds.
- **Memory.** About 105 MB for the loaded API, at most 2 password checks at once (64 MiB each), and
  at most 450 MB of address space for the process that reads one file.
- **Shared daily limits** keep a public demo inside Gemini's free allowance: 200 questions, 300
  searches and 30 new accounts a day across everyone, and 30 questions a day for each user. When a
  shared limit is reached, Knowra says so and asks people to come back tomorrow.
- **Visitor addresses** come from the `x-nf-client-connection-ip` header that Netlify adds, since
  every request to Render arrives from Netlify. See the limits of this in
  [security.md](security.md#known-risks).

### Steps

You need a GitHub account with the Knowra repository, and a Gemini API key from
[Google AI Studio](https://aistudio.google.com/api-keys). Sign up to each service with GitHub. None of
them asks for a card on the free plan.

**1. Database on Neon**

1. Create a project. Pick the region closest to Render's (for example US East for Render's Virginia,
   or Frankfurt for both).
2. Open the connection details, choose the direct connection rather than the pooled one, and copy
   the connection string.
3. Change its start from `postgresql://` to `postgresql+psycopg://`. Keep `?sslmode=require` at
   the end. This is your `DATABASE_URL`. Keep it private: it contains the password.

The API creates the tables and enables pgvector itself when it starts.

**2. API on Render**

1. Choose **New → Blueprint** and select the Knowra repository. Render reads `render.yaml`.
2. Paste `DATABASE_URL` and `GEMINI_API_KEY` when asked. They are stored by Render, not in the
   repository.
3. Apply, and wait for the first deploy (several minutes: it builds the Docker image).
4. Open `https://<your service>.onrender.com/api/health/ready` (this project's is `knowra-api-gaqm.onrender.com`). It should show `"status":"ready"`.

Render adds a few letters to the address when the name is already taken, as it did here. Put the
address Render shows in [`netlify.toml`](../netlify.toml), and push the change before setting up Netlify.

**3. Website on Netlify**

1. Import a new project from Git, and select the Knowra repository.
2. Netlify reads `netlify.toml`, so leave the build settings as they are, and deploy.
3. In the project settings, change the project name: the site becomes `https://<name>.netlify.app`.

**4. Check it**

Open the site, wait for the server to start, create an account, upload a sample document and ask a
question. In Render's **Logs**, a line `Document ready` shows that the worker thread is running.

If the visitor address header does not arrive, every visitor appears to come from Netlify and they
share one set of limits: ten new accounts an hour for everyone. The integration tests cover reading
the header. If many people see "Too many attempts" at once, check that Netlify still sends
`x-nf-client-connection-ip`.

### Updating

- **Render** deploys only when you press **Manual Deploy** (`autoDeploy: false`), so a push that
  only changes documentation does not restart the API.
- **Netlify** builds on every push to `main`. Each build uses about 15 of the 300 monthly credits.
  To save credits, stop automatic builds in Netlify's build settings and deploy by hand.
- **Migrations** run each time the API starts, before it accepts requests.

### Backups

Neon keeps a short history on the free plan. For a copy of your own, from a machine with PostgreSQL
installed:

```sh
pg_dump "postgresql://…your Neon connection string…" --format=custom --file=knowra.dump
```

Use the string as Neon gives it, starting with `postgresql://`.

### Troubleshooting

| Symptom | Likely cause |
|---|---|
| Health check shows `database` not ready | Wrong `DATABASE_URL`, or `postgresql://` not changed to `postgresql+psycopg://` |
| Every document fails at "indexing" | `GEMINI_API_KEY` missing or wrong, or Gemini's daily limit reached |
| Documents fail as "unreadable" on Render only | Reading the file needed more memory: raise `EXTRACTION_MEMORY_MB`, staying below 512 |
| The website shows "Starting the server" for over a minute | Render is still deploying, or the service has stopped. Check Render's dashboard |
| "Knowra has used up its AI allowance for today" | A shared daily limit, or Gemini's own. It resets at midnight Pacific time for Gemini, and after 24 hours for Knowra's |

## Docker Compose

The [README](../README.md#run-with-docker) has the commands. Compose runs the database, a migration
step, the API, a separate worker and nginx, with uploads on a volume. Put it behind HTTPS before
exposing it: set `ENVIRONMENT=production` and let a reverse proxy such as Caddy handle certificates.

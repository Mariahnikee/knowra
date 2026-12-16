# Search

```text
Question ─► check access ─► check limits ─► embed ─► compare with pgvector ─► ranked passages
```

`POST /api/knowledge-bases/{id}/search`

| Field | Meaning |
|---|---|
| `query` | Up to 1,000 characters |
| `limit` | 1 to 20 passages, 8 by default |
| `document_ids`, `file_types` | Optional filters |

## Choices

**Embedding model: `gemini-embedding-2`.** Google offers it free of charge, which suits a project
with no budget. It accepts an instruction that tells questions and documents apart, and Knowra uses
the wording Google documents. Vectors are shortened to 1,536 dimensions to fit pgvector's index
types. In the benchmark Google publishes, that scores about the same as 2,048.

**OpenAI is optional.** Set `EMBEDDING_PROVIDER=openai` to use `text-embedding-3-small`, which is
paid. Answers still use Gemini. Its vectors have the same size, so no migration is needed. To add another service, implement
`EmbeddingProvider` and choose it in `app/embeddings/factory.py`.

**File names and headings are embedded with each passage.** "Sixteen weeks at full pay" says nothing
about parental leave unless the title does. The stored passage is unchanged, so quotes stay exact.

**Exact search.** Every passage in the knowledge base is compared by cosine distance. An approximate
index such as HNSW is faster on very large collections, but it applies filters after picking
candidates and can miss results. Add one if measurements show that search is too slow.

**Minimum similarity: 0.55 for Gemini.** Vector search always returns its nearest passages, even for
an unrelated question, so weak matches are dropped. Every model has its own scale, so each provider
sets its own default. In a trial of 11 questions on four short documents, the right passage scored
0.64 to 0.77, and the best unrelated one 0.50 to 0.57. The cut-off is set low on purpose: a weak
passage that gets through can still be judged by the answer model, but a missing one cannot. In the
[evaluation](evaluation.md) it kept every evidence passage but stopped only 1 of 9 unanswerable
questions: near misses scored as high as real matches (up to 0.72), so declining them is the answer
model's job.

**Room for hybrid search.** Callers depend on the `Retriever` interface. A hybrid version would merge
these results with PostgreSQL full-text search, which is better at exact codes and names.

## Access

`SearchRequest` requires an owner and a knowledge base, and both are conditions in the SQL itself.
Passages are never fetched first and filtered later.

## Cost and privacy

- Each user can make 30 searches a minute and 500 a day. The limits are configurable.
- Document passages and questions are sent to the embedding service.
- **On Gemini's free tier, Google may use that content to improve its products, and people may
  review it.** Google says not to submit personal or confidential information. Use sample documents,
  or a paid plan, where Google does not use content this way.
- Google's terms also require a paid plan to offer an app to users in the European Economic Area,
  Switzerland or the United Kingdom.
- Questions are not logged. Neither is the service's own error text, because it can repeat part of
  the request or the API key.

## Free tier limits

Google limits requests and tokens for each minute, and requests for each day. The numbers depend on
the account and are shown in Google AI Studio. Passages are sent in small batches, and the worker
waits when told to. A very long document can still exceed the limits and fail. Searches never wait:
they report that search is unavailable.

## Changing the model

Vectors from different models cannot be compared, so search ignores documents indexed with another
model. Change `EMBEDDING_PROVIDER` or `EMBEDDING_MODEL`, restart the API and the worker, then run:

```sh
uv run python -m app.ingestion.reindex
```

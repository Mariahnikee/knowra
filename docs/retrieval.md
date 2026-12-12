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

**Embedding model: `text-embedding-3-small`.** It is OpenAI's low-cost embedding model and its 1,536
dimensions fit pgvector's index types. `text-embedding-3-large` also works, shortened to 1,536
dimensions. The evaluation stage will show whether it is worth its higher price.

**File names and headings are embedded with each passage.** "Sixteen weeks at full pay" says nothing
about parental leave unless the title does. The stored passage is unchanged, so quotes stay exact.

**Exact search.** Every passage in the knowledge base is compared by cosine distance. An approximate
index such as HNSW is faster on very large collections, but it applies filters after picking
candidates and can miss results. Add one if measurements show that search is too slow.

**Minimum similarity: 0.2.** Vector search always returns its nearest passages, even for an unrelated
question, so weak matches are dropped. The value is a cautious starting point that has not been
tuned yet.

**Room for hybrid search.** Callers depend on the `Retriever` interface. A hybrid version would merge
these results with PostgreSQL full-text search, which is better at exact codes and names.

## Access

`SearchRequest` requires an owner and a knowledge base, and both are conditions in the SQL itself.
Passages are never fetched first and filtered later.

## Cost and privacy

- Each user can make 30 searches a minute and 500 a day. The limits are configurable.
- Document passages and questions are sent to OpenAI to be embedded.
- Questions are not logged. OpenAI's error text is not logged either, because it can contain part of
  the API key.

## Changing the model

Vectors from different models cannot be compared, so search ignores documents indexed with another
model. Change `EMBEDDING_MODEL`, restart the API and the worker, then run:

```sh
uv run python -m app.ingestion.reindex
```

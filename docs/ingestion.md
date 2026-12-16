# Document ingestion

```text
Upload ─► validate ─► store file + queue job ─► worker: extract ─► clean ─► chunk ─► embed ─► save
```

## Upload

The API checks the login and the knowledge base before it reads the file. It then checks that:

- the extension is PDF, DOCX or TXT, and the first bytes match it;
- the file is not empty and is at most 20 MB (`MAX_UPLOAD_BYTES`);
- the same content is not already in that knowledge base, using a SHA-256 hash.

Files are stored under random names. The user's file name is cleaned and used only for display.

## Extraction

| Type | Library | Location kept |
|---|---|---|
| PDF | PDFium (`pypdfium2`) | Page number |
| DOCX | `python-docx` | Heading. Word files do not store reliable page numbers |
| TXT | UTF-8, or UTF-16 with a byte order mark | Position in the text |

Uploaded files are untrusted, so each one is read in a separate process with a time limit, a 1 GB
memory limit (on Linux) and no access to secrets in the environment. DOCX files are also checked for
zip bombs first.

To add a type, write an extractor and register it in `app/ingestion/extractors/__init__.py` and
`FileType`, then add its content check in `app/documents/uploads.py`.

**Not read:** scanned pages (there is no OCR), and headers, footers, footnotes and text boxes in Word
files. A PDF's text order is the order stored in the file, so complex layouts and tables can come
out jumbled.

## Clean-up

Clean-up removes invisible characters, joins words split by a hyphen at the end of a line, and
tidies spacing. It avoids Unicode's broader "compatibility" conversion because that changes meaning:
it would turn 10² into 102.

## Chunking

Whole sentences are packed into chunks of up to 500 tokens (`CHUNK_SIZE_TOKENS`). Each chunk starts
by repeating up to 75 tokens of the one before (`CHUNK_OVERLAP_TOKENS`).

- **Why sentences:** cutting at a fixed length splits statements in half, which harms both search and
  citations. Only a sentence longer than a whole chunk is cut.
- **Why 500 tokens:** large enough to hold a complete policy clause and its conditions, yet small
  enough that one embedding still describes one topic. The [evaluation](evaluation.md) compared 100,
  200 and 500 tokens and found no meaningful difference on its small set, so 500 stayed.
- **Why overlap:** a sentence such as "This does not apply to contractors" needs its neighbour.
- **Why headings matter:** in DOCX files, a chunk ends early at a heading once it is half full.

A chunk may cross a page break. Its exact position is stored, so a quote can still be traced to the
right page.

## Queue and failures

A worker leases a job for 10 minutes. If the worker dies, another takes over when the lease ends.
Results are saved only while the lease is held, so a late worker cannot overwrite newer results.

All times in the queue come from the database clock, so workers whose own clocks differ still agree.

- **Problems with the file**, such as a password or no text, fail at once with a clear reason.
- **Indexing problems**: an outage is retried. If Gemini's limit for each minute is reached, the
  worker pauses and continues, for up to five minutes a document. A missing or refused API key, or a
  used-up daily limit or credit, fails at once because waiting would not help.
- **Unexpected errors** are tried three times, with a growing delay, and then reported.

Users can start a failed document again. Document text is never written to the logs.

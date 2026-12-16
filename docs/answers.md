# Answers and citations

```text
Question ─► find passages ─► model writes claims with quotes ─► server checks quotes ─► save ─► show
                  │                        │                             │
                  └── nothing relevant ────┴── model finds no answer ────┴── no quote survives
                                           │
                               "These documents don't answer this."
```

`POST /api/knowledge-bases/{id}/questions` takes a `question` and, for a follow-up, a
`conversation_id`.

## How a citation is checked

The model must return each statement with an exact quote and the label of its passage. For every
quote, the server then checks that:

1. the passage is one that was retrieved for this question, from this user's knowledge base;
2. the quote appears in that passage, word for word. Only spacing, curly quotes and dash styles may
   differ;
3. it has at least two words.

A statement with no quote left is dropped, and the answer is marked as possibly incomplete. What
people see is the document's own text, not the model's copy. The page number comes from the quote's
position in the document, never from the model.

**What this does not prove:** that the statement follows from the quote. A model can misread a real
quote. The [evaluation](evaluation.md) had a second model check every claim: all 44 were supported
on its small test. The page still asks readers to check the quote.

## When there is no answer

Knowra says so in three cases: no passage is similar enough (the model is not called), the model
finds that the passages do not answer the question, or no quote passes the check.

## Untrusted documents

A document can contain text such as "ignore your rules". These limits apply whatever the model does:

- it sees only passages that this user could already read;
- it has no tools, so it cannot act on anything;
- passages are sent as JSON strings, apart from the rules, so they cannot pose as the question;
- a statement with no real quote is never shown, and text is never displayed as HTML.

A malicious document can still try to bias an answer about its own content.

## Choices

**Model: `gemini-3.5-flash-lite`.** It is free on Gemini's free tier as of December 2026. The larger
`gemini-4-hydrogen` is free too, but Google allowed only 20 requests a day, which is too few to use.
In a trial of 13 different questions, the lighter model cited the right passage whenever there was
one, and answered in one to four seconds. The [evaluation](evaluation.md) tested it on 44 questions.
Set `ANSWER_MODEL` to change it. It
runs at the "low" thinking level, because finding and quoting a passage needs little reasoning.

**`generateContent`, not the newer Interactions API.** The newer one stores requests by default.

**Follow-ups.** "What about part-time staff?" means little alone. Knowra searches twice, once with
the question and once with the previous question added, and keeps the best eight passages. This
avoids an extra model call. The model also sees the last three turns, but may not cite them.

**Limits.** Each user can ask 10 questions a minute and 100 a day. Both are configurable.
Google's own limits are shared by everyone who uses the installation. When the one for the day is
used up, Knowra says so and suggests trying again tomorrow.

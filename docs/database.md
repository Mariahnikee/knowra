# Database schema

PostgreSQL 18 with pgvector. The schema changes only through the migrations in
`backend/migrations/versions`, and a test fails if the models and migrations disagree.

```mermaid
erDiagram
    users ||--o{ user_sessions : "has"
    users ||--o{ knowledge_bases : "owns"
    users ||--o{ usage_events : "is limited by"
    knowledge_bases ||--o{ documents : "contains"
    knowledge_bases ||--o{ conversations : "is asked in"
    conversations ||--o{ turns : "has"
    turns ||--o{ answer_claims : "is answered by"
    answer_claims ||--o{ answer_citations : "is supported by"
    documents ||--o{ answer_citations : "is quoted in"
    documents ||--o{ document_sections : "has text in"
    documents ||--o{ chunks : "is split into"
    documents ||--o| ingestion_jobs : "waits in"

    users {
        uuid id PK
        varchar email UK "stored in lower case"
        varchar name
        varchar password_hash "Argon2id"
        timestamptz created_at
    }
    user_sessions {
        uuid id PK
        uuid user_id FK
        bytea token_hash UK "SHA-256 of the cookie value"
        timestamptz created_at
        timestamptz expires_at
    }
    knowledge_bases {
        uuid id PK
        uuid owner_id FK
        varchar name "unique for each owner, ignoring case"
        varchar description
        timestamptz created_at
        timestamptz updated_at
    }
    documents {
        uuid id PK
        uuid knowledge_base_id FK
        uuid owner_id FK
        varchar filename "for display only"
        varchar file_type
        bigint size_bytes
        bytea sha256 "unique in a knowledge base"
        varchar storage_key UK "random file name on disk"
        varchar status "queued, processing, ready or failed"
        varchar failure_code
        int page_count
        int chunk_count
        varchar embedding_model "model that made the vectors"
        timestamptz created_at
        timestamptz processed_at
    }
    document_sections {
        uuid document_id PK, FK
        int position PK
        int start_offset
        int page "PDF only"
        varchar heading "DOCX only"
        text text
    }
    chunks {
        uuid id PK
        uuid document_id FK
        uuid knowledge_base_id FK
        uuid owner_id FK
        int position
        int start_offset
        int end_offset
        int page_start
        int page_end
        varchar heading
        int token_count
        text text
        vector embedding "1,536 dimensions"
    }
    conversations {
        uuid id PK
        uuid knowledge_base_id FK
        uuid owner_id FK
        varchar title "the first question"
        timestamptz created_at
        timestamptz updated_at
    }
    turns {
        uuid id PK
        uuid conversation_id FK
        int position
        text question
        bool complete
        varchar model
        timestamptz created_at
    }
    answer_claims {
        uuid id PK
        uuid turn_id FK
        int position
        text text
    }
    answer_citations {
        uuid id PK
        uuid claim_id FK
        uuid document_id FK
        int position
        text quote "copied from the document"
        int passage_position
        int page
        varchar heading
    }
    usage_events {
        bigint id PK
        uuid user_id FK
        varchar kind
        timestamptz created_at
    }
    ingestion_jobs {
        uuid document_id PK, FK
        int attempts
        timestamptz available_at "or when the lease ends"
        uuid lease_id
    }
    auth_attempts {
        bigint id PK
        varchar kind "login or signup"
        varchar client "address, or /64 range for IPv6"
        varchar email
        timestamptz created_at
    }
    stored_files {
        varchar key PK "documents.storage_key"
        bytea data
        timestamptz created_at
    }
```

- Deleting a user deletes their sessions and knowledge bases. Deleting a knowledge base deletes its
  documents and passages. The API also removes the stored files.
- Deleting a document deletes its quotes from saved answers. The statements stay in the history, shown
  without a source.
- A turn without claims means that no answer was found.
- `documents` and `chunks` repeat `owner_id` so that searches can filter by owner in one table.
  Composite foreign keys make the database refuse a row whose owner differs from its parent's.
- Offsets count characters in the document's full text, which is its sections joined by a blank
  line. Each chunk's text is exactly that range, so any quote can be traced to its page.
- `auth_attempts` has no link to `users`, because attempts can name accounts that do not exist. Rows
  older than an hour are removed as new attempts arrive.
- `stored_files` holds uploaded files only when `STORAGE_BACKEND=database`, for hosts without a
  lasting disk. Like a file on disk, a row is linked to its document by key alone and is removed by
  the API after the document is deleted.

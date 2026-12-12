# Database schema

PostgreSQL 18 with pgvector. The schema changes only through the migrations in
`backend/migrations/versions`, and a test fails if the models and migrations disagree.

```mermaid
erDiagram
    users ||--o{ user_sessions : "has"
    users ||--o{ knowledge_bases : "owns"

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
    auth_attempts {
        bigint id PK
        varchar kind "login or signup"
        varchar client "address, or /64 range for IPv6"
        varchar email
        timestamptz created_at
    }
```

- Deleting a user deletes their sessions and knowledge bases.
- `auth_attempts` has no link to `users`, because attempts can name accounts that do not exist. Rows
  older than an hour are removed as new attempts arrive.

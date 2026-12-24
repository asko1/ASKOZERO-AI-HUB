# Chat history SQLite storage

Chat history is stored under the active ASKOZERO data root at
`chats/history.sqlite3`. The Tauri command boundary continues to expose the
existing `{ threads, activeId }` payload, so the React chat model does not need
to know the database layout.

## Schema version 1

- `chats`: one row per conversation, including stable order, title, update
  timestamp, summary and a JSON payload for unknown/future thread fields.
- `messages`: one row per message, linked to `chats` with `ON DELETE CASCADE`,
  ordered within the conversation. The original message JSON is retained in
  `payload_json` so fields added by future UI versions are not discarded.
- `app_metadata`: schema-adjacent application values including the active chat
  ID and one-time legacy-import marker.

SQLite uses foreign keys, WAL, `synchronous=FULL`, a bounded busy timeout and
transactional replacement of the current history snapshot. Invalid or
oversized history is rejected before the transaction commits; the previous
committed chat state remains intact.

## One-time migration

On the first load, ASKOZERO reads the legacy `chats/history.json`, falling back
to `history.json.bak` according to the existing recovery rules. It writes the
result to SQLite and commits the import marker only after the data is safely
stored. The old JSON and backup files are deliberately retained. This makes
rollback/recovery possible and prevents a migration from deleting the only
remaining copy of a user's conversations.

The WebView localStorage migration remains a separate fallback: when the
SQLite/legacy store is empty and the existing browser chat store contains
threads, the UI saves that snapshot through the same SQLite Tauri command.

# Schema versioning & migrations

- The SQLite schema is versioned via `PRAGMA user_version`. `SCHEMA_VERSION` lives in
  `src/spheres/db.py` (currently **2**).
- **Fresh** databases get the current schema directly and `user_version = SCHEMA_VERSION`.
- **Existing** databases are upgraded by `_run_migrations`, which walks from the stored
  `user_version` up to `SCHEMA_VERSION`, applying `MIGRATIONS[target_version](conn)`.
- v1 → v2 added the `task` issue type. SQLite cannot `ALTER` a `CHECK` constraint, so the
  migration **rebuilds the `issues` table** (create `issues_new`, copy, drop, rename).
  Foreign keys are turned **OFF around the rebuild** so `deps`/`comments` rows survive the
  `DROP` without cascading.
- Any change to a `CHECK` constraint or column set requires a new migration + bumping
  `SCHEMA_VERSION`. Simple additive table/`CREATE TABLE IF NOT EXISTS` changes need not.
- `sp move` (reparent) re-mints an issue's id and its subtree, so it also toggles
  `foreign_keys = OFF` around the id rewrites for the same reason.

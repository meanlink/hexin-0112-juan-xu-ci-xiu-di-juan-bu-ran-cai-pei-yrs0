# JSON transport

A client posts a JSON object with `role` and `password` to `/session`. Send the returned token as `Authorization: Bearer <token>`. `GET /commands` lists operations permitted for this role. `POST /commands/{operation}` accepts a JSON object. All successful responses contain JSON.

Supply an `Idempotency-Key` for a mutation that may be retried. The same operation, role and body return the stored result. Reusing the key with a different body returns 409. An operation that fails rolls back its mutation and its reply record.

`cut-panels` is replay-safe by the order's `reservation` as well: two operators signing the same reservation concurrently, or a retry after a lost receipt (with or without the same `Idempotency-Key`), returns the original cut receipt (`bolt` and actual `metres`) and deducts the segment exactly once. The inspection dispatch commands (`dispatch-inspection` and its aliases) are idempotent by vat natural key: two workshops submitting the same retest concurrently, or a retried dispatch receipt, all read back the same assigned original cutting order from `inspection-by-vat`; the key cache is an additional replay layer. Read-only candidate and lookup commands always recompute against current revisions and colour controls, so their keys are not cached.

`GET /health` checks the database connection without requiring a session. Request bodies are limited to 256 KiB. Keep session responses out of logs.

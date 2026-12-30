# The playground server tests ask a stopped server whether it closed

- **Date:** 2026-12-15
- **Type:** process
- **Scope:** `tests`
- **PR:** [#399](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/399)

[中文版](2026-12-15-playground-stop-test.zh.md)

## What changed

- `test_start_serves_the_saved_table_and_stop_closes_it` and `test_restart_applies_the_saved_table` in `src_py/tests/test_playground_server.py` stopped sending a request to the stopped server's port and expecting `urllib.error.URLError`. Under `pytest -n 16` a test in another worker could listen on the freed port by then, and the request ended in a `ConnectionResetError`, which failed the test. They asserted from the server itself instead: its `mmsp-server` accept-loop thread ended and its listening socket was closed.
- `start serves the saved table and stop closes it` and `restart applies the saved table` in `src_ts/tests/playground-server.test.ts` likewise checked that the server the start created emitted `close` and no longer listened, in place of a `fetch` to its port expected to reject.

# Playground 服务端测试改为询问已停止的服务器是否已关闭

- **Date:** 2026-12-15
- **Type:** process
- **Scope:** `tests`
- **PR:** [#399](https://github.com/Prism-Shadow/model-message-stream-protocol/pull/399)

[English](2026-12-15-playground-stop-test.md)

## 变更内容

- `src_py/tests/test_playground_server.py` 中的 `test_start_serves_the_saved_table_and_stop_closes_it` 与 `test_restart_applies_the_saved_table` 不再向已停止服务器的端口发送请求并期望 `urllib.error.URLError`。在 `pytest -n 16` 下，另一个 worker 中的测试此时可能已在空出的端口上监听，请求以 `ConnectionResetError` 结束，测试随之失败。两个测试改为由服务器自身断言：其 `mmsp-server` 接收循环线程已结束，监听 socket 已关闭。
- `src_ts/tests/playground-server.test.ts` 中的 `start serves the saved table and stop closes it` 与 `restart applies the saved table` 同样改为检查启动时创建的服务器已触发 `close` 且不再监听，取代原先向其端口发送并期望被拒绝的 `fetch`。

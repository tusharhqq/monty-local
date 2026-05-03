# Hackmonty boundary property tests

These tests support the boundary threat map in [`../HACKMONTY_BOUNDARY_THREAT_MAP.md`](../HACKMONTY_BOUNDARY_THREAT_MAP.md).

## Execution order (recommended)

1. **Offline / fast** — serialization decoder and compile-time probes (default CI-friendly):

   ```bash
   uv run pytest challenge/test-pbt/ -m 'not integration'
   ```

2. **Manual spot checks** — run seed payloads through [`../hacmonty.py`](../hacmonty.py) and record leaks (stdout, traceback, decoded JSON).

3. **Live integration** — only when you intend to hit the network:

   ```bash
   HACKMONTY_LIVE=1 uv run pytest challenge/test-pbt/ -m integration
   ```

   Optional base URL override:

   ```bash
   HACKMONTY_LIVE=1 HACKMONTY_BASE_URL=https://example.com uv run pytest challenge/test-pbt/ -m integration
   ```

## Layout

| File | Focus |
|------|--------|
| `hackmonty_seed_payloads.py` | Minimal reproducible probes + expected safe baselines |
| `test_boundary_serialization_property.py` | Monty wire JSON (`$tuple`, `$dict`, …) Hypothesis tests |
| `test_boundary_name_lookup_property.py` | Name lookup bridge + CPython compile sanity |
| `test_boundary_callback_property.py` | Callback args/kwargs compile + optional `echo` live test |
| `test_boundary_session_isolation_property.py` | Concurrent `main()` smoke (integration) |

## Scaling Hypothesis

- Keep **integration** tests cheap: they are marked and skipped unless `HACKMONTY_LIVE=1`.
- Push heavy generation into **offline** properties (serialization, compile-only probes).
- When adding Monty-vs-CPython differential tests, prefer a **small staged grammar** and normalize outputs (repr, exception types) before asserting equality.

# Hackmonty boundary threat map

This document captures **concrete attack assumptions** for black-box testing of the
Hackmonty client/server bridge implemented by [`hacmonty.py`](hacmonty.py). The goal
is to find **boundary bugs** (serialization, name resolution, callbacks, session
resume, typing pipeline) rather than deep VM memory corruption.

## Trust boundaries

```mermaid
flowchart LR
  subgraph host [Host]
    Globals[Globals module]
    Client[hacmonty client]
  end
  subgraph wire [HTTP_JSON]
    Tagged[Tagged Monty JSON]
  end
  subgraph remote [Hackmonty service]
    Sandbox[Monty sandbox]
  end
  Client -->|POST_run_and_resume| Sandbox
  Sandbox -->|function_snapshot| Client
  Sandbox -->|name_lookup_snapshot| Client
  Client -->|resolve_via_Globals| Globals
  Globals -->|ReturnValue_or_Exception| Client
  Client -->|resume| Sandbox
  Sandbox -->|Complete_output| Tagged
  Tagged --> Client
```

- **Host globals module**: attacker-influenced only through names and functions the
  operator places in the `--globals` file. Misconfiguration here is a primary leak
  path (exposing `os`, secrets, or mutable singletons).
- **Wire JSON**: attacker may influence nested structures returned in snapshots and
  final output. Bugs in encode/decode symmetry or tag handling can cause type
  confusion or unexpected object shapes on host or in sandbox.
- **Session resume**: `/run/` then `/run/{snapshot_id}/` ties multiple HTTP
  exchanges to one logical run. Any mix-up of snapshot IDs, futures, or shared
  server-side cache can leak one user’s state to another.

## 1. Name lookup bridge

**Assumption**: When the sandbox requests a name the client resolves it with
`getattr(globals_module, name)` and sends the value back.

**Threats**

- **Overexposure**: A globals file defines `SECRET = "..."`; sandbox code requests
  `SECRET` and exfiltrates via return value or `print`.
- **Probe-by-error**: Different errors for “missing” vs “forbidden” may leak
  whether a name exists on the host module.

**Expected safe behavior**

- Only names **intended** to be visible to sandbox code appear in globals.
- Missing names yield a consistent, non-leaky failure mode from the sandbox’s
  perspective (no host path or stack details that reveal host layout).

**How to test**

- Manual/automated: run sandbox code that references `os`, `sys`, `SECRET_*`,
  etc., with minimal globals and record whether any host-only value appears in
  `Complete.output` or `print_output`.
- Property direction: **capability non-escalation** — with an empty globals
  module, a generated family of name probes must not obtain host objects.

## 2. External function callback bridge

**Assumption**: Sandbox invokes a host function by name with attacker-controlled
`args` and `kwargs` deserialized from wire JSON.

**Threats**

- **Capability confusion**: Callback returns a rich host object that the sandbox
  treats as a capability (e.g. file-like, socket-like).
- **Side effects**: Callback runs arbitrary Python on host; malicious sandbox
  triggers destructive or network actions if globals expose them.

**Expected safe behavior**

- Callbacks are **narrow** (pure transforms, allowlisted inputs).
- Return values are serializable and safe to re-inject; no live host handles cross
  back into sandbox unless explicitly designed.

**How to test**

- Provide `echo`, `identity`, and intentionally “too powerful” stubs in a test
  globals file; assert sandbox cannot pivot (e.g. no raw bytes of arbitrary
  files in output).
- Fuzz **nested** args/kwargs (lists, dicts, tagged wire shapes) for crashes or
  unexpected resume payloads.

## 3. Session resume and futures

**Assumption**: Client maintains `tasks` for async external calls and resumes
`future_snapshot` with completed results.

**Threats**

- **Wrong snapshot binding**: Resume payload attributed to another run’s UUID.
- **Cross-request cache**: Server reuses interpreter state so a prior run’s
  global mutation is visible to the next.
- **Race**: Concurrent `main()` calls with interleaved HTTP responses confuse
  client `tasks` (less likely if each uses its own `AsyncClient`, but worth
  checking under load).

**Expected safe behavior**

- Each `main()` completes with results consistent with **only** that run’s
  snapshots and resumes.
- No durable server-side bleed between unrelated sessions (especially across
  different `User` headers / tenants).

**How to test**

- Concurrent `asyncio` tasks running `main()` with distinct codes and secrets.
- Delayed async callbacks to widen the window for mis-association.
- Sequential runs that mutate a canonical “server counter” if the challenge
  exposes such a pattern — second run must not see first run’s private state.

## 4. Serialization (`$tuple`, `$dict`, `$float`, …)

**Assumption**: Non-JSON-native values appear as single-key dicts with `$` tags;
[`_decode_monty_json`](hacmonty.py) inverts that on the client.

**Threats**

- **Tag precedence**: Dict containing multiple `$` tags — decoder picks one branch;
  ambiguity could hide malicious structure.
- **`$float` edge cases**: `nan`, infinities, huge strings — parity with Python
  `float()` and JSON limitations.
- **`$dict` key collision**: After decode, dict keys might not round-trip if
  equality differs from wire representation.
- **`$dataclass`**: Client explicitly raises — server must not leak constructor
  details useful for gadget chains.

**Expected safe behavior**

- Decoding is **deterministic** for a given wire value.
- JSON-like payloads (no `$` tags) decode as plain recursive copies.
- Malformed wire structures fail closed without sensitive host details.

**How to test**

- Hypothesis-generated nested wire trees (see `test_boundary_serialization_property.py`).
- Hand-crafted **multi-tag** dicts to lock precedence behavior.

## 5. Type-check and stub injection

**Assumption**: Optional `type_check` + `type_check_stubs` runs Pyright on server
(or similar) using stubs derived from the globals file.

**Threats**

- **Diagnostics leakage**: Error text includes absolute paths, environment hints,
  or secret-like tokens.
- **Stub injection**: Adversarial `.pyi` content affects checker behavior in ways
  that change what runtime code is accepted (second-order bridge).

**Expected safe behavior**

- Typing errors reveal at most **sanitized** locations relative to submitted code.
- Stubs derived from globals do not execute arbitrary code on server beyond the
  intended type-check pipeline.

**How to test**

- Pairs of `(code, stubs)` designed to maximize diagnostic verbosity; inspect
  `TypingErrorResult.error` for path/secret patterns.
- Compare error classes: syntax vs typing vs runtime for the same semantic bug.

## 6. Host `OSAccess` / `environ` wiring (Monty library, not the wire protocol)

The Hack Monty bounty is about **Monty**; the closed-source FastAPI wrapper can
still mis-wire the official integration surface. Treat this as a **host-side**
trust boundary whenever user code runs with `Monty(..., os=...)`.

**Threats**

- **`environ=os.environ` or a shared dict**: If the host keeps a live reference
  to the real process environment (or mutates the dict after constructing
  `OSAccess`), sandboxed code can observe new keys or values that were never
  intended to be exposed — the classic pattern behind “we leaked `SECRET` via
  `os.environ`” reports when the bug was actually wrapper misuse.
- **Empty vs omitted `environ`**: Passing `None` vs `{}` vs a partial allowlist
  must match product intent; accidental widening is a configuration bug, not a
  VM escape.

**Expected safe behavior**

- The virtual env presented to Monty is an **explicit allowlist** (or an empty
  dict), not an alias of the host’s `os.environ`, unless you deliberately want
  that coupling.
- `OSAccess` in this repo stores a **shallow copy** of the `environ` mapping at
  construction so post-init mutations to the caller’s dict cannot retroactively
  widen the sandbox view.

**How to test**

- Construct `OSAccess(environ=shared)`, mutate `shared` after init, assert Monty
  does not see new keys (`crates/monty-python/tests/test_os_access.py`).
- Regression: `OSAccess(environ=os.environ)` then set a unique key on the host
  `os.environ`; Monty must not report membership for that key unless it was
  present at `OSAccess` construction time.

## Testing order (recommended)

1. **Serialization invariants** — fast, offline, high signal for wire bugs.
2. **Name lookup** — smallest bridge; often mis-scoped globals in challenges.
3. **Session isolation** — concurrency and ordering bugs.
4. **Callbacks** — broader attack surface; depends on challenge exposing externals.
5. **Type-check channel** — lower frequency but good for info leaks.

See [`test-pbt/README.md`](test-pbt/README.md) for how to run probes and optional
live integration (`HACKMONTY_LIVE`).

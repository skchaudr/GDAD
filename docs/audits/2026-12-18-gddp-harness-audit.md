# GDDP evaluation harness audit (for GDAD m5)

Date: 2026-12-18. Read-only. No code run. Marks: [V] = I read it. [I] = inferred.
Paths below are relative to `/Users/sab-mini/repos/gddp-runtime/scripts/runtime/verification/` unless a full path is given.
I do not propose node text. Sab decides node content.

## 0. Verdict in four lines
- GDDP built an agentic, read-only evaluator: it runs the `pi` coding agent twice per attempt, once per lane, in a git worktree pinned to the result commit. [V]
- Most of the engineering that is worth porting is around the model call: process isolation, typed lane status, SHA binding, per-attempt receipts, captured prompts. [V]
- The deterministic floor almost never decides in practice: 495 of 511 recorded criterion checks were "indeterminate". The model did the real work. [V, counted from 156 receipts]
- The design gates the model on the deterministic result and lets the integrity lane "halt progression". Both conflict with GDAD invariants 3, 4 and 9. See section 8.

## 1. What the harness does, end to end

### Entry points
- Production: `bridge.verify_job_return()` (bridge.py:54). The heartbeat reconciler calls it on a worker pool named `gddp-evaluator` (heartbeat/reconciler.py:40, 175, 1272). [V]
- `bridge._verify_once` runs the CLI as a subprocess (bridge.py:485). A hang or crash in the evaluator cannot kill the caller (docstring bridge.py:10-12). [V]
- CLI: `cli.py` `main()` (cli.py:164). It calls `orchestrator.verify()` (orchestrator.py:24). [V]
- Manual use: `gddp verify node` calls the same CLI. [V, commit message 48ab42f]

### Order of work inside `verify()` (orchestrator.py:24-139)
1. Deterministic lane, `deterministic.assemble()`: runs criterion probes, constraint scan, dependency status, artifact presence, and a name-status diff. [V]
2. Criteria (semantic) lane, only if `_should_run_semantic` is true (orchestrator.py:190-198). It needs at least one "indeterminate" criterion. It also needs deps satisfied, no constraint violated, and no criterion failed. [V]
3. `decision_engine.decide()`: a pure 12-row matrix (decision_engine.py:331-446). It turns the deterministic result plus semantic output into a verdict. [V]
4. Integrity lane. It always runs when wired (orchestrator.py:77-94). [V]
5. `integrity_combiner.combine()`: takes the worse of the two verdicts (integrity_combiner.py:40-64). [V]
6. Context coverage and timing are computed. The receipt is built. [V]

### Inputs and context assembly
- `bridge._verify_once` reads node YAML, `project.yaml` and the receipt dir from `gddp-config/graphs/<project>/` (bridge.py:128-131). [V]
- It resolves the repo checkout and fetches origin (bridge.py:146, 314). It creates a detached `git worktree` at `merge_commit_sha` (bridge.py:325-332). [V]
- Criteria-lane prompt (semantic/prompt.py:35-62, pi_runner.py:155-200). [V]
  - System message: `PI_SYSTEM_PROMPT` (pi_runner.py:55-108).
  - User message, four zones: framing, `canonical_pointers`, the whole `project.yaml` as inline JSON, the node as inline JSON, `deterministic_result` as inline JSON, `shape_profile`, and neighbor pointers.
  - `canonical_pointers` holds file paths, not file contents: README, PROJECT-BRIEF, the first node in `project.yaml`, an invariants file if present, and `depends_on` + `unlocks` neighbor node YAML paths (context_builder.py:15-101).
  - Prompt text also tells the model that the full graph config at `config_root` is readable (pi_runner.py:179-184).
  - The model reads the files itself with `read`, `grep`, `find`, `ls` and `bash`.
- Integrity-lane prompt (integrity_runner.py:347-385): node, graph, neighbor file map and deterministic result as indented JSON, plus the canonical pointers. It uses a different system prompt (integrity_runner.py:44-117). [V]
- Executor-facing context is excluded. The target repo's AGENTS.md is never offered, and the command uses `--no-context-files` (pi_runner.py:97, 340-348). [V]
- The prompt text is a four-zone cache topology (prompt.py:9-22). [V]

### Model and harness
- Harness: the `pi` coding-agent CLI. Extensions are TypeScript files loaded with `-e`. [V]
- Command (pi_runner.py:336-366). [V]
  - `pi --print --mode json --no-approve --no-context-files --no-skills --no-prompt-templates --no-themes --no-extensions --no-session -e gddp_verifier.ts -e gddp_verifier_guard.ts --provider P --thinking T --system-prompt S <user prompt> [--model M]`
  - `--no-extensions` is dropped only for provider `clinepass`.
  - No `--tools` allowlist and no `--exclude-tools`. The guard extension blocks by pattern instead.
- Provider and model (cli.py:123-161, pi_environment.py:12-16). [V]
  - `--semantic-provider auto` asks `pi auth check` in this order. First `openai-codex`, model `gpt-5.6-terra`, thinking forced to `high`. Then `openrouter`, model `deepseek/deepseek-v4.1-flash`, thinking `medium`.
  - Other approved providers: `clinepass`, `deepseek` (`deepseek-v4-flash`). GLM is rejected.
- The bridge default args name `--semantic-provider deepseek --semantic-pi-model deepseek-v4-flash` (bridge.py:35-38). The CLI help says `auto`. The two defaults disagree. Env `GDDP_VERIFY_SEMANTIC_ARGS` overrides. [V]
- The criteria lane uses `--mode json`. The integrity lane still uses `--mode text` (integrity_runner.py:266). Commit ae35509 said text mode "hangs on this host". [V] Whether the integrity lane has hung since is not shown. [I]
- Auth environment (pi_environment.py:36-88). [V]
  - It strips every `*_API_KEY`, `*_BASE_URL`, `*_OAUTH_TOKEN` and `*_TOKEN_FILE` variable.
  - It exposes one approved route only.
  - It pins `PI_REAL_BIN` so a managed `pi` wrapper cannot exec itself.

### Bounds
- Wall clock per lane: `PI_TIMEOUT_SECONDS` = 1200 s by default, env `GDDP_PI_TIMEOUT_SECONDS` (semantic/timeouts.py:8). [V]
- Lanes run one after the other. The outer bridge timeout is `max(configured, 2*1200+120)` = 2520 s (timeouts.py:15-21; bridge.py:39-41). [V]
- Timeout kill: SIGTERM, 5 s grace, then SIGKILL to the whole process group (subprocess_utils.py:74-103). [V]
- Command proof: 300 s default, env `GDDP_COMMAND_PROOF_TIMEOUT`. Output tail 1500 chars (probes.py:268, 279). [V]
- Subject diff: name-status only, no diff text. Capped at 50 files. `git diff` timeout 60 s (deterministic/__init__.py:19, 39, 62). [V]
- Bridge retry: one retry of the whole evaluation for transient errors (bridge.py:73-106). [V]
- No turn cap, token cap or diff-content cap exists in the command or in GDDP code. [V for the command, I for "none anywhere"] `budget_exhausted` is a boolean the model reports about itself (gddp_verifier.ts:43). [V]

### Output
- Receipt: `VerdictReceipt` (schemas.py:203-242). [V]
  - Fields: `project_id`, `node_id`, `verdict`, `criteria_verdict`, `integrity`, `confidence`, `criteria_confidence`, `completeness`, `graph_readiness`, `completeness_status`, `deterministic`, `semantic`, `decision_reasoning`, `required_next_action`, `generated_at`, `evaluated_tree_sha`, `evaluated_commit_sha`, `merge_commit_sha`, `expected_base_commit_sha`, `pr_ref`, `job_id`, `execution_attempt_id`, `evidence_manifest_sha256`, `mission_receipt_id`, `canonical_context`, `context_coverage`, `evaluation_timing`, `evaluation_capture_path`, `evaluation_capture_errors`.
- Path: `<config_root>/verification/<project>/<node>/<job_id>-attempt<N>.json`. Created with exclusive open, `-rerunN` suffix on collision (receipt_sink.py:7-56). Default root `~/.gddp/receipts`. [V]
- Capture directory `<receipt stem>.capture-XXXX/` beside the receipt (capture.py:29-72; cli.py:171-172, 231). [V]
  - Contents: `node.yaml`, `project.yaml`, `input.json`, then per lane `request.json` (system and user prompt, provider, model, thinking), `command.json`, `events.jsonl`, `stderr.log`, `verdict.json`, `tool-trace.jsonl`; then `receipt.json`.
  - It exists only when `--semantic-mode live` or `--integrity on` (cli.py:171-172). [V]
- CLI also prints a JSON summary to stdout (cli.py:240-347). [V]
- Downstream: reconciler stores the summary in the jobs DB column `acceptance_check` (reconciler.py:1326, 1512). [V]

## 2. Size and language
Python 3 with pydantic, plus 3 TypeScript pi extensions. Total in `verification/`: 11,379 lines including tests and fixtures. [V, wc]

Non-test code, 5,176 lines by `git ls-files` (includes the 410 TS lines and 2 YAML profiles). [V]
| File | Lines |
|---|---|
| bridge.py | 535 |
| decision_engine.py | 446 |
| orchestrator.py | 438 |
| cli.py | 352 |
| schemas.py | 278 |
| deterministic/probes.py | 642 |
| deterministic/__init__.py | 136 |
| deterministic/constraints.py | 105 |
| deterministic/artifacts.py | 57 |
| deterministic/deps.py | 12 |
| admission.py | 121 |
| retry_budget.py | 113 |
| capture.py | 72 |
| receipt_sink.py | 68 |
| integrity_combiner.py | 64 |
| semantic/pi_runner.py | 437 |
| semantic/integrity_runner.py | 424 |
| semantic/pi_environment.py | 215 |
| semantic/subprocess_utils.py | 140 |
| semantic/context_builder.py | 101 |
| semantic/prompt.py | 87 |
| semantic/timeouts.py | 21 |
| pi_harness/gddp_integrity.ts | 142 |
| pi_harness/gddp_verifier_guard.ts | 170 |
| pi_harness/gddp_verifier.ts | 98 |
| shape_profiles/*.yaml | 38 |

Tests: about 5,943 lines (test_orchestrator 857, test_bridge 594, deterministic/test_deterministic 905, and others). [V]
Outside the package, `scripts/prompt_topology.py` (336 lines) and `scripts/runtime/repo_resolver.py` (138 lines) are imported (pi_runner.py:46; bridge.py:22). [V]

### The two lanes
- Lane 1 = criteria: deterministic probes first, then the semantic pi investigator on whatever stays "indeterminate". Lane 2 = integrity: a fresh-eyes pi review of intent and graph integrity. [V]
- Which lane worked, from 171 receipts (my count). [V]
  - Both lanes "completed" in 126. Criteria lane timed out in 6. Both crashed in 5 (one bad DeepSeek key, 401, repeated 5 times). Integrity timed out in 1.
  - Lane 1 deterministic floor did not work as designed. Method counts over 511 checks: `keyword_scan_source` 324, `no_probe` 126, `path_mentioned_missing` 55, `path_content_check` 4, `command_proof` 2. Only 16 were decisive (10 keyword passes, 4 path-content passes, 1 command pass, 1 command fail). In practice the semantic criteria lane decided.
  - The registry of hand-written probes (`CHECK_PROBES`) was emptied on 2026-08-09 (probes.py:16-18; commit c4f0bab). That commit says "no live graph currently reaches [the deterministic PASS path] without per-project probe data".
  - Lane 2 produced the human-readable blocks: 30 `fail` and 15 `needs-human-review` receipts exist. In 4 of the 30 fails, integrity said "pass" while criteria said "fail" (my count: heartbeat-crash-recovery, node-08-khoj-ingest attempt0, node-16-test-select-handoff, node-04-project-mdx-myapi). So the lanes disagree and the combiner takes the worse.
  - Handoff 050 records the first run with both lanes "completed" and pass on `neutral-executor-contract` after the routing fix (.handoffs/050:9). [V]
- Whether lane 2 is accurate or only agreeable is not measurable from these files. No calibration against human decisions was found. [I] The "graded cases" (test_graded_cases.py) inject stub lane outputs through the real orchestrator. They test plumbing, not model quality. [I from docstring, file lines 1-22]

## 3. Coupling to the rest of gddp-runtime
Verified imports from the package to the outside: `scripts.prompt_topology` (pi_runner.py:46), `scripts.runtime.repo_resolver` (bridge.py:22-25). No import of a jobs DB, adapters or heartbeat inside the package. [V]

Callers and runtime coupling:
- Heartbeat reconciler owns the worker pool, `PendingEvaluation`, receipt-binding, and `maybe_mark_provisional` (reconciler.py:83, 175, 1362, 1445, 1532). [V]
- `return_router.py` calls `verify_job_return` and `should_retry` (return_router.py:15, 225, 261, 282). [V]
- `admission.read_validated_receipt` checks receipt fields against the job row: `project_id`, `node_id`, `job_id`, `execution_attempt_id`, `merge_commit_sha`, `evaluated_commit_sha`, `expected_base_commit_sha` (admission.py:55-121). [V]
- `retry_budget.should_retry` reads `job["attempt"]`, `job["max_attempts"]` and `project_yaml["execution_policy"]["retry_budget"]` (retry_budget.py:100-111). [V]
- Reconciler writes results into SQLite `results.acceptance_check`. `scripts/export_evaluations.py` reads that table. [V] LOOP.md:46 lists `export_evaluations.py` as frozen infrastructure. [V]

Node schema fields the evaluator reads: `node_id`, `acceptance_criteria[].id/.criterion/.command`, `constraints`, `required_artifacts`, `depends_on`, `unlocks`, and the `project.yaml` fields `project_id`, `nodes[].id`, `nodes[].status`, `repo`, `execution_policy.retry_budget`. [V: probes.py:262-266; constraints.py:25-60; artifacts.py:31; context_builder.py:63-98; deps.py:12; repo_resolver via bridge.py:146]

Dependencies GDAD's design removes: [I, from reading m5 and GDAD invariants 7 and 9]
- Job DB, `PendingEvaluation`, heartbeat, worker pool, provisional promotion, `jobs_status`, `export_evaluations`. GDAD invariant 7 puts dispatch and process supervision outside GDAD.
- Node `status` and `unlocks` as inputs. `deps.py` reads `status` from the project index. `decision_engine` row 1 returns BLOCKED when a dep is not "complete" or "provisional". GDAD m5 nodes have no `unlocks` field.
- `gddp-config` path conventions, `gddp verify node`, GitHub PR and webhook language (`pr_ref`, `merge_commit_sha`, "open evidence PR").
- Python plus a `pi` binary with its own login store. GDAD is TypeScript on Node 22.

## 4. Deterministic checks
- Yes. They run before model judgment in the same process (orchestrator.py:47-53). [V]
- Check types (probes.py:255-526). [V]
  - `command_proof`: if the criterion dict has a `command`, run it with `shell=True`, `cwd=repo`. Exit 0 = pass at 0.95, non-zero = fail at 0.9, timeout or OSError = "indeterminate" (probes.py:266-316).
  - `path_content_check`: one named path plus one quoted literal. "exactly" = equality, else substring (probes.py:86-133).
  - Keyword scan of source files: always "indeterminate" by design (probes.py:357-361).
  - Registered probe types (`path`, `paths`, `symbol`, `func`, `project_policy`, `tier_distinct`): only reachable through `CHECK_PROBES`, which is now an empty dict (probes.py:18).
  - Constraint scan against two hard-coded patterns about zsh libs (constraints.py:18-22). Presence check of `required_artifacts` (artifacts.py:31-57).
- Who wrote the checks. [V for code, I for people]
  - `command` strings and quoted literals live in the node YAML in `gddp-config`. LOOP.md:7-8 says "Only humans author or approve nodes". AGENTS.md says nodes are "human-owned proposals" (AGENTS.md, Canonical node workflow section). I did not read node files, so who typed a given `command` is not verified.
  - The old `CHECK_PROBES` data was archived to `gddp-config/graphs/sell-valuables/CHECK_PROBES_archive.py` (probes.py:3-4). Probe authorship not verified.
  - The module says probes were "ported from gddp-config/scripts/verify_node.py" (probes.py:1). [V]
- Gaps against GDAD m5.1 (m5.1 patch criterion 1). [V]
  - The command runs in the evaluation worktree, which holds the executor's commit. The executor can change test code and any file the command reads. Nothing hashes or pins the node YAML or `command` at dispatch. The bridge reads YAML from `gddp-config` at evaluation time (bridge.py:128-131).
  - `shell=True` with no sandbox, no network block, no resource limit. [V]

## 5. Failure handling

### Crash isolation, timeout, auth, invalid output
| Event | What the code does | Resulting state |
|---|---|---|
| pi exits non-zero (includes auth 401) | `_empty_verdict` / `_empty_integrity` with `lane_status=CRASHED` and `harness_error` (pi_runner.py:281-292; integrity_runner.py:220-231) | Criteria: empty judgments, `budget_exhausted=True`, so matrix row 8 or 9 gives `needs-more-evidence`. Integrity: verdict `unknown`, `required_human_review=True`, which floors to `needs-human-review`. |
| Timeout | Kill process group; `lane_status=TIMED_OUT` (pi_runner.py:268-277) | Same empty-output path. A receipt exists. |
| No `submit_verdict` file | `lane_status=NO_VERDICT` (pi_runner.py:295-304) | Same. |
| Invalid verdict JSON or schema | `json.loads` and `model_validate` are not wrapped (pi_runner.py:305, 331; integrity_runner.py:244, 258). Only bad `graph_recommendations` are dropped (integrity_runner.py:287-316). | An exception escapes. CLI exits non-zero. Bridge returns `verification_status: "error"` and no receipt (bridge.py:501-505). [V] Bridge retries once. |
| Evaluator crash in the CLI | `capture` writes `error.json` and re-raises (cli.py:174-181) | Same: no receipt, error dict. |
| Missing node/project YAML or repo | Error dict, `retryable: False` (bridge.py:121-156) | No receipt. |
| No `merge_commit_sha`, or worktree cannot be made | Bridge mints a minimal `needs-more-evidence` receipt, `semantic: null`, `verification_status: subject_mismatch` (bridge.py:160-212, 223-295) | A receipt exists but no model judgment ran. The reason text says "Evaluator ran", which is not accurate when no lane ran. |
| Missing `pi`, or missing DeepSeek key | `RuntimeError` raised (pi_runner.py:153, 257; pi_environment.py:71) | Same as invalid output: error dict, no receipt. |

- `receipt_admits` refuses a pass unless both lanes are "completed", `completeness_status == "complete"`, and integrity flags are clean (admission.py:14-52). [V] This is a real guard against crashed lanes becoming "pass".
- A failed lane still produces a `Verdict` value (`needs-more-evidence` or `needs-human-review`). It is distinguishable only through `lane_status`, `harness_error` and `completeness_status`. [V] See section 8, conflict B.
- Verified live example: five receipts at `gddp-config/verification/gddp-runtime/job-state-consistency/job_20260723T...-attempt0.json` and `...attempt1.json`. All have `verdict: needs-human-review`, both lanes `crashed`, error `401 Authentication Fails ... api key invalid`. [V]

### Fix history (93 commits touching the package, 2026-06-30 to 2026-09-29; 18 titled "fix"; 6 about providers/auth) [V, `git log`]
Bugs that came back more than once:
1. Provider and auth routing. At least six commits in about three months: 5b59119 (lock one route, 2026-07-21), b0d9ad2 (pi-lite wrapper exec loop), f5f8a66 (OpenRouter + fallback), 7064312, 70e695c (auto order changed twice in two days), 50-pi-evaluator-routing-fixed handoff, plus the 401 receipts above. A provider outage or a bad key took out both lanes each time.
2. Resolving the evaluation subject. 6bb931e (fetch before `worktree add`, race with webhook), 08fbf2a (tree SHA compared with commit SHA), 3e64a38 (bind receipt to job), 09eb58e (graph id is not the checkout dir; two evaluations errored "repo not found"), bbe69c4 (base SHA dropped on one line), f5bf9e2 (no commit means no judgment).
3. Subprocess liveness and cleanup. e35f93c (temp logs), 08fbf2a (orphaned pi children, process group kill, timeout budget), ae35509 (text mode hangs), b0d9ad2.
4. Deterministic probe false negatives. d83ca5d (`.txt` not recognised), e665a2d (`.jsonl` cut to `.js`), 185e6fe (YAML scalar parsed as mapping crashed the lane), d2b2313.
5. Dependency state gates. 74fe53d: matrix row 1 and the semantic gate hard-coded "complete", blocking when a dep was "provisional". The fix was found in a live smoke run, as a "third gate" after two other sites were already fixed.
6. Receipt storage and provenance. d1462e1 (four different receipt roots), 24b7a57, 08fbf2a (overwrite on rerun), 3087071 (timing).
7. Repeated "built in agent" removal. 7b85f9d, 26bb590, ef926d8, 0ac5067: the old non-pi path was deleted after it caused "broken coverage traces".

## 6. Typed verdict (handoff 012)
- Handoff 012 (2026-07-02) changed the OLD built-in semantic agent path. [V: .handoffs/012:11-22]
  - Added a `submit_verdict` tool schema (`semantic/tools.py`) and a prompt that tells the model to finish through it.
  - `semantic/agent.py`: typed submit validation, retry on a malformed submit, and a near-limit forced-finalization prompt. The legacy free-text final JSON parse stayed as a retryable fallback.
  - `schemas.py`: bounded judgment confidence. Split receipt fields: `criteria_confidence` and `completeness_status`.
- `semantic/tools.py` and `semantic/agent.py` no longer exist (`ls semantic/`). They were removed in 26bb590 and 7b85f9d (2026-08-20). [V] So the retry-on-malformed and forced-finalization behaviour is gone. [I from the files being deleted]
- What survives: the typed terminal tool is now a pi extension, `pi_harness/gddp_verifier.ts` (TypeBox schema :26-45; writes `GDDP_VERDICT_OUT`; returns `terminate: true` :91-95). The integrity twin is `gddp_integrity.ts`. [V]
- Final schemas (schemas.py). [V]
  - `Verdict` enum: `pass`, `fail`, `blocked`, `needs-human-review`, `needs-more-evidence`, `out-of-scope-change-detected` (:18-24).
  - `CriterionJudgment`: `criterion_id`, `judgment` in `judged_pass | judged_fail | indeterminate`, `confidence` 0-1, `evidence[]` strings, `reasoning` (:86-91).
  - `SemanticOutput`: `judgments[]`, `overall_reasoning`, `risks`, `followup_candidates`, `budget_exhausted`, `budget_trace`, `lane_status`, `harness_error` (:94-103).
  - `IntegrityOutput`: `verdict` in `pass | block | drift | insufficient | contradicted | unknown`, `intent_preserved`, `graph_integrity_preserved`, `required_human_review`, `confidence`, `findings[]` (severity, summary, `affected_node_ids`), `reasoning`, `tool_trace`, `graph_observations[]`, `graph_recommendations[]` (closed action list of 8; `evidence` min 1), `lane_status`, `harness_error` (:106-167).
  - `LaneExecutionStatus`: `completed`, `no-verdict`, `crashed`, `timed-out` (:10-15).
- Evidence fields are free strings. A criterion judgment is not required to hold a path:line. Citation is asked for only in the system prompt (pi_runner.py:99-101). `retry_budget` later decides "cited" with a regex for something that looks like a file name (retry_budget.py:18, 36-49). [V]

## 7. Map onto GDAD

### runNodeEvals (m5.1)
- GDDP code: `deterministic/probes.py` `command_proof` and `path_content_check`, plus `deterministic/__init__.py` assemble. Verdict: port with changes. [V for the code, I for the verdict]
  - Port as-is: the command-run shape (exit code, output tail, timeout becomes "indeterminate not fail", OSError becomes "indeterminate"); the rule that a non-decidable check is "indeterminate", never "fail" (probes.py:357-361); neighbor-free evidence list.
  - Change: take check definitions from a pinned, human-approved set (GDDP reads `command` from live node YAML at probes.py:266).
  - Change: run in an isolated checkout with the result commit; GDDP has no sandbox.
  - Leave behind: keyword scans, `CHECK_PROBES`, hard-coded zsh patterns, `tier_distinct`, artifact heading search in `executor-receipt.md`, `required_artifacts`.
- GDAD requires, GDDP lacks (all [V] by absence in the package): `check_refs` resolved against pinned definitions; a check that detects executor changes to canonical nodes, journal, receipts or approved checks; unresolved reference reported as explicit evidence.

### buildEvaluatorContext (m5.2)
- GDDP code: `semantic/prompt.py`, `semantic/context_builder.py`, `integrity_runner._build_integrity_prompt`. Verdict: port with changes (the zone ordering idea and the "pointers vs content" idea); the function is not pure. [V]
  - It reads the filesystem to test whether files exist (context_builder.py:41-57, 76, 93).
  - It mixes the pointer build with the process launch in `PiHarnessRunner.run`. Two lanes build prompts in two different ways.
  - Port as-is: stable-to-volatile zone order (prompt.py:9-22); explicit "UNAVAILABLE: ..." markers for missing files, so absence is visible (context_builder.py:32-34).
  - Leave behind: `shape_profile` YAML (no GDAD analogue) and the `prompt_topology` cache accounting, unless Sab wants cache numbers.
- GDAD requires, GDDP lacks: a pure function over pinned evidence with a bounded size; upstream and child receipts as inputs; executor fix claims labelled "claims" (GDDP gives no such label; the integrity prompt hands over `deterministic_result` only); visible truncation (GDDP inlines the whole `project.yaml`, with no size limit, and lets the model read the rest of `config_root` freely, pi_runner.py:179-184); prior findings as input; canonical invariants as pinned content (GDDP gives only a path to a file that may be live-edited).
- Packet-before-invocation: GDDP stores `request.json` before the process starts (capture.py:59-69; pi_runner.py:230-233), only in live or integrity mode, and only the prompt, which holds paths. The files the model then reads are live files, not recorded. `tool-trace.jsonl` holds the path or command, not the result (guard.ts:115-135). `events.jsonl` holds the stream (pi_runner.py:262), which would include tool results. [I] So the "exact context the evaluator saw" is reconstructable only partly. This is a gap against m5.2 criterion 3.

### evaluateAttempt (m5.3)
- GDDP code: `orchestrator.verify`, `semantic/pi_runner.py`, `semantic/integrity_runner.py`, `subprocess_utils.py`, `pi_environment.py`, `pi_harness/*.ts`, `schemas.py`, `receipt_sink.py`, `capture.py`, `bridge._create_worktree/_run_cli`, `admission.read_validated_receipt`. Verdict: port with changes. [V code, I verdict]
  - Port as-is: process-group timeout kill; typed lane status (completed/no-verdict/crashed/timed-out); empty typed output on failure with harness error and log paths; exclusive-create per-attempt receipts; read-only guard hook with trace of every tool call; typed terminal `submit_verdict` tool; coverage computed from successful reads only (orchestrator.py:388-399); SHA checks at admission (admission.py:99-119); evaluation timing record.
  - Change: a failed lane must map to an explicit "unevaluated" state, not to a `Verdict` value. Today it maps to one (section 8 B).
  - Change: unwrap the unguarded `json.loads` / `model_validate` so invalid output becomes a typed record and not "no receipt".
  - Change: remove the 12-row matrix, `blocked`, `out-of-scope-change-detected`, `needs-more-evidence` as combiner outputs, `completeness`/`graph_readiness` scalars.
  - Leave behind: bridge env/credential fetching (`pass show`), `GDDP_*` env, `repo_resolver`, worktree creation (GDAD owns workspaces), provider fallback chain (unless GDAD needs one), `retry_budget` (m6).
- GDAD requires, GDDP lacks, all [V] by absence in the package:
  - Milestone passes. GDDP evaluates only after the job returns (LOOP.md:16). `rg milestone|node_ref` in the package returns nothing.
  - `node_ref` criteria and parent-node evaluation. GDDP knows `depends_on`/`unlocks` neighbors only, as pointers, no receipts as evidence. Aggregate receipt without a fake attempt: no analogue.
  - Verification of executor fix claims against prior findings. No such field exists; retry findings go in via `return_router` (not read).
  - Slot for a proposed corrective node: closest is `graph_recommendations` (schemas.py:125-145; closed 8-action list; `draft_node_yaml`), lane 2 only.
  - Separate report of "attempt shortcomings" and "graph or intent drift": GDDP has `findings` (current node) vs `graph_observations` and `graph_recommendations` (forward-looking), schemas.py:106-146. That split is close to the patch, criterion 4, and is worth reading closely before writing m5.3.
  - Bounded diff and context scope. GDDP bounds only the file list (50) and wall time.
  - Bound the evaluator by turns. None in GDDP.
  - Pinned node and invariants at the evaluated commit. GDDP pins the repo commit only. Node YAML, graph and invariants (when in the target repo) come from different places at different times.
  - SHA binding of receipt to attempt: present and good (admission.py:99-119; orchestrator.py:167-187). It binds `evaluated_commit_sha` to `merge_commit_sha` after the fact. It does not bind the node definition version.

## 8. Conflicts with GDAD invariants
GDAD text: docs/invariants/invariants.md at /Users/sab-mini/repos/GDAD.

A. Deterministic result gates the model. Orchestrator.py:190-198 skips the semantic lane when any criterion fails, any constraint is violated, or a dep is not complete. Decision rows 1-3 then decide without any model judgment (decision_engine.py:224-234, 331-364). Conflicts with invariant 3 bullet 4 ("must not substitute for, suppress, or preempt independent evaluation ... including failures", invariants.md:42-44) and with the patch m5.1 criterion 3. Note the integrity lane still runs (orchestrator.py:77-94), so a fully skipped evaluation does not occur on this path. [V]

B. Failed evaluation shows as a verdict. A crashed or timed-out lane yields `needs-more-evidence` or `needs-human-review` (pi_runner.py:403-413; integrity_runner.py:388-400; integrity_combiner.py:33-36). Receipt `completeness_status: "partial"` and `lane_status` give the truth, but `verdict` is a normal value. Conflicts with invariant 4 bullet 2 ("must not be presented as work merely awaiting human acceptance", invariants.md:57-58) and m5.3 criterion 1. The five 401 receipts show it. `receipt_admits` rescues the admission path but only for code that calls it. [V]

C. Integrity lane halts progression. `integrity_combiner.py:59-63` writes "halts progression ... no dependent node may dispatch on this node", and the module docstring calls it the "authority boundary" (integrity_combiner.py:3). Conflicts with invariant 3 bullet 6 (drift is evidence, not a halt, invariants.md:49-52) and invariant 9 bullet 1 (authority to block must be assigned and justified, invariants.md:116-118). The AGENTS.md and invariants.md of GDDP allow "provisional traversal" (GDDP invariants.md:11), so GDDP's own doctrine disagrees with its combiner. [V]

D. Executor-controlled grading inputs. The command proof runs `shell=True` inside the executor's commit (probes.py:270-272). Conflicts with invariant 3 bullet 1 (independent of executor) in spirit and with the m5.1 patch criterion 1 (pinned checks). Nothing pins or hashes node YAML at dispatch (bridge.py:128-131). [V]

E. Unbounded, unrecorded context. The model may read all of `config_root` and the repo through `bash` and `read` (pi_runner.py:179-184, 351-353). Only paths and commands are traced (guard.ts:115-135). The inline `project.yaml` is not size-limited. Conflicts with m5.2 criteria 2 and 3 (visible bounds, durable record of the actual packet) and invariant 4 bullet 3 (evidence inspectable independently, invariants.md:59-61). [V for code; I for "events.jsonl holds results"]

F. Retry evidence test is a regex. `_FILE_REF_RE = [\w/]+\.\w+(?::\d+)?` matches things like "e.g" or "v1.2" (retry_budget.py:20). `affected_node_ids` alone counts as cited evidence (retry_budget.py:39-42). Conflicts with invariant 4 bullet 4 (concrete, cited evidence, invariants.md:61-62). Out of scope for m5, but it shows a pattern that m6 may copy. [V]

G. Evaluator results can retrigger the whole evaluation. Bridge reruns a whole failed evaluation once (bridge.py:76-106), doubling cost with no regard to partial lane evidence. Invariant 9 bullet 3 says recovery must account for the work done. Weak conflict. [V]

H. Provisional status means "has a receipt". LOOP.md:37-38: "provisional label without a verdict receipt behind it is unevidenced". A `needs-human-review` receipt with crashed lanes is still a receipt. Compare invariant 4 bullet 1 (evidence "bound to the actual work and attempt being judged"). Inferred weak conflict because the promotion code is in `heartbeat/provisional_status` which I did not read. [I]

I. Doctrine text vs code on tests. Tests-can-fail-nodes-can-pass.md and the criteria system prompt tell the model not to count passing tests unless the criteria say so (pi_runner.py:77-90). Consistent with GDAD invariant 3. Not a conflict. But note the doc is a chat transcript, not a decision record, and lines 8-186 contain conversational filler. [V]

## 9. Things Sab may want to decide (facts only, no node text)
- GDDP's strongest proven pieces are lane status typing, process-group kill, SHA binding at admission, exclusive-create receipts, and the guard hook.
- GDDP's weakest proven pieces are the deterministic floor (16 decisive checks in 511) and any route that sends a failed evaluation through the same `Verdict` enum as a real one.
- The two-lane split is a measured design: 126 of 171 receipts completed both. Lane agreement was not measured against a human.
- Provider routing needed repeated fixes (six or more commits, plus 401 receipts). GDAD must decide whether it owns provider choice (invariant 7 says executors are replaceable) or hands the model call to a harness.
- No documentation or test in the package measures evaluator accuracy against human accept/reject. [I: I did not search outside the named files for such a study.]

## Not read (by instruction or time)
- `heartbeat/reconciler.py` beyond grep; `return_router.py` beyond grep; `provisional_status`; `jobs_status.py` (only `test_jobs_status_evaluator.py` first 60 lines).
- `scripts/export_evaluations.py` lines 80-221.
- `gddp-config` node files and other receipts beyond statistics and five receipts (neutral-executor-contract attempt0 pass; node-08-khoj-ingest attempt0 fail; job-state-consistency 232626... crashed; node-05-inventory-handoffs attempt0 timed-out).
- `docs/decisions/` other than the one named. `.handoffs` other than 012 plus lines from 046 and 050.

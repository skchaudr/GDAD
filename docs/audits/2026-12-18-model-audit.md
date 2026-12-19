# GDAD model audit (read-only). Repo: /Users/sab-mini/repos/GDAD. Date 2026-12-17.
Paths are relative to the repo. V = verified by reading the file. I = inference.

## 1. gdad.machine.ts (model/gdad.machine.ts, 175 lines) - V
Line 1 comment: "// Another unapproved porting that served no need beyond Codex deciding it was writing the project now"
Machine id 'GDAD' (112), initial ChooseScenario (113). XState 5 setup() (52).
States (11): ChooseScenario 123, AwaitingWork 131, AwaitingEvaluation 137, CheckBinding 143 (always), ReadVerdict 149 (always),
 Provisional 156, EvaluatedFail 163, UnmatchedReceipt 166, UnfinishedEvaluation 169, Accepted 172 (final), Rejected 173 (final).
Events (17, 26-30): RUN_PASS, RUN_FAIL, RUN_NO_RECEIPT, RUN_OTHER_COMMIT (scenario selectors, test fixtures);
 COMMIT_RECEIVED{commit}; RECEIPT_RECEIVED{receipt}; HUMAN_ACCEPTED; HUMAN_REJECTED.
Transitions:
 ChooseScenario --RUN_*--> AwaitingWork (125-128)
 AwaitingWork --COMMIT_RECEIVED--> AwaitingEvaluation (134); --after 2000ms--> AwaitingEvaluation [sampleCommit] (132)
 AwaitingEvaluation --RECEIPT_RECEIVED--> CheckBinding (140); --after 2000ms [suppliesReceipt]--> CheckBinding [sampleReceipt] (138)
 CheckBinding --[matchesCommit]--> ReadVerdict; else --> UnmatchedReceipt (145-146)
 ReadVerdict --[verdict==='pass']--> Provisional; --[verdict==='fail']--> EvaluatedFail; else --> UnfinishedEvaluation (151-153)
 Provisional --HUMAN_ACCEPTED--> Accepted [accept]; --HUMAN_REJECTED--> Rejected [reject] (159-160)
 EvaluatedFail, UnmatchedReceipt, UnfinishedEvaluation: no on, no after, no always (163-171) = no outgoing transitions, not final.
 No handler for: HUMAN_* outside Provisional; COMMIT_RECEIVED outside AwaitingWork; RECEIPT_RECEIVED outside AwaitingEvaluation.
 AwaitingEvaluation with no receipt waits forever (test 86-92).
matchesCommit guard (59-66): receipt.node == commit['GDAD-Node'] == dispatch.node; receipt.attempt == dispatch.attempt; receipt.sha == commit.sha; commit['GDAD-At']==='done'; receipt.pass==='final'.
Types:
 Dispatch {node, attempt:number} (4); Commit {sha, 'GDAD-Node', 'GDAD-At'} (5);
 Receipt {node, attempt:number, sha, pass:string, verdict?:'pass'|'fail'|'unevaluated', criteria:{id,met:boolean,evidence:string}[],
   findings:{kind,what,where,evidence?}[], graph:{corrective_nodes:unknown[], recommendations:unknown[]}} (6-15);
 Decision = Dispatch & {sha, decision:'accept'|'reject'} (16).
Context (18-25): scenario, dispatch, commit, receipt, decision, message.
Single node, single attempt. model/README.md:66-67 says dependencies, frontier, milestones, retries, corrective nodes, human override after failure, journal replay are outside.
Provisional message line 157. EvaluatedFail message line 164 "...this model schedules no retry."

## 2. Proposed-State-Diagram.ts vs gdad.machine.ts - V unless marked
File: model/Proposed-State-Diagram.ts, 487 lines. Machine id 'GDADContractReview' (406).
Self-labels: line 4 reviewStatus = 'UNAPPROVED REVIEW DRAFT. All example records are synthetic.'; line 6 'Starting surface: model/gdad.machine.ts and current/contract-scenarios.md. Added fields and transitions are proposals.'
Differences:
 - Multi-node: ProjectDefinition/NodeDefinition with dependsOn (14-31), exampleProject with 2 nodes (180-204). machine.ts has one node.
 - Bindings: Binding{project,projectRevision,node,nodeRevision,attempt} (32-38). machine.ts uses node+attempt+sha.
 - Records: ExecutorInput 51, ExecutorActivity 59, ExecutorOutput 67 (outcome completed|partial|failed|cancelled), EvaluatorInput 80, EvaluatorOutput 106 (outcome completed{verdict pass|fail|needs-review} | unfinished{reason,partialReport}), HumanDecision 120 (adds human, at, reason), DependencyRecord 130, Attempt 137, NodeView 146.
 - Attempts are a list (Context.attempts, 163-170); several attempts per node.
 - New events (171-178): RUN_UNFINISHED, RUN_EXECUTOR_FAIL, EXECUTOR_ACTIVITY, EXECUTOR_RETURNED, EVALUATOR_RETURNED, HUMAN_DECIDED, SELECT_NODE, RETURN_SAMPLE_WORK, RETURN_SAMPLE_EVALUATION, RETRY_WORK, RECOVER_EVALUATION, NEXT_EXAMPLE_NODE. Not in Proposed: COMMIT_RECEIVED, RECEIPT_RECEIVED (replaced).
 - States (432-478): ChooseScenario, AwaitingWork, AwaitingEvaluation, CheckBinding, ReadVerdict, Provisional, EvaluatedFail, UnfinishedEvaluation, UnmatchedReceipt, NeedsReview (new, 475), ReadDecision (new, 476), Accepted, Rejected. Accepted/Rejected are NOT type:'final' (477-478). No after timers.
 - Root-level transitions (411-430) fire from any state: EVALUATOR_RETURNED, RETURN_SAMPLE_EVALUATION, HUMAN_DECIDED, HUMAN_ACCEPTED, HUMAN_REJECTED, RETRY_WORK->AwaitingWork (423), RECOVER_EVALUATION->AwaitingEvaluation (424), SELECT_NODE, NEXT_EXAMPLE_NODE.
 - ReadVerdict order (464-468): unfinished -> UnfinishedEvaluation; pass -> Provisional; fail -> EvaluatedFail; else NeedsReview.
 - Human decision allowed once an executor output exists (canDecide 345, 421-422), not only after pass. machine.ts: only from Provisional.
 - Retry: RETRY_WORK guard canRetry = attempt has output (354); prepareWork increments attempt (367); previousFindings keeps only findings with evidence (372). No cap.
 - Eligibility: projectView 248-255: dependency satisfied if predecessor.humanDecision==='accept' || predecessor.provisional; eligible = execution==='unstarted' && no waitingOn. provisional = completed && verdict==='pass' && no decision (241).
 - Verdict values: 'needs-review' added. 'unevaluated' verdict removed; replaced by outcome 'unfinished'.
 - checkpoint is only 'final' (89, 114). The pass field is gone.
 - Author comments: line 16 "// no clue what revision is "; line 18 "// what is intent lol "; line 20 "// constraints is out bruh "; line 21 "// not even acceptance criteria "; line 22 "// wtf is sources lol ".
Which is current: NOT STATED. Evidence (V):
 - package.json:9 test script runs model/*.test.ts; the only test file is gdad.machine.test.ts, which imports gdad.machine.ts (test:4). package.json:11 simulate runs model/simulate.ts, which imports gdad.machine.ts (simulate.ts:2). No file imports Proposed-State-Diagram.ts (searched repo, excluding node_modules, .delta, .shadow, .git, slices).
 - model/README.md:16 "The TypeScript machine in `gdad.machine.ts` is the source for this simulation." README never mentions Proposed-State-Diagram.ts.
 - tsconfig.json:11 include model/**/*.ts: Proposed-State-Diagram.ts IS typechecked, not tested.
 - Both added in commit 766196b 2026-12-03 (git log). Neither approved: machine.ts:1; model/README.md:8; Proposed:4.
 - current/contract-scenarios.md:11 says "The review model now lives in `model/gdad.machine.ts`". It mentions only that file.
 - Inference (I): gdad.machine.ts is the one wired to scripts; Proposed is a later, richer draft. Nothing states that Proposed supersedes it.

## 3. Unresolved-choice markers (verbatim) - V
model/gdad.machine.ts:1  "// Another unapproved porting that served no need beyond Codex deciding it was writing the project now"
model/Proposed-State-Diagram.ts:4  "export const reviewStatus = 'UNAPPROVED REVIEW DRAFT. All example records are synthetic.';"
model/Proposed-State-Diagram.ts:6  "'Starting surface: model/gdad.machine.ts and current/contract-scenarios.md. Added fields and transitions are proposals.',"
model/Proposed-State-Diagram.ts:7  "'Evidence URIs and timestamps are fixtures. This machine runs in memory; real executors, evaluators and persistence remain external.',"
model/Proposed-State-Diagram.ts:8  "'The existing verdict-only pass rule is retained, including its documented criterion-completeness and consistency limitation.',"
model/Proposed-State-Diagram.ts:9  "'These are TypeScript contracts. Runtime validation of arbitrary JSON payloads is a separate, unimplemented boundary.',"
model/Proposed-State-Diagram.ts:16,18,20,21,22  the five author comments quoted in section 2
model/README.md:6  "# TODO: State Machines in Codebases "
model/README.md:8  "None of this is authoritative and treat ALL of it as unapproved untold explicitly told otherwise. This is exactly how agents began to change what by ostensibly focusing on the just the "how" - Sab 10.24.26 "
model/README.md:21-22  "The exported types describe those examples, not an adopted GDAD data contract or node schema. / The node definition remains external and human-authored."
model/README.md:53-54  "The simulation's assigned-attempt and decision objects retain their proposed status. / Executor-side attempt encoding and journal storage are still undecided here."
model/README.md:55  "The two-second timers simulate record arrival; they are not GDAD scheduling policy."
model/README.md:59-62  "...two characterization checks for the known limitation that a matching pass verdict reaches provisional even with empty criteria or an unmet criterion. Those checks describe the current model; they do not adopt that behavior as the production contract."
model/README.md:64  "The model checks identity and verdict, not criterion completeness or consistency."
model/README.md:66-67  "Dependencies, frontier calculation, milestones, retries, corrective nodes, human override after failure, and journal replay remain outside this simulation."
model/README.md:68  "The previously reported Sketch `RUN_PASS` discrepancy still needs browser verification."
model/README.md:70-77  "Next implementation step: Review the concrete executor result, receipt and journal examples together. Keep their writers explicit... Then write tests for the smallest pure status/frontier reader using those agreed records, before connecting one real node. The review machine does not itself approve the contract or replace that reader."
model/gdad.machine.test.ts:159,165  "known model limit: a pass verdict with empty criteria reaches provisional" / "known model limit: a pass verdict with an unmet criterion reaches provisional" (tests assert Provisional)
model/gdad.machine.ts:164  "...this model schedules no retry."
No TODO/TBD/TBT in package.json, tsconfig.json, .devcontainer, .gitignore.
Outside the listed files: slices/v0-addendum-plan-9jumctd.md:3 "This was the WRONG direction and so was /Users/sab-mini/repos/GDAD/docs/context/first-v0-push.md"; line 49 "The visualization technology and interaction design remain decisions we haven't made."
docs/evaluator/evaluator-contract.proposed.patch (untracked, 266 lines) proposes rewrites of m1.1, m1.2, m1.3, m2.2 criteria. It is not applied to nodes/.

## 4. Node terms vs machine - V (node text and machine lines)
Term | gdad.machine.ts | Proposed-State-Diagram.ts
retry cap | NO. 164 "schedules no retry"; test 71-84 asserts no retry; dispatch.attempt stays 1 | NO cap. RETRY_WORK 423, canRetry 354 (needs output only), attempt+1 at 367
blocked (node state) | NO (string 'blocked' absent from model/*.ts) | NO. Nearest: ExecutorOutput.outcome failed|cancelled|partial (73); waitingOn (156) is a dependency wait
provisional | YES: state 156; reached by guard 'passed' 151 (verdict==='pass'); message 157 | YES: state 471; NodeView.provisional 154, computed 241
evaluated_pass (name) | NO string. Equivalent: receipt.verdict==='pass' (67) | NO string. Equivalent: outcome 'completed' && verdict 'pass' (338)
provisional unlocks dependents | NO (one node) | YES: 250-254 (predecessor.provisional or accept satisfies a dependency)
reject cascade | NO. Rejected final 173; README 66-67 excludes it | NO explicit cascade. A rejected predecessor is neither accept nor provisional (252), so unstarted dependents stop being eligible. Already-started dependents are untouched (I)
unevaluated | YES: verdict 'unevaluated' (11) -> UnfinishedEvaluation (153); absent verdict also. Tests 94-101, 150-157. Evaluator crash/timeout/bounds: no event | Different: EvaluatorOutput outcome 'unfinished' (118); RECOVER_EVALUATION 424. String 'unevaluated' absent
milestone vs final receipts | PARTIAL: receipt.pass:string (10); guard needs 'final' (65); test 55-69 shows pass='milestone-1' -> UnmatchedReceipt. No state or event for a valid milestone receipt | checkpoint 'final' only (89,114). No milestone
defer | NO | NO
abandon | NO | NO
process exit without result | NO | PARTIAL: ExecutorOutput outcome failed|cancelled (73), work may be null (75). No exit-without-result event, no last-seen timestamp, no silent threshold. ExecutorActivity 59-66 exists
commit SHA binding | YES: Commit.sha (5), Receipt.sha (9), guard 65, test 55-69 | YES: matchesEvaluation 214-219 (request.work.sha vs receipt.sha); decisionMatches 349-350; Binding has no sha (32-38)
attempt bound to receipt | YES guard 63-64 | YES sameBinding 210-212
human decision bound to work | YES Decision.sha (16) | YES decisionMatches 346-351

Node terms the machine lacks: retry cap, blocked, defer, abandon, reject cascade, dependent unlocking, frontier, journal events, exit-without-result, silent-attempt liveness, evaluator crash isolation, milestone receipts as valid evidence, evaluation recovery (Proposed has RECOVER_EVALUATION only), node digest or revision bound to receipt (Proposed has nodeRevision in Binding 32-38; the patch to m1.2 proposes it).
Machine terms the nodes never mention (searched nodes/): ChooseScenario and RUN_* selectors; state names AwaitingWork/AwaitingEvaluation/CheckBinding/ReadVerdict/UnmatchedReceipt; commit trailers 'GDAD-Node' and 'GDAD-At' (zero matches in nodes/); 'needs-review' verdict, NeedsReview, cancelled/partial outcomes, 'checkpoint' (Proposed only; zero node matches). receipt.graph{corrective_nodes,recommendations} (machine.ts:14) vs m6.1-advance.yaml:17 "corrective-node slot": nodes name the slot, not the field.
Node-internal tension (V): m2.2-derive.yaml:16 criterion 2 says dependents release on "a passing final receipt matches the latest attempt's commit SHA". m2.2-derive.yaml:18 criterion 3 says an "evaluated_pass receipt enters provisional state and unlocks its dependents without auto-accepting". Machine.ts reaches Provisional on matching final pass; it does not model unlocking.
m4.1-packet-and-dispatch.yaml:14 says ExecutorResult is "reached or blocked with a reason"; neither model file has 'reached' or 'blocked'.
m6.3-record-decision.yaml:13: decisions accept, reject, defer, abandon. machine.ts:16: accept, reject only.

## 5. Record shapes and Zod - V
 Defined in model/gdad.machine.ts:4-16 (Dispatch, Commit, Receipt, Decision) and model/Proposed-State-Diagram.ts:12-162.
 NO ExecutorResult, ExecutorResultSchema, JournalEvent or JournalEventSchema in code in the current tree (matches only in slices/v0-graph.py, docs/, current/, the untracked patch).
 Proposed-State-Diagram.ts:9: "These are TypeScript contracts. Runtime validation of arbitrary JSON payloads is a separate, unimplemented boundary."
 Closest to ExecutorResult: Commit (machine.ts:5) and ExecutorOutput (Proposed:67-79). Closest to Receipt: Receipt (machine.ts:6-15), EvaluatorOutput (Proposed:106-119). Closest to JournalEvent: none; Proposed Attempt (137) is in-memory only. model/README.md:54: journal storage "still undecided here".
 Zod is NOT a dependency: package.json:13-20 lists xstate (dep) and @types/node, tsx, typescript (dev). node_modules has no zod. package-lock.json has no zod.
 `yaml` is also NOT a dependency now (removed in d4b9f48; node_modules has no yaml). m1.3 needs a YAML reader.
 History (V, git): at d4b9f48^ src/types.ts had Node, Finding, Graph, AttemptStarted, AttemptResult{outcome 'reached'|'blocked', commit?, detail?}, Activity, Decision{accept|reject|defer|abandon}, JournalEvent, Receipt{v:1,node,attempt:string,commit,verdict pass|fail|unevaluated,evaluator,at,findings,file}, State incl. blocked/evaluated_pass/unevaluated/deferred/abandoned. Its header: "Provisional: not accepted by Sab." Removed in d4b9f48 as "never accepted by Sab"; tag v0-slices-unaccepted holds it.

## 6. Implementation of m1.3 to m6 - V
Current tree (HEAD plus untracked): NO implementation of readNodes, buildGraph, derive, writeNode, viewer, dispatch, evaluator, advance. No src/ directory. Only model/*.ts (simulation) exists.
 Mentions only:
 - slices/v0-graph.py (396 lines, tracked): generator of slice prompts; header "DRAFT: not reviewed, not sent." Holds buildGraph contract text (lines 99-103) and loadNodes. Points at worktree /Users/sab-mini/repos/GDAD/.delta/worktrees/2pjvdvx5qs9r/GDAD. Prompts only, no code. Looks abandoned (I): addendum plan line 3 calls first-v0-push "WRONG direction".
 - slices/v0-addendum-plan-9jumctd.md (untracked, 51 lines); .trash/mx9rqfca-qe6t1gt/slices/v0-addendum-plan-u9euoqy.md (stale copy); tracked slices/v0-ADDENDUM-plan.md is deleted in the worktree (git status ' D').
 - docs/Derived Status Reader.html:340 "function derive(ns){": HTML sandbox, not wired to package.json.
 - docs/subnodes-are-just-nodes.md:161 and current/GDAD Architecture Map.md/.html: text only.
 - archive/ (gitignored, .gitignore:15): archive/.pi/workflows/{evidence-review,hello}.workflow.ts; archive/prototypes/shadow-evaluator/{shadow.py,test_shadow.py}; archive/docs/... None is m1.3-m6 code. Shadow evaluator is Python, archived (I).
 - prototypes/shadow-evaluator/ holds only __pycache__ .pyc files. tests/ holds only tests/__pycache__/test_gdad.cpython-314.pyc. Root __pycache__/gdad.cpython-314.pyc. No Python source for them in the live tree. Gitignored (.gitignore:11). Bytecode not read.
 - .trash/: stale plan copy only. .delta/: 18 bare-git clones (.delta/clones/*/GDAD.git), worktrees (not inspected), settings.json; slice tooling. .shadow/: shadow-evaluator output from 2026-09-29, gitignored (.gitignore:10). .remember/: session logs and tmp, not code. .pi/, .pi-hawk/, .pr-lens/: listed only (.pr-lens/gdad-explained is the origin of the port per model/README.md:20).
 - History only: commit 1d826e0 (2026-12-02) "Land v0 foundation: 20 generated slices, 166 tests passing" added src/*.ts (node, graph, records, journal, status, frontier, activity, cli, nodewrite, view, mermaid, export, plus tests). Removed in d4b9f48 (2026-12-03) "Remove unaccepted slice-run work from main". Commit body: "agents read them as settled". Abandoned on main.
 - Git tags: archive/pre-archive-2026-10-12, archive/pre-archive-2026-12-02, archive/seed-graph, v0-slices-unaccepted.

## 7. Commitments - V
 package.json: name gdad, private, type module (1-4); engines node >=22 (5-7); scripts test "node --import tsx --test model/*.test.ts", typecheck "tsc --noEmit", simulate "tsx model/simulate.ts" (8-12); dependencies xstate 5.33.3 (13-15); devDependencies @types/node ^22.0.0, tsx ^4.20.6, typescript ~5.9.3 (16-20).
 tsconfig.json: target ES2023, module and moduleResolution NodeNext, strict, noEmit, allowImportingTsExtensions, types [node], include model/**/*.ts (2-12). Relative imports end in .ts (machine.test.ts:4).
 Tests use node:test and node:assert/strict (gdad.machine.test.ts:1-2). No lint, no dependency-cruiser (m2.2-derive.yaml:21 milestone needs an import guard; none present), no build script, no bundler.
 .devcontainer/devcontainer.json: image mcr.microsoft.com/devcontainers/universal:2 (line 4); Codespaces read permission for skchaudr/nvim (line 9). No Node pin, no postCreateCommand.
 .gitignore (1-15): .DS_Store, *.log, .env, .env.*, node_modules/, dist/, build/, coverage/, .tmp/, .shadow/, __pycache__/, .pi-hawk/, archive/.
 package.json has no YAML parser, schema library, CLI framework, git library (m4 mentions execa), or viewer stack. Python appears only in slices/v0-graph.py and the archived shadow evaluator.
 Not run: no npm commands were executed (read-only task). Test results unknown.

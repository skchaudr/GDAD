---
title: "Capability graph (proposal)"
date: 2026-12-18
tags: [proposal]
---

# Capability graph — PROPOSAL, not approved

Status: draft by claude-code opus-5.5 on 2026-12-18, at Sab's request. Nothing
here is canonical. It does not change `nodes/` or `schema/node.yaml`.

## Purpose

`nodes/m1`–`m6` is an execution graph: phases, functions and libraries. It is
good at that, and it stays. It has no `why`, because a "why" belongs to an
outcome, not to a function.

This file proposes a capability graph above it. Each capability node states
what Sab can do when it is done, in terms that survive an architecture change.
Each criterion is written so that a person or a script can check it.

Rules for this draft:
- Capability nodes use the existing node schema. No new fields.
- `why` is empty on purpose. `why` is Sab's to write. Each node lists a
  candidate quote from existing GDAD docs as a starting point, not as his words.
- The link to execution nodes is a table at the end, not a schema field. The
  link mechanism is an open decision (see "Decisions for Sab").
- `[N]` marks a number Sab sets.

## Graph

```mermaid
flowchart LR
  C1[cap-1 state intent] --> C2[cap-2 see the graph]
  C3[cap-3 trust the record] --> C4[cap-4 delegate and know]
  C2 --> C4
  C1 --> C5[cap-5 independent judgment]
  C3 --> C5
  C4 --> C6[cap-6 decide and keep moving]
  C5 --> C6
  C6 --> C7[cap-7 v0 finish line]
  C2 --> C7
```

cap-5 does not depend on cap-4: the evaluator can judge any commit against a
node, including work done by hand. This lets judgment exist before dispatch.

## Nodes

```yaml
node:
  id: cap-1-state-intent
  title: I can write down what I want built, and GDAD tells me when it is malformed
  why: ""  # Sab writes. Candidate (GDAD-ORIGINS.md): "Preserve intent."
  depends_on: []
  scope: >
    Creating, updating and validating node definitions. Not in scope: how a
    node is implemented or by whom.
  acceptance_criteria:
    - id: "1"
      criterion: "I can create a node and update an existing node through GDAD. A write followed by a read returns the same why, criteria, milestones and links."
    - id: "2"
      criterion: "A malformed node file produces a finding that names the file and the problem, and every valid node still loads."
    - id: "3"
      criterion: "GDAD changes a canonical node only after I approve that exact change."
  milestones:
    - "This capability graph loads with zero findings."
    - "A deliberately broken node file produces a finding, and the rest of the graph still loads."
```

```yaml
node:
  id: cap-2-see-the-graph
  title: I can see the whole project, its order, and what can run at the same time
  why: ""  # Sab writes. Candidate (GDAD-ORIGINS.md): "make rapid progress legible and grounded enough that the human does not lose the project while agents race ahead."
  depends_on:
    - cap-1-state-intent
  scope: >
    A visual surface for the graph and each node. Not in scope: execution
    state, which cap-4 to cap-6 add to the same surface.
  acceptance_criteria:
    - id: "1"
      criterion: "The viewer shows every node, its dependencies and its parent/child links. I can collapse a parent into one box and expand it again."
    - id: "2"
      criterion: "The viewer marks which nodes can start now and which can run at the same time."
    - id: "3"
      criterion: "Missing dependencies, cycles and containment deadlocks appear in the viewer as plain-language findings."
    - id: "4"
      criterion: "Selecting a node shows its why, scope, criteria and milestones. No shell command is needed."
    - id: "5"
      criterion: "Editing a node file updates the viewer within [N] seconds, with no restart."
  milestones:
    - "GDAD's own graph renders with layers, concurrency and findings."
    - "An edit to a node file appears in the open viewer without a restart."
```

```yaml
node:
  id: cap-3-trust-the-record
  title: Everything GDAD shows me comes from files I can open, and survives a restart
  why: ""  # Sab writes. Candidate (GDAD-BLACKBOX-FAILURE.md): "Every stage writes a file the operator can open: node YAML, journal, receipt. Nothing derivable is stored; nothing stored needs a query to read."
  depends_on: []
  scope: >
    The durable records and the rules that turn them into status. Not in
    scope: what writes the records (cap-4 to cap-6).
  acceptance_criteria:
    - id: "1"
      criterion: "Every status, timeline entry and decision that GDAD shows traces to a record file I can open."
    - id: "2"
      criterion: "Closing GDAD and opening it again shows the same status for every node. A script compares a status snapshot before and after and finds no difference."
    - id: "3"
      criterion: "GDAD never overwrites or deletes a record. Corrections are new records."
    - id: "4"
      criterion: "I have approved every lifecycle state and transition, and each transition has a test. A missing transition is an undecided case, not a silent default."
  milestones:
    - "I approve the lifecycle and the record shapes."
    - "The restart snapshot comparison passes on GDAD's own graph."
```

```yaml
node:
  id: cap-4-delegate-and-know
  title: I can hand a node to a coding agent and know whether it started, is working, or stopped
  why: ""  # Sab writes. Candidate (GDAD-ORIGINS.md): "After the owner gave the go-ahead, OpenClaw did not actually dispatch the tasks. The owner discovered this the next morning."
  depends_on:
    - cap-2-see-the-graph
    - cap-3-trust-the-record
  scope: >
    Starting an external executor on an eligible node and recording what
    happened. Not in scope: running, supervising or restarting the executor's
    session (Invariant 7).
  acceptance_criteria:
    - id: "1"
      criterion: "I can send an eligible node to an executor I configure. GDAD refuses a node that is not eligible or is already running, and says why."
    - id: "2"
      criterion: "Within [N] seconds of a dispatch, the viewer shows the attempt as started or shows that it failed to start. A dispatch request alone never shows as started."
    - id: "3"
      criterion: "The viewer shows last activity for each running attempt, marks an attempt silent after [N] minutes, and shows an exit without a result."
  milestones:
    - "One node is dispatched to a real executor and shows as started in the viewer."
    - "A killed executor shows as exited without a result."
```

```yaml
node:
  id: cap-5-independent-judgment
  title: I can see whether an attempt achieved its intent, judged by something other than the agent that did it
  why: ""  # Sab writes. Candidate (GDAD-ORIGINS.md): "progress need not stop while the human is away, nor should progress mean uncritically accepting generated work."
  depends_on:
    - cap-1-state-intent
    - cap-3-trust-the-record
  scope: >
    Evaluating a commit against a node and its project context, and showing
    the result. Not in scope: acting on the result (cap-6).
  acceptance_criteria:
    - id: "1"
      criterion: "For a node and a commit, I get a receipt that marks each criterion met or unmet with cited evidence. The evaluator is not the executor."
    - id: "2"
      criterion: "Drift from the node's why or the project invariants appears as a finding, even when every criterion is met."
    - id: "3"
      criterion: "When an evaluation crashes, times out or returns invalid output, the viewer shows 'evaluation unfinished'. It never shows a pass or a fail for that run."
    - id: "4"
      criterion: "For any receipt, I can open the exact context the evaluator received."
    - id: "5"
      criterion: "Findings from a milestone evaluation appear in the viewer while the attempt is still running."
  milestones:
    - "A hand-made commit on one GDAD node gets a receipt with cited evidence."
    - "A forced evaluator crash shows as 'evaluation unfinished'."
```

```yaml
node:
  id: cap-6-decide-and-keep-moving
  title: I decide what counts as done, and work keeps moving while I am away without that decision being made for me
  why: ""  # Sab writes. Candidate (GDAD-BLACKBOX-FAILURE.md): "'Observed something going wrong' has to be followed by 'acted on it' from the same surface, or the observation was only a log."
  depends_on:
    - cap-4-delegate-and-know
    - cap-5-independent-judgment
  scope: >
    Human decisions, provisional progress, retries and corrective proposals.
    Not in scope: changing the graph without approval.
  acceptance_criteria:
    - id: "1"
      criterion: "I can accept, reject, defer or abandon a node from the same screen where I see its status and receipts."
    - id: "2"
      criterion: "A passing evaluation lets dependents start provisionally. No node becomes accepted without my decision."
    - id: "3"
      criterion: "Rejecting a node withdraws downstream provisional work. No commit or record is deleted."
    - id: "4"
      criterion: "A failed attempt either retries with the evaluator's findings, up to [N] attempts, or waits for me with the reason visible."
    - id: "5"
      criterion: "A corrective node that the evaluator proposes appears as a proposal. It changes the graph or starts work only after I approve it."
  milestones:
    - "A provisional pass unlocks a dependent, and my rejection pulls it back."
    - "A failed attempt retries with findings and stops at the cap."
```

```yaml
node:
  id: cap-7-v0-finish-line
  title: GDAD carries real work end to end while I am not watching
  why: ""  # Sab writes. Candidate (README.md): "The goal: make it safe to not be watching."
  depends_on:
    - cap-2-see-the-graph
    - cap-6-decide-and-keep-moving
  scope: >
    The release test for v0. Not in scope: any capability not already in
    cap-1 to cap-6.
  acceptance_criteria:
    - id: "1"
      criterion: "A multi-node slice of a real graph goes from dispatch to milestone findings, final receipt, provisional pass and my decision, with every step visible in the viewer."
    - id: "2"
      criterion: "The same run includes at least one failed attempt and one rejection."
    - id: "3"
      criterion: "After the run, I can reconstruct what happened from the viewer alone, without asking an agent (Invariant 8)."
    - id: "4"
      criterion: "GDAD runs on a new machine after less than 10 minutes of setup."
  milestones:
    - "The multi-node run completes with every step visible."
    - "A fresh machine runs the same graph after setup."
```

## Link to the execution graph

| Execution node | Capability |
|---|---|
| m1.1 lifecycle machine | cap-3 (4) |
| m1.2 strict records | cap-3 (1, 3) |
| m1.3 node reader | cap-1 (2) |
| m1.4 path iterator | cap-3 (4) |
| m2.1 build graph | cap-2 (2, 3) |
| m2.2 derive | cap-3 (1), cap-6 (2, 3, 4) |
| m3.1 write node | cap-1 (1, 3) |
| m3.2 viewer feed | cap-2 (1, 4), cap-4 (3), cap-5 (3) |
| m3.3 live refresh | cap-2 (5) |
| m4.1 packet and dispatch | cap-4 (1, 2) |
| m4.2 dispatch guards | cap-4 (1) |
| m4.3 liveness | cap-4 (3) |
| m5.1 node evals | cap-5 (1) |
| m5.2 evaluator context | cap-5 (4) |
| m5.3 evaluate attempt | cap-5 (1, 2, 3) |
| m6.1 advance | cap-5 (5), cap-6 (2, 4, 5) |
| m6.2 retry packet | cap-6 (4) |
| m6.3 record decision | cap-6 (1, 3) |
| m3 criterion 4, m6 criterion 4 | cap-7 (1, 2) |

Every execution leaf maps to at least one capability.

## Gaps: capability criteria with no execution node

- **cap-3 (2), restart.** No execution node names where records live or tests a restart.
- **cap-4 (2), failed to start.** m4.1 records `attempt_started`. No node records a failed start.
- **cap-6 (1), decide from the viewer.** m6.3 is a function. No node gives the viewer a way to record a decision. m3.2 only shows which nodes await one.
- **cap-7 (3), reconstruct from the viewer alone.** No node.
- **cap-7 (4), 10-minute setup.** No node.
- **cap-5 (2), drift against why and invariants.** m5.3 grades criteria. Drift findings exist only in the uncommitted evaluator patch.

## Proposed Claude-Determined Decisions for Sab

1. **Link mechanism.** Options: (a) this table only; (b) capability criteria
   `node_ref` execution nodes, which gives each leaf two parents (an m-phase and
   a capability); (c) a new schema field. Draft default: (a).
2. **Phase parents.** Keep m1–m6 as phase parents of the leaves, or let the
   capability nodes become the only parents. Draft default: keep them.
3. **Location.** Capability nodes in `nodes/` beside the execution nodes, or in
   their own directory. Draft default: undecided.
4. **`[N]` values** in cap-2 (5), cap-4 (2, 3) and cap-6 (4).
5. **Gaps above.** For each: add an execution node, add a criterion to an
   existing one, or drop the capability criterion.


# Proposed Nodes So Far 

1. Nodes
│ nodes can be written and drafted without having to do so by hand for myself and agents alike, nodes are held to a deterministic (validator) and semantic (agent skill and written criteria) standard so that every viable node and unviable node are differentiable

│ Optional is viable
│ optional does not mean preferable/ideal

This is first because every other node is about nodes.

2. Journal
│ The journal is the one record of what happened to a node: when it was dispatched, which milestones it reached, and whether I accepted or rejected it. It is only ever added to, never edited.
│
│ Nobody updates a node's status by hand. Status is derived from the journal and the evaluator's receipts.
│
│ Nothing is accepted until I actually accept it, and that acceptance is a line in the journal.

This sits after 1 because it records what happens to nodes, and every node after it writes to it or reads from it.

3. Evaluator
│ An evaluator agent operates in an event-driven and heartbeat-driven dispatch schedule, investigating executor work at milestones and at executor completion, and proposes evals/tests when ready nodes exist and sit ready for dispatch.
│
│ The evaluator is my personal project-wide legibility into the intent and integrity of the project, therefore its findings and verdicts are accessible with minimal effort, and its return format is legible and understandable
│
│ Evaluator acceptance enables provisional passage onto the rest of the graph, evaluator not-passing enables retries of non-discarded work up to a certain limit as determined project by project.
│
│ Evaluator has the power to route provisionally passing and provisionally not passing with the requirement of citing the node and the project in simple plain English for each verdict.
│
│ a) in the scenario of provisionally passing, the next node(s) may be worked on
│ b) in the scenario of provisionally not passing, a reason must be given that allows the executor to make the appropiate changes to resubmit and fulfill the node's acceptance criteria
│ c) provisional nodes may be recommended by an evaluator when it determines that a node's acceptance criteria was fulfilled, but relative to the graph, project integrity/intent is at risk, in jeopardy, or simply unlikely. Provisional nodes, corrective nodes, or supplementary nodes, meant to fulfill project intent/integrity. Provisional nodes are utilized because identifiable shortcomings do not need to wait on a human draftig up another node vaguely later for a viable fix now.
│
│ When the evaluator recommends a corrective node, it says in plain English whether the nodes after it should wait. They wait if they would have to be redone once the correction lands, or if that is unclear. Otherwise they carry on, and the corrective node still has to be finished before the graph is done.
│
│ d) Only when it is undeniably unclear on what to do should there be a call to human and gating or holding until a decision can be made
│
│ Just like evaluator work is accessible to me, it ought to be accessible to executors, who ought to be able to search and query evaluator findings, and while working live are updated / pinged the moment an evaluator verdict is done.

This sits after 1 and 2 because it acts on ready nodes and their milestones.

4. Evaluation
│ Evaluation is run in a highly efficient context-rot-resistant as a result of various deterministic tooling. Evaluation is required per node, and although some progress is better than no progress and the evaluator may not step in and own the executor's run, a non-working evaluator is the highest importance equal to the work being done itself, nodes do not dispatch if the evaluator is down until it is ready to evaluate again.
│
│ Because of its importance, there ought to be multiple mechanisms for evaluation, and on-demand evalution must be a functional trigger that can be invoked, as well as more than one schedule by which the evaluator can make it to completed nodes ready to evaluate

This sits after 3 because it is about how the evaluator runs.

5. Dispatch
│ Drafted nodes that sit ready are allowed to be dispatched through approved mechanisms and contingent on evaluator-findings deeming the work provisionally acceptable. Nodes are dispatched with consideration to my personal inference budget; concurrency of many nodes across multiple projects should be possible, or work can be dispatched conservatively and carefully by me, by hand, or by agent assistance.
│
│ Both routes must have an interface that is operable by me and by me alone, if an agent is necessary to operate it, the interface is a failure.

This sits after 3 and 4 because of "contingent on evaluator-findings" and "nodes do not dispatch if the evaluator is down".

6. Legibility
│ The GDAD graph viewer is crucial to this project. When a node run is live, I can see in the viewer which node it is, what it depends on, and where it currently presides along its milestones. Capturing that is the purpose of milestones and depends_on, as part of the observability process.
│
│ The GDAD tooling for project legibility involve a graph and node overview and receipts and documentation; I am aware of all nodes that are ready or are live-execution. GDAD does not own the executor lifecycle, but nodes cannot be executed in a black-box, there must be transparency in what node is being worked on and where it currently presides along its milestones.
│
│ The 2:2 approach for GDAD is one terminal CLI/TUI tool, and then one browser/desktop tool, one tool that centers text as the interface, and one tool that centers non-text (diagrams, rendered HTML, etc) as the interface.
│
│ They must share a common backend and not be two sources of truth.
│
│ I can accept or reject a node from either tool, and doing so is what writes it to the journal.

This sits after 5 because it covers "live-execution" and "what node is being worked on".

7. Portable
│ runs against any project repo on a new machine in under 10 minutes. That's the goal yes, and I think its totally reasonable

This is last because it is about the whole tool.

# Nodes matched to the schema

```yaml
node:
  id: gdad/nodes
  title: Nodes
  why: >
    So that nodes are not drafted by hand by human or agent alike, that there
    is a programmatic validator/"linter" for the node, and a standard by which
    nodes can be held to, ensuring each node and each graph does not have to
    reinvent proper node drafting. Nodes and subnodes can be made quickly and
    seamlessly, and drafting is never the bottleneck for beginning work.
  depends_on: []
  scope: >
    A "setup wizard" like process for drafting nodes and subnodes, in a robust
    CLI/TUI and in the GDAD graph viewer app, a validator, and the written
    standard with the agent skill that applies it.
  acceptance_criteria:
    - id: "1"
      criterion: "Nodes and subnodes can be drafted through a \"setup wizard\" like process, in the CLI/TUI and in the GDAD graph viewer app, without having to do so by hand, for myself and agents alike."
    - id: "2"
      criterion: "Nodes are held to a deterministic (validator) and semantic (agent skill and written criteria) standard, so that every viable node and unviable node are differentiable."
    - id: "3"
      criterion: "Optional is viable: a node missing only optional fields is still a viable node. Optional does not mean preferable/ideal."
    - id: "4"
      criterion: "Nodes and subnodes can be made quickly and seamlessly, and drafting is never the bottleneck for beginning work."
  milestones:
    - "The written standard for a viable node is agreed."
    - "The validator and the agent skill each tell a viable node from an unviable one."
    - "I have drafted a node through the CLI/TUI, and so has an agent."
    - "I have drafted a node through the GDAD graph viewer app."
```

```yaml
node:
  id: gdad/journal
  title: Journal
  why:
  depends_on: [gdad/nodes]
  scope: >
    The journal: an add-only log with a line for each dispatch, milestone
    reached, executor completion, and decision of mine: accept, reject, defer,
    or abandon.
    The reader: works out each node's status from the nodes, the journal, and
    the evaluator's receipts, using the latest attempt. The statuses are
    waiting, ready, in flight, stalled, awaiting evaluation, provisional,
    failed (retries apply), blocked (retries used up), needs you, accepted,
    rejected, deferred, and abandoned.
    The CLI/TUI, the graph viewer, dispatch, and the evaluator all use these
    two, so none of them keeps its own record of status.
    Build from docs/Derived Status Sandbox.html for the rules and
    docs/Derived Status Reader.html for who writes which file. Where they
    differ from this node, this node wins.
  acceptance_criteria:
    - id: "1"
      criterion: "The journal records when a node was dispatched, which milestones it reached, when the executor finished, and whether I accepted, rejected, deferred, or abandoned it."
    - id: "2"
      criterion: "The journal is only ever added to, never edited."
    - id: "3"
      criterion: "A node's status is derived from the journal and the evaluator's receipts, never updated by hand."
    - id: "4"
      criterion: "Nothing is accepted until I actually accept it, and that acceptance is a line in the journal naming the receipt it answers."
    - id: "5"
      criterion: "Every node has exactly one status from the list in the scope."
  milestones:
    - "What a journal line contains is agreed."
    - "A node's status can be derived from a journal and receipts."
```

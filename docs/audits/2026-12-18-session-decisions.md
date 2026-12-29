---
title: "Session decisions 2026-12-18"
date: 2026-12-18
tags: []
---

# Session decisions 2026-12-18

Sab's answers in the MVP v0 questions session. FACT lines are Sab's statements; STATE and ASK are the agent's summary.

FACT: Sab rejected the earlier 20-slice / 166-test GDAD run because it had no architecture review, built a read-only CLI before he wanted one, and he could not tell whether it followed the proposed architecture.
FACT: GDAD rules Sab stated: tests are written together, before implementation. No GDAD node is dispatched until the whole node graph is drafted and Sab has reviewed every node for intent. Acceptance needs preserved intent and project integrity, not passing tests alone. Pieces get built the normal way (write code, test it); Sab did NOT say "built as nodes".
FACT: The evaluator pipeline is to be a port of GDDP's harness (~/repos/gddp-runtime/scripts/runtime/verification/, Python + pi agent, about 5.2k lines). Audit: `docs/audits/2026-12-18-gddp-harness-audit.md`.
FACT: Sab is uncomfortable that nodes m1-m6 read as an implementation decomposition (function names, libraries, design patterns in `scope` and criteria) rather than a capability milestone graph.
STATE: Audits are in `docs/audits/` (GDDP harness, model code). The MVP question list exists only in the session transcript. The uncommitted evaluator-contract.proposed.patch is still undecided. No node has a `why`.
ASK: Sab reviews all GDAD nodes for intent and the Architecture Map. Decide the port language for the evaluator (TypeScript rewrite vs. calling the Python harness).

## 2026-12-20

FACT: Node 1 of the capability graph: Sab and agents can draft and revise nodes without editing YAML by hand. Every node is held to a deterministic standard (validator) and a semantic standard (agent skill plus written criteria), so viable and unviable nodes are distinguishable. Sab does not want a read-only CLI.
FACT: Node state names do not matter. Two rules hold: an empty optional field is viable; optional does not mean preferable or ideal. GDAD works best when every optional field is filled.
FACT: No GDAD node is dispatched through the full loop until the whole graph is drafted.
FACT (correction, same day): Do NOT start building node 1 ahead of the others. Building nodes one at a time repeats GDDP's failure. Next step is planning all remaining capability nodes.
FACT (clarification): Working on nodes is allowed. What is ruled out is building them one at a time ahead of planning the graph.

### Sab's capability statements, 2026-12-20 (verbatim)

> An evaluator agent operates in an event-driven and heartbeat-driven dispatch schedule, investigating executor work at milestones and at executor completion, and proposes evals/tests when ready nodes exist and sit ready for dispatch.
>
> The evaluator is my personal project-wide legibility into the intent and integrity of the project, therefore its findings and verdicts are accessible with minimal effort, and its return format is legible and understandable
>
> Evaluator acceptance enables provisional passage onto the rest of the graph, evaluator not-passing enables retries of non-discarded work up to a certain limit as determined project by project.
>
> Just like evaluator work is accessible to me, it ought to be accessible to executors, who ought to be able to search and query evaluator findings, and while working live are updated / pinged the moment an evaluator verdict is done.

> Drafted nodes that sit ready are allowed to be dispatched through approved mechanisms and contingent on evaluator-findings deeming the work provisionally acceptable. Nodes are dispatched with consideration to my personal inference budget; concurrency of many nodes across multiple projects should be possible, or work can be dispatched conservatively and carefully by me, by hand, or by agent assistance.
>
> Both routes must have an interface that is operable by me and by me alone, if an agent is necessary to operate it, the interface is a failure.

> Evaluation is run in a highly efficient context-rot-resistant as a result of various deterministic tooling. Evaluation is required per node, and although some progress is better than no progress and the evaluator may not step in and own the executor's run, a non-working evaluator is the highest importance equal to the work being done itself, nodes do not dispatch if the evaluator is down until it is ready to evaluate again.
>
> Because of its importance, there ought to be multiple mechanisms for evaluation, and on-demand evalution must be a functional trigger that can be invoked, as well as more than one schedule by which the evaluator can make it to completed nodes ready to evaluate

> The GDAD tooling for project legibility involve a graph and node overview and receipts and documentation; I am aware of all nodes that are ready or are live-execution. GDAD does not own the executor lifecycle, but nodes cannot be executed in a black-box, there must be transparency in what node is being worked on and where it currently presides along its milestones.
>
> The 2:2 approach for GDAD is one terminal CLI/TUI tool, and then one browser/desktop tool, one tool that centers text as the interface, and one tool that centers non-text (diagrams, rendered HTML, etc) as the interface.
>
> They must share a common backend and not be two sources of truth.

> [Portable: runs against any project repo on a new machine in under 10 minutes] That's the goal yes, and I think its totally reasonable

FACT: Sab rejected the agent-drafted node "Intent holds while agents work" as unusable.

FACT: The capability graph and the m1-m6 execution graph are "spiritually right". Sab's six drafted nodes (Nodes, Evaluator, Evaluation, Dispatch, Legibility, Portable; now in `nodes/`) are almost certainly the actual nodes. They are not final. Finalizing them is the next big push.

## Corrective nodes and the journal (Sab, verbatim)

On whether B waits, when A passes, B depends on A, and the evaluator recommends a corrective node for A:

> I think it makes sense, B literally depends on A, A_corrective is not a fork or a branch from the graph, it is appended to its original path, so makes sense it would be connected

On the journal, where a human accept is recorded:

> Makes sense and the journall absolutely deserves a home in this graph, lets map out where once complete here

FACT: There are now seven nodes, in order: Nodes, Journal, Evaluator, Evaluation, Dispatch, Legibility, Portable. Sab agreed to the Journal text, the accept/reject line in Legibility (works in both the terminal CLI/TUI and the GUI), and the corrective-node waiting line in Evaluator. This narrows the ruling above: later nodes wait on a corrective node only if they would have to be redone, or if that is unclear.

## 2026-12-26 and 27

FACT: What GDAD's words mean is agreed and lives in `definitions.jsonl`. It replaces `GDAD-TERMINOLOGY.md`. The invariants live in `AGENTS.md` only.
FACT: The evaluator judges a node at two levels. Sab, verbatim:

> at the node level, it is evaluating against the acceptance criteria, the why, and it may use explicit project docs as context ie project-brief or README if allowed
>
> but secondly, it judges the node through the *scope* (a good word too, better than the others) of the rest of the graph!
>
> A node could be locally passing and locally stellar, but its presence in the rest of the graph is actually destructive, it threatens the integrity of the graph by allowing that node to exist as is *even* if at a local level its great.

FACT: A node that damages the graph is provisionally not passing, however good it is locally. A corrective node is for when the node is fine but shows that something else is missing.
FACT: Corrective nodes are provisional nodes. Provisional nodes get worked on and completed; none joins the graph until the human accepts it.
FACT: The evaluator can read the executor's transcript as evidence.
STATE: The evaluator's return fields are not pinned yet.

## 2026-12-28: the executor's interface into GDAD (Sab, verbatim)

> a huge mistake made in GDDP was executor lifecycle ownership, and as a result, the entre thing was in a blackbox
>
> If I was using Claude Code interactively, and GDAD ran via an MCP/CLI, like, so much of the project would have been made more legible to me
>
> I could see "Oh okay, a node is being dispatched/selected by the executor, the executor (me and claude code interactively) have begin working on it, milestone 1 is done, so we report it via the tool, oh we received the executor ping via say a hook or a file in gdad / .gdad under the node (recall my preference for each node is its own folder for gdad), the they caught a foundational issue in our milestone progress, so lets continue to completion and ensure its fixed, ok we now use another GDAD tool to submit the node, and the evaluator is now running, the CLI/MCP is showing us the evaluators run because transparency goes bothways, the evaluator returned a failing result! Lets see what it said in the node folder...oh easy enough fix.." you get the idea
>
> The process of receiving evaluator verdict, and then submitting again, passing, and then using the tool to checkout the next node...So somewhere or eventually we need to make it clear, the executors have to have an interface into GDAD as much as I do from the oppoosite side

## 2026-12-28: Journal, settled with Sab message by message

FACT: No "stalled" status. Sab: "it fixates on the executor, rather than the project, getting eerily close to being an executor watchdog".
FACT: Blocked is not failed. Sab: "I think of some external blocker that got in its way, not, it failed". "Needs You and Blocked are basically the same thing".
FACT: Sab puts each proposed eval in one of three buckets: part of the node, evaluator only, or rejected.
FACT: The evaluator records that it received something, separately from judging it. Sab: "that is a helluva blackbox not knowing if the evaluator even got it".
FACT: If Sab rejects a proposed eval, the evaluator can propose again until it reviews the first milestone. This belongs in Evaluator.
FACT: Lists of what must be true go in acceptance criteria, not in scope.
STATE: Journal is complete in `nodes/2-journal.yaml`, except `why`, which is Sab's.

## 2026-12-28: Evaluator (Sab, verbatim)

On the line "The evaluator is my personal project-wide legibility...": "Its a good line, but the focus seems to be on the latter two points I would add":

> The evalutor is an agent with a custom harness, it runs in an event driven architecture, where nodes drafted, milestones hit, and executors completing nodes all trigger it to run with the only the most necessary context. With the right instructions, and the right access to the nodes, graph, project, and the executors own session transcript (plus any of its subagents), it acts as an semantic intent auditor, a drift detection alarm, and a project integrity code reviewer (but if it had to be only one, semantic intent and drift detection matter more, thankfully we do not have to choose and the two are intertwined).
>
> Its tooling is constrained to what it needs to succesfully audit, understand, and evaluate work; this may mean web tooling, research documentation, code intelligence tools, various domain documentation, or runtime tooling to verify genuine outcomes and project behaviors.
>
> The data contract details from human intent -> node -> executor -> evaluator -> human review, where the evaluator where returns a verdict; the evaluators output must be legible and accessible. Every minute the evaluator's verdicts are completed, available, but not accessible or legible by a human or executor alike is considered downtime for GDAD.

## 2026-12-28: Evaluation, what a test result is worth (Sab, verbatim)

> a node could fail all of its tests, and still preserve intent and project integrity, and provisionally be worth building ontopp of. Tests can pass, and the node could violate intent or break project integrity. Failed checks are only as valuable as what was actually being checked and how it holds up to the acceptance criteria and "why."

## 2026-12-28: operable, legible, accessible, portable (Sab, verbatim)

On the Dispatch line "operable by me and by me alone":

> The newer standard is that someone with no experience building this could operate it on a fresh machine, within 10 minutes, they can clone the repo, provide an API key, an LLM sub, a local model (we can hold off on that for now but should be viable), and working with an agent, could draft nodes and dispatch nodes interactively or non-interactively, begin receiving evaluations, and start accepting or reviewing nodes based on that entire loop, etc

On Legibility:

> There are terms getting mixed up here
>
> Legible, Portable (this might be the weak node), Accessible, and Operable
>
> The end to end pipeline has to be operable
>
> The evaluators verdicts and evaluations have to be legible
>
> All of it needs to be accessible
>
> And finally, being portable ensures all of the above stays true but also enabbles multi machine usage like I can easily go to my other machine and get up and running in no time, for GDDP it was the opposite, it was so difficult to get started on a new machine

## 2026-12-29: Interfaces, Portable, Dispatch

FACT: The Legibility node is now Interfaces (`gdad/interfaces`). It builds the CLI/TUI and the graph viewer. Legible verdicts are a requirement of Evaluator.
FACT: Portable is the test of the whole project: someone new, on a fresh machine, goes from cloning the repo to accepting or reviewing a node.
FACT: Dispatch covers only sending out nodes, interactively or non-interactively. The "by me alone" line is replaced by the newer standard above.
FACT: An agent can help with any step, and a person can do every step without one.
FACT: What the 10 minutes covers. Sab, verbatim:

> 10 mins => clone/install, configure hooks, configure LLM/providers, and becoming familiar with either the TUI or the browser view --> within 10 mins they can begin drafting their first node and dispatching is the goal

## 2026-12-29: bringing your own agent (Sab, verbatim)

> I think I discussed the idea of bringing their agent, could they work on GDAD and *feel* like their agent was part of GDAD
>
> That is the goal, rather than the agent is lost or treated as separate from the human experience
FACT: Agents do not propose a `why`. Sab: "it defeats the point to give me it based on words I didn't directly say".
FACT: The journal does not have to be shared between machines. Sab: "who is to say it cant be machine per machine?" Portable does not require it.
STATE: Portable is complete in `nodes/8-portable.yaml`.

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
FACT: No GDAD node is dispatched through the full loop until the whole graph is drafted. Exception in kind, not in rule: work on node 1 starts now in part (code and tests by hand, some agent-assisted). Once the loop exists, node work does a capability pass and a polish/harden pass on node 1.

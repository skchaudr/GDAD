---
title: "Session decisions 2026-12-18"
date: 2026-12-18
tags: []
---

# Session decisions 2026-12-18

Sab's answers in the MVP v0 questions session. FACT lines are Sab's statements; STATE and ASK are the agent's summary.

FACT: Sab rejected the earlier 20-slice / 166-test GDAD run because it had no architecture review, built a read-only CLI before he wanted one, and he could not tell whether it followed the proposed architecture.
FACT: GDAD rules Sab stated: tests are written together, before implementation. No GDAD node is dispatched until the whole node graph is drafted and Sab has reviewed every node for intent. Acceptance needs preserved intent and project integrity, not passing tests alone. Pieces get built the normal way (write code, test it); Sab did NOT say "built as nodes".
FACT: The evaluator pipeline is to be a port of GDDP's harness (~/repos/gddp-runtime/scripts/runtime/verification/, Python + pi agent, about 5.2k lines). Audit: ~/.cache/gdad-mvp-questions/gddp-harness-audit.md.
STATE: The MVP question list and three audits are in ~/.cache/gdad-mvp-questions/. The uncommitted evaluator-contract.proposed.patch is still undecided. No node has a `why`.
ASK: Sab reviews all GDAD nodes for intent and the Architecture Map. Decide the port language for the evaluator (TypeScript rewrite vs. calling the Python harness).

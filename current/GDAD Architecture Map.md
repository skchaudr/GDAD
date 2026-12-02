GDAD · TypeScript rebuild of GDDP

# GDAD Architecture Map

How to choose each piece of the architecture and stack, what got proposed along the way, and what it landed on. Every item is tagged by where it came from.

Repo items come from Fable's read of the GDDP repo. I haven't seen the repo, so check those against it.

Show

How to choose

The discovery process

## Same five steps for every piece, answered with GDAD's real answers

The left column is the general method. The right column is what it produces when you feed it GDAD's actual constraints instead of generic ones.

1. Step 1

   ### Start from the catalog

   There is a standard list of architecture styles. Most architects start there.

   One codebaseLayeredHexagonal / Clean / OnionPipelineMicrokernelModular monolith

   Across processesClient-serverEvent-drivenMicroservicesServerlessSpace-based

   StateEvent sourcingCQRSState machine
2. Step 2

   ### Answer three questions from the project

   These are the scoring criteria. Generic answers give a generic design.

   What must never change silently?
   - RepoThe three records GDAD writes: executor result, receipt, journal line. Strict, versioned, checked at every boundary.
   - RepoThe node is different. You write it by hand, so it's read tolerantly.

   What will change?
   - RepoThe executor command and the evaluator model. Both are config strings.

   What matters most, ranked?
   - RepoThe nine invariants. Invariants 8 and 4, the ones GDDP actually broke, break ties.
   - YouExtreme pragmatism: the least machinery that does the job.
3. Step 3

   ### Shortlist against the answers

   Keep what matches the answers and cross off the rest, with a reason for each.

   Keep**Pipeline**Node, execute, evaluate, receipt is a fixed sequence of stages.

   Keep, as one rule**Hexagonal idea**A pure center that doesn't know which executor it's using.

   Keep**Event sourcing**Status is derived from the journal and receipts.

   Keep**State machine**One lifecycle every node travels.

   Cut**Microkernel**The executor is a config string, not a plugin system.

   Cut**Layered**The flow is a sequence of stages, not tiers.

   Cut**Microservices, serverless, space-based**Single-user tool with no distributed scale.
   - ProposedThese verdicts. To compare the survivors, rate each on your top qualities (testability, simplicity, auditability), the way Richards & Ford's *Fundamentals of Software Architecture* star-rates styles.
4. Step 4

   ### Take the smallest dose

   Use the least structure that still delivers the benefit.
   - RepoThe hexagonal idea becomes one import rule on `derive()`, not a tree of folders.
   - RepoSwappable parts become one command template, not four ports with adapters.
   - RepoGuards only for failures you've seen or know are coming, and those go in up front.
5. Step 5

   ### Encode it so it can't drift

   A decision only holds if something checks it.
   - ProposedAn ADR: a few lines on what was chosen and why.
   - ProposedA lint rule (dependency-cruiser) that fails the build if `derive()` imports disk, git, or LLM code.
   - YouTests written blind, before the implementation exists.

What got proposed

First pass vs. landed

## The first proposal shrank once real answers came in

My first pass ran the same questions from scratch. Fable ran them against the repo. The difference is the lesson: same method, real answers, much smaller result.

First pass · Claude, from scratch Landed

Structure Six folders: contracts, core, ports, adapters, app, cli →

RepoOne pure function plus one import rule

Swappable parts Ports for executor, evaluator, store, viewer →

RepoTwo config strings and one command template

Contracts Node and records all treated as strict contracts →

RepoRecords strict, node tolerant. Proposed floor: a node missing criteria or milestones fails loudly.

Guards Add one after a failure shows up →

RepoKnown failures guarded up front: duplicate dispatch, index.lock, evaluator crash isolation

Operator A `cli/` folder and nothing else →

RepoViewer feed, accept and reject with cascade, provisional state

Walking skeleton Fake executor and fake evaluator →

RepoStand-ins are fine, but the receipt must be real. A receipt nobody read was GDDP's failure.

Zod Offered as a library pick →

YouFollows from your TypeScript decision. Fable flagged it as a language call because the old repo is Python.

The landed shape

## A pipeline with one pure function at the center

Work flows around the loop. Status is never stored; `derive()` computes it from the records. Select any box to see its contract.

Scroll the diagram sideways

Tech stack

## One tool per job

Each row is a job the codebase needs done. Open rows are still yours to decide.

| Source | Job | Pick | Alternatives |
| --- | --- | --- | --- |
| You | Language | TypeScript | GDDP was Python |
| Proposed | Contracts: type, runtime check, JSON Schema | Zod | Valibot, ArkType, TypeBox |
| Open | Runtime | Node or Bun | Bun runs TypeScript directly |
| Proposed | Tests | Vitest | Jest |
| Proposed | Testing the tests | fast-check, Stryker | Property tests, mutation tests |
| Open | Node lifecycle in code | XState or a plain function | Library earns its place if the lifecycle grows |
| You | Drawing the lifecycle | Stately Studio | Drawing board only. The machine's code lives in the repo. |
| Proposed | Running executors | execa | Node's child_process |
| Proposed | Git | git CLI | Same commands you already use |
| Repo | Storage | Files | No database |
| Proposed | File formats | YAML for nodes, JSON and JSONL for records | YAML for hand-writing, JSON for machine-writing |
| Proposed | Architecture guard | dependency-cruiser | One rule: keep `derive()` pure |

Codebase design patterns

## Which pattern serves which need

Every pattern earns its place by serving at least one of the project's needs.

| Source | Pattern | In GDAD | Fail loud | Auditable | Deter­ministic | Swappable | Testable | You in control |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Proposed | Parse at the boundary | Zod checks each record as it enters, once |  |  |  |  |  |  |
| Repo | Discriminated union | A result is reached or blocked; an unhandled case won't compile |  |  |  |  |  |  |
| Repo | Reducer | `derive()` folds records into status |  |  |  |  |  |  |
| Repo | Append-only records | Never edit, only add; a restore is a new line |  |  |  |  |  |  |
| Repo | Command template | Each executor is one config string |  |  |  |  |  |  |
| Proposed | Schema versioning | Every record carries a version number |  |  |  |  |  |  |
| You | State machine | One node lifecycle; a missing arrow is an undecided case |  |  |  |  |  |  |

Build order

## From contracts to a running loop

Each step proves the one before it.

1. Step 1**Pin the records**

   Executor result first, then the receipt and the journal line.

   You
2. Step 2**Build derive()**

   Tests written blind, then the implementation.

   Repo
3. Step 3**Walking skeleton**

   One node, one milestone, stand-ins allowed. A real receipt lands, the frontier moves, the viewer shows it.

   Repo
4. Step 4**Swap in the real parts**

   The real executor first, then the real evaluator.

   Proposed
5. Step 5**Close the loop**

   Accept and reject with cascade, retries, corrective nodes.

   Repo

- RepoGuards for duplicate dispatch, index.lock, and evaluator crash isolation go in from day one.

Still your call

- OpenThe executor result's full field list.
- OpenProvisional nodes: an extra stop at the front of the one lifecycle, or a lifecycle of their own.
- OpenXState in the runtime, or a plain function.
- OpenNode or Bun.
- OpenHow many retries before a node is marked blocked.

Sources: your decisions in this conversation, Fable's read of the GDDP repo, and my proposals. Nothing here was checked against the repo directly.
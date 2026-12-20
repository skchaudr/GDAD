# GDAD terminology

## Status and authority

This index records the project owner's definitions and account supplied in the
Delta conversation accompanying its creation. It preserves vocabulary, not a
completed architecture or independently verified vendor specification.

GDAD's relationship to MyGraph is not yet established in this conversation.
This document does not supersede MyGraph's root product documents. The expansion
of the acronym GDAD is Graph Driven Agentic Development, per the README.

See [origins and intent](GDAD-ORIGINS.md) for the motivating history.

## Terms

| Term | Meaning in this discussion |
| --- | --- |
| **GDAD** | A project-legibility tool whose stated goals are to preserve intent, detect and correct drift, and maintain functional and semantic integrity while preserving agent momentum. It is not intended to own agent/execution lifecycles or session lifecycles. How it achieves these goals remains to be discussed. |
| **Project map / milestone graph** | A human- and machine-legible statement of project intent. Nodes represent sets of acceptance criteria. Fulfilling the full graph is intended to yield a working product, feature, or tool; visual polish is not inherently required. |
| **Acceptance criteria** | The requirements represented by a node that must be fulfilled for it to be valid or accepted. The precise evidence requirements and acceptance protocol are not yet defined here. |
| **Agent momentum** | Continued useful progress without unnecessary waits for a human to return. The originating example is a remote agent producing work and a local agent proactively reviewing it, enabling correction or onward progress. Not a license to continue without evidence. |
| **Unlocking** | Progression to the next eligible node after demonstrable completion of the current work, analogous to unlocking a level or region in a game. Dependency and eligibility rules are by successful evaluation aka passing or provisionally passing verdict. Acceptance still solely belongs to the human, but provisional nodes enable sanity-checked work via our evaluator to endorse the executor to move forwards. |
| **Provisionally passing** | The equivalent of saying the agent did quality work that is aligned with project intent; project-breaking changes were not discovered, nor was project drift detected. This means the work was aligned with what the node was asking, meaning the work merits moving forward to the next part of the project to continue building. This is not a finalized, conclusive acceptance of the work, only human-review provides true acceptance.   |
| **Evaluator / evaluation harness** | The mechanism for assessing work against intent and acceptance requirements. The evaluator from v1 was unusually reliable relative to other parts of the project. |
| **Observability / legibility** | Making actual work and evaluation progress visible and understandable to humans and machines. A request to dispatch must not be confused with evidence that dispatch occurred. Black-box operation and silent non-execution are motivating failures. |

## Distinctions to retain

- Preserving momentum is not equivalent to maximizing dispatch volume.
- A branch or PR exists does not mean its work has earned acceptance.
- A dispatch request is not evidence of actual execution.
- Provisional passing must not silently become final acceptance.
- Typed evaluator output and confidence are relevant capabilities; no acceptance
  thresholds, calibration guarantees, or automatic merge policy have been agreed.
- A legibility and integrity tool need not own the workers or their sessions.
  The integration boundary remains open.

# The architecture can remain remarkably small

I would preserve these properties:

* Every node uses the same schema.
* Every node follows the same lifecycle.
* Every node is independently evaluable.
* Acceptance criteria may reference other nodes.
* Parent state is derived from child evidence and its own evaluation.
* Recursion depth is a configurable constraint.

No separate parent-node class, subnode executor, hierarchical evaluator protocol, or independently mutable parent status.

The depth cap bounds nesting, although it doesn't eliminate the need to define release, rejection, and dependency semantics. Those remain real design questions.

It also strengthens proactive evaluation

Imagine an evaluator inspecting a newly authored node and determining that three of its acceptance criteria are straightforward behavioral checks, but the fourth constitutes a substantial implementation in its own right.

It could propose promoting that fourth criterion into a subnode, complete with its own why, scope, acceptance criteria, milestones, and independently generated evals.

That makes decomposition itself an evaluator capability, subject to human approval.

And unlike conventional agent-driven task decomposition, the resulting work doesn’t disappear into an executor’s private context or get compressed into a handoff summary. It becomes part of the canonical, inspectable development graph.

I think that’s the strongest justification for recursion in GDAD. It isn’t about making the graph prettier or supporting arbitrary nesting. It’s about preserving governance at the same granularity at which meaningful work occurs.

The parent remains a substantial capability boundary without becoming a substantial execution burden.

# A Clean Fit 

I actually think recursive subnodes fit GDAD quite naturally,
particularly if we introduce them through `acceptance_criteria` rather
than creating an entirely separate hierarchy of epics, tasks, and
subtasks.

## Why Not `depends_on` 

Your proposal gives us two orthogonal relationships:

- depends_on — horizontal relationship: What other work must be satisfied before this node becomes eligible?
- `acceptance_criteria` — vertical relationship: What must be accomplished for this node itself to be considered satisfied?

A subnode would simply be a more substantial expression of an acceptance criterion — one that warrants its own scope, intent, execution, and evaluation.

1. Extending the existing schema

Take m4-author-and-see, which currently encompasses node reading, writing, graph construction, visualization, and live refresh. m4-author-and-see.yaml

Rather than discarding that node, we could retain it as a meaningful capability boundary.

node:
id: m4-author-and-see
title: Author and inspect the graph
why: >
Humans must be able to author, understand and
inspect the development graph independently
of execution.
depends_on: []
`acceptance_criteria`: - id: "1"
criterion: Nodes can be read and validated.
node_ref: m4-node-reader - id: "2"
criterion: Nodes can be created and updated.
node_ref: m4-node-writer - id: "3"
criterion: Graph structure can be analyzed.
node_ref: m4-graph-analysis - id: "4"
criterion: Graphs can be visualized and inspected.
node_ref: m4-graph-viewer - id: "5"
criterion: Changes appear without restarting.
node_ref: m4-live-refresh - id: "6"
criterion: >
The complete authoring and inspection
workflow functions coherently.
milestones: []

Notice that not every acceptance criterion references a subnode. Some remain directly evaluable at the parent level.

That allows decomposition to be proportional to the complexity of the work.

2. Subnodes are just nodes

A referenced subnode would use the exact same schema.

node:
id: m4-node-writer
title: Create and update node definitions
why: >
Node authoring must preserve human intent
and produce schema-compliant artifacts.
depends_on: - m4-node-reader
`acceptance_criteria`: - id: "1"
criterion: New nodes conform to the schema. - id: "2"
criterion: Existing nodes can be updated. - id: "3"
criterion: Invalid writes are rejected. - id: "4"
criterion: Read-write round trips preserve intent.
milestones: # Independently defined milestone checks

There is no special SubNode type. No separate lifecycle machine. No separate execution protocol.

If the node writer itself becomes sufficiently complex, one of its `acceptance_criteria` can reference another node.

The recursion emerges from the relationships rather than from introducing new categories of objects.

3. The resulting graph

m4: Author and inspect the graph
│
├── m4.1: Node reader
│ │
│ ├── m4.2: Node writer
│ │
│ └── m4.3: Graph construction
│ │
│ ├── m4.4: Graph analysis
│ │
│ └── m4.5: Visualization
│ │
│ └── m4.6: Inspection
│ │
│ └── m4.7: Live refresh
│
└── Parent-level integration evaluation

The parent owns the capability-level intent. The children own independently executable and evaluable units of work. Dependencies among children establish their execution order.

The viewer could collapse the entire structure into m4 or expand it into its constituent graph.

4. Where this gets particularly interesting for the evaluator

The evaluator now has opportunities to operate at different levels of abstraction.

Level Evaluation responsibility
Parent before execution Is the decomposition sufficient to achieve the parent’s why?
Subnode before execution Generate independent, node-specific evals.
Subnode during execution Evaluate milestones and detect drift.
Subnode after execution Adjudicate criteria and implementation integrity.
Parent after child completion Evaluate composition, integration, and overarching intent.

All children passing does not necessarily mean the parent passes.

The reader, writer, graph analyzer, and viewer could all independently satisfy their criteria while failing to compose into a coherent authoring experience.

That is precisely where parent-level evaluation becomes valuable. It evaluates properties that only emerge from the integration of the children.

It also gives proactive evaluation a particularly interesting responsibility: identifying when an acceptance criterion is too substantial, ambiguous, or independently testable to remain merely a criterion and proposing its promotion into a subnode.

5. Preserving deterministic state

Given our previous problems with independently mutable state, I would keep the parent-child relationship declarative.

Property Source
Parent-child relationship Acceptance criterion reference
Execution order depends_on
Child completion Child’s derived state
Parent criterion satisfaction Derived from referenced child
Parent completion Child satisfaction plus parent-level evaluation
Progress Computed from underlying records

No manually synchronized parent status. No independently mutable completion counters. No second state machine dedicated to hierarchical nodes.

The existing derive() philosophy remains intact: status is derived, never independently stored.

The graph validator would additionally need to detect recursive containment cycles and dependency deadlocks introduced through containment.

6. Why I prefer this to a separate subnodes field

A conventional hierarchy might introduce:

children:

- m4-node-reader
- m4-node-writer

But that only communicates membership. It doesn’t communicate why those children exist or what their completion establishes.

Referencing children through `acceptance_criteria` creates a traceable chain:

Project intent
↓
Parent node intent
↓
Acceptance criterion
↓
Subnode intent
↓
Subnode `acceptance_criteria`
↓
Independent evaluation evidence

You can recursively trace implementation evidence back to the original intent that justified the work.

And that is extremely aligned with GDAD’s purpose.

The seven existing nodes could therefore remain relatively large capability packages without forcing executors or evaluators to consume them as monolithic units. Their decomposition becomes visible, independently evaluable, and recursively refinable.

The schema change I’m proposing is essentially one optional field:

`acceptance_criteria`:

- id: string
  criterion: string
  node_ref: optional<NodeId>

I haven’t inspected the complete canonical schema/node.yaml, so node_ref is a proposed extension rather than confirmed existing syntax. The precise semantics of parent release, provisional child completion, and cross-level dependencies also remain architectural decisions.

But conceptually, I think your approach is elegant: a subnode is an acceptance criterion expanded into an independently governed unit of work.

// The graph as JSON for a viewer: a derived view, rewritten from nodes/ and the records.
import type { Criterion, Decision, Finding, State } from './types.ts';
import { renderDetail, type ViewInput } from './view.ts';

export type ExportNode = {
  id: string;
  /** The title, under the name graph viewers read. */
  label: string;
  title: string;
  why?: string;
  scope: string;
  depends_on: string[];
  dependents: string[];
  acceptance_criteria: Criterion[];
  milestones: string[];
  file: string;
  malformed: boolean;
  state: State;
  provisional: boolean;
  eligible: boolean;
  /** Index into layers, or null when the node is unordered. */
  layer: number | null;
  attempts: number;
  attempt?: string;
  decision?: Omit<Decision, 'v' | 'type'>;
  /** Findings that name this node. */
  findings: Finding[];
  /** The same text `gdad show <id>` prints. */
  detail: string[];
};

export type GraphExport = {
  gdad: 1;
  generated_at: string;
  eligible: string[];
  layers: string[][];
  unordered: string[];
  findings: Finding[];
  nodes: ExportNode[];
  /** source is the dependency, target the node that depends on it. Only edges between existing nodes. */
  links: { source: string; target: string; relation: 'depends_on' }[];
};

export function toGraphJson(input: ViewInput): GraphExport {
  const { graph } = input;
  const layerOf = new Map<string, number>();
  graph.layers.forEach((layer, i) => layer.forEach((id) => layerOf.set(id, i)));
  const nodes: ExportNode[] = [];
  const links: GraphExport['links'] = [];
  for (const [id, node] of graph.nodes) {
    const status = input.statuses.get(id)!;
    const out: ExportNode = {
      id,
      label: node.title,
      title: node.title,
      scope: node.scope,
      depends_on: node.depends_on,
      dependents: graph.dependents.get(id) ?? [],
      acceptance_criteria: node.acceptance_criteria,
      milestones: node.milestones,
      file: node.file,
      malformed: node.malformed,
      state: status.state,
      provisional: status.provisional,
      eligible: input.eligible.includes(id),
      layer: layerOf.get(id) ?? null,
      attempts: status.attempts,
      findings: input.findings.filter((f) => f.nodes.includes(id)),
      detail: renderDetail(id, input),
    };
    if (node.why !== undefined) out.why = node.why;
    if (status.attempt !== undefined) out.attempt = status.attempt;
    if (status.decision !== undefined) {
      const { v: _v, type: _type, ...decision } = status.decision;
      out.decision = decision;
    }
    nodes.push(out);
    for (const dep of new Set(node.depends_on)) {
      if (dep !== id && graph.nodes.has(dep)) links.push({ source: dep, target: id, relation: 'depends_on' });
    }
  }
  return {
    gdad: 1,
    generated_at: input.now.toISOString(),
    eligible: input.eligible,
    layers: graph.layers,
    unordered: graph.unordered,
    findings: input.findings,
    nodes,
    links,
  };
}

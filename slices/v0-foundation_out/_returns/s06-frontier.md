=== FILE: src/frontier.ts ===
```ts
import type { Finding, Graph } from './types.ts';

/**
 * Computes the ids of nodes eligible to be worked on, in ascending string order.
 * Eligibility is derived solely from the graph structure and the caller-supplied
 * releases predicate; graph.unordered is intentionally not consulted.
 */
export function frontier(graph: Graph, releases: (id: string) => boolean): string[] {
  const eligibleIds: string[] = [];

  for (const [id, node] of graph.nodes) {
    if (node.malformed) {
      continue;
    }
    if (releases(id)) {
      continue;
    }

    let allExistingDependenciesRelease = true;
    for (const dependencyId of node.depends_on) {
      // Missing dependencies are reported by buildGraph and do not block eligibility here.
      if (!graph.nodes.has(dependencyId)) {
        continue;
      }
      if (!releases(dependencyId)) {
        allExistingDependenciesRelease = false;
        break;
      }
    }

    if (allExistingDependenciesRelease) {
      eligibleIds.push(id);
    }
  }

  return eligibleIds.sort();
}

/**
 * Reports nodes that release their dependents while one or more of their
 * existing dependencies do not.
 */
export function statusFindings(graph: Graph, releases: (id: string) => boolean): Finding[] {
  const findings: Finding[] = [];
  const sortedIds = Array.from(graph.nodes.keys()).sort();

  for (const id of sortedIds) {
    const node = graph.nodes.get(id);
    if (node === undefined) {
      continue;
    }
    if (!releases(id)) {
      continue;
    }

    const seenDependencies = new Set<string>();
    for (const dependencyId of node.depends_on) {
      if (seenDependencies.has(dependencyId)) {
        continue;
      }
      seenDependencies.add(dependencyId);

      // Missing dependencies are ignored here because buildGraph already reports them.
      if (!graph.nodes.has(dependencyId)) {
        continue;
      }
      if (!releases(dependencyId)) {
        findings.push({
          kind: 'ahead_of_dependency',
          nodes: [id, dependencyId],
          file: node.file,
          detail: `${id} releases its dependents but its dependency ${dependencyId} does not`,
        });
      }
    }
  }

  return findings;
}
```
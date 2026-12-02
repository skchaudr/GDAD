=== FILE: src/graph.ts ===
```ts
import type { Finding, Graph, GraphResult, Node } from './types.ts';

function compareAsc(left: string, right: string): number {
  return left < right ? -1 : left > right ? 1 : 0;
}

/**
 * Find all strongly connected components of size >= 2 using iterative Tarjan's
 * algorithm so deeply chained graphs cannot overflow the call stack.
 */
function findCycleComponents(
  ids: readonly string[],
  existingDeps: ReadonlyMap<string, readonly string[]>,
): string[][] {
  let nextIndex = 0;
  const indexMap = new Map<string, number>();
  const lowlinkMap = new Map<string, number>();
  const onStack = new Set<string>();
  const tarjanStack: string[] = [];
  const components: string[][] = [];

  type Frame = {
    node: string;
    neighbors: readonly string[];
    neighborIndex: number;
  };

  for (const startId of ids) {
    if (indexMap.has(startId)) {
      continue;
    }

    const callStack: Frame[] = [
      {
        node: startId,
        neighbors: existingDeps.get(startId) ?? [],
        neighborIndex: 0,
      },
    ];
    indexMap.set(startId, nextIndex);
    lowlinkMap.set(startId, nextIndex);
    nextIndex += 1;
    tarjanStack.push(startId);
    onStack.add(startId);

    while (callStack.length > 0) {
      const frame = callStack[callStack.length - 1];
      if (frame === undefined) {
        break;
      }

      if (frame.neighborIndex < frame.neighbors.length) {
        const neighbor = frame.neighbors[frame.neighborIndex];
        frame.neighborIndex += 1;
        if (neighbor === undefined) {
          continue;
        }

        if (!indexMap.has(neighbor)) {
          indexMap.set(neighbor, nextIndex);
          lowlinkMap.set(neighbor, nextIndex);
          nextIndex += 1;
          tarjanStack.push(neighbor);
          onStack.add(neighbor);
          callStack.push({
            node: neighbor,
            neighbors: existingDeps.get(neighbor) ?? [],
            neighborIndex: 0,
          });
        } else if (onStack.has(neighbor)) {
          const currentLow = lowlinkMap.get(frame.node);
          const neighborIndex = indexMap.get(neighbor);
          if (currentLow !== undefined && neighborIndex !== undefined && neighborIndex < currentLow) {
            lowlinkMap.set(frame.node, neighborIndex);
          }
        }
      } else {
        callStack.pop();
        const nodeLow = lowlinkMap.get(frame.node);
        const nodeIndex = indexMap.get(frame.node);

        if (nodeLow !== undefined && nodeIndex !== undefined && nodeLow === nodeIndex) {
          const component: string[] = [];
          while (tarjanStack.length > 0) {
            const member = tarjanStack.pop();
            if (member === undefined) {
              break;
            }
            onStack.delete(member);
            component.push(member);
            if (member === frame.node) {
              break;
            }
          }
          if (component.length >= 2) {
            component.sort();
            components.push(component);
          }
        }

        const parentFrame = callStack[callStack.length - 1];
        if (parentFrame !== undefined && nodeLow !== undefined) {
          const parentLow = lowlinkMap.get(parentFrame.node);
          if (parentLow !== undefined && nodeLow < parentLow) {
            lowlinkMap.set(parentFrame.node, nodeLow);
          }
        }
      }
    }
  }

  components.sort((left, right) => compareAsc(left[0] ?? '', right[0] ?? ''));
  return components;
}

export function buildGraph(nodes: Node[]): GraphResult {
  const nodesById = new Map<string, Node[]>();
  for (const node of nodes) {
    const existing = nodesById.get(node.id);
    if (existing !== undefined) {
      existing.push(node);
    } else {
      nodesById.set(node.id, [node]);
    }
  }

  const duplicateIds: string[] = [];
  for (const [id, group] of nodesById) {
    if (group.length > 1) {
      duplicateIds.push(id);
    }
  }

  if (duplicateIds.length > 0) {
    duplicateIds.sort();
    const findings: Finding[] = [];
    for (const id of duplicateIds) {
      const group = nodesById.get(id);
      const firstNode = group?.[0];
      if (group === undefined || firstNode === undefined) {
        continue;
      }
      const files = group.map((entry) => entry.file).join(', ');
      findings.push({
        kind: 'duplicate_id',
        nodes: [id],
        file: firstNode.file,
        detail: `duplicate node id "${id}" in ${files}`,
      });
    }
    return { ok: false, findings };
  }

  const sortedIds = Array.from(nodesById.keys()).sort();
  const nodeMap = new Map<string, Node>();
  const dependentsMap = new Map<string, string[]>();
  const existingDeps = new Map<string, string[]>();
  const remainingDeps = new Map<string, number>();

  for (const id of sortedIds) {
    const group = nodesById.get(id);
    const node = group?.[0];
    if (node !== undefined) {
      nodeMap.set(id, node);
    }
    dependentsMap.set(id, []);
    existingDeps.set(id, []);
    remainingDeps.set(id, 0);
  }

  const findings: Finding[] = [];

  for (const id of sortedIds) {
    const node = nodeMap.get(id);
    if (node === undefined) {
      continue;
    }

    const seen = new Set<string>();
    const depsForNode = existingDeps.get(id);
    let unresolvedCount = 0;

    for (const depId of node.depends_on) {
      if (seen.has(depId)) {
        continue;
      }
      seen.add(depId);

      if (depId === id) {
        unresolvedCount += 1;
        findings.push({
          kind: 'self_dependency',
          nodes: [id],
          file: node.file,
          detail: `node "${id}" depends on itself`,
        });
        continue;
      }

      if (!nodeMap.has(depId)) {
        findings.push({
          kind: 'missing_dependency',
          nodes: [id, depId],
          file: node.file,
          detail: `node "${id}" depends on missing node "${depId}"`,
        });
        continue;
      }

      unresolvedCount += 1;
      depsForNode?.push(depId);
      dependentsMap.get(depId)?.push(id);
    }

    remainingDeps.set(id, unresolvedCount);
  }

  const cycleComponents = findCycleComponents(sortedIds, existingDeps);
  for (const component of cycleComponents) {
    findings.push({
      kind: 'cycle',
      nodes: component,
      detail: `cycle among ${component.join(', ')}`,
    });
  }

  const layers: string[][] = [];
  let currentLayer: string[] = [];
  for (const id of sortedIds) {
    if (remainingDeps.get(id) === 0) {
      currentLayer.push(id);
    }
  }

  while (currentLayer.length > 0) {
    layers.push(currentLayer);
    const nextLayer: string[] = [];

    for (const id of currentLayer) {
      const directDependents = dependentsMap.get(id) ?? [];
      for (const dependentId of directDependents) {
        const count = remainingDeps.get(dependentId);
        if (count === undefined) {
          continue;
        }
        const nextCount = count - 1;
        remainingDeps.set(dependentId, nextCount);
        if (nextCount === 0) {
          nextLayer.push(dependentId);
        }
      }
    }

    nextLayer.sort();
    currentLayer = nextLayer;
  }

  const unordered: string[] = [];
  for (const id of sortedIds) {
    const count = remainingDeps.get(id);
    if (count !== undefined && count > 0) {
      unordered.push(id);
    }
  }

  const graph: Graph = {
    nodes: nodeMap,
    dependents: dependentsMap,
    layers,
    unordered,
  };

  return { ok: true, graph, findings };
}

export function dependenciesOf(graph: Graph, id: string): string[] {
  if (!graph.nodes.has(id)) {
    return [];
  }

  const visited = new Set<string>([id]);
  const result: string[] = [];
  const stack: string[] = [id];

  while (stack.length > 0) {
    const current = stack.pop();
    if (current === undefined) {
      break;
    }

    const node = graph.nodes.get(current);
    if (node === undefined) {
      continue;
    }

    for (const depId of node.depends_on) {
      if (graph.nodes.has(depId) && !visited.has(depId)) {
        visited.add(depId);
        result.push(depId);
        stack.push(depId);
      }
    }
  }

  result.sort();
  return result;
}

export function dependentsOf(graph: Graph, id: string): string[] {
  if (!graph.nodes.has(id)) {
    return [];
  }

  const visited = new Set<string>([id]);
  const result: string[] = [];
  const stack: string[] = [id];

  while (stack.length > 0) {
    const current = stack.pop();
    if (current === undefined) {
      break;
    }

    const directDependents = graph.dependents.get(current) ?? [];
    for (const dependentId of directDependents) {
      if (graph.nodes.has(dependentId) && !visited.has(dependentId)) {
        visited.add(dependentId);
        result.push(dependentId);
        stack.push(dependentId);
      }
    }
  }

  result.sort();
  return result;
}
```
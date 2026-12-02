=== FILE: src/node.ts ===
```ts
import { readdirSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';
import { parse } from 'yaml';
import type { Criterion, Finding, Node } from './types.ts';

const KNOWN_NODE_KEYS = new Set([
  'id',
  'title',
  'why',
  'depends_on',
  'scope',
  'acceptance_criteria',
  'milestones',
]);

function isPlainObject(value: unknown): value is Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return false;
  }
  const prototype = Object.getPrototypeOf(value);
  return prototype === Object.prototype || prototype === null;
}

function firstLineOfError(error: unknown): string {
  if (!(error instanceof Error)) {
    return '';
  }
  return error.message.split(/\r?\n/)[0]?.trim() ?? '';
}

function parseRequiredString(
  rawNode: Record<string, unknown>,
  field: 'title' | 'scope',
  file: string,
  findingNodes: string[],
  findings: Finding[],
): string {
  if (!Object.hasOwn(rawNode, field)) {
    findings.push({
      kind: 'missing_field',
      nodes: findingNodes,
      file,
      field,
      detail: `${field} is missing`,
    });
    return '';
  }

  const value = rawNode[field];
  if (typeof value !== 'string') {
    findings.push({
      kind: 'wrong_type',
      nodes: findingNodes,
      file,
      field,
      detail: `${field} must be a string`,
    });
    return '';
  }

  return value;
}

function parseStringArray(
  rawNode: Record<string, unknown>,
  field: 'depends_on' | 'milestones',
  file: string,
  findingNodes: string[],
  findings: Finding[],
): string[] {
  if (!Object.hasOwn(rawNode, field)) {
    findings.push({
      kind: 'missing_field',
      nodes: findingNodes,
      file,
      field,
      detail: `${field} is missing`,
    });
    return [];
  }

  const value = rawNode[field];
  if (!Array.isArray(value)) {
    findings.push({
      kind: 'wrong_type',
      nodes: findingNodes,
      file,
      field,
      detail: `${field} must be an array`,
    });
    return [];
  }

  const items: string[] = [];
  for (let index = 0; index < value.length; index += 1) {
    const item: unknown = value[index];
    if (typeof item === 'string') {
      items.push(item);
    } else {
      const itemField = `${field}[${index}]`;
      findings.push({
        kind: 'wrong_type',
        nodes: findingNodes,
        file,
        field: itemField,
        detail: `${itemField} must be a string`,
      });
    }
  }

  return items;
}

function parseAcceptanceCriteria(
  rawNode: Record<string, unknown>,
  file: string,
  findingNodes: string[],
  findings: Finding[],
): Criterion[] {
  if (!Object.hasOwn(rawNode, 'acceptance_criteria')) {
    findings.push({
      kind: 'missing_field',
      nodes: findingNodes,
      file,
      field: 'acceptance_criteria',
      detail: 'acceptance_criteria is missing',
    });
    return [];
  }

  const value = rawNode.acceptance_criteria;
  if (!Array.isArray(value)) {
    findings.push({
      kind: 'wrong_type',
      nodes: findingNodes,
      file,
      field: 'acceptance_criteria',
      detail: 'acceptance_criteria must be an array',
    });
    return [];
  }

  const criteria: Criterion[] = [];
  for (let index = 0; index < value.length; index += 1) {
    const item: unknown = value[index];
    const itemField = `acceptance_criteria[${index}]`;

    if (!isPlainObject(item)) {
      findings.push({
        kind: 'wrong_type',
        nodes: findingNodes,
        file,
        field: itemField,
        detail: `${itemField} must be an object`,
      });
      continue;
    }

    const hasValidId =
      Object.hasOwn(item, 'id') && typeof item.id === 'string' && item.id.length > 0;
    const hasValidCriterion =
      Object.hasOwn(item, 'criterion') && typeof item.criterion === 'string';

    if (!hasValidId || !hasValidCriterion) {
      let detail: string;
      if (!hasValidId && !hasValidCriterion) {
        detail = `${itemField} must have a non-empty string id and a string criterion`;
      } else if (!hasValidId) {
        detail = `${itemField} must have a non-empty string id`;
      } else {
        detail = `${itemField} must have a string criterion`;
      }

      findings.push({
        kind: 'wrong_type',
        nodes: findingNodes,
        file,
        field: itemField,
        detail,
      });
      continue;
    }

    for (const key of Object.keys(item)) {
      if (key !== 'id' && key !== 'criterion') {
        const extraField = `${itemField}.${key}`;
        findings.push({
          kind: 'unknown_field',
          nodes: findingNodes,
          file,
          field: extraField,
          detail: `${extraField} is not a known field`,
        });
      }
    }

    criteria.push({
      id: item.id as string,
      criterion: item.criterion as string,
    });
  }

  return criteria;
}

export function parseNode(text: string, file: string): { node: Node | null; findings: Finding[] } {
  let parsed: unknown;
  try {
    parsed = parse(text);
  } catch (error: unknown) {
    const reason = firstLineOfError(error);
    return {
      node: null,
      findings: [
        {
          kind: 'unreadable',
          nodes: [],
          file,
          detail: reason ? `Could not parse YAML: ${reason}` : 'Could not parse YAML',
        },
      ],
    };
  }

  if (!isPlainObject(parsed) || !Object.hasOwn(parsed, 'node') || !isPlainObject(parsed.node)) {
    return {
      node: null,
      findings: [
        {
          kind: 'no_node',
          nodes: [],
          file,
          detail: 'Document does not contain a top-level node mapping',
        },
      ],
    };
  }

  const rawNode = parsed.node;
  const findings: Finding[] = [];

  let id: string | null = null;
  if (!Object.hasOwn(rawNode, 'id')) {
    findings.push({
      kind: 'missing_field',
      nodes: [],
      file,
      field: 'id',
      detail: 'id is missing',
    });
  } else if (rawNode.id === '') {
    findings.push({
      kind: 'missing_field',
      nodes: [],
      file,
      field: 'id',
      detail: 'id is empty',
    });
  } else if (typeof rawNode.id !== 'string') {
    findings.push({
      kind: 'wrong_type',
      nodes: [],
      file,
      field: 'id',
      detail: 'id must be a string',
    });
  } else {
    id = rawNode.id;
  }

  const findingNodes = id !== null ? [id] : [];

  const title = parseRequiredString(rawNode, 'title', file, findingNodes, findings);

  let why: string | undefined;
  if (Object.hasOwn(rawNode, 'why')) {
    if (typeof rawNode.why === 'string') {
      why = rawNode.why;
    } else {
      findings.push({
        kind: 'wrong_type',
        nodes: findingNodes,
        file,
        field: 'why',
        detail: 'why must be a string',
      });
    }
  }

  const depends_on = parseStringArray(rawNode, 'depends_on', file, findingNodes, findings);
  const scope = parseRequiredString(rawNode, 'scope', file, findingNodes, findings);
  const acceptance_criteria = parseAcceptanceCriteria(rawNode, file, findingNodes, findings);
  const milestones = parseStringArray(rawNode, 'milestones', file, findingNodes, findings);

  for (const key of Object.keys(rawNode)) {
    if (!KNOWN_NODE_KEYS.has(key)) {
      findings.push({
        kind: 'unknown_field',
        nodes: findingNodes,
        file,
        field: key,
        detail: `${key} is not a known field`,
      });
    }
  }

  for (const key of Object.keys(parsed)) {
    if (key !== 'node') {
      findings.push({
        kind: 'unknown_field',
        nodes: findingNodes,
        file,
        field: key,
        detail: `${key} is not a known top-level field`,
      });
    }
  }

  if (id === null) {
    return { node: null, findings };
  }

  const node: Node = {
    id,
    title,
    ...(why !== undefined ? { why } : {}),
    depends_on,
    scope,
    acceptance_criteria,
    milestones,
    file,
    malformed: findings.length > 0,
  };

  return { node, findings };
}

export function loadNodes(dir: string): { nodes: Node[]; findings: Finding[] } {
  const entries = readdirSync(dir, { withFileTypes: true });
  const fileNames: string[] = [];

  for (const entry of entries) {
    if (!entry.name.endsWith('.yaml') && !entry.name.endsWith('.yml')) {
      continue;
    }
    if (entry.isFile()) {
      fileNames.push(entry.name);
    } else if (entry.isSymbolicLink()) {
      try {
        if (statSync(join(dir, entry.name)).isFile()) {
          fileNames.push(entry.name);
        }
      } catch {
        // Broken symlink: keep it so readFileSync reports an unreadable finding for the file.
        fileNames.push(entry.name);
      }
    }
  }

  fileNames.sort();

  const nodes: Node[] = [];
  const findings: Finding[] = [];

  for (const name of fileNames) {
    const filePath = join(dir, name);
    let text: string;
    try {
      text = readFileSync(filePath, 'utf8');
    } catch (error: unknown) {
      const reason = firstLineOfError(error);
      findings.push({
        kind: 'unreadable',
        nodes: [],
        file: filePath,
        detail: reason ? `Could not read file: ${reason}` : 'Could not read file',
      });
      continue;
    }

    const result = parseNode(text, filePath);
    if (result.node !== null) {
      nodes.push(result.node);
    }
    findings.push(...result.findings);
  }

  return { nodes, findings };
}
```
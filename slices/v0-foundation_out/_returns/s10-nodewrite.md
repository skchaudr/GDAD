=== FILE: src/nodewrite.ts ===
```ts
import * as fs from 'node:fs';
import * as path from 'node:path';
import { stringify } from 'yaml';
import type { NodeInput } from './types.ts';

// Node ids become file names and must be non-empty for the strict reader.
const NODE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]*$/;

function hasErrorCode(error: unknown, code: string): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'code' in error &&
    (error as { code?: unknown }).code === code
  );
}

export function validateNodeInput(input: NodeInput): string[] {
  const problems: string[] = [];

  if (!NODE_ID_PATTERN.test(input.id)) {
    problems.push(
      'Node id must start with an ASCII letter or digit and contain only ASCII letters, digits, ".", "_" or "-".',
    );
  }

  for (const [index, criterion] of input.acceptance_criteria.entries()) {
    if (criterion.id === '') {
      problems.push(`acceptance_criteria[${index}] has an empty id.`);
    }
  }

  return problems;
}

export function renderNode(input: NodeInput): string {
  const acceptanceCriteria = input.acceptance_criteria.map((entry) => ({
    id: entry.id,
    criterion: entry.criterion,
  }));

  // Build the mapping explicitly so keys stay in schema order and undefined `why` is omitted.
  const node =
    input.why === undefined
      ? {
          id: input.id,
          title: input.title,
          depends_on: [...input.depends_on],
          scope: input.scope,
          acceptance_criteria: acceptanceCriteria,
          milestones: [...input.milestones],
        }
      : {
          id: input.id,
          title: input.title,
          why: input.why,
          depends_on: [...input.depends_on],
          scope: input.scope,
          acceptance_criteria: acceptanceCriteria,
          milestones: [...input.milestones],
        };

  const yamlText = stringify({ node });
  return yamlText.endsWith('\n') ? yamlText : `${yamlText}\n`;
}

export function writeNode(
  dir: string,
  input: NodeInput,
): { ok: true; file: string } | { ok: false; problems: string[] } {
  const problems = validateNodeInput(input);
  if (problems.length > 0) {
    return { ok: false, problems };
  }

  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, `${input.id}.yaml`);
  const text = renderNode(input);

  try {
    // Exclusive create prevents overwriting an existing human-owned node file.
    fs.writeFileSync(file, text, { flag: 'wx' });
  } catch (error: unknown) {
    if (hasErrorCode(error, 'EEXIST')) {
      return { ok: false, problems: [`${file} already exists`] };
    }
    throw error;
  }

  return { ok: true, file };
}
```
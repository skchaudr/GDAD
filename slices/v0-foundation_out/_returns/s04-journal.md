=== FILE: src/journal.ts ===
```ts
import fs from 'node:fs';
import path from 'node:path';
import type { Finding, JournalEvent, Receipt } from './types.ts';
import { parseEvent, parseReceipt, serializeEvent } from './records.ts';

function isEnoent(error: unknown): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'code' in error &&
    (error as { code?: unknown }).code === 'ENOENT'
  );
}

function extractNodeIds(value: unknown): string[] {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    return [];
  }
  const node = (value as Record<string, unknown>).node;
  return typeof node === 'string' && node.length > 0 ? [node] : [];
}

export function readJournal(file: string): { events: JournalEvent[]; findings: Finding[] } {
  let content: string;
  try {
    content = fs.readFileSync(file, 'utf8');
  } catch (error) {
    if (isEnoent(error)) {
      return { events: [], findings: [] };
    }
    throw error;
  }

  const lines = content.split('\n');
  const events: JournalEvent[] = [];
  const findings: Finding[] = [];

  for (let index = 0; index < lines.length; index += 1) {
    const rawLine = lines[index];
    if (rawLine === undefined || rawLine.trim().length === 0) {
      continue;
    }

    const lineNumber = index + 1;
    let parsed: unknown;
    try {
      parsed = JSON.parse(rawLine);
    } catch {
      findings.push({
        kind: 'bad_record',
        nodes: [],
        file,
        line: lineNumber,
        detail: `line ${lineNumber} is not JSON`,
      });
      continue;
    }

    const result = parseEvent(parsed);
    if (!result.ok) {
      findings.push({
        kind: 'bad_record',
        nodes: extractNodeIds(parsed),
        file,
        line: lineNumber,
        detail: result.problems.join('; '),
      });
      continue;
    }

    events.push(result.event);
  }

  return { events, findings };
}

export function appendEvent(file: string, event: JournalEvent): void {
  const validated = parseEvent(event);
  if (!validated.ok) {
    throw new Error(`invalid journal event: ${validated.problems.join('; ')}`);
  }

  fs.mkdirSync(path.dirname(file), { recursive: true });

  // Inspect only the final byte so a torn trailing line is separated without reading the whole file.
  let needsLeadingNewline = false;
  let fd: number | undefined;
  try {
    fd = fs.openSync(file, 'r');
    const stats = fs.fstatSync(fd);
    if (stats.size > 0) {
      const lastByte = Buffer.alloc(1);
      fs.readSync(fd, lastByte, 0, 1, stats.size - 1);
      if (lastByte[0] !== 0x0a) {
        needsLeadingNewline = true;
      }
    }
  } catch (error) {
    if (!isEnoent(error)) {
      throw error;
    }
  } finally {
    if (fd !== undefined) {
      fs.closeSync(fd);
    }
  }

  const prefix = needsLeadingNewline ? '\n' : '';
  fs.appendFileSync(file, `${prefix}${serializeEvent(validated.event)}\n`, 'utf8');
}

export function readReceipts(dir: string): { receipts: Receipt[]; findings: Finding[] } {
  let entries: string[];
  try {
    entries = fs.readdirSync(dir);
  } catch (error) {
    if (isEnoent(error)) {
      return { receipts: [], findings: [] };
    }
    throw error;
  }

  const jsonNames = entries.filter((name) => name.endsWith('.json')).sort();
  const receipts: Receipt[] = [];
  const findings: Finding[] = [];

  for (const name of jsonNames) {
    const filePath = path.join(dir, name);
    let rawText: string;
    try {
      rawText = fs.readFileSync(filePath, 'utf8');
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      findings.push({
        kind: 'unreadable',
        nodes: [],
        file: filePath,
        detail: `cannot read receipt: ${message}`,
      });
      continue;
    }

    let parsed: unknown;
    try {
      parsed = JSON.parse(rawText);
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error);
      findings.push({
        kind: 'unreadable',
        nodes: [],
        file: filePath,
        detail: `receipt is not valid JSON: ${message}`,
      });
      continue;
    }

    const result = parseReceipt(parsed, filePath);
    if (!result.ok) {
      findings.push({
        kind: 'bad_record',
        nodes: extractNodeIds(parsed),
        file: filePath,
        detail: result.problems.join('; '),
      });
      continue;
    }

    receipts.push(result.receipt);
  }

  return { receipts, findings };
}
```
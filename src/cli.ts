import { mkdirSync, realpathSync, renameSync, watch, writeFileSync } from 'node:fs';
import { userInfo } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { parseArgs } from 'node:util';
import { activityState, pidAlive } from './activity.ts';
import { toGraphJson } from './export.ts';
import { frontier, statusFindings } from './frontier.ts';
import { buildGraph } from './graph.ts';
import { renderMarkdown } from './mermaid.ts';
import { appendEvent, readJournal, readReceipts } from './journal.ts';
import { loadNodes } from './node.ts';
import { writeNode } from './nodewrite.ts';
import { derive, releases } from './status.ts';
import type {
  Activity,
  ActivityKind,
  ActivityState,
  AttemptResult,
  AttemptStarted,
  Decision,
  DecisionKind,
  Finding,
  Graph,
  JournalEvent,
  Node,
  NodeInput,
  NodeStatus,
  Receipt,
} from './types.ts';
import { findingsBlock, renderDetail, renderSummary } from './view.ts';

export type Deps = {
  cwd: string;
  now: () => Date;
  user: string;
  isAlive: (pid: number) => boolean;
};

type Paths = {
  nodesDir: string;
  journalFile: string;
  receiptsDir: string;
};

type LoadedView = {
  graph: Graph;
  statuses: Map<string, NodeStatus>;
  eligible: string[];
  activity: ReadonlyMap<string, ActivityState>;
  findings: Finding[];
  now: Date;
};

const USAGE =
  'usage: gdad [-C <root>] [status | show <id> | graph [--watch] | new ... | start <id> ... | result <id> ... | activity <id> ... | accept|reject|defer|abandon <id> ...]';

function usage(err: (line: string) => void): number {
  err(USAGE);
  return 2;
}

function emit(write: (line: string) => void, lines: readonly string[]): void {
  for (const line of lines) {
    write(line);
  }
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function isEnoent(error: unknown): boolean {
  return (
    typeof error === 'object' &&
    error !== null &&
    'code' in error &&
    (error as { code?: unknown }).code === 'ENOENT'
  );
}

function loadView(
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): { ok: true; view: LoadedView } | { ok: false; code: number } {
  let loadedNodes: { nodes: Node[]; findings: Finding[] };
  try {
    loadedNodes = loadNodes(paths.nodesDir);
  } catch (error) {
    err(`gdad: cannot read ${paths.nodesDir}: ${errorMessage(error)}`);
    return { ok: false, code: 2 };
  }

  const graphResult = buildGraph(loadedNodes.nodes);
  if (!graphResult.ok) {
    emit(out, findingsBlock([...loadedNodes.findings, ...graphResult.findings]));
    err('gdad: duplicate node ids; graph not built');
    return { ok: false, code: 1 };
  }

  let journal: { events: JournalEvent[]; findings: Finding[] };
  try {
    journal = readJournal(paths.journalFile);
  } catch (error) {
    err(`gdad: cannot read ${paths.journalFile}: ${errorMessage(error)}`);
    return { ok: false, code: 2 };
  }

  let receipts: { receipts: Receipt[]; findings: Finding[] };
  try {
    receipts = readReceipts(paths.receiptsDir);
  } catch (error) {
    err(`gdad: cannot read ${paths.receiptsDir}: ${errorMessage(error)}`);
    return { ok: false, code: 2 };
  }

  const { graph, findings: graphFindings } = graphResult;
  const derived = derive([...graph.nodes.keys()], journal.events, receipts.receipts);
  const { statuses, findings: deriveFindings } = derived;
  const released = (id: string): boolean => releases(statuses.get(id)!);

  const eligible = frontier(graph, released).filter((id) => {
    const state = statuses.get(id)?.state;
    return state !== 'deferred' && state !== 'abandoned';
  });

  const now = deps.now();
  const activity = new Map<string, ActivityState>();
  for (const [id, status] of statuses) {
    if (status.state === 'running') {
      const state = activityState(status, now, deps.isAlive);
      if (state !== null) {
        activity.set(id, state);
      }
    }
  }

  const findings: Finding[] = [
    ...loadedNodes.findings,
    ...graphFindings,
    ...journal.findings,
    ...receipts.findings,
    ...deriveFindings,
    ...statusFindings(graph, released),
  ];

  return {
    ok: true,
    view: { graph, statuses, eligible, activity, findings, now },
  };
}

function readNodeStatus(
  journalFile: string,
  id: string,
  err: (line: string) => void,
): { ok: true; status: NodeStatus } | { ok: false; code: number } {
  let events: JournalEvent[];
  try {
    events = readJournal(journalFile).events;
  } catch (error) {
    err(`gdad: cannot read ${journalFile}: ${errorMessage(error)}`);
    return { ok: false, code: 2 };
  }
  const nodeEvents = events.filter((event) => event.node === id);
  const status = derive([id], nodeEvents, []).statuses.get(id)!;
  return { ok: true, status };
}

function appendAndReport(
  journalFile: string,
  id: string,
  event: JournalEvent,
  confirmation: string,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  try {
    appendEvent(journalFile, event);
  } catch (error) {
    err(`gdad: ${errorMessage(error)}`);
    return 2;
  }

  out(confirmation);

  let events: JournalEvent[];
  try {
    events = readJournal(journalFile).events;
  } catch (error) {
    err(`gdad: cannot read ${journalFile}: ${errorMessage(error)}`);
    return 2;
  }

  const nodeEvents = events.filter((entry) => entry.node === id);
  const postFindings = derive([id], nodeEvents, []).findings;
  if (postFindings.length > 0) {
    emit(out, findingsBlock(postFindings));
  }
  return 0;
}

function runStatus(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: { positionals: string[] };
  try {
    parsed = parseArgs({ args, options: {}, strict: true, allowPositionals: true });
  } catch {
    return usage(err);
  }
  if (parsed.positionals.length !== 0) {
    return usage(err);
  }

  const loaded = loadView(paths, deps, out, err);
  if (!loaded.ok) {
    return loaded.code;
  }
  emit(out, renderSummary(loaded.view));
  return 0;
}

function runShow(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: { positionals: string[] };
  try {
    parsed = parseArgs({ args, options: {}, strict: true, allowPositionals: true });
  } catch {
    return usage(err);
  }
  if (parsed.positionals.length !== 1) {
    return usage(err);
  }
  const id = parsed.positionals[0]!;

  const loaded = loadView(paths, deps, out, err);
  if (!loaded.ok) {
    return loaded.code;
  }
  if (!loaded.view.graph.nodes.has(id)) {
    err(`gdad: no node with id ${id}`);
    return 2;
  }
  emit(out, renderDetail(id, loaded.view));
  return 0;
}

/** Write <root>/graph.md and <root>/.gdad/graph.json; with --watch, rewrite them whenever nodes/ or the records change. */
function runGraph(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: { values: { watch?: boolean }; positionals: string[] };
  try {
    parsed = parseArgs({ args, options: { watch: { type: 'boolean' } }, strict: true, allowPositionals: true });
  } catch {
    return usage(err);
  }
  if (parsed.positionals.length !== 0) {
    return usage(err);
  }
  const root = dirname(paths.nodesDir);
  const mdFile = join(root, 'graph.md');
  const jsonFile = join(dirname(paths.journalFile), 'graph.json');
  const write = (): number => {
    const loaded = loadView(paths, deps, out, err);
    if (!loaded.ok) {
      return loaded.code;
    }
    writeAtomic(mdFile, renderMarkdown(loaded.view));
    writeAtomic(jsonFile, `${JSON.stringify(toGraphJson(loaded.view), null, 2)}\n`);
    out(`wrote ${mdFile} and ${jsonFile}`);
    return 0;
  };
  const code = write();
  if (!parsed.values.watch) {
    return code;
  }
  let timer: NodeJS.Timeout | undefined;
  const schedule = (file: string | null): void => {
    if (file !== null && /graph\.json/.test(file)) {
      return; // our own output
    }
    clearTimeout(timer);
    timer = setTimeout(() => {
      write();
    }, 150);
  };
  mkdirSync(paths.nodesDir, { recursive: true });
  mkdirSync(dirname(paths.journalFile), { recursive: true });
  watch(paths.nodesDir, { recursive: true }, (_event, file) => schedule(file));
  watch(dirname(paths.journalFile), { recursive: true }, (_event, file) => schedule(file));
  out(`watching ${paths.nodesDir} and ${dirname(paths.journalFile)}`);
  return code;
}

function writeAtomic(file: string, text: string): void {
  mkdirSync(dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.tmp`;
  writeFileSync(tmp, text);
  renameSync(tmp, file);
}

function runNew(
  args: string[],
  paths: Paths,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: ReturnType<
    typeof parseArgs<{
      args: string[];
      options: {
        id: { type: 'string' };
        title: { type: 'string' };
        scope: { type: 'string' };
        why: { type: 'string' };
        'depends-on': { type: 'string'; multiple: true };
        criterion: { type: 'string'; multiple: true };
        milestone: { type: 'string'; multiple: true };
      };
      strict: true;
      allowPositionals: true;
    }>
  >;
  try {
    parsed = parseArgs({
      args,
      options: {
        id: { type: 'string' },
        title: { type: 'string' },
        scope: { type: 'string' },
        why: { type: 'string' },
        'depends-on': { type: 'string', multiple: true },
        criterion: { type: 'string', multiple: true },
        milestone: { type: 'string', multiple: true },
      },
      strict: true,
      allowPositionals: true,
    });
  } catch {
    return usage(err);
  }

  if (parsed.positionals.length !== 0) {
    return usage(err);
  }
  const { id, title, scope, why } = parsed.values;
  if (id === undefined || title === undefined || scope === undefined) {
    return usage(err);
  }

  let existingNodes: Node[];
  try {
    existingNodes = loadNodes(paths.nodesDir).nodes;
  } catch (error) {
    if (isEnoent(error)) {
      existingNodes = [];
    } else {
      err(`gdad: cannot read ${paths.nodesDir}: ${errorMessage(error)}`);
      return 2;
    }
  }

  const existing = existingNodes.find((node) => node.id === id);
  if (existing) {
    err(`gdad: node ${id} already exists (${existing.file})`);
    return 2;
  }

  const input: NodeInput = {
    id,
    title,
    ...(why !== undefined ? { why } : {}),
    depends_on: parsed.values['depends-on'] ?? [],
    scope,
    acceptance_criteria: (parsed.values.criterion ?? []).map((criterion, index) => ({
      id: String(index + 1),
      criterion,
    })),
    milestones: parsed.values.milestone ?? [],
  };

  let writeResult: { ok: true; file: string } | { ok: false; problems: string[] };
  try {
    writeResult = writeNode(paths.nodesDir, input);
  } catch (error) {
    err(`gdad: cannot write ${paths.nodesDir}: ${errorMessage(error)}`);
    return 2;
  }

  if (!writeResult.ok) {
    for (const problem of writeResult.problems) {
      err(`gdad: ${problem}`);
    }
    return 2;
  }

  out(`created ${writeResult.file}`);

  let reloaded: { nodes: Node[]; findings: Finding[] };
  try {
    reloaded = loadNodes(paths.nodesDir);
  } catch (error) {
    err(`gdad: cannot read ${paths.nodesDir}: ${errorMessage(error)}`);
    return 2;
  }

  const graphResult = buildGraph(reloaded.nodes);
  if (!graphResult.ok) {
    emit(out, findingsBlock(graphResult.findings));
  } else {
    const relevant = [...reloaded.findings, ...graphResult.findings].filter((finding) =>
      finding.nodes.includes(id),
    );
    if (relevant.length > 0) {
      emit(out, findingsBlock(relevant));
    }
  }
  return 0;
}

function runStart(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: ReturnType<
    typeof parseArgs<{
      args: string[];
      options: {
        executor: { type: 'string' };
        attempt: { type: 'string' };
        base: { type: 'string' };
      };
      strict: true;
      allowPositionals: true;
    }>
  >;
  try {
    parsed = parseArgs({
      args,
      options: {
        executor: { type: 'string' },
        attempt: { type: 'string' },
        base: { type: 'string' },
      },
      strict: true,
      allowPositionals: true,
    });
  } catch {
    return usage(err);
  }

  if (parsed.positionals.length !== 1 || parsed.values.executor === undefined) {
    return usage(err);
  }
  const id = parsed.positionals[0]!;
  const current = readNodeStatus(paths.journalFile, id, err);
  if (!current.ok) {
    return current.code;
  }

  const attempt = parsed.values.attempt ?? `${id}-${current.status.attempts + 1}`;
  const event: AttemptStarted = {
    v: 1,
    type: 'attempt_started',
    at: deps.now().toISOString(),
    node: id,
    attempt,
    executor: parsed.values.executor,
    ...(parsed.values.base !== undefined ? { base_commit: parsed.values.base } : {}),
  };

  return appendAndReport(
    paths.journalFile,
    id,
    event,
    `started ${attempt} on ${id}`,
    out,
    err,
  );
}

function runResult(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: ReturnType<
    typeof parseArgs<{
      args: string[];
      options: {
        outcome: { type: 'string' };
        commit: { type: 'string' };
        detail: { type: 'string' };
        attempt: { type: 'string' };
      };
      strict: true;
      allowPositionals: true;
    }>
  >;
  try {
    parsed = parseArgs({
      args,
      options: {
        outcome: { type: 'string' },
        commit: { type: 'string' },
        detail: { type: 'string' },
        attempt: { type: 'string' },
      },
      strict: true,
      allowPositionals: true,
    });
  } catch {
    return usage(err);
  }

  if (parsed.positionals.length !== 1 || parsed.values.outcome === undefined) {
    return usage(err);
  }
  const id = parsed.positionals[0]!;
  const current = readNodeStatus(paths.journalFile, id, err);
  if (!current.ok) {
    return current.code;
  }

  const attempt = parsed.values.attempt ?? current.status.attempt;
  if (attempt === undefined) {
    err(`gdad: ${id} has no attempt`);
    return 2;
  }

  const event: AttemptResult = {
    v: 1,
    type: 'attempt_result',
    at: deps.now().toISOString(),
    node: id,
    attempt,
    outcome: parsed.values.outcome as AttemptResult['outcome'],
    ...(parsed.values.commit !== undefined ? { commit: parsed.values.commit } : {}),
    ...(parsed.values.detail !== undefined ? { detail: parsed.values.detail } : {}),
  };

  return appendAndReport(
    paths.journalFile,
    id,
    event,
    `recorded attempt_result for ${attempt} on ${id}`,
    out,
    err,
  );
}

function runActivity(
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: ReturnType<
    typeof parseArgs<{
      args: string[];
      options: {
        kind: { type: 'string' };
        pid: { type: 'string' };
        detail: { type: 'string' };
        attempt: { type: 'string' };
      };
      strict: true;
      allowPositionals: true;
    }>
  >;
  try {
    parsed = parseArgs({
      args,
      options: {
        kind: { type: 'string' },
        pid: { type: 'string' },
        detail: { type: 'string' },
        attempt: { type: 'string' },
      },
      strict: true,
      allowPositionals: true,
    });
  } catch {
    return usage(err);
  }

  if (parsed.positionals.length !== 1 || parsed.values.kind === undefined) {
    return usage(err);
  }
  const id = parsed.positionals[0]!;
  const current = readNodeStatus(paths.journalFile, id, err);
  if (!current.ok) {
    return current.code;
  }

  const attempt = parsed.values.attempt ?? current.status.attempt;
  if (attempt === undefined) {
    err(`gdad: ${id} has no attempt`);
    return 2;
  }

  const event: Activity = {
    v: 1,
    type: 'activity',
    at: deps.now().toISOString(),
    node: id,
    attempt,
    kind: parsed.values.kind as ActivityKind,
    ...(parsed.values.pid !== undefined ? { pid: Number(parsed.values.pid) } : {}),
    ...(parsed.values.detail !== undefined ? { detail: parsed.values.detail } : {}),
  };

  return appendAndReport(
    paths.journalFile,
    id,
    event,
    `recorded activity for ${attempt} on ${id}`,
    out,
    err,
  );
}

function runDecision(
  decision: DecisionKind,
  args: string[],
  paths: Paths,
  deps: Deps,
  out: (line: string) => void,
  err: (line: string) => void,
): number {
  let parsed: ReturnType<
    typeof parseArgs<{
      args: string[];
      options: {
        note: { type: 'string' };
        attempt: { type: 'string' };
      };
      strict: true;
      allowPositionals: true;
    }>
  >;
  try {
    parsed = parseArgs({
      args,
      options: {
        note: { type: 'string' },
        attempt: { type: 'string' },
      },
      strict: true,
      allowPositionals: true,
    });
  } catch {
    return usage(err);
  }

  if (parsed.positionals.length !== 1) {
    return usage(err);
  }
  const id = parsed.positionals[0]!;
  const current = readNodeStatus(paths.journalFile, id, err);
  if (!current.ok) {
    return current.code;
  }

  const attempt = parsed.values.attempt ?? current.status.attempt;
  const event: Decision = {
    v: 1,
    type: 'decision',
    at: deps.now().toISOString(),
    node: id,
    ...(attempt !== undefined ? { attempt } : {}),
    decision,
    by: deps.user,
    ...(parsed.values.note !== undefined ? { note: parsed.values.note } : {}),
  };

  const confirmation =
    attempt !== undefined
      ? `recorded decision for ${attempt} on ${id}`
      : `recorded decision on ${id}`;

  return appendAndReport(paths.journalFile, id, event, confirmation, out, err);
}

export function main(
  argv: string[],
  out: (line: string) => void,
  err: (line: string) => void,
  deps?: Partial<Deps>,
): number {
  const resolvedDeps: Deps = {
    cwd: deps?.cwd ?? process.cwd(),
    now: deps?.now ?? (() => new Date()),
    user: deps?.user ?? userInfo().username,
    isAlive: deps?.isAlive ?? pidAlive,
  };

  let root = resolvedDeps.cwd;
  let rest = argv;
  if (rest[0] === '-C') {
    if (rest.length < 2 || rest[1] === undefined) {
      return usage(err);
    }
    root = resolve(resolvedDeps.cwd, rest[1]);
    rest = rest.slice(2);
  }

  const paths: Paths = {
    nodesDir: join(root, 'nodes'),
    journalFile: join(root, '.gdad', 'journal.jsonl'),
    receiptsDir: join(root, '.gdad', 'receipts'),
  };

  if (rest.length === 0) {
    return runStatus([], paths, resolvedDeps, out, err);
  }

  const [command, ...cmdArgs] = rest;
  switch (command) {
    case 'status':
      return runStatus(cmdArgs, paths, resolvedDeps, out, err);
    case 'show':
      return runShow(cmdArgs, paths, resolvedDeps, out, err);
    case 'graph':
      return runGraph(cmdArgs, paths, resolvedDeps, out, err);
    case 'new':
      return runNew(cmdArgs, paths, out, err);
    case 'start':
      return runStart(cmdArgs, paths, resolvedDeps, out, err);
    case 'result':
      return runResult(cmdArgs, paths, resolvedDeps, out, err);
    case 'activity':
      return runActivity(cmdArgs, paths, resolvedDeps, out, err);
    case 'accept':
    case 'reject':
    case 'defer':
    case 'abandon':
      return runDecision(command, cmdArgs, paths, resolvedDeps, out, err);
    default:
      return usage(err);
  }
}

if (process.argv[1] && import.meta.url === pathToFileURL(realpathSync(process.argv[1])).href) {
  process.exitCode = main(process.argv.slice(2), (l) => console.log(l), (l) => console.error(l));
}

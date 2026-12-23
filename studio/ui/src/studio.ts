import { useCallback, useEffect, useRef, useState } from 'react';
import { bridgeClipboard, pasteText } from './touchdesigner';

export type Field = 'label' | 'group' | 'summary' | 'words' | 'link';
export type Platform = 'windows' | 'mac';
/** `os_compatible` of a family_info or an OpInfo. A platform that is left out is on. */
export type Platforms = Partial<Record<Platform, number>>;

export interface FileStatus {
  state: 'unknown' | 'same' | 'changed' | 'error';
  text: string;
}

export interface Operator {
  id: string;
  type: string;
  source: 'embedded' | 'folder' | 'patched';
  label: string;
  derivedLabel: string;
  group: string;
  derivedGroup: string;
  /** OP Create inputs before family settings are applied. A folder category may be masked by a mapping. */
  menu?: { key: string; name: string; label: string; category: string };
  summary: string;
  words: string;
  link: string;
  /** '1' or '0', the operator's own OpInfo.os_compatible. Both are on until one is turned off. */
  windows: string;
  mac: string;
  version: string;
  /** null: the parameters are inside a .tox file and were not read */
  help: { written: number; total: number } | null;
  storedIn: string;
  file: string;
  fileStatus?: FileStatus;
  /** why the operator cannot be edited, or empty */
  locked: string;
  problems: ['error' | 'warning', string][];
  details: string[];
  /** a previous master or file is kept */
  previous: boolean;
}

export type Kept = 'both' | 'update' | 'stub' | 'none';

export interface Parameter {
  /** operator inside the master, empty for the operator itself */
  child: string;
  name: string;
  label: string;
  style: string;
  page: string;
  help: string;
  /** when the value of a placed operator survives. mixed: not the same for every part, like x and y */
  kept: Kept | 'mixed';
  /** why kept cannot be chosen, or empty */
  fixed: string;
}

export type Shortcut = string | { callback: string };
export interface StateRules {
  storage?: string[];
  dats?: string[];
  extensions?: Record<string, string[]>;
}
export interface RulesDocument {
  Shortcuts: Record<string, Shortcut>;
  StateRetain: Record<string, StateRules>;
}
export interface Manifest {
  id: string;
  stamp: string;
  document: RulesDocument;
  location: string;
  packed: Partial<Record<keyof RulesDocument, string[]>>;
  warning: string;
}

export interface Parameters {
  custom: Parameter[];
  /** built-in parameters and parameters inside, if they have a rule or were dropped on the studio */
  others: Parameter[];
  /** ParRetain rules for a page or a pattern */
  rules: { path: string; rule: string; unused: boolean }[];
  /** why the rules could not be read, or empty */
  problem: string;
}

export interface Difference {
  id: string;
  part: 'operator' | 'wires' | 'definition' | 'parameter' | 'text' | 'flags' | 'storage' | 'manifest' | 'help';
  /** operator inside the copy, empty for the operator itself */
  path: string;
  name: string;
  master: string;
  copy: string;
  /** copy: the developer's work, master: a setting of this copy, ask: cannot be told */
  keep: 'copy' | 'master' | 'ask';
  /** the side cannot be chosen for this one alone */
  fixed: boolean;
  warning: string;
  lines?: string[];
}

export interface Comparison {
  copy: string;
  master: string;
  differences: Difference[];
  notes: string[];
  /** since the copy was taken */
  masterChanged: 'yes' | 'no' | 'unknown';
  /** changes when the work in the copy or the master changes */
  stamp: string;
  /** null: the operator is embedded */
  file: { name: string; version: string; suggested: string; warning: string } | null;
}

/** Placed copies that follow one of them while it is being worked on. */
export interface CopyLink {
  /** the copy the others follow, or empty */
  live: string;
  following: string[];
  /** followed a copy that is gone */
  broken: string[];
}

export interface Finding {
  level: 'error' | 'warning' | 'fixed' | 'note';
  where: string;
  text: string;
  fix?: Fix;
}

/** What would be released. */
export interface Plan {
  /** counts the plans, so the page starts over with a new one */
  id: number;
  version: string;
  suggested: string;
  /** version of the last release, or empty */
  last: string;
  build: string;
  operators: {
    type: string;
    source: 'embedded' | 'folder';
    version: string;
    suggested: string;
    last: string;
    change: 'first' | 'new' | 'changed' | 'same' | 'unknown';
    fileStatus?: FileStatus;
    editable: boolean;
  }[];
  findings: Finding[];
}

export interface ReleaseRecord {
  version: string;
  state: 'written' | 'released';
  written: string;
  build: string;
  notes: string;
  folder: string;
  files: { name: string; bytes: number }[];
}

/** What removing an operator from the family would do. */
export interface Removal {
  id: string;
  /** The operator type: `type` is the message's own */
  name: string;
  masters: string[];
  files: string[];
  copies: string[];
}

/** The selected COMP that can become a new operator. */
export interface Foreign {
  path: string;
  sourceId: number;
  origin: string;
  family: string;
  source: string;
  destination: string;
  name: string;
}

export interface Replacement {
  path: string;
  family: string;
  name: string;
  target: string;
  file: boolean;
  previous: boolean;
  warning: string;
  outside: string;
  stamp: string;
}

export interface Candidate {
  path: string;
  sourceId: number;
  origin?: { family: string; name: string; stamp: string };
  family: string;
  masters: string;
  name: string;
  /** the operator folder of the family, empty if it has none */
  folder: string;
  /** what the steps start with: empty, or what an earlier FamManifest says */
  fields: Record<'label' | 'group' | 'summary' | 'words', string>;
  /** its custom parameters, with what the new operator would keep */
  parameters: Parameter[];
  /** A placed copy of an operator that was taken out of the family: what its FamManifest brings */
  adopted?: {
    type: string;
    label: string;
    group: string;
    version: string;
    kept: string[];
    dropped: string[];
    ships: 'embedded' | 'file';
  };
}

/** Where a new family comes from: the release of TDXFam_create and the files that are here. */
export interface Source {
  /** if GitHub was asked for the newest release */
  known: 'no' | 'asking' | 'yes' | 'failed';
  problem: string;
  repository: string;
  fileName: string;
  /** where downloads are kept */
  folder: string;
  /** versions on their way */
  downloading: string[];
  /** version -> path */
  downloaded: Record<string, string>;
  /** a file chosen by hand, or empty */
  chosen: string;
  release: { version: string; notes: string; published: string; page: string; bytes: number } | null;
}

/** What making a family would do. */
export interface FamilyPlan {
  request: string;
  source: string;
  version: string;
  stamp: string;
  name: string;
  tox: string;
  network: string;
  /** the Base COMP made in the network, which holds the family and is released */
  package: string;
  comp: string;
  operators: 'embedded' | 'folder';
  folder: string;
}

/** What migrating a family made with TDFam_create would do. */
export interface MigrationPlan {
  request: string;
  source: string;
  stamp: string;
  installed: boolean;
  package: string;
  wrap: boolean;
  destination: string;
  info: string;
  operators: string;
  folder: string;
  callbacks: string;
  references: Record<string, string>;
  name: string;
  path: string;
  version: string;
  /** the release of TDFam_create it was made with, or empty */
  from: string;
  tox: string;
  backup: string;
  parameters: string[];
  tables: string[];
  /** operators the developer added inside the family COMP */
  inside: string[];
  notes: string[];
}

export interface FamilyValues {
  Family: string;
  Version: string;
  Colorr: number;
  Colorg: number;
  Colorb: number;
  Index?: number;
  Compatibletypes?: string;
  Installonstart?: boolean;
  Colorfileops?: boolean;
  Enforceopcolors?: boolean;
  Opcomp: string;
  Opfolder: string;
}

export interface MenuEntry {
  label: string;
  callback?: string;
  disabled?: boolean;
}

/** The family's entry on the TDXFam website, as far as TouchDesigner can't know it (listing.ts) */
export type Listing = Partial<Record<'creator' | 'creator_url' | 'website' | 'access' | 'support' | 'source' | 'video'
  | 'tags' | 'os' | 'name' | 'about', string>>;

export interface Compatibility { windows: number; mac: number; exclude: number }
export interface FamilyConfig {
  family_info: { summary?: string; doc_url?: string; support_url?: string; PopMenu?: MenuEntry[]; listing?: Listing;
    os_compatible?: Platforms };
  settings: Record<string, string>;
  tables: {
    group_mapping: Record<string, string[]>;
    label_replacements: Record<string, string>;
    os_incompatible: Record<string, Compatibility>;
  };
}

export interface Settings {
  stamp: string;
  info: string;
  moveTo?: string;
  locked: (keyof FamilyValues)[];
  values: FamilyValues;
  config: FamilyConfig;
}

export type CallbackKind = 'menu' | 'shortcut';

export interface CallbackTarget {
  path: string;
  target: string;
  stamp: string;
  names: string[];
  issue: string;
  manual: boolean;
  /** Older Studio COMPs only support the original empty function. */
  templates?: Record<CallbackKind, string>;
}

interface Rename {
  id: string;
  from: string;
  to: string;
}

export interface RenamePlan extends Rename {
  request: string;
  stamp: string;
  path: string;
  masters: { path: string; name: string }[];
  previous: boolean;
  copies: string[];
  stubs: string[];
  files: { path: string; target: string }[];
  repack: string[];
  groups: number;
  rules: number;
  shortcuts: number;
}

/** A TouchDesigner Color parameter: red, green and blue from 0 to 1 */
export type RGB = [number, number, number];

export interface Snap {
  canRename?: boolean;
  renamed?: Rename & { oldId: string; settingsBefore: string | null };
  platform?: 'windows' | 'mac';
  families: string[];
  choices: { name: string; path: string; legacy: boolean; installed: boolean; color?: RGB | null }[];
  legacy: boolean;
  wrapProblem?: string;
  target: string;
  package: string;
  family: string;
  path: string;
  version: string;
  /** the family's OP Create tab color */
  color?: RGB | null;
  build: string;
  /** the Studio's own version and the people who make TDXFam */
  about: { version: string; creators: string[] };
  /** why there is nothing to show, or empty */
  problem: string;
  /** Puts the problem right in one step, if that is possible. */
  fix: Fix | null;
  warning: string;
  settings?: Settings;
  callbacks?: CallbackTarget | { problem: string };
  settingsProblem?: string;
  groups: string[];
  operators: Operator[];
}

export type Edit = { id: string; value: string; expected: string } & (
  | { field: Field | Platform }
  | { field: 'help'; parameter: string }
  | { field: 'kept'; child: string; parameter: string }
);

export interface Notice {
  ok: boolean;
  text: string;
  undo?: boolean;
  fix?: Fix | null;
}

/** A message that puts a problem right, sent by a button with its label. */
export interface Fix {
  type: string;
  label: string;
  [field: string]: unknown;
}

/** The message a fix button sends: the fix without its label. */
export const fixMessage = ({ label: _, ...message }: Fix) => message;

export type Link = 'connecting' | 'open' | 'lost' | 'denied';

const token = location.hash.slice(1);
// TouchDesigner's browser gets a new token when the server restarts
window.addEventListener('hashchange', () => location.reload());
// Version of this page, from the first message. Another one means the studio has been updated.
let loadedPage: number | undefined;
const port = new URLSearchParams(location.search).get('port') ?? location.port;

export function useStudio() {
  const [link, setLink] = useState<Link>('connecting');
  const [snap, setSnap] = useState<Snap | null>(null);
  const [foreign, setForeign] = useState<Foreign | null>(null);
  const [replacement, setReplacement] = useState<Replacement | null>(null);
  const [parameters, setParameters] = useState<{ id: string; found: Parameters | null } | null>(null);
  const [manifest, setManifest] = useState<Manifest | { id: string; problem: string } | null>(null);
  const [copies, setCopies] = useState<{ id: string; paths: string[] | null; link: CopyLink | null } | null>(null);
  const [release, setRelease] = useState<{ folder: string; hooks: string; records: ReleaseRecord[]; package: string; file: string; external: string } | null>(null);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [source, setSource] = useState<Source | null>(null);
  const [familyPlan, setFamilyPlan] = useState<FamilyPlan | null>(null);
  const [migrationPlan, setMigrationPlan] = useState<MigrationPlan | null>(null);
  const [renamePlan, setRenamePlan] = useState<RenamePlan | null>(null);
  const [selections, setSelections] = useState(0);
  const [answeredRequest, setAnsweredRequest] = useState('');
  const familyPath = useRef('');
  const [removal, setRemoval] = useState<Removal | null>(null);
  // A copy that was dropped on the panel, until its page has taken it over
  const [dropped, setDropped] = useState<{ id: string; path: string; added?: boolean } | null>(null);
  // Parameters that were dropped, marked on the page of their operator
  const [marked, setMarked] = useState<{ id: string; keys: string[] } | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  // Counts answers to edits. Cells drop what was typed when it changes and show the live value again.
  const [answers, setAnswers] = useState(0);
  const socket = useRef<WebSocket | null>(null);
  const lastHeard = useRef(0);

  const send = useCallback((message: object) => {
    if (socket.current?.readyState === WebSocket.OPEN) {
      socket.current.send(JSON.stringify({ ...message, token }));
      return true;
    }
    return false;
  }, []);

  useEffect(() => {
    let denied = false;

    const connect = () => {
      const ws = new WebSocket(`ws://${location.hostname}:${port}/?token=${token}`);
      socket.current = ws;
      ws.onopen = () => { lastHeard.current = Date.now(); };
      ws.onmessage = event => {
        lastHeard.current = Date.now();
        const { type, page, ...message } = JSON.parse(event.data);
        loadedPage ??= page;
        if (page !== loadedPage) {
          location.reload();
          return;
        }
        if (type === 'snap') {
          if (message.path !== familyPath.current) {
            familyPath.current = message.path;
            setForeign(null);
            setReplacement(null);
            setCandidate(null);
            setComparison(null);
            setParameters(null);
            setManifest(null);
            setCopies(null);
            setRemoval(null);
            setDropped(null);
            setMarked(null);
            setRelease(null);
            setPlan(null);
            setFamilyPlan(null);
            setMigrationPlan(null);
            setRenamePlan(null);
          } else if (message.renamed) {
            const { oldId } = message.renamed;
            setRenamePlan(null);
            setParameters(value => value?.id === oldId ? null : value);
            setManifest(value => value?.id === oldId ? null : value);
            setCopies(value => value?.id === oldId ? null : value);
            setComparison(null);
            setRemoval(null);
            setReplacement(null);
            setPlan(null);
          }
          setSnap(message);
          setLink('open');
        } else if (type === 'parameters') {
          setParameters({ id: message.id, found: message.parameters });
        } else if (type === 'manifest') {
          if (message.path === familyPath.current) setManifest(message);
        } else if (type === 'copies') {
          setCopies({ id: message.id, paths: message.paths, link: message.link });
        } else if (type === 'removal') {
          setRemoval(message);
        } else if (type === 'release') {
          setRelease(message);
        } else if (type === 'plan') {
          setPlan(old => ({ ...message, id: (old?.id ?? 0) + 1 }));
        } else if (type === 'comparison') {
          setComparison(message);
        } else if (type === 'source') {
          setSource(message);
        } else if (type === 'familyplan') {
          setFamilyPlan(message);
        } else if (type === 'migrationplan') {
          setMigrationPlan(message);
        } else if (type === 'renameplan') {
          if (message.path === familyPath.current) setRenamePlan(message);
        } else if (type === 'familymade' || type === 'selected') {
          setFamilyPlan(null);
          setMigrationPlan(null);
          setNotice(null);
          setCandidate(null);
          setPlan(null);
          setRelease(null);
          setSelections(n => n + 1);
        } else if (type === 'foreign') {
          if (message.family === familyPath.current) {
            setForeign(message);
            setNotice(null);
          }
        } else if (type === 'replacement') {
          if (message.family === familyPath.current) setReplacement(message);
        } else if (type === 'candidate') {
          setForeign(null);
          setReplacement(null);
          setCandidate(message.path ? message : null);
          if (message.path) setNotice(null);
        } else if (type === 'show') {
          setForeign(null);
          setReplacement(null);
          setCandidate(null);
          setNotice(null);
          if (message.parameters) setMarked({ id: message.id, keys: message.parameters });
          else setDropped(message);
        } else if (type === 'result' || type === 'notice') {
          if (message.request) setAnsweredRequest(message.request);
          setNotice({ ok: message.ok ?? true, text: message.text, undo: message.undo, fix: message.fix });
          setAnswers(n => n + 1);
        } else if (type === 'clipboard') {
          pasteText(message.text);
        } else if (type === 'denied') {
          denied = true;
          setLink('denied');
        }
      };
      ws.onclose = () => {
        setFamilyPlan(null);
        setMigrationPlan(null);
        if (!denied) setLink(old => (old === 'connecting' ? old : 'lost'));
      };
    };

    connect();
    const beat = setInterval(() => {
      const ws = socket.current!;
      if (denied) return;
      if (ws.readyState === WebSocket.CLOSED) connect();
      else if (ws.readyState === WebSocket.OPEN && Date.now() - lastHeard.current > 10000) ws.close();
      else send({ type: 'ping' });
    }, 1000);

    // Changes made in TouchDesigner are picked up when you come back to the page
    const refresh = () => { send({ type: 'refresh' }); };
    window.addEventListener('focus', refresh);
    document.documentElement.addEventListener('mouseenter', refresh);
    const stopBridge = bridgeClipboard(send);
    return () => {
      clearInterval(beat);
      stopBridge();
      window.removeEventListener('focus', refresh);
      document.documentElement.removeEventListener('mouseenter', refresh);
      denied = true;
      socket.current?.close();
    };
  }, [send]);

  /** `arrange` puts operators in a group of the Groups page, in the same undo step. */
  const edit = useCallback((edits: Edit[], arrange?: { group: string; ids: string[] }) => {
    if ((edits.length || arrange) && !send({ type: 'edit', edits, ...(arrange && { arrange }) })) {
      setNotice({ ok: false, text: 'Not saved: no connection to TouchDesigner.' });
      setAnswers(n => n + 1);
    }
  }, [send]);

  // A plan belongs to one family and is done once it was released
  const released = release?.records.find(r => r.state === 'released')?.version;
  useEffect(() => setPlan(null), [snap?.family, released]);

  const clearNotice = useCallback(() => setNotice(null), []);

  return { link, snap, source, familyPlan, migrationPlan, renamePlan, selections, answeredRequest, parameters, manifest, copies, release, plan, comparison, setComparison, candidate, setCandidate, foreign, setForeign, replacement, setReplacement, removal, setRemoval, dropped, setDropped, marked, setMarked, notice, clearNotice, answers, send, edit };
}

export type Studio = ReturnType<typeof useStudio>;

"""Family configuration shared by the runtime, callbacks and Studio.

Infocomp is optional. Standalone and older families keep using their own DATs.
When linked, the five editable DATs live together outside the runtime. Local
copies stay available to old registries and to a detached template.
"""

from __future__ import annotations

import json


HEADERS = {
    'group_mapping': ['group'],
    'label_replacements': ['find', 'replace'],
    'os_incompatible': ['operator_name', 'windows', 'mac', 'exclude'],
    'settings': ['key', 'value'],
}
TABLES = ('group_mapping', 'label_replacements', 'os_incompatible')
DATA = (*HEADERS, 'family_info')
DEFAULT_INFO = {'summary': '', 'doc_url': '', 'support_url': '', 'PopMenu': []}
INFO_POSITIONS = {'family_info': (0, 0), 'settings': (200, 0), 'group_mapping': (400, 0),
                  'label_replacements': (200, -200), 'os_incompatible': (400, -200)}


def info_comp(family: COMP) -> COMP:
    par = family.par['Infocomp']
    target = par.eval() if par is not None and par.style == 'COMP' and family.op('TDXFamRegistry') else None
    return target if target is not None and target.isCOMP else family


def data_dat(family: COMP, name: str) -> DAT | None:
    return info_comp(family).op(name) or family.op(name)


def contents(dat: DAT) -> list | str:
    # DAT.text flattens cells containing tabs or newlines.
    return [[cell.val for cell in row] for row in dat.rows()] if dat.isTable else dat.text


def write(dat: DAT, data: list | str) -> None:
    if contents(dat) == data:
        return
    if isinstance(data, str):
        dat.text = data
    else:
        dat.clear()
        for row in data:
            dat.appendRow(row)


def annotate(owner: COMP, name: str, title: str, children: list) -> None:
    """Copy the stock annotation without stealing keyboard focus."""
    master = getattr(op, 'TDAnnotate', None)
    if not children or not master or not master.op('annotate'):
        return
    box = owner.copy(master.op('annotate'), name=name)
    box.utility = True
    box.par.Titletext = title
    box.nodeX = min(c.nodeX for c in children) - 70
    box.nodeY = min(c.nodeY for c in children) - 70
    box.nodeWidth = max(c.nodeX + c.nodeWidth for c in children) - box.nodeX + 70
    box.nodeHeight = max(c.nodeY + c.nodeHeight for c in children) - box.nodeY + 170


def _info_spot(family: COMP) -> tuple:
    siblings = [c for c in family.parent().children if c.OPType != 'annotateCOMP']
    for row in range(12):
        y = round(family.nodeY / 200) * 200 - row * 200
        for column in range(1, 7):
            x = (round(family.nodeX / 200) + column) * 200
            if not any(x < c.nodeX + c.nodeWidth + 20 and x + 180 > c.nodeX
                       and y < c.nodeY + c.nodeHeight + 20 and y + 150 > c.nodeY for c in siblings):
                return x, y
    raise ValueError('Make space beside the family for an Info COMP.')


def create_info_comp(family: COMP, spot: tuple | None = None) -> COMP:
    """Shared by the Family pulse and Studio. Only ever write to a new sibling."""
    par = family.par.Infocomp
    if par.mode != ParMode.CONSTANT:
        raise ValueError('Set Info COMP to constant mode before creating one.')
    linked = par.eval()
    if linked is not None:
        return linked
    old_path = par.val or ''  # An unresolved authored path must survive a failed attempt.
    sources = {}
    for name in INFO_POSITIONS:
        dat = family.op(name)
        if not dat or not dat.isDAT or (name != 'family_info' and not dat.isTable):
            raise ValueError('Missing or incompatible %s in %s.' % (name, family.path))
        if dat.par['file'] is not None and dat.par.file.eval():
            raise ValueError('Unlink the file on %s before copying it.' % dat.path)
        sources[name] = (dat, dat.expose)

    parent_comp = family.parent()
    spot = spot or _info_spot(family)
    name, number = 'TDXFam_Info', 1
    if old_path.startswith(name) and old_path[len(name):].isdigit() and not parent_comp.op(old_path):
        name = old_path
    while parent_comp.op(name):
        number += 1
        name = 'TDXFam_Info%d' % number
    owner = parent_comp.create(baseCOMP, name)
    try:
        owner.nodeX, owner.nodeY = spot
        owner.comment = 'Edit these DATs here or in Studio. Callbacks can use ExportConfig and ImportConfig.'
        for name, (source, _) in sources.items():
            dat = owner.copy(source, name=name)
            dat.nodeX, dat.nodeY = INFO_POSITIONS[name]
            dat.expose = True
            dat.tags.clear()
            if contents(dat) != contents(source):
                raise ValueError('The copy of %s lost data.' % name)
        annotate(owner, 'family_data', 'Family settings', owner.children)
        par.val = family.relativePath(owner)
        if par.eval() != owner:
            raise ValueError('The family could not resolve its Info COMP.')
        for source, _ in sources.values():
            source.expose = False
        return owner
    except Exception:
        par.val = old_path
        for source, visible in sources.values():
            source.expose = visible
        owner.destroy()
        raise


def read_info(dat: DAT | None) -> dict:
    if dat is None:
        return {}
    if dat.isTable:  # Older two-column family_info DATs.
        result = {}
        for row in contents(dat):
            if row and row[0] and row[0].lower() not in ('key', 'name'):
                value = row[1] if len(row) > 1 else ''
                result[row[0]] = json.loads(value or '[]') if row[0] == 'PopMenu' else value
        return result
    result = json.loads(dat.text.strip() or '{}')
    if not isinstance(result, dict):
        raise ValueError('family_info must be a JSON object.')
    return result


def read_table(dat: DAT | None, name: str) -> dict:
    rows = contents(dat) if dat is not None else []
    if not rows:
        return {}
    if name == 'group_mapping':
        result = {}
        for i, key in enumerate(rows[0]):
            ops = [row[i] for row in rows[1:] if i < len(row) and row[i]]
            if key and (ops or rows[0] != HEADERS[name]):
                result[key] = ops
        return result
    if name == 'os_incompatible':
        return {row[0]: {key: int(row[i]) if len(row) > i and row[i] else int(i != 3)
                         for i, key in enumerate(HEADERS[name][1:], 1)}
                for row in rows[1:] if row and row[0]}
    start = int(name != 'label_replacements' or rows[0][0] in ('find', 'old', 'search'))
    return {row[0]: row[1] if len(row) > 1 else '' for row in rows[start:] if row and row[0]}


def table_rows(name: str, values: dict) -> list:
    if name == 'group_mapping' and values:
        columns = list(values.values())
        return [list(values)] + [[col[i] if i < len(col) else '' for col in columns]
                                 for i in range(max(map(len, columns)))]
    if name == 'os_incompatible':
        return [HEADERS[name]] + [[key, str(item.get('windows', 1)), str(item.get('mac', 1)),
                                   str(item.get('exclude', 0))] for key, item in values.items()]
    return [HEADERS[name]] + [[key, str(value)] for key, value in values.items()]


def read_document(family: COMP, strict: bool = True) -> dict:
    """Read the actual DATs even before end-of-frame callbacks have run.

    With strict off, a family_info that is not valid JSON is left out instead of raising.
    """
    document = {'tables': {name: read_table(data_dat(family, name), name) for name in TABLES},
                'settings': read_table(data_dat(family, 'settings'), 'settings')}
    try:
        document['family_info'] = read_info(data_dat(family, 'family_info'))
    except ValueError:
        if strict:
            raise
    return document


def changes(document: dict) -> dict:
    """Validate all sections before writing any. An omitted section is never cleared."""
    if not isinstance(document, dict) or not isinstance(document.get('tables', {}), dict):
        raise ValueError('Config and tables must be JSON objects.')
    tables = document.get('tables', {})
    result = {key: tables[key] for key in TABLES if key in tables}
    if 'label_replacements' not in result and 'replace_index' in tables:
        result['label_replacements'] = tables['replace_index']
    for key in ('settings', 'family_info'):
        if key in document:
            result[key] = document[key]
    for name, section in result.items():
        if not isinstance(section, dict):
            raise ValueError('%s must be a JSON object.' % name)
        for key, value in section.items():
            if not isinstance(key, str) or not key.strip():
                raise ValueError('Empty key in %s.' % name)
            if name == 'group_mapping':
                if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
                    raise ValueError('Group %s needs a list of operator names.' % key)
            elif name == 'os_incompatible':
                if not isinstance(value, dict) or any(flag not in HEADERS[name][1:] or v not in (0, 1, '0', '1')
                                                      for flag, v in value.items()):
                    raise ValueError('Use windows, mac and exclude flags of 0 or 1 for %s.' % key)
            elif name == 'family_info':
                if key == 'PopMenu' and not isinstance(value, list):
                    raise ValueError('family_info.PopMenu must be a list.')
                if key in ('summary', 'doc_url', 'support_url') and not isinstance(value, str):
                    raise ValueError('family_info.%s must be text.' % key)
                if key == 'os_compatible' and (not isinstance(value, dict) or any(
                        flag not in ('windows', 'mac') or v not in (0, 1) for flag, v in value.items())):
                    raise ValueError('family_info.os_compatible takes windows and mac flags of 0 or 1.')
            elif not isinstance(value, (str, int, float)):
                raise ValueError('%s in %s must be a string or number.' % (key, name))
    if 'os_incompatible' in result:
        result['os_incompatible'] = {key: {k: int(v) for k, v in flags.items()}
                                     for key, flags in result['os_incompatible'].items()}
    json.dumps(result, allow_nan=False)
    return result


def formatted(dat: DAT, name: str, value: dict) -> list | str:
    if name != 'family_info':
        return table_rows(name, value)
    if not dat.isTable:
        return json.dumps(value, indent=4, ensure_ascii=False)
    return [['key', 'value']] + [[key, item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)]
                                 for key, item in value.items()]


class ConfigManager:
    def __init__(self, installer) -> None:
        self.installer = installer
        self.ownerComp = installer.ownerComp
        self._syncing = False

    def create_info_comp(self) -> None:
        """Native pulse handler. No Studio or installed registry is required."""
        par = self.ownerComp.par['Infocomp']
        if par is None or par.style != 'COMP' or par.eval() is not None:
            return
        try:
            ui.undo.startBlock('Create Info COMP')
            try:
                owner = create_info_comp(self.ownerComp)
            finally:
                ui.undo.endBlock()
            ui.status = 'Created ' + owner.path
        except Exception as exc:
            ui.messageBox('Create Info COMP', str(exc), buttons=['OK'])

    def _sync(self, name: str) -> None:
        dat = data_dat(self.ownerComp, name)
        if name in HEADERS:
            self.installer.Config[name] = read_table(dat, name)
        local = self.ownerComp.op(name)
        if dat is not None and local is not None and local != dat:
            # Compatibility for older registries that use installer.op('settings'), etc.
            if local.isTable == dat.isTable:
                write(local, contents(dat))
            elif name == 'family_info':
                write(local, formatted(local, name, read_info(dat)))
        if name == 'family_info':
            # The OP Create help table is a cached copy. Callback imports and direct
            # DAT edits do not pass through Studio's normal refresh.
            registry = getattr(self.installer, 'fam_registry', None)
            if (registry and registry.valid and
                    hasattr(getattr(registry.ext, 'OpFamRegistryExt', None), 'rebuildSummaries')):
                registry.ext.OpFamRegistryExt.rebuildSummaries()

    def sync_tables_to_config(self) -> None:
        for name in DATA:
            self._sync(name)
        self.refresh_collection()

    def refresh_collection(self) -> None:
        """Publish only complete edits. Older shared registries have no project bridge."""
        registry = getattr(self.installer, 'fam_registry', None)
        if registry and registry.valid and hasattr(registry, 'RefreshLegacyCOMPCollection'):
            registry.RefreshLegacyCOMPCollection(self.ownerComp)

    def sync_config_to_tables(self) -> None:
        self._apply({name: self._to_plain_dict(self.installer.Config[name]) for name in HEADERS})

    def on_table_change(self, table_name: str) -> None:
        if not self._syncing and table_name in DATA:
            self._sync(table_name)
            self.refresh_collection()

    def _ensure(self, name: str) -> DAT:
        dat = data_dat(self.ownerComp, name)
        if dat is None:
            owner = self.ownerComp
            dat = owner.create(textDAT if name == 'family_info' else tableDAT, name)
            dat.nodeX = 0
            dat.nodeY = (min((c.nodeY for c in owner.children if c != dat), default=0) // 200 - 2) * 200
            if name == 'family_info':
                dat.par.language = 'json'
                write(dat, formatted(dat, name, DEFAULT_INFO))
            else:
                write(dat, [HEADERS[name]])
        return dat

    def ensure_tables_exist(self) -> None:
        for name in HEADERS:
            self._ensure(name)
        # Stock 1.0.1 dispatches pulses by method name. Studio can upgrade the
        # config DAT without replacing an author's main extension.
        pulse = getattr(self.ownerComp.par, 'Createinfocomp', None)
        if (pulse is not None and pulse.isPulse and pulse.label == 'Create Info COMP'
                and self.ownerComp.op('TDXFamRegistry')
                and not hasattr(self.installer, 'onParCreateinfocomp')):
            self.installer.onParCreateinfocomp = self.create_info_comp

    def ensure_table_headers(self) -> None:
        table = data_dat(self.ownerComp, 'label_replacements')
        if table and table.numRows and table[0, 0].val not in ('find', 'old', 'search'):
            table.insertRow(HEADERS['label_replacements'], 0)

    def ensure_settings_table(self) -> DAT:
        return self._ensure('settings')

    def ensure_family_info(self) -> DAT:
        return self._ensure('family_info')

    def get_setting(self, key: str, default=None):
        return self.installer.Config.get('settings', {}).get(key, default)

    def set_setting(self, key: str, value) -> None:
        settings = read_table(self.ensure_settings_table(), 'settings')
        settings[key] = value
        self._apply({'settings': settings})

    def _apply(self, sections: dict) -> None:
        previous = []
        self._syncing = True
        try:
            for name, data in sections.items():
                dat = data_dat(self.ownerComp, name)
                before = contents(dat) if dat is not None else None
                if dat is None:
                    dat = self._ensure(name)
                previous.append((dat, before))
                write(dat, formatted(dat, name, data))
                self._sync(name)
            menu = self.ownerComp.op('OP_fam')
            if menu:
                menu.cook(force=True)
        except Exception:
            for dat, before in reversed(previous):
                if before is None:
                    dat.destroy()
                else:
                    write(dat, before)
            self.sync_tables_to_config()
            raise
        finally:
            self._syncing = False
        self.refresh_collection()

    def import_config(self, source: str | dict) -> tuple:
        """Accept a dictionary, a JSON string or a file path as before."""
        try:
            if isinstance(source, dict):
                document, description = source, 'dict'
            elif isinstance(source, str) and source.lstrip().startswith(('{', '[')):
                document, description = json.loads(source), 'JSON string'
            elif isinstance(source, str):
                with open(source, encoding='utf-8-sig') as f:
                    document, description = json.load(f), source
            else:
                raise ValueError('Expected a config dict, JSON or file path.')
            self._apply(changes(document))
            return True, 'Imported config from %s' % description
        except Exception as exc:
            return False, 'Config import failed. %s' % exc

    def _to_plain_dict(self, obj):
        if hasattr(obj, 'getRaw'):
            obj = obj.getRaw()
        if isinstance(obj, dict):
            return {k: self._to_plain_dict(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self._to_plain_dict(item) for item in obj]
        return obj

    def export_config(self, path: str | None = None) -> dict | tuple:
        """One document contains all five DATs, including custom family_info fields.

        A family_info that is not valid JSON is left out, as in exports before it was
        included, so callers and OP Create registration still get the tables and settings.
        """
        if path is None:
            return read_document(self.ownerComp, strict=False)
        try:
            document = read_document(self.ownerComp, strict=False)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(document, f, indent=2, ensure_ascii=False)
            if 'family_info' not in document:
                return True, 'Exported config to %s without family_info, which is not valid JSON.' % path
            return True, 'Exported config to %s' % path
        except Exception as exc:
            return False, 'Export error. %s' % exc

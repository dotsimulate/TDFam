# Config Reference

Studio's **Settings** page edits the same DATs that the menu and callbacks use.
New packages store `family_info`, `settings`, `group_mapping`, `label_replacements`
and `os_incompatible` in the sibling `TDXFam_Info` COMP. The path above the
editor opens the active data location in TouchDesigner.

Manifest fields are the preferred place for per-operator metadata. Config tables define family-level defaults and bulk presentation behavior.

The updated runtime watches the active DATs and keeps hidden copies inside
the family for older registries. Edit the linked DATs or use `ImportConfig`.
When the link is empty or absent, the family uses its internal DATs. Older
runtimes may require a recook after direct edits.

On the **Family** parameter page, pulse **Create Info COMP** under **Info COMP**
to copy the five internal DATs into a sibling and link it. This works without
Studio. An existing sibling stays untouched, so a second family in the same
network can get `TDXFam_Info2`. The pulse is disabled while a COMP is linked.
If you delete the linked COMP, pulse again to rebuild it from the internal
copies. To keep the current sibling and make another copy, clear **Info COMP**
first. Save the enclosing package so the link travels with the family.

## Config Tables

### `settings`

Key/value pairs controlling menu behavior.

| Key | Values | Default | Description |
|-----|--------|---------|-------------|
| `sort_within_group` | `alphabetical`, `by_name`, `custom` | `alphabetical` | How operators are sorted within groups. `custom` uses row order in `group_mapping`. |
| `ungrouped_label` | any string | `Other` | Group header for operators not assigned to any group. |
| `show_ungrouped` | `0`, `1` | `1` | Whether to show ungrouped operators in the menu. |
| `exclude_behavior` | `hide`, `disable` | `hide` | What to do with excluded/incompatible operators: hide them or show them disabled. |

### `group_mapping`

Controls default operator grouping and optional custom sort order.

- Row 0 contains group names.
- Column order determines display order.
- Rows 1+ contain operator names under each group.
- Empty cells are ignored.

Example:

| Generators | Filters | Utility |
|------------|---------|---------|
| noise_gen | blur | inspector |
| color_ramp | sharpen | |

Group resolution order:

1. `OpInfo.op_group`
2. `group_mapping`
3. File-based category folder
4. `settings.ungrouped_label`, if ungrouped operators are shown

### `label_replacements`

String find/replace rules applied to generated labels.

| Column | Description |
|--------|-------------|
| `find` | String to search for. |
| `replace` | Replacement string. |

Rules are applied in row order. JSON import also accepts the legacy key `replace_index`.

### `os_incompatible`

OS compatibility and exclusion flags. Only operators that deviate from the default need entries.

| Column | Type | Description |
|--------|------|-------------|
| `operator_name` | string | Operator name. |
| `windows` | `0`/`1` | `1` = compatible with Windows, `0` = incompatible. |
| `mac` | `0`/`1` | `1` = compatible with Mac, `0` = incompatible. |
| `exclude` | `0`/`1` | `1` = excluded from menu regardless of OS. |

Operators not listed default to `windows=1`, `mac=1`, `exclude=0`. Incompatible or excluded operators are handled according to `settings.exclude_behavior`.

## Manifest-Driven Menu Data

Use `family_info` for family-level menu data and `OpInfo` for per-operator menu data.

The initial `family_info` document has four standard fields.

```json
{
  "summary": "",
  "doc_url": "",
  "support_url": "",
  "PopMenu": []
}
```

| OpInfo field | Effect |
|--------------|--------|
| `op_group` | Assigns the operator to a menu group. |
| `op_label` | Sets the display label before label replacements are applied. |
| `summary` | Adds help text in the OP Create dialog. |
| `doc_url` | Enables the right-click `Documentation` item for embedded menu entries. |
| `pop_menu` | Adds custom right-click menu entries for embedded menu entries. Clicks can route to functions in the family callback DAT. |
| `op_color` | Applies a per-operator network color. |
| `isFilter` | Chooses filter vs generator menu display. |
| `compatible_types` | Overrides append/connect compatibility for this operator. |
| `search_words` | Adds extra search terms. |

| family_info key | Effect |
|-----------------|--------|
| `summary` | Adds a family-level help summary. |
| `doc_url` | Provides the family documentation fallback. |
| `support_url` | Adds the built-in `Support` right-click item. |
| `PopMenu` | Adds family-level right-click entries. |

## Family Parameters That Affect Config

| Parameter | Description |
|-----------|-------------|
| `Family` | Family name. Rename is rejected if another owner already holds the name; accepted renames update registry/UI references and manifest tags. |
| `Version` | Family version string (e.g. `1.2.0`). This is inherited by operator manifests as `fam_version`, and fills `op_version` for any operator that does not define its own version. **Keep this updated when releasing a new version of your family.** When packaging the family component for distribution, consider promoting `Version` to the top level so users can see it without opening the component. |
| `Index` | Absolute position of this family in the OP Create menu tab bar, including built-in families. A custom family with `Index=3` appears at slot 3, allowing insertion between built-ins. Multiple families at the same index are sorted alphabetically. Set to `-1` to auto-assign: the family fills the next available slot after all built-ins, in alphabetical order among other wildcard families. |
| `Colorr`, `Colorg`, `Colorb` | Family menu/network color. Existing placed ops are updated only when they still match the old family color; custom colors are preserved. |
| `Enforceopcolors` | On (default): installing the family or changing its color recolors the operators in `Opcomp` and the placed ones, and stub replacement and updates reset the operator color. Off: operators that already exist always keep their color. Newly placed operators are still colored by `Colorfileops` and `OpInfo.op_color`. |
| `Colorfileops` | Applies the family color to file-based operators when they do not define `OpInfo.op_color`. |
| `Opcomp` | Embedded operator source container. |
| `Opfolder` | External `.tox` source folder. |
| `Infocomp` | Optional sibling holding all five family DATs. Keep it inside the release package. |
| `Createinfocomp` | Creates and links a sibling from the internal DATs if the link is empty or missing. |
| `Namingconvention` | Regex used to parse file-based operator names and versions. |
| `Compatibletypes` | Family-level append/connect compatibility types. |
| `Ensuremanifests` | Validates embedded manifests and updates existing external manifest JSON entries. |
| `Packagecomp` | The enclosing COMP to release. Studio keeps a relative reference in the packed family. If the parameter is empty or absent, sibling masters or callbacks identify a legacy wrapper. Otherwise Studio releases the family COMP. [Layout and folder behavior](tdx-integration.md#opening-and-releasing-families) |

## JSON Import/Export

In **Settings → Import / export JSON**, copy the document or paste JSON
and choose **Import into form**. Review the draft, then choose **Save
family settings**. The document contains family menu data. Wizard parameters
such as the family name and source paths stay on the family COMP.

Callbacks on the updated runtime can use the same document. Read the current
section first to preserve custom fields. This example takes the family COMP
as an argument so it works with both layouts.

```python
def set_summary(family, summary):
    data = family.ExportConfig()
    data['family_info']['summary'] = summary
    ok, message = family.ImportConfig({'family_info': data['family_info']})
    if not ok:
        raise RuntimeError(message)
```

An exported config can contain all five sections in one file.

```json
{
  "family_info": {
    "summary": "Generators and filters",
    "doc_url": "",
    "support_url": "",
    "PopMenu": []
  },
  "tables": {
    "group_mapping": {
      "Generators": ["noise_gen", "color_ramp"],
      "Filters": ["blur", "sharpen"],
      "Utility": ["inspector"]
    },
    "label_replacements": {
      "_": " ",
      "td": "TD"
    },
    "os_incompatible": {
      "metal_shader": {
        "windows": 0,
        "mac": 1,
        "exclude": 0
      }
    }
  },
  "settings": {
    "sort_within_group": "alphabetical",
    "ungrouped_label": "Other",
    "show_ungrouped": "1",
    "exclude_behavior": "hide"
  }
}
```

### Notes

- `ImportConfig` accepts a dict, a JSON string or a file path and returns `(ok, message)`.
- Each supplied section replaces that section. Omitted sections and individual omitted tables stay unchanged. Use an empty object to clear a section.
- `tables.replace_index` is accepted for older configs. New exports use `tables.label_replacements`.
- `ExportConfig()` with no arguments returns a Python dict.
- Passing a file path to `ExportConfig(path)` writes JSON to disk.
- Older distributed families keep their original Python API until their runtime is upgraded. Older exports without `family_info` still load in Studio.

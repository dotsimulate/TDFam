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

## Preview and arrange OP Create

Open **Settings → Groups** in Studio. The preview shows the selected family
and its currently loaded operators. It updates as you edit the family color,
labels, groups and menu settings. **Labels** and **Compatibility** also show
the preview by default. Choose **OP Create preview** on any other settings tab.
Changing an operator source takes effect after you save.

### Edit an operator

Select an entry and choose **Edit operator**, double-click it, or press **F2**
on a focused entry. With the keyboard, press Enter to select a search result
and Enter again to edit it. Selecting an entry never places an operator in
the network. Locked entries offer **View operator**.

- Use **Details** to change the label, summary, group, search words or
  documentation link, and **Runs on** to turn Windows or Mac off for the
  operator. Editing a label preserves the type ID. Leaving a field
  saves its value to the operator. Press Escape while typing to cancel that
  field. Discarding the family settings draft leaves saved operator edits intact.
- Right-click an entry, choose **More** or press **Shift + F10** to jump to
  **Parameters**, **Shortcuts & state** or **Copies**. You can also locate
  the master or file, copy its type, or add or edit a compatibility rule.
  Choose **Save family settings** to apply compatibility rules and group mappings.
- In **Shortcuts & state**, choose **Save manifest** to apply your changes.
  Studio asks before discarding unsaved changes when you leave or switch operators.
- **Previous** and **Next** follow the filtered list in its original order,
  even if a label edit changes how the preview sorts the operators.
  **Back to preview** returns to the last operator with your pending family
  settings and group undo history intact. The preview keeps your search unless
  it would hide the edited operator.

### Rename an operator type

Open an operator and choose **Rename type…** beside its ID. In OP Create
you can also right-click an entry or select it and choose **More → Rename type…**.
Save or discard any pending **Shortcuts & state** edits first.

Enter an unused type such as `tape_delay`. Use lowercase letters, digits and
underscores. Start with a letter and finish with a letter or underscore.
Choose **Review rename** to see the affected masters, placed copies, stubs,
group entries, compatibility rules, shortcuts and files. Choose **Rename type**
to apply the review. The change takes effect immediately. Pending group moves
and compatibility edits follow the new ID and stay in the family draft.

- A master named after the type follows the rename, including any numeric
  suffix. Placed node names and custom display labels stay the same.
- For folder operators, check every listed version, including any
  `.tox.previous`, JSON sidecar and shared manifest. Studio repacks files
  containing the old type in their internal metadata. The current TouchDesigner
  build writes those files, which can affect compatibility with older builds.
- **Undo** restores the original values and files. If a target has changed
  independently or new copies exist, review a new rename instead.
- Scripts, callbacks, other projects and earlier releases can still refer to
  the old ID. Check those references before distributing the family.
  Release comparisons use the new ID.

### Edit group rows

- Click **+ Add operator** in a group to browse the family. To narrow the list,
  type a label, operator type, internal name or keyword. Click a result or use
  the arrow keys and Enter. **Move from** shows which group an operator will
  leave. The list stays open for more choices. Escape closes it. When you
  name a new group, press Enter to open its picker.
- Drag an operator label within its row or into another group. The line
  shows where it will land. Drop on **+ Add operator** to put it last.
  Hold near the top or bottom of the window to scroll. Press Escape to cancel.
- With a label focused, use **Alt + Left** or **Alt + Right** to reorder it.
  **Alt + Up** and **Alt + Down** move it to the end of the adjacent group.
- A lock marks an operator that names its own group. It can move within that
  group. Click the lock to arrange it here instead, or choose the operator
  under **+ Add operator** in another group. Saving the settings clears the
  group on the operator.
- Click **×** beside a label to remove its mapping. The operator stays in the
  family and follows its folder or the ungrouped settings.
- Choose **Edit as text** to paste comma-separated types, including operators
  that are not loaded. **Use picker** switches back.

### Arrange the preview

- Drag a group header or use its arrows to move the column. Empty columns are
  drop targets in the editor. The live dialog skips them.
- Drag an operator into a column, or click it and choose **Group → New group…**
  or an existing group. **Automatic** clears the mapping and restores the
  folder category or the ungrouped behavior.
- Drag within a column or use the up and down buttons to change its row order.
- Search by label, type, internal name or keyword. Use the arrow keys to
  navigate and Enter to select. Clear the search to reorder the full list.
- Switch between **Windows** and **Mac** to check platform availability.
  Click the hidden count to inspect excluded or hidden ungrouped operators.
  Searching, switching platforms and selecting an operator only affect the preview.
- In **Compatibility**, **The family runs on** turns a platform off for the
  whole family. The preview shows the result for the platform you switch to.
- In **Compatibility**, select an operator and choose **Add rule** to fill
  in its internal name. **Edit rule** jumps to an existing row. This also
  works on operators in the hidden column.

### Sorting and undo

Placing a label among other operators in a group row or reordering a preview
column's contents switches **Sort** to **Order in Groups** for the family.
Moving a label into an empty row keeps the current sort setting. To return to
automatic sorting, choose **Alphabetical** for labels or **By name** for
internal names.

An operator’s own `OpInfo.op_group` takes priority and shows as a lock. Click
the lock to hand the operator over to this page, or edit or clear **Group** in
**Operator Details**. Clearing it there restores the family mapping, folder
category or ungrouped behavior. **New operator** adds the operator to its group
on this page, so new operators start without a lock. So does **Set group** for
the operators ticked in the table, which also removes their locks.

**Undo move** restores the previous assignment and sort setting for each
consecutive picker or preview edit. Other form edits, imports and saves start
a new undo history. Choose **Save family settings**
to apply the draft, or **Discard changes** to drop it. The preview uses the same
configuration as [JSON import and export](#json-importexport).

## Config Tables

### `settings`

Key/value pairs controlling menu behavior.

| Key | Values | Default | Description |
|-----|--------|---------|-------------|
| `sort_within_group` | `alphabetical`, `by_name`, `custom` | `alphabetical` | How operators are sorted within groups. `custom` uses row order in `group_mapping`. |
| `ungrouped_label` | any string | `Other` | Group header for operators not assigned to any group. |
| `show_ungrouped` | `0`, `1` | `1` | Whether to show ungrouped operators in the menu. |
| `exclude_behavior` | `hide`, `disable` | `hide` | Hide excluded operators or show them disabled. Platform incompatibility alone disables an operator. |

### `group_mapping`

Controls default operator grouping and optional custom sort order.

- Row 0 contains group names.
- Column order determines display order.
- Rows 1+ contain operator names under each group.
- Empty cells are ignored.

The registry looks up membership by operator type and custom order by
`op_name`. If they differ, a manual reorder can put both names in the
same column. They refer to one operator in the picker, preview and live dialog.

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
| `operator_name` | string | Internal name (`op_name`) in the OP Create dialog. |
| `windows` | `0`/`1` | `1` = compatible with Windows, `0` = incompatible. |
| `mac` | `0`/`1` | `1` = compatible with Mac, `0` = incompatible. |
| `exclude` | `0`/`1` | `1` = excluded from menu regardless of OS. |

Operators not listed default to `windows=1`, `mac=1`, `exclude=0`. An unsupported platform disables the operator. The `exclude` flag applies `settings.exclude_behavior` on both platforms.

### OS compatibility

Windows and Mac are flags in three places, and both are on by default in each:

| Level | Where | Set in Studio |
|-------|-------|---------------|
| Family | `family_info.os_compatible`, for example `{"windows": 1, "mac": 0}` | **Settings → Compatibility**, **The family runs on** |
| Operator | `OpInfo.os_compatible` in the operator's manifest, the same shape | **Details** of the operator, **Runs on** |
| Family rule for one operator | a row in `os_incompatible` | **Settings → Compatibility**, **Rules** |

A platform is on for an operator only while all three leave it on. Nothing
turns it back on: an operator in a family that is off on Mac stays disabled
there. A platform that is off disables the operator in the OP Create dialog on
that platform. It is still listed, and `PlaceOp` still places it.

A field or a flag that is left out is on, so existing families and manifests
need no change. Studio writes `os_compatible` only while a flag is off.

The flag in `OpInfo` travels with the operator, also as a `.tox` with its
manifest JSON. After editing an embedded `OpInfo` by hand, pulse
`Ensuremanifests` so the dialog reads it again.

If `op_type` differs from `op_name`, the family can also hide the operator
by type before the registry builds the dialog. Use the internal name for
platform restrictions and disabled rows. Studio links to both rules if a
separate type rule already exists.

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
| `os_compatible` | Turns Windows or Mac off for this operator. See [OS compatibility](#os-compatibility). |
| `search_words` | Adds extra search terms. |

| family_info key | Effect |
|-----------------|--------|
| `summary` | Adds a family-level help summary. |
| `doc_url` | Provides the family documentation fallback. |
| `support_url` | Adds the built-in `Support` right-click item. |
| `PopMenu` | Adds family-level right-click entries. |
| `os_compatible` | Turns Windows or Mac off for the whole family. See [OS compatibility](#os-compatibility). |

## Family Parameters That Affect Config

| Parameter | Description |
|-----------|-------------|
| `Family` | Family name. Rename is rejected if another owner already holds the name; accepted renames update registry/UI references and manifest tags. |
| `Version` | Family version string (e.g. `1.2.0`). This is inherited by operator manifests as `fam_version`. Operators have their own `op_version`. **Keep this updated when releasing a new version of your family.** When packaging the family component for distribution, consider promoting `Version` to the top level so users can see it without opening the component. |
| `Index` | Absolute position of this family in the OP Create menu tab bar, including built-in families. A custom family with `Index=3` appears at slot 3, allowing insertion between built-ins. Multiple families at the same index are sorted alphabetically. Set to `-1` to auto-assign: the family fills the next available slot after all built-ins, in alphabetical order among other wildcard families. |
| `Colorr`, `Colorg`, `Colorb` | Family menu/network color. Existing placed ops are updated only when they still match the old family color; custom colors are preserved. |
| `Enforceopcolors` | On (default): installing the family or changing its color recolors the operators in `Opcomp` and the placed ones, and stub replacement and updates reset the operator color. Off: operators that already exist always keep their color. Newly placed operators are still colored by `Colorfileops` and `OpInfo.op_color`. |
| `Colorfileops` | Applies the family color to file-based operators when they do not define `OpInfo.op_color`. |
| `Opcomp` | Embedded operator source container. |
| `Opfolder` | External `.tox` source folder. |
| `Infocomp` | Optional sibling holding all five family DATs. Keep it inside the release package. |
| `Createinfocomp` | Creates and links a sibling from the internal DATs if the link is empty or missing. |
| `Namingconvention` | Regex for the name and version in an operator's file name, tried before `name_v1.2.0.tox` and `name_1.2.0.tox`. |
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

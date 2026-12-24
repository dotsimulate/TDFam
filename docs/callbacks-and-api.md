# Callbacks & API Reference

## API Surfaces

The TDFam family component is the developer-facing API surface. Its extension, `OpFamExt`, exposes the methods most family authors should call directly and routes lifecycle events into the family's callback DAT.

The TD Registry, available as `op.FAMREGISTRY`, is documented internal infrastructure shared by all registered TDFam families in the project. TDFam components inject or update it, and the highest compatible TD Registry version wins. Family users and family developers should use the TDFam owner component API; TDFam calls the TD Registry on their behalf.

## Public API

These methods are available on your TDFam family extension instance.

### `Install(install: bool = None)`

Toggle family installation. If `install` is `None`, read `par.Install`. A family with Install off can remain registered for editing. The [OP Create integration](tdx-integration.md#op-create-project-registration) depends on the capabilities of the running build.

### `PlaceOp(target, op_type, name=None, x=None, y=None) -> OP`

Programmatically place an operator into `target`. This uses the same clone preparation, manifest validation, color application, and callback chain as the OP Create dialog path.

### `GetMasterOps() -> dict`

Return available operators for this family with full metadata.

The dict is keyed by operator type. Values include:

```python
{
    "op_type": "noise_gen",
    "op_name": "noise_gen",
    "op_label": "Noise Generator",
    "op_version": "1.2.0",
    "fam_version": "1.0.0",
    "op_fam": "MYFAM",
    "group": "Generators",
    "source": ("embedded", op("noise_gen")),
    "os_compatible": {"windows": 1, "mac": 1, "exclude": 0},
    "compatible_types": ["CHOP"],
    "isFilter": False
}
```

Manifest values are merged with config-table data. `OpInfo.op_group` takes priority over `group_mapping`; external folder categories are used as a fallback group for file-based operators.

`os_compatible` is the result for the operator: `windows` or `mac` is `0` when the family (`family_info.os_compatible`), the operator (`OpInfo.os_compatible`) or its row in `os_incompatible` turns the platform off. `exclude` comes from the table row.

### `GetOpSource(lookup_name: str) -> tuple | None`

Return the source for a specific operator: `("embedded", op)`, `("file", path)`, or `None`. Lookup uses manifest `op_type` when present, then filename/name fallbacks.

### `FindOps(...) -> list`

Find placed operators belonging to this family. Mirrors TD's `findChildren` style.

```python
FindOps(
    type=None,
    name=None,
    path=None,
    depth=None,
    maxDepth=None,
    tags=[],
    allTags=False,
    parValue=None,
    parExpr=None,
    parName=None,
    key=None,
    include_stubs=True,
    network=None
)
```

`type` matches manifest `OpInfo.op_type`, `<TYPE:...>` tags, or legacy type tags.

### `StubOp(comp) -> OP`

Create a stub from a placed operator. Returns the stub, or `None` on failure.

### `UpdateOp(comp) -> tuple`

Update an operator to the newest available version. Returns `(success: bool, message: str)`.

### `ExportConfig(path: str = None) -> dict | tuple`

Export config to a dict when no path is provided, or write JSON to `path`. File writes return `(success: bool, message: str)`. The updated runtime reads all five active DATs, including `family_info`.

### `ImportConfig(source: str | dict) -> tuple`

Import config from a dict, JSON string, or file path. Returns `(success: bool, message: str)`. Each supplied section replaces its previous contents. See the [callback example and JSON format](config-reference.md#json-importexport).

## Internal TD Registry Notes

The TD Registry methods below are documented to explain how TDFam coordinates multiple families. They are not the public family-developer API. They generally require a family name or family owner and validate the registered owner before mutating shared state.

Key internal TD Registry methods include:

- `IsFamilyInstalled(fam_name)`
- `IsFamilyUIInstalled(fam_name)`
- `RefreshLegacyCOMPCollection(family_owner)` retries a failed project registration or sends changed data for the installed owner. It does nothing on builds without the project method.
- `GetFamilyOwner(fam_name)`
- `GetFamilyExt(fam_name)`
- `UpdateFamilyName(family_owner, new_name)`
- `CallHook(fam_name, hook_name, *args)`

TD Registry family operations validate the owner comp. A duplicate family name held by another owner is rejected; family renames refresh TD Registry dictionaries, UI entries, tags, and manifest family references.

## Callbacks

Callbacks hook into the operator lifecycle. Implement them in a callbacks DAT pointed to by `par.Callbackdat`.

All callbacks receive an `info` dict containing at minimum `ownerComp` and `callbackName`.

### Placement

#### `onFilterMenu(info) -> list | None`

Called when OP Create opens from a wire. Use it to show which operators fit that wire. The others are greyed out, and Enter in the search field skips them.

| Key | Type | Description |
|-----|------|-------------|
| `source` | `str` | `output` when the wire comes out of an operator, `input` when it goes in. |
| `connectTo` | `str` | Family at the other end, such as `TOP` or a custom family. |
| `op` | `OP` or `None` | Operator the wire belongs to. For a COMP this can be the In or Out operator inside it. |
| `opTypes` | `list` | Every operator type in the menu. |

Return a list of the types that fit, or `None` to leave the menu as it is. An empty list greys out everything.

```python
def onFilterMenu(info):
    if info['connectTo'] == 'CHOP':
        return ['audio_filter', 'audio_delay']
```

The hook runs while the menu is open, also when the search changes, so keep it quick. TouchDesigner does not say which connector the wire belongs to. The hook isn't called when OP Create opens without a wire, or on builds where [the project registers the family](tdx-integration.md#op-create-project-registration).

#### `onPlaceOp(info) -> bool | None`

Called before an operator is placed from the TAB menu or `PlaceOp()`.

| Key | Type | Description |
|-----|------|-------------|
| `lookupName` | `str` | Operator lookup name. Set it to the type of another operator of the family to place that one instead. A name the family does not have places nothing. |
| `panelValue` | `int` or `None` | Panel click position, or `None` for programmatic placement. |

Return values:

- `True`: proceed with placement.
- `False`: cancel and close the menu.
- `None`: cancel placement but keep the menu open.

#### `onPostPlaceOp(info)`

Called after placement.

| Key | Type | Description |
|-----|------|-------------|
| `clone` | `OP` | The placed operator. |

### Stubbing

#### `onPreStub(info) -> bool`

Called before creating a stub.

| Key | Type | Description |
|-----|------|-------------|
| `comp` | `OP` | Operator to stub. Modifiable. |

Return `False` to skip this operator.

#### `onPostStub(info)`

Called after stub creation.

| Key | Type | Description |
|-----|------|-------------|
| `stub` | `OP` | The created stub. |
| `original` | `OP` | The original operator. |

### Replacing Stubs

#### `onPreReplace(info) -> bool`

Called before replacing a stub with a full operator.

| Key | Type | Description |
|-----|------|-------------|
| `stub` | `OP` | Stub being replaced. Modifiable. |

Return `False` to skip.

#### `onPostReplace(info)`

Called after a stub is replaced.

| Key | Type | Description |
|-----|------|-------------|
| `newComp` | `OP` | Restored operator. |
| `stub` | `OP` | Original stub. |
| `extraInfo` | `dict` | Data captured by `onCaptureExtraInfo`. |

### Updating

#### `onPreUpdate(info) -> bool`

Called before updating an operator.

| Key | Type | Description |
|-----|------|-------------|
| `oldComp` | `OP` | Current operator. |
| `master` | `OP` | New source. Modifiable. |

Return `False` to skip.

#### `onPostUpdate(info)`

Called after an operator is updated.

| Key | Type | Description |
|-----|------|-------------|
| `newComp` | `OP` | Updated operator. |
| `extraInfo` | `dict` | Data captured by `onCaptureExtraInfo`. |

### State Capture

#### `onCaptureExtraInfo(info) -> dict`

Called during stub and update operations to capture arbitrary data for later restoration.

| Key | Type | Description |
|-----|------|-------------|
| `comp` | `OP` | Operator being captured. |
| `scenario` | `str` | `stub` or `update`. |

Return a dict with the data to keep, or `None` for nothing. This dict is passed as `extraInfo` in `onPostReplace` and `onPostUpdate`. Setting `info["returnValue"]` has no effect, because the value the hook returns replaces it.

#### `onPreserveSpecialParams(info)`

Called during stub/update to handle parameters that need custom preservation logic.

| Key | Type | Description |
|-----|------|-------------|
| `newComp` | `OP` | New operator. |
| `source` | `OP` or `dict` | Old operator or stored params dict. |

#### `onCaptureChildrenParams(info)`

Called to capture or modify child component parameter data.

| Key | Type | Description |
|-----|------|-------------|
| `comp` | `OP` | Parent operator. |
| `children_data` | `dict` | Captured child params. Modifiable. |

### Manifest Deployment

#### `onDeployManifest(info)`

Called when `Ensuremanifests` deploys or validates a manifest on an embedded operator.

| Key | Type | Description |
|-----|------|-------------|
| `comp` | `OP` | Operator receiving the manifest. |
| `opType` | `str` | Resolved operator type. |
| `OpInfo` | `dict` | Validated OpInfo data. |
| `ParRetain` | `dict` | ParRetain rules. |
| `Shortcuts` | `dict` | Shortcut mappings. |

External disk manifest deployment updates existing sidecars/folder entries directly and then refreshes caches and UI data.

### Installation

#### `onPreInstall(info)` / `onPostInstall(info)`

Called before/after installation.

#### `onPreUninstall(info)` / `onPostUninstall(info)`

Called before/after uninstallation.

## Right-Click Menu Notes

Families can add right-click menu entries with owner-comp `family_info.PopMenu`. Embedded manifest operators can add per-operator entries with `OpInfo.pop_menu`. `OpInfo.doc_url` enables the built-in `Documentation` item; `family_info.doc_url` is the fallback; `family_info.support_url` enables the built-in `Support` item.

Custom actions use the same family callback DAT mechanism as the rest of TDFam. Put the callback DAT function name in the manifest:

```json
{
  "PopMenu": [
    {
      "label": "Support",
      "callback": "onSupportDot"
    }
  ]
}
```

Then implement it in `par.Callbackdat`:

```python
def onSupportDot(info):
    return
```

The callback receives the standard `ownerComp` and `callbackName` keys plus `family`, `opType`, `opLabel`, `item`, `menuEntry`, and `scope`. `scope` is `family` for `family_info.PopMenu` entries and `operator` for `OpInfo.pop_menu` entries.

## Editing callbacks in Studio

Open **Settings → Menu** or an operator’s **Shortcuts & state** tab. **Edit callbacks** opens the selected family’s Callback DAT in TouchDesigner’s configured text editor. Click the DAT path to find it in the network.

Saving a menu item or shortcut stores the function name. To create the function, enter a name such as `onRender` and choose **Add definition…**. Studio checks the script’s top-level names without running it. Review the function, then choose **Add and edit** to append it and open the editor.

Studio includes the comments shown in the preview when it adds or copies the function. For a right-click menu action, it generates this starting point.

```python
def onRender(info):
    # info['item'] is the clicked menu label.
    # info['opType'] is the operator type in OP Create.
    # info['opLabel'] is the operator's display name.
    # info['menuEntry'] holds the original menu entry.
    #
    # Example using a saved family setting
    # family = op.FAMREGISTRY.GetFamilyOwner(info['family'])
    # folder = family.Config['settings'].get('output_folder')
    pass
```

OP Create can pass its popup as `info['ownerComp']`, so the menu example looks up the family COMP by name. Shortcuts receive the family COMP directly in `info['ownerComp']`.

For a shortcut, the comments describe `info['op']`, `info['shortcut']` and `info['opType']`. The shortcut runs once for each selected operator that matches the binding.

Replace `pass` with your code. To use the example, uncomment the last two assignments and replace `output_folder` with a key from **Settings → Menu → Custom settings**. Saving a custom setting by itself requires no callback.

If the DAT is linked to a file or already open in an editor, **Copy definition…** puts the function on the clipboard after confirmation. Paste it into the script yourself. Studio leaves the file alone.

Save the menu or shortcut assignment separately. Undo can remove an appended definition until you change the script again.

## Creating a Callbacks DAT

Pulse `par.Createcallbacks` on your TDFam comp to generate a callbacks DAT from the built-in template. Set `par.Callbackdat` to point at it.

The template includes callback signatures and docstrings. Delete the callbacks you do not need.

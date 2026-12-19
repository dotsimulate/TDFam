# Studio on the renamed dev project

The starting point is `dev` at `14a2258`. The project and its two suspect files
already use `TDXFam_create` and `TDXFamRegistry`. No rename step is needed.

## Studio About and updates

Select the **About** parameter page on the `TDXFam_studio` COMP. It has the
project link, bundled license, creator support links and Studio version.
The controls work without a family selected.

Existing development projects that already have **Rename type…** can add
the page by running this once in the TD 2023 Textport.

```python
exec(open(project.folder + '/scripts/migrations/studio_about.py', encoding='utf-8').read())
```

Save the Studio suspect with Private Investigator and then save the project.
The family and registry stay unchanged. Current first installs and the full
authoring migration include this step. Set `DRY_RUN = True` in the script
to preview it. No migration starts a download or saves a component.

**Check for Updates** looks for `TDXFam_studio.tox` in the latest GitHub
release of the configured **Repository**. Checks run on demand. New Family
uses its own requests and asset. A source-linked development Studio reports
new versions and stays linked to the checkout.

On a standalone Studio, **Update Studio** asks for confirmation before
downloading a newer version. Save unfinished edits first. Studio verifies
the size and any published SHA-256 digest, checks the component and version
in a non-cooking network and backs up the old Studio in the project's
`Backup/` folder. The replacement keeps the settings on the Studio page.
If reloading fails, Studio attempts to restore the backup. For an active
external link, the new file goes in the palette's `TDXFam/` folder and the
original file stays in place. Save the project after a successful update.

Before tagging a release, set `VERSION` in `studio/StudioUpdate.py` to match
the release tag, run the About migration and save Studio in TD 2023.
Use Private Investigator to build the three standalone release files under
`modules/release/`. Include `TDXFam_studio.tox`, `TDXFam_create.tox` and
`TDXFamRegistry.tox` in the release commit. The tag workflow publishes those
exact names. Studio rejects a component whose version disagrees with its tag.

## After the authoring migration

If you already ran `studio_authoring.py` before **Rename type…** was added,
run this incremental update in the TouchDesigner textport. Set `DRY_RUN = True`
in the script first to preview the changes.

```python
exec(open(project.folder + '/scripts/migrations/studio_rename.py', encoding='utf-8').read())
```

It adds the linked `OperatorRename` DAT to the development Studio and refreshes
the extension and built page if needed. No family data changes during setup.
In TD 2023, verify [Rename type…](config-reference.md#rename-an-operator-type)
in Operator Details, then save the Studio suspect with Private Investigator
and save the project. TD 2025 is for in-memory checks.

The current first installation and authoring scripts already include this DAT.

## After the first Studio migration

If you ran `dev_studio.py` and still need the authoring update, run this in the
TouchDesigner textport with `opfam-create_dev.toe` open in the integration
checkout. For a preview, set `DRY_RUN = True` in the script first.

```python
exec(open(project.folder + '/scripts/migrations/studio_authoring.py', encoding='utf-8').read())
```

The script finds the source-linked development family and Studio. It adds
the Studio modules for family settings and migration, refreshes stale linked
Studio sources and stock runtime DATs, copies the five family DATs to a
sibling `TDXFam_Info` and verifies the link and config. If you already ran
this script before **Create Info COMP** was added, run it again to add the
pulse on the Family page. It reuses the linked data and leaves installed user
families and releases alone. If a sibling already owns that name, check the
conflict before retrying.

In TD 2023, check that **Settings** shows the new data path. Save the changed
registry, family and Studio suspects in Private Investigator, then save the
project so it includes the new sibling. The script itself saves no suspects
or project files. Use the 2025 project for in-memory checks.

## First Studio installation

Open `opfam-create_dev.toe` with the integration checkout active. Run this in the
TouchDesigner textport. Set `DRY_RUN = True` in the script first for a preview.

```python
exec(open(project.folder + '/scripts/migrations/dev_studio.py', encoding='utf-8').read())
```

The script finds the family by its linked `install_scripts/OpFamExt.py`, checks
the Studio files, adds **Enforce Op Colors** and **Package COMP**, and creates
`TDXFam_studio` beside the family. It changes the stock updater Location on the
embedded and active TDX registries to `TDXFam/`. It preserves custom locations
and leaves files in both palette folders alone.

In TD 2023, wait about 30 frames for the Private Investigator message. Check the
Studio suspect, save the changed registry and family suspects, then save the
project. The script can be repeated. The synced TDX updater also corrects the
old stock Location at startup if a linked suspect restores it before the
2023 save. Custom paths and legacy updater filenames are preserved.
The 2025 copy skips writing suspects. Its Studio uses port 9988 in the
`-wt-dev` checkout so the other worktree can keep 9987. Until you save the
linked registry in 2023, rerun the core migration after reopening the 2025
copy if you need the menu library embedded in the development registry.
Once the first migration has finished, run the
[authoring follow-up](#after-the-first-studio-migration).

## Studio and the FAM menu

### Opening and releasing families

Choose a family by name or drop its COMP on Studio. You can also drop the
outer package or point **Family** at either COMP. TDFam and TDXFam families
both support editing and release. A registered family with Install off has
an **Install** action. Migrating is optional.

Studio uses the registry that owns the family for editing. The bundled
registry determines which runtime ships. A TDFam family on the shared TDX
registry still exports a TDFam family.

| Layout | What Studio releases |
| --- | --- |
| Family COMP with callbacks and masters inside | The family COMP |
| Wrapper containing the family and its referenced sibling callbacks or masters | The wrapper, including the other tools inside it |
| Explicit **Package COMP** | The specified enclosing COMP |
| Folder operators on any of these layouts | The same COMP plus the operator files and their JSON |

Without **Package COMP**, a reference to sibling masters, callbacks or
family data identifies an old wrapper.
Studio asks you to review the whole wrapper before writing it. A folder path
alone never selects the parent network. If a package holds multiple families,
select the intended family directly. When **Package COMP** exists, the release
keeps a relative path such as `..` so the package can move between projects.
Studio verifies the bundled registry and references after reloading the packed
files. The authoring COMP keeps its original settings.

Copy the distributed operator directory into the receiving project folder.
Studio keeps portable project-relative paths and maps absolute or outside
paths to `operators/<family>` in the release. For expressions and binds, check
the destination shown during release against the expression in the receiving
project. The development template's factory reset runs when publishing the
template itself. Studio skips recognized factory resets on family copies and
runs custom `pre_release` hooks.

### New Family

Set the name, color and version, then choose **Embedded** or **Files in a
folder**. Both create a new Base COMP containing the family, a callbacks DAT
and `TDXFam_Info`.
Embedded adds a masters COMP inside that package and produces one `.tox`.
Folder mode accepts the first operator directly as a file. If an existing
family has both sources you can choose where to add each operator.

Studio can use a cached template, a local TDXFam_create file or a release
from the configured repository. The template must bundle `TDXFamRegistry`.
**Review package** shows the destination. **Create and install** selects the
package in its original network so working copies stay outside the release.

For the stock 1.0.1 template, Studio updates the config reader, watcher
and handling of external state rules and shortcut callbacks in the **new
copy** during creation or migration. The original template file and active
registry stay untouched. An older registry already running in a receiving
project still needs the corresponding runtime fixes.

### Editing a family

Choose **Settings** to change the name, version, color, operator sources,
tab index, compatible types and available install or color switches. A rename
updates registered references and shortcuts. The package path, operator
directory and previous releases keep their names. Changing sources leaves
existing masters and files in place. Choose **Both** to work with both sources.
Parameters driven by expressions, binds or exports are read-only here.

**Menu**, **Groups**, **Labels** and **Compatibility** edit the five DATs.
Open **Groups** to [arrange the OP Create dialog](config-reference.md#preview-and-arrange-op-create).
The preview follows your edits before you save. Drag a column to reorder
groups, or select an operator to assign it to an existing or new group.

**Import / export JSON** lets you copy their combined configuration or preview
an import before saving. Callbacks can use the same
[config document](config-reference.md#json-importexport). If another editor
or callback changes the family while you have a draft, Studio asks you to
reload before saving.

In **Settings → Menu** and **Shortcuts & state**, **Edit callbacks** opens
the selected family’s Callback DAT. Saving an action records the function name.
For a missing function, **Add definition…** lets you review it before Studio
appends it. A linked file or active editor gets **Copy definition…** instead.
See [Editing callbacks in Studio](callbacks-and-api.md#editing-callbacks-in-studio).

Older families keep their internal DATs and can be edited in place. An existing
TDX package can opt into **Move data to TDXFam_Info…** when the sibling name
is free. Studio checks the stock config reader and DAT Execute callback,
copies the current data, and verifies the result. It refuses to overwrite
custom runtime code or file links. Keep the whole package when saving it.

You can also use **Family → Create Info COMP** directly on an updated family.
It copies the internal data and links a new sibling when **Info COMP** is
empty or missing. See the [config reference](config-reference.md) for recovery.

### Editing and adopting operators

- **Shortcuts & state** edits keyboard actions and the storage, extension
  and DAT rules used during updates and stubbing. The editor shows the
  destination, including for folder operators. See the
  [manifest reference](manifest-reference.md#editing-in-studio).
- Drop a master or placed copy belonging to another installed family to
  choose between opening the original and adopting a copy. Adoption leaves
  the source alone. Check that the destination callbacks DAT implements
  any callback names used by the copy.
- If an operator type is taken, choose **Review overwrite…** to see the
  incoming COMP and target. **Overwrite master** replaces the network and
  starting values, keeping the destination manifest and existing copies.
  **Copies** can restore the previous master. Files also have a
  `.tox.previous` backup. The next overwrite replaces that backup.

- To change the ID itself, [rename the operator type](config-reference.md#rename-an-operator-type)
  from Operator Details or the OP Create preview. Python can request the same
  review with `plan = studio.RenameOperator('tone', 'synth')` on the Studio COMP.
  After checking the plan, pass `expected=plan['stamp']` to the same call to
  apply it. Studio checks the plan again before writing.

### Checking external files

The lamp beside a folder operator compares the SHA-256 hashes of the source
`.tox` and its own JSON entry against the last marked release. A warning
identifies which input changed or why Studio could not read it. Hover over the
lamp or open the operator for details. Use **Changed files** to filter the list.
An edit to another operator in a shared manifest leaves this lamp alone.
The comparison ignores JSON formatting and the automatic `fam_version` stamp.

Before the first release, or for releases without source hashes, Studio
compares against the first observation in the current session. A hollow
circle indicates that initial observation. Revisit Studio or refresh after
editing a file. The release review reads the source bytes again. Marking a
version as released establishes the baseline for the next comparison.

### Migrating a TDFam family

Open the family and choose **Migrate to TDXFam…** to open the review dialog.
For a standalone family, **Create a Package COMP** is recommended when safe.
It moves the family one level deeper and adds `TDXFam_Info` beside it. Check
references in your own scripts that use absolute paths. Clear the checkbox
to keep the original path and internal data. Wired, docked or externally
reloaded families keep their path. An existing wrapper is reused and gets
the new data COMP beside the family.

Choose a TDXFam_create template and press **Review migration**. Studio builds a non-cooking trial
copy, checks the parameters and connections it can transfer, and shows the
backup path and operator references. If the template, family or destination
changes, review again.

**Back up and migrate** writes `Backup/<COMP>_before_TDX.tox` with a numbered
suffix if needed. The backup is the original family COMP. To restore it inside
a wrapper, load it alongside the same sibling operators at its original path.

Studio keeps the original until the replacement has the expected references,
registration and install state. A failed handoff restores the original and
reports the backup path. A family that started uninstalled stays uninstalled.

- Family parameters, custom parameter groups, configuration DATs, embedded
  operators, wires, docks and keyboard shortcuts carry over. Studio stops
  before replacement if a parameter cannot be copied safely, including
  exports and custom sequences.
- Edited `default_callbacks` text stays inside the family. Sibling callback
  DATs and masters stay where they are. An unchanged default uses the new
  template's version.
- Runtime internals and the About and Version Ctrl pages come from the new
  template. Custom edits to the old runtime remain in the backup.
- If the family is linked to an external `.tox`, save the migrated family to
  that file before reopening the project.

To review and confirm a standalone migration from Python, pass the returned
stamp and use the same `wrap` choice both times. The default is `False` for
compatibility with existing scripts.

```python
studio = op('/TDXFam_studio')
path = '/project1/MYFAM_FAM'
template = 'C:/path/TDXFam_create.tox'
plan = studio.MigrateFamily(path, source=template, dry=True, wrap=True)
# After reviewing the plan
studio.MigrateFamily(path, source=template, expected=plan['stamp'], wrap=True)
```

### OP Create project registration

The shared registry checks for `project.registerLegacyCOMPCollection` before
looking up the old dialog. Without that method, it uses the existing OP Create
integration. With the method, it skips all dialog edits, including cleanup,
keyboard scripts and compatibility tables. The separate FAM menu bar button,
family callbacks, shortcuts and programmatic placement stay available.

On install or restore, the registry calls the method once per installed family.
It passes a single Python dictionary. The [example payload](legacy-comp-collection.json)
shows the proposed fields inside the two entries. Derivative has specified
the method and the outer dictionary so far.

- `manifest` follows the [folder manifest](manifest-reference.md#folder-manifest)
  format, keyed by lowercase operator type. Each entry includes `OpInfo` and
  the winning `source`. An embedded source names a TD operator path. A file
  source names the selected `.tox` using forward slashes. The registry reads
  the cached sidecar or folder metadata without opening the `.tox`. Files
  without JSON still get a name, type and label. Labels and groups already
  reflect menu rules. Consumers can use `op_label` as supplied.
- `config` starts with [`ExportConfig()`](config-reference.md#json-importexport).
  The registry adds missing `family_info` for older packages, the family name,
  owner path, version, color, index and compatible types. The normal config
  export stays unchanged. All values in the handoff are detached data.

The registry skips identical snapshots and resends changed data after a
rename, menu edit, manifest deployment or folder refresh. Direct config and
version edits also trigger a refresh on updated families. If the call raises
or returns `False`, the family stays installed and `IsFamilyUIInstalled`
returns false. The Textport diagnostic names the family. The registry never
falls back to patching a missing dialog.

Turning off Install or deleting the family clears the local record. Reinstalling
publishes it again. Native removal and replacement still need confirmation.
Older projects benefit when they run this updated registry, including TDFam
families forwarded to it. An old registry embedded in a previously released
package cannot pick up these Python changes on its own.

For the development project, the [authoring migration](#after-the-first-studio-migration)
can reload the previous stock DATs if their source links still match. Ship the
updated registry in the next family and registry builds. Give the registry a
newer release version so an older copy cannot win a version tie.

#### Questions for Derivative

1. Can a new call replace the previous collection for the same owner, including
   a family rename? Is there a preferred identifier if the owner COMP moves?
2. How should the registry withdraw a collection when Install turns off or
   the family is deleted?
3. Can native placement call the owning family's `PlaceOp(target, op_type)`
   for families that need placement callbacks, manifest validation and shortcuts?

### FAM menu

In TD 2025 the active TDX registry registers the bar's `OpFamUI` item with
`FNS_MainMenuRegistry.AdoptBarWidget`. FNS manages order and visibility.
The Select COMP keeps its original path so older installers can find it.
It displays the panel inside the active registry. Studio has its own separate
`TDXFamStudio` menu entry. The TDX registry bundles the menu library and its
license as virtual files so Studio is optional. The TD 2023 path uses the
original menu wiring without loading the newer library. Studio removes its
own plain button through `__delTD__` in 2023 and `onDestroyTD` in 2025.
Both names point at the same method. See the [2025 extension changes](https://derivative.ca/release/202531550/73152).
To check the 2023 fallback, reinitialize the Studio extension and wait five
frames. A single `/ui/dialogs/mainmenu/TDXFamStudio_button` should point to
the Studio's `menubar/button` with its visibility set by **Menu Bar Button**.

The [DAW example](../examples/daw/README.md) is optional. Run it separately
after the core migration and wait for `ready: /DAW_FAM`.

```python
exec(open(project.folder + '/scripts/migrations/daw_example.py', encoding='utf-8').read())
```

Without a renamed release, the example detaches a copy of the development
family in memory. It disables the demo's development overrides, file links
and updater. Only the 2023 path writes the metronome operator file.
The engine and track schedule their setup from `__init__` in both builds.
Both [post-init callback names](https://forum.derivative.ca/t/extension-methods-onpostinit-oninittd/951312)
first appeared in 2025.

## Which registry owns /sys?

In the normal case only `/sys/TDXFamRegistry` holds `op.FAMREGISTRY`.
`/sys/TDFamRegistry` is a compatibility component with version `1.99.99`
and no shortcut. It points each incoming family at the real registry.

The following results came from released family components in an isolated
TD 2025.33070 project. The installed TDX build reports 1.0.1. For the two
same-frame load orders the test used a temporary TDX version of 1.1.0 and
TDFam 1.0.1. Both orders finished with both families on the same TDX registry.
The 0.9 tests supplied each answer to the legacy version dialog in code.

| Incoming TDFam after TDX | Outcome with the normal legacy cache through 1.0.1 |
| --- | --- |
| 1.0.0 or 1.0.1, normal install | TDX keeps the shortcut. No version prompt. |
| 0.9.0 through 0.9.6, **Keep Existing** | TDX keeps the shortcut. The incoming family joins it. |
| 0.9.0 through 0.9.3, **Update** | Two registries claim the shortcut. It still resolves to TDX, while the incoming family uses its own registry. |
| 0.9.4 through 0.9.6, **Update** | The old installer destroys TDX and takes the shortcut. Existing family references can become stale. |
| 1.0.1 with the internal Force flag deliberately re-enabled on reinitialization | The old installer takes over. |

Use **Keep Existing** in the old **Major Version Change** prompt. The
**Hello TDFam Developer!** dialog is a separate download prompt from a
developer-mode updater. Reinitializing the TDX family extension restored
a single registry in the tested takeover and split cases. Check that the
old installer will no longer force a replacement before retrying.

## Palette files

- TDX scans only `TDXFam/TDXFamRegistry_<version>.tox`, including updater
  tags with a leading `v` or trailing `f`. A file must be newer than both
  the live registry and the template. The migration leaves release versions
  unchanged.
- Studio stores family downloads in `TDXFam/` and refuses the legacy palette
  root or a reserved TDX registry filename. The repository setting stays
  aligned with the TDX updater at `dotsimulate/TDFam`. The stock Family File
  is `TDXFam_create.tox`. Studio never falls back to a legacy asset.
- Released 0.9.2 through 1.0.1 installers scan `TDFam/` broadly. A higher
  version in a `TDFam*.tox` filename can override **Keep Existing**. Even
  `TDFam_create_9.0.0.tox` qualifies. In a redirected test cache, a file named
  `TDFamRegistry_1.2.0.tox` made 1.0.1 replace TDX 1.1.0. The fixture contained
  the 1.0.1 registry, demonstrating selection by filename. Keep new releases
  and family downloads out of the legacy folder.

## Repeat the source tests

Run from the root of a clone with the release tags. These use the Python
standard library, the tagged installers, and in-memory registry substitutes.
They never open TouchDesigner, download updates or write to the palette.

```sh
python scripts/tests/palette.py
python scripts/tests/registry_order.py
python scripts/tests/legacy_collections.py
python scripts/tests/studio_about.py
python scripts/tests/studio_callbacks.py
python scripts/tests/studio_rename.py
python scripts/tests/studio_menu.py
python scripts/tests/family_migrate.py
python scripts/tests/family_config.py
python scripts/tests/studio_files.py
python scripts/tests/studio_manifest.py
```

From `studio/ui`, run the Studio component tests and rebuild the single
page that TouchDesigner serves.

```sh
npm test
npm run build
```

# Studio on the renamed dev project

The starting point is `dev` at `14a2258`. The project and its two suspect files
already use `TDXFam_create` and `TDXFamRegistry`. No rename step is needed.

## Replay in the main project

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

Without **Package COMP**, a reference to a sibling identifies an old wrapper.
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
folder**. Both create a new Base COMP containing the family and a callbacks DAT.
Embedded adds a masters COMP inside that package and produces one `.tox`.
Folder mode accepts the first operator directly as a file. If an existing
family has both sources you can choose where to add each operator.

Studio can use a cached template, a local TDXFam_create file or a release
from the configured repository. The template must bundle `TDXFamRegistry`.
**Review package** shows the destination. **Create and install** selects the
package in its original network so working copies stay outside the release.

### Migrating a TDFam family

Open the family and choose **Migrate to TDXFam**. Choose a TDXFam_create
template and press **Review migration**. Studio builds a non-cooking trial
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

To review and confirm the same migration from Python, pass the returned stamp.

```python
studio = op('/TDXFam_studio')
path = '/project1/MYFAM_FAM'
template = 'C:/path/TDXFam_create.tox'
plan = studio.MigrateFamily(path, source=template, dry=True)
# After reviewing the plan
studio.MigrateFamily(path, source=template, expected=plan['stamp'])
```

For an existing Studio installation, rerun `scripts/migrations/family_studio.py`
to add the `FamilyLayout` and `FamilyMigrate` DATs.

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
python scripts/tests/studio_menu.py
python scripts/tests/family_migrate.py
```

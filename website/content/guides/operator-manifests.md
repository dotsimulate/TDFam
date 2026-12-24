---
title: Operator manifests
summary: Describe an operator once, and the menu, stubs and updates all use it.
---

A manifest says what an operator is and what to keep when it is stubbed or updated. Every placed operator carries one, in a child COMP named `FamManifest`. It has four parts:

| Part | What it holds |
|---|---|
| `OpInfo` | Identity and menu text: type, label, group, version, search words |
| `ParRetain` | Which parameters survive a stub or an update |
| `StateRetain` | Which storage, extension state and DATs survive |
| `Shortcuts` | Keyboard shortcuts for the operator |

## Start with OpInfo

```json
{
  "op_type": "noise_gen",
  "op_label": "Noise Generator",
  "op_version": "1.2.0",
  "op_group": "Generators",
  "summary": "Band-limited procedural noise source.",
  "doc_url": "https://example.com/docs/noise_gen",
  "search_words": ["random", "texture", "grain"]
}
```

**Choose `op_type` carefully and don't change it.** It is how TDXFam recognises an operator when it replaces a stub or runs an update. You can change the label, the node name and the file name whenever you like.

## Say where it runs

An operator runs on Windows and Mac unless you say otherwise. Turn a platform off in `OpInfo`:

```json
{
  "os_compatible": {"windows": 1, "mac": 0}
}
```

It stays in the menu there, greyed out. In the Studio this is **Runs on**, in the operator's **Details**. A whole family has the same flags in `family_info`. [OS compatibility](/docs/config-reference/#os-compatibility) explains how they combine.

## Where to put it

**Embedded operators:** pulse `Ensuremanifests` and edit the DATs inside `FamManifest`.

**Files in a folder:** put a JSON file with the same name beside the `.tox`.

```text
operators/
  noise_gen_v1.2.0.tox
  noise_gen_v1.2.0.json
```

The file holds the same four parts as top-level keys. One `manifest.json` per folder also works, with an entry for each operator. `Ensuremanifests` updates these files once they exist, but it doesn't create them.

## Decide what survives an update

By default, an update keeps all of the operator's own custom parameters. List only the exceptions:

```json
{
  ".": ["!Debug", "!Cache*"],
  "filter1": ["Type", "Cutoff"]
}
```

`.` is the operator itself, where you exclude with `!`. For its children nothing is kept unless you list it. The [manifest reference](/docs/manifest-reference/#parretain) has every rule.

Test this before you release. Place the old version, change some values, update it, and check what came back.

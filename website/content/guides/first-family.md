---
title: Build your first family
summary: From a few components to your own tab in the OP Create dialog.
---

You need TouchDesigner 2023 or newer and one or more COMPs you keep reusing.

## In the Studio

1. Download [TDXFam_studio.tox](/download/studio), drag it into a project and press `Open` on it.
2. Under **New family**, set the name on your tab, its color and a version. Choose **Embedded** to ship one `.tox`, or **Files in a folder** to keep a `.tox` per operator. **Review package** shows what will be made, and **Create and install** makes it.
3. Select a COMP in the network editor and press **Add operator**. The Studio asks for a name, what survives an update, and help for its parameters. The COMP stays where it is.
4. Press `Tab` in a network. Your family has its own tab, and its operators place like any others.
5. Under **Operators**, fill in what is left to do, such as summaries and search words. Under **Settings → Groups**, arrange the tab.

When it is ready, **Release** checks the family and writes the files you send out. [Ship your family](/docs/ship-your-family/) has the rest.

## By hand

The Studio works with the same parameters and files you can set yourself. If you have a folder of `.tox` files, this is quick too.

### 1. Add TDXFam

Download [TDXFam_create.tox](/download/create) and drag it into a project. This component is your family. One component makes one family, and the shared registry is already inside it.

### 2. Name it

On the **Family** page, set:

- `Family`: the name on your tab. Keep it short.
- The family color, used in the menu and on placed operators.
- `Version`: for example `0.1.0`. Operators have versions of their own, and one without counts as `0.0.0`.

### 3. Point it at your operators

Operators can live in two places, and you can use both.

**A folder of `.tox` files.** Set `Opfolder` to the folder. Subfolders become groups in the menu:

```text
my_operators/
  Generators/
    noise_gen_v1.2.0.tox
    color_ramp_v1.0.0.tox
  Filters/
    blur_v0.3.0.tox
```

**COMPs inside the family.** Pulse `Createopcomp` to make a container, put your operators in it, and `Opcomp` points at it.

A folder is easier while you are working on operators, because each one is a separate file. Embedding gives your users a single `.tox` to install. If the same operator is in both, the higher version is used.

### 4. Give the operators manifests

Pulse `Ensuremanifests`. Each embedded operator gets a manifest with its identity filled in: type, label and version. You can add a group, a description and search words later. For files in a folder, you write the manifest yourself as a JSON file. [Operator manifests](/docs/operator-manifests/) covers both.

### 5. Install

Turn on `Install`, then press `Tab` in a network. Your family has its own tab, and its operators place like any others.

## Next

- [Describe your operators](/docs/operator-manifests/) so people can find them.
- [Add callbacks](/docs/callbacks-and-api/#callbacks) to run your own code when an operator is placed, stubbed or updated.
- [Ship it](/docs/ship-your-family/), then [list it on this site](/get-listed/).

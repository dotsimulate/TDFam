---
title: Build your first family
summary: From a folder of .tox files to your own tab in the OP Create dialog.
---

You need TouchDesigner 2023 or newer and one or more operators saved as COMPs or `.tox` files. If you have a folder of tools you keep dragging into projects, start with that.

## 1. Add TDXFam

Download `TDXFam_create.tox` from the [latest release](https://github.com/dotsimulate/TDFam/releases/latest) and drag it into a project. This component is your family. One component makes one family, and the shared registry is already inside it.

## 2. Name it

On the **Family** page, set:

- `Family`: the name on your tab. Keep it short.
- The family color, used in the menu and on placed operators.
- `Version`: for example `0.1.0`. Operators without a version of their own use this one.

## 3. Point it at your operators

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

## 4. Give the operators manifests

Pulse `Ensuremanifests`. Each embedded operator gets a manifest with its identity filled in: type, label and version. You can add a group, a description and search words later. For files in a folder, you write the manifest yourself as a JSON file. [Operator manifests](/docs/operator-manifests/) covers both.

## 5. Install

Turn on `Install`, then press `Tab` in a network. Your family has its own tab, and its operators place like any others.

## Next

- [Describe your operators](/docs/operator-manifests/) so people can find them.
- [Add callbacks](/docs/callbacks-and-api/#callbacks) to run your own code when an operator is placed, stubbed or updated.
- [Ship it](/docs/ship-your-family/), then [propose it for the index](/propose/).

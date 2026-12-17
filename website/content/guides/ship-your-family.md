---
title: Ship your family
summary: What to check before a release, what to credit, and how to get listed.
---

## Before you release

- Raise `Version` on the family. Raise `op_version` on each operator that changed, or updates won't pick it up.
- Turn off dev mode on the **About** page.
- Fill in `family_info` with a summary, a documentation link and a support link. They appear in the OP Create dialog and the right-click menu.
- Try it in an empty project. Place an operator, stub it, replace it, and update it from your last release.
- Try it beside another family.
- If some operators only work on one OS, mark them in the [`os_incompatible` table](/docs/config-reference/#os_incompatible).

## Choose how to package it

| | One `.tox` | `.tox` and a folder |
|---|---|---|
| Operators | Embedded | Separate files |
| Installing | Drag one file | Unzip, then drag one file |
| Updating one operator | Release the whole family | Replace one file |
| Good for | Small families, paid downloads | Large families, frequent updates |

## License and credit

TDXFam is Apache-2.0. Keep its license and `NOTICE` file in what you ship. Your own operators can use any license, including a commercial one.

Please add a visible credit in your docs, readme or About panel:

> Built with TDXFam by dotsimulate and function.str.

[Licensing and attribution](/docs/licensing/) has the details.

## Get listed

[Propose your family](/propose/) for the index. Have these ready:

- a one-line description
- a link to where people get it
- a link to its documentation
- an image or a short video of it in use

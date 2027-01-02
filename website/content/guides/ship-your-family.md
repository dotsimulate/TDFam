---
title: Ship your family
summary: What to check before a release, what to credit, and how to get listed.
---

## Before you release

- Raise `Version` on the family. Raise `op_version` on each operator that changed, or updates won't pick it up.
- Fill in `family_info` with a summary, a documentation link and a support link. They appear in the OP Create dialog and the right-click menu.
- Try it in an empty project. Place an operator, stub it, replace it, and update it from your last release.
- Try it beside another family.
- If the family or some of its operators only work on Windows or on a Mac, turn the other one off. In the Studio, use **The family runs on** under **Settings → Compatibility**, and **Runs on** in an operator's **Details**. By hand, set [`os_compatible`](/docs/config-reference/#os-compatibility).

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

[List your family](/get-listed/) on this site. It gets its own page, a tab in the OP Create dialog on the front page, and a place in search. The listing is sent as a GitHub issue, so you need a GitHub account.

The Studio can fill in the form for you, including which operators only run on Windows or macOS. Open **Settings → Website**, add your credit and links, save, and press **Copy listing**, then **Open the website**. The [form from the Studio](/get-listed/studio/) fills itself in from what you copied. If your browser asks to see the clipboard, allow it, or press Ctrl+V. Look it over and add your pictures there.

Without the Studio, have these ready:

- the family's name, the short name on its tab, and its color
- a one-line description
- a link to where people get it
- links to its documentation and support pages, if it has them
- images or a short video of it in use
- its operator names, if you want them in search

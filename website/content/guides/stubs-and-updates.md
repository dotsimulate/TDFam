---
title: Stubs and updates
summary: Share a project without the operators inside it, and move placed operators to a newer version.
---

These actions are parameters on the family component. They only touch operators that belong to that family.

## Share a project with stubs

A stub is a light placeholder for a placed operator. It keeps the operator's position, wiring, parameter values and saved state, but not the operator itself. Use stubs to send someone a project that contains paid or private operators.

1. On the family component, choose what to stub: one operator, everything inside a component, or everything in the project.
2. Create the stubs and save the project.
3. The other person opens it, installs the same family, and replaces the stubs. Each one becomes the full operator again, with its wires and values back.

| Scope | Set first | Create stubs | Bring back |
|---|---|---|---|
| One operator | `Targetop` | `Createstubop` | `Replacestubop` |
| Inside a component | `Targetcomp` | `Createstubscomp` | `Replacestubcomp` |
| Whole project | nothing | `Createstuball` | `Replacestuball` |

> Replacing a stub needs the family. Without it, the stub stays a placeholder.

## Update placed operators

When a family ships a new version, operators you already placed stay on the old one until you update them.

| Scope | Set first | Update |
|---|---|---|
| One operator | `Targetop` | `Updateop` |
| One operator type | `Targettype` | `Updatetype` |
| Inside a component | `Targetcomp` | `Updatecomp` |
| Whole project | nothing | `Updateall` |

An update loads the new version in place and puts your parameter values, state and wires back. The author decides what is kept, through rules in the operator's manifest. Save a copy of your project before a large update.

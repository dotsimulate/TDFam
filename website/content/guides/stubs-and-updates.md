---
title: Stubs and updates
summary: Strip a placed COMP down to a stub, restore it from a family source, or update a working instance.
---

## What a stub keeps

Creating a stub changes the placed COMP **in place**. TDXFam removes its internal network except for the operators that provide its inputs and outputs and the `FamManifest` COMP. It tags the manifest `<STUB>` and turns cooking off. The node stays in the network with its external wires, but it no longer processes its inputs.

The COMP stores a snapshot of parameters, connections and flags. Its manifest controls which values can be restored. `ParRetain` filters parameters and `StateRetain` selects data such as storage entries and DAT contents. A family can also save extra data through callbacks.

## Share a project with stubs

1. **Save a separate copy of the project.** Create stubs in the copy. Any edits inside a placed operator that exist only in the removed network will be lost.
2. On the family component, select the scope below and pulse the corresponding create parameter. Check the result before saving.
3. Before sharing, check the copy for embedded masters, source files and sensitive data. Stubbing a placed instance does not remove the family component or scrub stored values.
4. To restore a stub, make the matching operator available through the family and pulse the corresponding replace parameter.

| Scope | Set first | Create stubs | Bring back |
|---|---|---|---|
| One operator | `Targetop` | `Createstubop` | `Replacestubop` |
| Inside a component | `Targetcomp` | `Createstubscomp` | `Replacestubcomp` |
| Whole project | nothing | `Createstuball` | `Replacestuball` |

## How replacement works

TDXFam looks up the operator by family and `op_type`. It copies an embedded master or loads a source `.tox` to create a **new COMP** at the stub's position. If the source is missing, the stub cannot rebuild itself.

Replacement uses the snapshot taken when the stub was created. The new COMP receives matching custom parameters by default. Child parameters need explicit rules. TDXFam also attempts to restore the selected state and reconnect the saved wires by path and connector index. If the source has changed, check the resulting values, connections and output before saving.

See the [manifest reference](/docs/manifest-reference/) for retention rules.

## Update placed operators

To update a working instance, make the new source available to the family and use an update parameter. You can skip the stub step.

| Scope | Set first | Update |
|---|---|---|
| One operator | `Targetop` | `Updateop` |
| One operator type | `Targettype` | `Updatetype` |
| Inside a component | `Targetcomp` | `Updatecomp` |
| Whole project | nothing | `Updateall` |

A family can set different retention rules for an update and a stub replacement. Test one operator in a copy of the project before updating a whole network.

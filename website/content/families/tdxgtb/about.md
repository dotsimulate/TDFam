TDXGTB is the operator family behind [Grand Theft Banana](https://gtb.functionstore.tools), an open-world game made in TouchDesigner. It has three layers: motion (a body you can fly, walk or drive), physics on TouchDesigner's built-in Bullet solver, and gameplay on top.

Each component is a COMP set up by its parameters and one table. Components talk over an EventBus instead of wires, so a pickup, a puzzle or a boss fight is a few table rows.

Example worlds ship with the family, one per idea, to open and copy from.

# EVE-NG topology pipeline

The 15 labs in this repo are written as prose — a **Cabling / addressing** block
plus configs. That is the right thing to read and the wrong thing to build by
hand. `gen_eve_labs.py` turns each lab's cabling block into an importable EVE-NG
`.unl` topology, so the node/interface wiring is transcribed once, by machine,
instead of 15 times by eye.

```
gen_eve_labs.py   topology + label data, and the .unl emitter.
                  One entry per lab: nodes (EVE template, RAM), links (node +
                  interface index), shared-L2 clouds, and the labels.
eve-labs/         GENERATED .unl files — import these into EVE-NG, do not edit.
```

## Everyday commands

```bash
python3 tools/eve/gen_eve_labs.py                  # regenerate eve-labs/*.unl
python3 tools/eve/gen_eve_labs.py --check          # data self-check only, no files
python3 tools/eve/gen_eve_labs.py --only s1,a1     # a subset
python3 tools/eve/gen_eve_labs.py --dry-run        # build + label-placement report only
```

`build` is idempotent — running it twice changes nothing. `verify.py` fails if a
committed `.unl` no longer matches its source, so a stale artefact cannot land.

## Deploying to an EVE-NG box

Generation is pure Python and runs anywhere. Deployment needs the box:

```bash
python3 tools/eve/gen_eve_labs.py \
    --out "/opt/unetlab/labs/EVE-NG Labs" --fix-perms
```

`--fix-perms` needs root (it chowns to `www-data` and chmods 640, which is what
EVE expects). Then refresh the EVE-NG GUI file manager.

### One-time fix on the EVE box: the PA-VM image name

`checkNodeImage()` only accepts an image whose name starts with `<template>-`,
and the PA-VM image ships as `pavm-11.1.2`, which the `paloalto` template
silently rejects — you get a PA node with no disk. Rename it once:

```bash
cd /opt/unetlab/addons/qemu && mv pavm-11.1.2 paloalto-11.1.2
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

## Adding or changing a lab

1. Edit the lab README's **Cabling / addressing** block — that block is the contract.
2. Mirror the change in `gen_eve_labs.py`: the lab's entry in `LABS`, its rows in
   `ROWS`, and its label set in `LABELS` (one label per link, one cloud label per
   cloud, or the build prints a WARN).
3. `python3 tools/eve/gen_eve_labs.py`
4. `python3 tools/diagrams/verify.py` — must print `0 problem(s)`.
5. Open the lab in EVE-NG and look at it. The gate checks structure, not taste.

## What the generator guarantees

- **Deterministic UUIDs.** Derived from `uuid5(lab name, node name)`, so
  regenerating never rewrites a file and never orphans a node's saved state —
  EVE keys each node's temp directory by that UUID.
- **No unlabelled wires.** Link-label and cloud-label counts are checked against
  the topology; a mismatch is a WARN, not a silent gap.
- **No impossible cabling.** A node interface claimed by two different networks
  is a hard error (one NIC cannot be on two segments), as is an interface index
  past its template's NIC ceiling (IOSv 4, IOSvL2 8, PA-VM 4).
- **No HTML injection.** Text objects are HTML, so a label containing `<` or `&`
  is rejected rather than emitted raw.
- **Labels are placed, not hoped.** Each label tries spots beside its wire, then
  rings around its node, and takes the first that hits neither a node nor another
  label. Anything unplaceable is reported and fails the build.

## EVE-NG quirks this works around

Verified against EVE-NG 6.x; each cost a debugging round.

| Quirk | Effect | Handling |
|---|---|---|
| `__lab.php` divides a string by an int for any `template="linux"` node with no `firstmac` | PHP fatal — the lab will not open in the GUI at all | every linux node emits `firstmac`, keyed on the **EVE template**, so a new linux image stays safe |
| `checkNodeImage()` requires `^<template>-` | PA node silently loses its disk (`invalid node_image`, 40006) | image must be renamed to `paloalto-11.1.2` on the box |
| `__node.php` numbers paloalto NICs as index 0 = `mgmt`, index N = `eth1/N` | all PA links one port off | `ifname()` mirrors that mapping |
| `unl_wrapper -a start` is not the GUI's code path | "it works" is a false positive — the GUI's PHP `Lab` parser is stricter | validation runs the same `Lab` class the GUI uses, then boots nodes |

## Notes

- Node RAM in `LABS` mirrors the lab READMEs' Devices tables; the container RAM
  budget lives in `00-platform-setup/README.md`.
- Node names are cross-checked against `tools/diagrams/labs.py`, so a topology
  that drifts from its diagram is caught. The two disagree on purpose in one
  place: a diagram draws only the nodes a lab is *about*, while the EVE topology
  carries the full build (S2 keeps all of S1's switches). The check is therefore
  "every EVE node appears in some diagram", not "the sets are equal".

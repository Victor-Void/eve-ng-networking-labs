# Device Image Inventory — all labs

Every device model used across the 15 labs — what to download, where to put it in EVE-NG, and which labs need it.
Loading steps: `00-platform-setup/README.md` § 5. Per-lab RAM and roles: each lab's `## Devices` table.

**All devices run inside EVE-NG** — they are nodes on the EVE-NG VM (which itself runs inside VMware Workstation
on the 32 GB Windows host). You never boot these images directly on Windows; you load them into EVE-NG's
`/opt/unetlab/addons/` folders and add them as lab nodes. The only exception is the optional Windows Server
2022 AD box for Lab P2, which runs as a separate VMware VM on the same LAN (noted below).


| # | Model / image | EVE-NG template | Labs | RAM/node | EVE-NG folder → file | License / source |
|---|---------------|----------------|------|----------|----------------------|------------------|
| 1 | **Cisco IOSv** | `Cisco IOSv` | A1, A2, A3, P1, P3, P4, R1, R2, R3, V1, V2, V3 | 512 MB | `Cisco IOSv` folder per §5 | see §5 |
| 2 | **Cisco IOSvL2** | `Cisco IOSvL2` | A1, A3, R1, S1 | 768 MB | `Cisco IOSvL2` folder per §5 | see §5 |
| 3 | **Palo Alto PA-VM** | `Palo Alto PA-VM` | P1, P3, P4 | 6144 MB | `Palo Alto PA-VM` folder per §5 | see §5 |
| 4 | **Linux (Ubuntu)** | `Linux (Ubuntu)` | A1, A2, A3, P1, P2, P3, P4, S1, V3 | 4096 MB | `Linux (Ubuntu)` folder per §5 | see §5 |
| 5 | **Linux (Kali)** | `Linux (Kali)` | A1, A2, A3, S2 | 2048 MB | `Linux (Kali)` folder per §5 | see §5 |

## Download checklist (exact EVE-NG paths)

| Model | LabHub / download link | File to place | RAM/node | Used in | License / source |
|---|---|---|---|---|---|
| Cisco IOSv | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) | virtioa.qcow2 (rename from vios-adventerprisek9-m*.qcow2) | 512 MB | A1, A2, A3, P1, P3, P4, R1, R2, R3, V1, V2, V3 | Cisco CML-Personal / DevNet channels |
| Cisco IOSvL2 | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) | virtioa.qcow2 (rename from vios_l2-adventerprisek9-m*.qcow2) | 768 MB | A1, A3, R1, S1 | Cisco CML-Personal / DevNet channels |
| Palo Alto PA-VM | [open folder ↗](https://labhub.eu.org/0:/OVA/vm-series-trial-esxi/) | virtioa.qcow2 (qemu-img convert if you get a .vmdk) | 6144 MB | P1, P3, P4 | PA support portal or official VM-Series 30-day eval |
| Linux (Ubuntu) | [open folder ↗](https://ubuntu.com/download/server) | virtioa.qcow2 (qemu-img create 40G, install from 22.04 ISO) + the ISO | 1024 MB | A1, A2, A3, P1, P2, P3, P4, S1, V3 | ubuntu.com — free |
| Linux (Kali) | [open folder ↗](https://www.kali.org/get-kali/) | virtioa.qcow2 (install from Kali ISO, or clone the Ubuntu qcow2) | 2048 MB | A1, A2, A3, S2 | kali.org — free |

## Per-lab device counts

| Lab | Devices (count) |
|---|-----------------|
| S1 | 4 |
| S2 | 2 |
| R1 | 3 |
| R2 | 2 |
| R3 | 2 |
| V1 | 2 |
| V2 | 2 |
| V3 | 4 |
| P1 | 4 |
| P2 | 2 |
| P3 | 5 |
| P4 | 5 |
| A1 | 5 |
| A2 | 4 |
| A3 | 5 |

---

## Where to download each image (LabHub)

Source: `https://labhub.eu.org/0:/` — open the folder in a browser and click **Download** on the file
(download links are session tokens, so they must be fetched from the site UI).

| Image | LabHub link → file | Size | What to do with it |
|---|---|---|---|
| Cisco IOSv | [addons/qemu/Cisco vIOS ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) → **`vios-adventerprisek9-m.spa.159-3.m9.tgz`** | 54.18 MB | Extract into `/opt/unetlab/addons/qemu/vios-adventerprisek9-m-15.9/`, rename inner `*.qcow2` → `virtioa.qcow2`, `fixpermissions` |
| Cisco IOSvL2 | [addons/qemu/Cisco vIOS ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) → **`viosl2-adventerprisek9-m.ssa.high_iron_20200929.tgz`** | 85.64 MB | Extract into `/opt/unetlab/addons/qemu/viosl2-adventerprisek9-m-15.2/`, rename → `virtioa.qcow2`, `fixpermissions` |
| Palo Alto PA-VM | [OVA/vm-series-trial-esxi ↗](https://labhub.eu.org/0:/OVA/vm-series-trial-esxi/) → **`PA-VM-ESX-10.2.5.vm_eval.ova`** (official 30-day eval) | 3.86 GB | `tar -xf` the OVA, `qemu-img convert` the `.vmdk` → qcow2 into `/opt/unetlab/addons/qemu/pavm-10.2.5/virtioa.qcow2`, `fixpermissions` |
| Ubuntu Server | [ubuntu.com ↗](https://ubuntu.com/download/server) | ~2.5 GB | Install into a `linux-ubuntu-22.04` qcow2 (see platform guide §5) |
| Kali Linux | [kali.org ↗](https://www.kali.org/get-kali/) | ~4 GB | Install into `linux-kali` qcow2 (or clone the Ubuntu one) |
| Splunk | [splunk.com ↗](https://www.splunk.com/en_us/download.html) | ~500 MB | Install on the `linux-splunk` Ubuntu clone |
| Cisco IOL *(lighter alternative to IOSv)* | [addons/iol/bin ↗](https://labhub.eu.org/0:/addons/iol/bin/) → `iol-xe-17-12-01`, `ioll2-xe-17-12-01`, `.iourc`, `CiscoIOUKeygen.py` | — | Optional; needs the iourc license file |
| Dynamips *(legacy alternative)* | [addons/dynamips ↗](https://labhub.eu.org/0:/addons/dynamips/) → `c7200-adventerprisek9-mz.152-4.S6.image` etc. | 30–120 MB | Optional; older IOS 15.2 images |
| EVE-NG naming reference | [Guides/QEMU image naming ↗](https://labhub.eu.org/0:/Guides/QEMU%20image%20naming/) → `README.md` | 29.57 KB | The official QEMU image-naming cheat sheet — grab it |
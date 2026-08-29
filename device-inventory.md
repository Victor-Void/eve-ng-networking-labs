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

Site: `https://labhub.eu.org/0:/` — navigate exactly as below, then click **Download** on the file (links are session tokens, so downloads must be started from the site).

### 1. Cisco IOSv (router)
```
addons/  →  qemu/  →  Cisco vIOS/  →  vios-adventerprisek9-m.spa.159-3.m9.tgz   (54.18 MB)
```
Extract into `/opt/unetlab/addons/qemu/vios-adventerprisek9-m-15.9/`, rename inner `.qcow2` → `virtioa.qcow2`, `fixpermissions`.

### 2. Cisco IOSvL2 (switch)
```
addons/  →  qemu/  →  Cisco vIOS/  →  viosl2-adventerprisek9-m.ssa.high_iron_20200929.tgz   (85.64 MB)
```
Extract into `/opt/unetlab/addons/qemu/viosl2-adventerprisek9-m-15.2/`, rename → `virtioa.qcow2`, `fixpermissions`.
*(Also available as ready folders in `qemu/`: `viosl2-15.2.4.55e`, `viosl2-adventerprisek9-m-15.2.4055`, `viosl2-adventerpriseK9-M_152_May_2018`.)*

### 3. Palo Alto PA-VM
```
OVA/  →  vm-series-trial-esxi/  →  PA-VM-ESX-10.2.5.vm_eval.ova   (3.86 GB)
```
`tar -xf` the OVA, `qemu-img convert` the `.vmdk` → qcow2 into `/opt/unetlab/addons/qemu/pavm-10.2.5/virtioa.qcow2`, `fixpermissions`.
*(Same folder also has `START UP _ FAQ for_ VM-Series 30-Day Trial 2023-04-04 - Copy.pdf` — the eval activation guide.)*

### 4. Ubuntu Server 22.04 — NOT on LabHub
[ubuntu.com/download/server ↗](https://ubuntu.com/download/server) → `ubuntu-22.04.x-live-server-amd64.iso` (~2.5 GB).
Install into `linux-ubuntu-22.04` qcow2 (platform guide §5).
*(LabHub fallback only: `VMDK/ubuntu-20.04-vmdk.7z` 2.11 GB — convert with qemu-img if you want 20.04.)*

### 5. Kali Linux — NOT on LabHub
[kali.org/get-kali ↗](https://www.kali.org/get-kali/) → `kali-linux-2026.x-installer-amd64.iso` (~4 GB).
Install into `linux-kali` qcow2, or clone the Ubuntu one.

### 6. Splunk — NOT on LabHub
[splunk.com/en_us/download.html ↗](https://www.splunk.com/en_us/download.html) → `splunk-9.x.x-<hash>-linux-amd64.tgz` (~500 MB).
Install on the `linux-splunk` Ubuntu clone.

### 7. Cisco IOL — optional lighter alternative (lives in `addons/iol/bin/`)
- `iol-xe-17-12-01` (dir) / `ioll2-xe-17-12-01` (dir) — IOL L3/L2 images
- `.iourc` (37 bytes) + `CiscoIOUKeygen.py` — license setup
- `i86bi_linux-adventerprisek9-ms.154-1.T_AntiGNS3.bin` — classic L3 IOL

### 8. Dynamips — optional legacy alternative (`addons/dynamips/`)
Pick one: `c7200-adventerprisek9-mz.152-4.S6.image` (89.01 MB) or `c7200-[2]-adventerprisek9-mz.152-4.M7.image` (122.52 MB).

### 9. EVE-NG naming cheat sheet
`Guides/  →  QEMU image naming/  →  README.md` (29.57 KB) — the official QEMU image-naming reference.

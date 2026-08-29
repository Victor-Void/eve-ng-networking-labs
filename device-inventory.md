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
| Palo Alto PA-VM | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Palo%20Alto/) | virtioa.qcow2 (qemu-img convert if you get a .vmdk) | 6144 MB | P1, P3, P4 | PA support portal or official VM-Series 30-day eval |
| Linux (Ubuntu) | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/ubuntu-22-04-20221028/) | virtioa.qcow2 (qemu-img create 40G, install from 22.04 ISO) + the ISO | 1024 MB | A1, A2, A3, P1, P2, P3, P4, S1, V3 | ubuntu.com — free |
| Linux (Kali) | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/kali/kali-2020-epiol/) | virtioa.qcow2 (install from Kali ISO, or clone the Ubuntu qcow2) | 2048 MB | A1, A2, A3, S2 | kali.org — free |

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
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/)
Extract into `/opt/unetlab/addons/qemu/vios-adventerprisek9-m-15.9/`, rename inner `.qcow2` → `virtioa.qcow2`, `fixpermissions`.

### 2. Cisco IOSvL2 (switch)
```
addons/  →  qemu/  →  Cisco vIOS/  →  viosl2-adventerprisek9-m.ssa.high_iron_20200929.tgz   (85.64 MB)
```
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/)
Extract into `/opt/unetlab/addons/qemu/viosl2-adventerprisek9-m-15.2/`, rename → `virtioa.qcow2`, `fixpermissions`.

### 3. Palo Alto PA-VM — **ready-made qemu image (preferred)**
```
addons/  →  qemu/  →  Palo Alto/  →  paloalto-11.2.5.tgz   (6.17 GB · PAN-OS 11.2.5)
```
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/Palo%20Alto/)
Extract into `/opt/unetlab/addons/qemu/pavm-11.2.5/`, rename inner `.qcow2` → `virtioa.qcow2`, `fixpermissions`.
*(Alternative: `OVA/vm-series-trial-esxi/PA-VM-ESX-10.2.5.vm_eval.ova` — needs vmdk→qcow2 conversion. Warning: the folders `paloalto-10.2.5` and `paloalto-11.0.0` are **empty** — don't use them. Same folder also has `panorama-10.2.3.tgz` if you ever want Panorama.)*

### 4. Ubuntu Server 22.04 — **ready-made cloud image**
```
addons/  →  qemu/  →  ubuntu-22-04-20221028/  →  jammy-server-cloudimg-amd64.img   (634 MB)
```
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/ubuntu-22-04-20221028/)
Keep the folder name `ubuntu-22-04-20221028` (it also contains `ubuntu-22-04-20221028.yaml` — EVE-NG reads the yaml for cloud-init Linux nodes). You now have Ubuntu covered — **no ISO install needed**.
*(Alternative: [ubuntu.com/download/server ↗](https://ubuntu.com/download/server) ISO if you prefer a manual install.)*

### 5. Kali Linux — **ready-made qemu image**
```
addons/  →  qemu/  →  kali/  →  kali-2020-epiol/  →  virtioa.qcow2   (4.74 GB)
```
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/kali/kali-2020-epiol/)
Rename/place as `/opt/unetlab/addons/qemu/linux-kali/virtioa.qcow2`. A bit dated (2020) but all lab tools are present.
*(Alternative: `addons/qemu/Linux/linux-kali-large-2019.3.tgz`, or a fresh ISO from [kali.org ↗](https://www.kali.org/get-kali/).)*

### 6. Splunk — NOT on LabHub
[splunk.com/en_us/download.html ↗](https://www.splunk.com/en_us/download.html) → `splunk-9.x.x-<hash>-linux-amd64.tgz` (~500 MB). Install on the Ubuntu node.

### 7. Extras worth grabbing (from `addons/qemu/Linux/`)
- `linux-metasploitable-2.0.0.tgz` — Metasploitable 2, a deliberately vulnerable VM for the attack labs — [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Linux/)
- `linux-debian-10.3.0.tgz`, `linux-ubuntu-18.04-server`, `linux-ubuntu-mate-20.04` — extra Linux nodes

### 8. Cisco IOL — optional lighter alternative (`addons/iol/bin/`)
`iol-xe-17-12-01` / `ioll2-xe-17-12-01` (dirs) · `.iourc` + `CiscoIOUKeygen.py` · `i86bi_linux-adventerprisek9-ms.154-1.T_AntiGNS3.bin`

### 9. Dynamips — optional legacy alternative (`addons/dynamips/`)
`c7200-adventerprisek9-mz.152-4.S6.image` (89 MB) or `c7200-[2]-adventerprisek9-mz.152-4.M7.image` (122 MB)

### 10. EVE-NG naming cheat sheet
`Guides/  →  QEMU image naming/  →  README.md` (29.57 KB)

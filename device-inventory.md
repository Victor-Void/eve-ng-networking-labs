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

| Model | **Exact file on LabHub (version)** | LabHub link | RAM/node | Used in | License / source |
|---|---|---|---|---|---|
| **Cisco IOSv** | `vios-adventerprisek9-m.spa.159-3.m9.tgz` (54.18 MB) · extract → `virtioa.qcow2` | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) | 512 MB | R1, R2, R3, V1, V2, V3, P1, P3, P4, A1, A2, A3 | Cisco CML / DevNet channels |
| **Cisco IOSvL2** | `viosl2-adventerprisek9-m.ssa.high_iron_20200929.tgz` (85.64 MB) · extract → `virtioa.qcow2` | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Cisco%20vIOS/) | 768 MB | S1, R1, A1, A3 | Cisco CML / DevNet channels |
| **Palo Alto PA-VM** | `paloalto-11.2.5.tgz` (6.17 GB) · PAN-OS **11.2.5** · extract → `virtioa.qcow2` · **login: `admin` / `admin`** | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/Palo%20Alto/) | 6144 MB | P1, P2, P3, P4 | PA VM-Series 30-day eval (image includes eval) |
| **Linux (Ubuntu)** | `jammy-server-cloudimg-amd64.img` (634 MB) · Ubuntu **22.04** cloud img + `.yaml` · **login: `root` / `root`** | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/ubuntu-22-04-20221028/) | 1024 MB | S1, V3, P1, P2, P3, P4, A1, A2, A3 | Ubuntu — free |
| **Linux (Kali)** | `virtioa.qcow2` (4.74 GB) · **Kali 2020** (folder `kali-2020-epiol`) · **login: `epiol` / `123456`** | [open folder ↗](https://labhub.eu.org/0:/addons/qemu/kali/kali-2020-epiol/) | 2048 MB | S2, A1, A2, A3 | Kali — free |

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
Keep the folder name `ubuntu-22-04-20221028` (it also contains `ubuntu-22-04-20221028.yaml` — EVE-NG reads the yaml for cloud-init Linux nodes).
**Usage:** rename the folder to `linux-ubuntu-22-04-20221028`, add a **Linux** node, select it and **tick Cloud-Init** — the yaml creates the login user (EVE-NG cloud images: `root`/`eve`; verify inside the yaml).
**Working login for this image: `root` / `root`** (per LabHub's `Passwords - QEMU.xlsx`). If that rejects, try `root` / `Test123` or `root` / `eve`. If none work, the cloud image shipped without cloud-init applied — rescue with `virt-customize` on the EVE host (injects `eve`/`eve` + root password) — exact commands in `00-platform-setup/README.md` § 5 (Route C).
*(Alternative: [ubuntu.com/download/server ↗](https://ubuntu.com/download/server) ISO if you prefer a manual install.)*

### 5. Kali Linux — **ready-made qemu image**
```
addons/  →  qemu/  →  kali/  →  kali-2020-epiol/  →  virtioa.qcow2   (4.74 GB)
```
[open folder ↗](https://labhub.eu.org/0:/addons/qemu/kali/kali-2020-epiol/)
Rename/place as `/opt/unetlab/addons/qemu/linux-kali/virtioa.qcow2`. A bit dated (2020) but all lab tools are present. **Login: `epiol` / `123456`** (the folder name `kali-2020-epiol` is the username!).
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

---

## Credentials (from LabHub's password files)

LabHub documents the login for every image in `/passwords/` on the drive:
- `Passwords - QEMU.xlsx` — QEMU image logins (the authoritative list for the qemu addons)
- `passwords_eve.xlsx` — EVE-NG image logins
- `Logins and Passwords - Network Labs.xlsx`, `eve-ng list.jpg` — wider reference

Credentials for the images used in these labs:

| Image | Username | Password |
|---|---|---|
| Ubuntu cloud image (jammy-server-cloudimg-amd64.img) | `root` | `root` (alt: `root`/`Test123`, `root`/`eve`) |
| Kali (kali-2020-epiol) | `epiol` | `123456` |
| Palo Alto PA-VM (paloalto-11.2.5) | `admin` | `admin` |
| Linux generic (other Linux images on the drive) | `root` | `root` |
| Linux-kali-large-2019.3 | `root` | `toor` |
| Cisco vIOS / vIOS L2 | (no login) | console prompt, no password |

> Tip: any image that boots to a login prompt with no working creds — check `/passwords/` on LabHub before patching anything.


---

## Working Linux images already on your machine (no patching needed)

These live in `Documents/EVE-NG Files/` (Windows side, copied into the EVE VM via WinSCP):

| Image | EVE folder | Login | Notes |
|---|---|---|---|
| **Debian 10** — *the Ubuntu replacement* | `Linux/linux-debian-10/virtioa.qcow2` | `user` / `Test123` | apt-based; covers every Ubuntu role in the labs: OpenVPN/WireGuard server, web servers, Samba AD DC, Splunk host |
| **Kali 2020** | `qemu/linux-kali/virtioa.qcow2` | `epiol` / `123456` | matches the LabHub `kali-2020-epiol` build (4.74 GB disk) |
| Ubuntu 22.04 cloud img | `qemu/linux-ubuntu-22.04/virtioa.qcow2` | ❌ no usable login | the `.yaml` beside it is a VIRL²/CML definition, not EVE cloud-init — the image boots with no user. Replace with Debian, or patch via `patch_ubuntu.sh` (fixed, fast) |

**Debian vs Ubuntu in the lab instructions — the only real difference:**
- The labs set static IPs with **netplan** — Debian 10 doesn't ship it by default. Either `sudo apt install -y netplan.io` (then the netplan snippets work as written), or use the universal alternative:
  ```bash
  sudo ip addr add 10.10.10.50/24 dev ens3
  sudo ip route add default via 10.10.10.1
  ```
- Everything else (apt packages, nginx, OpenVPN, WireGuard, Samba, Splunk) is identical.

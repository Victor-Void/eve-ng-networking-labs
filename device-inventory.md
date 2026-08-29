# Device Image Inventory — all labs

Every device model used across the 15 labs — what to download, where to put it in EVE-NG, and which labs need it.
Loading steps: `00-platform-setup/README.md` § 5. Per-lab RAM and roles: each lab's `## Devices` table.

| # | Model / image | EVE-NG template | Labs | RAM/node | EVE-NG folder → file | License / source |
|---|---------------|----------------|------|----------|----------------------|------------------|
| 1 | **Cisco IOSv** | `Cisco IOSv` | A1, A2, A3, P1, P3, P4, R1, R2, R3, V1, V2, V3 | 512 MB | `Cisco IOSv` folder per §5 | see §5 |
| 2 | **Cisco IOSvL2** | `Cisco IOSvL2` | A1, A3, R1, S1 | 768 MB | `Cisco IOSvL2` folder per §5 | see §5 |
| 3 | **Palo Alto PA-VM** | `Palo Alto PA-VM` | P1, P3, P4 | 6144 MB | `Palo Alto PA-VM` folder per §5 | see §5 |
| 4 | **Linux (Ubuntu)** | `Linux (Ubuntu)` | A1, A2, A3, P1, P2, P3, P4, S1, V3 | 4096 MB | `Linux (Ubuntu)` folder per §5 | see §5 |
| 5 | **Linux (Kali)** | `Linux (Kali)` | A1, A2, A3, S2 | 2048 MB | `Linux (Kali)` folder per §5 | see §5 |

## Download checklist (exact EVE-NG paths)

| Model | EVE-NG folder (create under /opt/unetlab/addons/qemu/) | File to place | RAM/node | Used in | License / source |
|---|---|---|---|---|---|
| Cisco IOSv | `vios-adventerprisek9-m-15.9` | virtioa.qcow2 (rename from vios-adventerprisek9-m*.qcow2) | 512 MB | A1, A2, A3, P1, P3, P4, R1, R2, R3, V1, V2, V3 | Cisco CML-Personal / DevNet channels |
| Cisco IOSvL2 | `viosl2-adventerprisek9-m-15.2` | virtioa.qcow2 (rename from vios_l2-adventerprisek9-m*.qcow2) | 768 MB | A1, A3, R1, S1 | Cisco CML-Personal / DevNet channels |
| Palo Alto PA-VM | `pavm-11.1.2` | virtioa.qcow2 (qemu-img convert if you get a .vmdk) | 6144 MB | P1, P3, P4 | PA support portal or official VM-Series 30-day eval |
| Linux (Ubuntu) | `linux-ubuntu-22.04` | virtioa.qcow2 (qemu-img create 40G, install from 22.04 ISO) + the ISO | 1024 MB | A1, A2, A3, P1, P2, P3, P4, S1, V3 | ubuntu.com — free |
| Linux (Kali) | `linux-kali` | virtioa.qcow2 (install from Kali ISO, or clone the Ubuntu qcow2) | 2048 MB | A1, A2, A3, S2 | kali.org — free |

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

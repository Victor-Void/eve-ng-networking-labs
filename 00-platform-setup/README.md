# 00 — Platform Setup (do once)

EVE-NG Community Edition inside VMware Workstation on Windows (32GB host).
All images are license-free in use and resume-relevant.

## 1. The Stack

| Role | Image (EVE-NG template) | RAM/node | License | Resume value |
|---|---|---|---|---|
| L3 router | **Cisco IOSv 15.9** (`vios-adventerprisek9-m`) — template `Cisco IOSv` | 512MB | No license enforcement inside image; source via Cisco CML-Personal / DevNet channels | Cisco IOS CLI — universal networking keyword |
| L2 switch | **Cisco IOSvL2 15.2** (`vios_l2-adventerprisek9-m`) — template `Cisco IOSvL2` | 768MB | Same | STP/EtherChannel/HSRP/L2-sec — core interview topics |
| NGFW | **Palo Alto PA-VM** (PAN-OS 11.1) — template `Palo Alto PA-VM` | 6144MB | Runs unlicensed: zones, security policy, NAT, basic App-ID work. Free 30-day VM-Series eval unlocks threat/URL content | #1 NGFW on job boards |
| Linux host | **Debian 10** — template `Linux` | 1024MB | Free | OpenVPN/WireGuard/syslog/Samba-AD (login user/Test123) |
| Splunk | **Splunk Enterprise 9.x** on Debian | 4096MB | Free dev license (10GB/day) or 60-day trial | Top SOC keyword |
| Attack box | **Kali Linux** | 2048MB | Free | L2 attack/defense lab |
| Optional AD | **Windows Server 2022 eval** (180 days) — run directly in VMware, *not* EVE | 2048MB | Free eval | User-ID (Lab P2); Samba-AD on Debian is the free alternative |

**Why IOSv/IOSvL2 (not IOL/Dynamips):** IOSvL2 is the only license-free image that does real L2 (STP variants, EtherChannel, port-security, DHCP snooping, DAI, HSRP). Constraint: **4 interfaces per node** — every lab topology is designed around that.

## 2. RAM Budget (32GB host)

- Windows 11 + VMware overhead: ~5GB
- **EVE-NG VM: allocate 24GB RAM, 8 vCPU, VT-x/EPT enabled**
- Headroom on host: ~3GB
- Rule inside EVE-NG: **keep total running node RAM ≤ 18GB** (largest lab uses ~12GB). Stop labs you're not using.

## 3. Build the EVE-NG VM

1. Download **VMware Workstation Pro** (free from the Broadcom support portal — free account required).
2. In BIOS: VT-x must be on (Task Manager → Performance → CPU → "Virtualization: Enabled").
3. Download the **EVE-NG Community Edition OVA** from eve-ng.net (v6.x).
4. VMware → **File → Open** → select the OVA → import as `EVE-NG`.
5. Before powering on, edit VM **Settings**:
   - **Memory:** 24576 MB
   - **Processors:** 8
   - **Processors → Virtualization engine:** ✅ **Virtualize Intel VT-x/EPT or AMD-V/RVI** (critical — EVE runs KVM inside)
   - **Network adapter:** **Bridged** (NAT works too if bridged misbehaves on Wi-Fi)
6. Power on — the setup wizard runs on the console:
   - Hostname `eve-ng`, domain `lab.local`, IP method **DHCP** (or static on your LAN)
   - NTP `pool.ntp.org` (matters later for certificates)
   - Root password — this is also your EVE-NG GUI login
7. Note the console IP.

**Verify nested virtualization** (console login `root`):

```bash
lscpu | grep -i virtualization     # expect: VT-x
ls -al /dev/kvm                    # must exist
free -h && df -h                   # 24GB RAM, disk ≥ 60GB free
apt update && apt upgrade -y       # patch it
```

If `/dev/kvm` is missing: BIOS VT-x is off, or the VMware VT-x/EPT checkbox isn't ticked.

## 4. Windows side (do once)

1. Install the **EVE-NG Community Client Side Pack** (eve-ng.net → downloads). Registers `telnet://` and `capture://` handlers; bundles PuTTY + Wireshark.
2. Browser → `http://<EVE-IP>` → login `root` / your password. HTML5 console is default in v6.
3. Captures on EVE links open in desktop Wireshark via the client pack.

## 5. Loading Images (exact commands)

Upload with **WinSCP**. After EVERY image addition:

```bash
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

### Cisco IOSv (router)
```bash
mkdir -p /opt/unetlab/addons/qemu/vios-adventerprisek9-m-15.9
# WinSCP the .qcow2 into that folder, then:
cd /opt/unetlab/addons/qemu/vios-adventerprisek9-m-15.9
mv vios-adventerprisek9-m*.qcow2 virtioa.qcow2     # file MUST be named virtioa.qcow2
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

### Cisco IOSvL2 (switch)
```bash
mkdir -p /opt/unetlab/addons/qemu/viosl2-adventerprisek9-m-15.2
cd /opt/unetlab/addons/qemu/viosl2-adventerprisek9-m-15.2
mv vios_l2-adventerprisek9-m*.qcow2 virtioa.qcow2
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

### Palo Alto PA-VM
```bash
mkdir -p /opt/unetlab/addons/qemu/pavm-11.1.2
cd /opt/unetlab/addons/qemu/pavm-11.1.2
# if you got a .vmdk instead of .qcow2:
qemu-img convert -f vmdk -O qcow2 pa-vm-11.1.2.vmdk virtioa.qcow2
# if already qcow2:  mv pa-vm-11.1.2.qcow2 virtioa.qcow2
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

### Debian 10 (the standard Linux node — replaces Ubuntu)

The labs use **Debian 10** (login **`user` / `Test123`**).
Download: `addons/ → qemu/ → Linux/ → linux-debian-10.3.0.tgz` on [LabHub](https://labhub.eu.org/0:/addons/qemu/Linux/), extract into `/opt/unetlab/addons/qemu/linux-debian-10/`, rename the inner `.qcow2` → `virtioa.qcow2`, `fixpermissions`.
(If you already have the image on the Windows drive at `Documents/EVE-NG Files/Linux/linux-debian-10/`, upload that instead.)
It is apt-based, so every lab command (nginx, OpenVPN, WireGuard, Samba, Splunk) works as written.
Clone it for the other Linux roles so every node boots with known credentials:

```bash
cp /opt/unetlab/addons/qemu/linux-debian-10/virtioa.qcow2 /opt/unetlab/addons/qemu/linux-splunk/virtioa.qcow2
cp /opt/unetlab/addons/qemu/linux-debian-10/virtioa.qcow2 /opt/unetlab/addons/qemu/linux-kali/virtioa.qcow2   # only if you skip the Kali image
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```

**Static IPs on Debian (the one adaptation vs Ubuntu):**
Debian 10 does not ship netplan by default. Use the universal form (works on every Linux image):

```bash
sudo ip addr add 10.10.10.50/24 dev ens3     # EVE virtio NIC is usually ens3 (check: ip a)
sudo ip route add default via 10.10.10.1
```

To persist across reboots, either install netplan (`sudo apt install -y netplan.io`, then the netplan YAML snippets in the labs work as written) or add the same lines to `/etc/network/interfaces`.

> **Why not the Ubuntu cloud image:** the `jammy-server-cloudimg-amd64.img` from LabHub ships as a VIRL²/CML image definition (`.yaml` has no credentials) — it boots with **no user** and no documented login works. Debian 10 is the supported substitute. (If you still want it: `patch_ubuntu.sh` on this host injects `eve`/`eve` in under a minute.)
## 5.5 How to read every lab (commands, prompts, expected results)

- **`enable` / `configure terminal`** — enter privileged exec, then global config mode (prompt becomes `CORE1(config)#`). IOS prints **nothing on success** — no output = the command worked. Errors print immediately (e.g. `% Invalid input`).
- **`!` lines are comments** in IOS configs — they explain the next block, not commands.
- **`show ...` = your proof.** Every lab's verification is a `show` command; the "What you should see" notes tell you which line matters (e.g. `show etherchannel summary` → the `SU/P` flags column).
- **Linux (Debian) commands** use `sudo` for root; output that matters is called out (e.g. `wg show` → `latest handshake`).
- **PAN-OS GUI steps** say what to click and what the *result* should be (rule committed, session seen in Monitor).
- Break/fix drills deliberately make commands fail — the failure output IS the lesson.

**Universal verification table (memorize these):**

| Command | What you're proving | What you should see |
|---|---|---|
| `show ip interface brief` | Every interface up/up with the right IP | `up/up` in both columns |
| `show ip route` | Routing table correct | `C` connected, `O`/`D`/`B` learned routes |
| `show ip ospf neighbor` | Adjacencies formed | state `FULL/ - ` for each neighbor |
| `show bgp summary` | BGP sessions up | state `Established` / `1` |
| `show crypto ikev2 sa` | Phase-1 SA alive | state `READY` |
| `show crypto ipsec sa` | Tunnel carrying traffic | encrypt/decrypt counters incrementing |
| `show standby brief` | HSRP role | one `Active`, one `Standby` per group |
| `show etherchannel summary` | Bundle formed | `SU/P` (Switched, in use, port-channel) |
| `show spanning-tree` | Root placement | "This bridge is the root" on the root switch |
| `show mac address-table` | CAM learned / attack behavior | entries appear per host |

## 6. EVE-NG UI mechanics (used in every lab)

- **Object → Node** → template, count, name, RAM. For PA-VM set **Interfaces = 4** (mgmt + ethernet1/1–1/3).
- **Connect node** → click node A → pick interface → click node B → pick interface.
- **Add Network Object → Cloud pnet0** = bridge to your real LAN/Internet (use when a node needs `apt`).
- Double-click node = console (PuTTY via client pack). Right-click → Start.

## 7. Common ops & fixes

```bash
# after adding ANY image or editing files under /opt/unetlab
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions

# disk / RAM / kvm sanity
df -h ; free -h ; ls -al /dev/kvm

# node won't start → check logs
tail -f /opt/unetlab/data/Logs/*.log

# time sync (certificates & PAN eval depend on it)
timedatectl status ; timedatectl set-ntp true
```
- **Take VMware snapshots** of the whole EVE VM before each lab phase — instant rollback.
- IOSv boots in 1–2 min; **PA-VM first boot 10–20 min**, every cold start ~5 min.
- IOSv 512MB / IOSvL2 768MB / PA-VM 6144MB are the RAM sweet spots on 32GB.

## 8. Image sourcing (legit routes)

- **Cisco IOSv / IOSvL2:** included with Cisco Modeling Labs Personal; DevNet sandboxes provide access too. No in-image license activation needed once you have the files.
- **Palo Alto PA-VM:** support portal (if your org has PA gear) or Palo Alto's official **VM-Series 30-day free eval** registration. Core firewalling (zones, policy, NAT, App-ID basics, GlobalProtect) runs unlicensed; eval license adds current threat/URL content.
- **Debian / Kali / Splunk dev / Windows Server eval:** free official downloads.

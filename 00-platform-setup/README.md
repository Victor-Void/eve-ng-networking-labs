# 00 — Platform Setup (do once)

EVE-NG Community Edition inside VMware Workstation on Windows (32GB host).
All images are license-free in use and resume-relevant.

## 1. The Stack

| Role | Image (EVE-NG template) | RAM/node | License | Resume value |
|---|---|---|---|---|
| L3 router | **Cisco IOSv 15.9** (`vios-adventerprisek9-m`) — template `Cisco IOSv` | 512MB | No license enforcement inside image; source via Cisco CML-Personal / DevNet channels | Cisco IOS CLI — universal networking keyword |
| L2 switch | **Cisco IOSvL2 15.2** (`vios_l2-adventerprisek9-m`) — template `Cisco IOSvL2` | 768MB | Same | STP/EtherChannel/HSRP/L2-sec — core interview topics |
| NGFW | **Palo Alto PA-VM** (PAN-OS 11.1) — template `Palo Alto PA-VM` | 6144MB | Runs unlicensed: zones, security policy, NAT, basic App-ID work. Free 30-day VM-Series eval unlocks threat/URL content | #1 NGFW on job boards |
| Linux host | **Ubuntu Server 22.04** — template `Linux` | 1024MB | Free | OpenVPN/WireGuard/syslog/Samba-AD |
| Splunk | **Splunk Enterprise 9.x** on Ubuntu | 4096MB | Free dev license (10GB/day) or 60-day trial | Top SOC keyword |
| Attack box | **Kali Linux** | 2048MB | Free | L2 attack/defense lab |
| Optional AD | **Windows Server 2022 eval** (180 days) — run directly in VMware, *not* EVE | 2048MB | Free eval | User-ID (Lab P2); Samba-AD on Ubuntu is the free alternative |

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

### Ubuntu 22.04 (generic Linux node)

**Route A — manual ISO install (known user/password, always works):**
```bash
mkdir -p /opt/unetlab/addons/qemu/linux-ubuntu-22.04
cd /opt/unetlab/addons/qemu/linux-ubuntu-22.04
qemu-img create -f qcow2 virtioa.qcow2 40G
# put ubuntu-22.04-live-server-amd64.iso in the same folder (offered as cdrom on first boot)
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```
When adding this node: template **Linux**, select the ISO in the "cdrom" field for install; afterwards edit the node and clear the cdrom. Clone the installed qcow2 to save reinstall time:
```bash
cp /opt/unetlab/addons/qemu/linux-ubuntu-22.04/virtioa.qcow2 /opt/unetlab/addons/qemu/linux-splunk/virtioa.qcow2
```
(Same trick for `linux-kali`.)

**Route B — cloud image (`.img` + `.yaml`, no install):**
The `jammy-server-cloudimg-amd64.img` from LabHub **is a qcow2** (cloud images ship with a `.img` extension). It has **no default user** — it only gets one when EVE-NG applies the yaml as cloud-init. To make it work:

1. Place the folder **exactly** as `linux-ubuntu-22-04-20221028` (EVE-NG matches the yaml by folder name):
   ```bash
   mkdir -p /opt/unetlab/addons/qemu/linux-ubuntu-22-04-20221028
   # copy both files in:  jammy-server-cloudimg-amd64.img  +  ubuntu-22-04-20221028.yaml
   /opt/unetlab/wrappers/unl_wrapper -a fixpermissions
   ```
2. Add node → template **Linux** → select that image folder → **tick Cloud-Init** (CE 6.x+ shows it when a `.yaml` sits in the folder).
3. First boot applies the yaml; login with the credentials inside it (verify: `cat /opt/unetlab/addons/qemu/linux-ubuntu-22-04-20221028/ubuntu-22-04-20221028.yaml`).
   **LabHub's own docs (`/passwords/Passwords - QEMU.xlsx` on the drive) say this image logs in with `root` / `root`** — try that first.

**Route C — rescue: inject a known user into the image (works even without EVE cloud-init):**
If you already booted it without Cloud-Init (login prompt, no credentials), patch the image once on the EVE host:
```bash
sudo apt install -y libguestfs-tools
IMG=/opt/unetlab/addons/qemu/linux-ubuntu-22-04-20221028/jammy-server-cloudimg-amd64.img
sudo virt-customize -a "$IMG"   --root-password password:eve   --run-command 'useradd -m -s /bin/bash eve && echo "eve:eve" | chpasswd && usermod -aG sudo eve'   --hostname ubuntu-eve
/opt/unetlab/wrappers/unl_wrapper -a fixpermissions
```
Boot it as a normal Linux node → **login `eve` / `eve`** (or root/eve). Root cause: cloud images ship with no user; they rely on cloud-init (the yaml) to create one — without it the login prompt is a dead end.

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
- **Ubuntu / Kali / Splunk dev / Windows Server eval:** free official downloads.

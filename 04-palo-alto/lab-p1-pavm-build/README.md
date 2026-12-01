# Lab P1 — Palo Alto Build: Zones, NAT, Security Policy

| | |
|---|---|
| Track | 04 · Palo Alto |
| RAM | ~9 GB (PA-VM 6G + IOSv + 2× Debian) |
| Prereqs | Platform ready (`00-platform-setup`); PA-VM image loaded |
| Access | PA mgmt GUI from Windows browser |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| PA-VM | Palo Alto PA-VM | 6144 MB | set Interfaces = 4 (mgmt + e1/1-3) |
| R-EXT | Cisco IOSv | 512 MB | internet sim, Lo0 8.8.8.8 |
| CLI, WEB-DMZ | Linux (Debian) | 1024 MB | trust client / dmz server (ens3) |

## Goal

Deploy a PA-VM and build the fundamental NGFW config: L3 interfaces in security zones, a virtual router with default route, a security policy starting from interzone default-deny, source NAT for outbound and destination NAT for an inbound-published DMZ server — then verify everything with PAN-OS session/CLI tools.

## What it simulates

An internet edge firewall protecting an internal user LAN and a published DMZ web server: exactly the first firewall you'd inherit or deploy on the job.

## Technologies utilized

- PAN-OS interface modes, security zones (trust/untrust/dmz), virtual router + static default route
- Security policy: interzone default deny, `application-default` vs `any` service
- Source NAT (dynamic IP-and-port) and destination NAT (+ Bi-directional)
- Security profiles (AV, Anti-Spyware, Vulnerability, URL) attached to rules
- Traffic/threat logging, log filters, Application Command Center (ACC)
- Verification CLI: `show session all`, `test security-policy-match`

## Topology

```
        ┌──────────────┐
        │    R-EXT     │
        │ Lo0 8.8.8.8  │
        └──────┬───────┘
               │e1/1 untrust
       ┌───────┴──────────┐
       │      PA-VM       │
       │   mgmt → pnet0   │
       └───┬──────────┬───┘
           │e1/2 trust│e1/3 dmz
           │          │
  ┌────────┴─────┐ ┌──┴───────────┐
  │     CLI      │ │   WEB-DMZ    │
  │     ens3     │ │     ens3     │
  └──────────────┘ └──────────────┘
    10.10.10.50      172.16.1.10
```
![PA-VM Build — P1: R-EXT, PA-VM, CLI, WEB-DMZ](../../diagrams/p1-pavm-build.svg)

**Cabling:**

```
PA e1/1 ── R-EXT Gi0/0     198.51.100.0/30 (PA .2 / R-EXT .1)
PA e1/2 ── CLI ens3        10.10.10.0/24   (PA .1 / CLI .50)
PA e1/3 ── WEB-DMZ ens3    172.16.1.0/24   (PA .1 / WEB .10)
R-EXT Lo0 8.8.8.8/32 — test target; run a web server on it later
PA mgmt ── pnet0 (your LAN) — GUI access from Windows
```

## Desired results

- [ ] All three interfaces up, in correct zones; default route in the virtual router
- [ ] CLI (10.10.10.50) can reach 8.8.8.8 via source NAT — traffic log shows translated address
- [ ] `curl http://198.51.100.2` from CLI hits the DMZ web server via destination NAT
- [ ] Deny test: SSH from trust→dmz fails; the deny appears in traffic logs with the right rule
- [ ] `show session all` for a test session shows: app identified, NAT applied, rule hit
- [ ] `test security-policy-match` used to predict a rule before sending traffic
- [ ] Commit review: no orphan rules; app-dependency warnings understood (read them)

## Build & configure

### PA-VM first boot
> **What's happening:** PAN-OS boots from the qcow2 you converted — the management plane comes up on the mgmt interface, which EVE-NG bridged to your LAN so your Windows browser can reach the web UI.  **What you should see:** Console eventually shows a login prompt (10–20 min on first boot — be patient). After `admin`/`admin` you're forced to set a password; `https://192.168.1.90` loads the GUI once mgmt IP is set.

1. Start the node, open console. First boot takes **10–20 min** — wait for the login prompt.
2. Login `admin` / `admin` → forced password change.
3. Mgmt IP (mgmt NIC bridges to pnet0 = your LAN):

```
configure
set deviceconfig system ip-address 192.168.1.90 netmask 255.255.255.0
set deviceconfig system default-gateway 192.168.1.1
set deviceconfig system dns-setting servers primary 192.168.1.1
set deviceconfig system services https ping ssh
commit
```
(adjust to your LAN subnet) → browse to `https://192.168.1.90` from Windows.

### GUI configuration
> **What's happening:** You're building the firewall's identity: interfaces get IPs AND a zone (security boundary), the virtual router owns the routing table and the default route, and security rules decide what may cross zones. NAT is separate from policy: policy says WHO may talk, NAT says HOW addresses translate.  **What you should see:** After Commit: every element shows a green check; Monitor → Logs shows sessions as you test. `show running security-policy` lists your rules with the right order (first match wins — order matters).

1. **Interfaces** (Network → Interfaces):
   - `ethernet1/1` L3, 198.51.100.2/30, zone **untrust**
   - `ethernet1/2` L3, 10.10.10.1/24, zone **trust**
   - `ethernet1/3` L3, 172.16.1.1/24, zone **dmz**
2. **Virtual Router:** add all 3 interfaces; static default route 0.0.0.0/0 → next-hop 198.51.100.1
3. **Security policy** (interzone default-deny already exists — add):
   - `trust-to-untrust-web`: trust → untrust, source 10.10.10.0/24, apps **web-browsing, ssl, dns**, service `application-default`, allow
   - `trust-to-dmz-web`: trust → dmz, apps web-browsing/ssl/ssh, allow
   - `dmz-to-untrust-patch`: dmz → untrust, apps web-browsing/dns, allow (patching)
4. **NAT:**
   - Source NAT: trust→untrust, source 10.10.10.0/24 → dynamic IP **and port**, interface e1/1
   - Destination NAT: untrust→dmz, destination 198.51.100.2, service http → static 172.16.1.10, port 80 (**Bi-directional** checked)
5. **Profiles:** attach Antivirus / Anti-Spyware / Vulnerability Protection / URL Filtering to the allow rules (unlicensed = limited DB, fine for learning)
6. **Commit** — read the App-ID dependency warnings, they are teaching moments.

### Test targets
> **What's happening:** You give the lab something to protect: a real web server on the DMZ and a fake "internet" endpoint.  **What you should see:** `curl` from CLI to the public IP returns the nginx page — proof the whole chain (policy + NAT + routing) works.

```bash
# WEB-DMZ
sudo apt install -y nginx
# R-EXT — simple "internet web"
python3 -m http.server 80
```

## Verification (PA CLI)

```
show session all filter destination 172.16.1.10
show nat policy name <rule-name>
test security-policy-match from trust to untrust source 10.10.10.50 destination 8.8.8.8 protocol 6 destination-port 80
show running security-policy
```

Monitor → Traffic logs: filter by your rules; confirm the NAT column shows pre/post translation.

## Break/fix drills

- Swap the zone on e1/2 → everything breaks; reason from session logs
- Change destination-NAT to the wrong service → publish breaks; find it in traffic logs
- Remove the default route → outbound dies while DMZ publishing still works; why?

## Stretch goals

- Two virtual routers + inter-VR routing
- Policy-Based Forwarding (PBF) for a chosen subset of traffic

## Evidence to keep

`configs/` (exported PAN config via Device → Setup → Operations → export named config snapshot) · `captures/` (session screenshots, log screenshots) · `notes.md` (traffic matrix test results: allowed/denied per zone pair)

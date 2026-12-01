# Lab P4 — Capstone: SOC-Style Visibility (Palo Alto + Splunk)

| | |
|---|---|
| Track | 04 · Palo Alto |
| RAM | ~12 GB (PA-VM 6G + Splunk 4G + nodes) |
| Prereqs | Lab P1 fully working; Kali optional for the attack story |
| This is | The capstone — ties firewall, network and SIEM skills together |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| PA-VM | Palo Alto PA-VM | 6144 MB | from P1 |
| R-EXT | Cisco IOSv | 512 MB | internet sim — logging host |
| CLI | Linux (Debian) | 1024 MB | trust client |
| SPLUNK | Linux (Debian) | 4096 MB | Splunk Enterprise — 2 NICs (untrust .10 + pnet0) |

## Goal

Ship Palo Alto traffic/threat/system logs and Cisco syslog into Splunk, build searches and alerts, then run a controlled attack through the firewall and follow it end-to-end in Splunk — event → firewall log → SIEM detection timeline. This is your detection-engineering origin story.

## What it simulates

A small SOC pipeline: network devices forward logs to a central SIEM, an analyst writes correlation searches and alerts, and an incident is traced from first packet to alert. The exact workflow of a tier-1/tier-2 SOC role.

## Technologies utilized

- PAN syslog server profiles + log forwarding profiles (traffic, threat, system)
- Cisco `logging host` / `logging trap`
- rsyslog receiver on Linux writing per-host files
- Splunk Enterprise (dev license), Palo Alto Networks Add-On (`pan:traffic`, `pan:threat` sourcetypes)
- SPL searches, stats, alerts; a simple detection story (MTTD write-up)
- Kali as the controlled attack source

## Topology

```
"untrust" L2 · 198.51.100.0/24
┌──────────────────────────────────────────────────┐
│ ┌────────────┐   ┌────────────┐   ┌────────────┐ │
│ │ PA-VM · .2 │   │ R-EXT · .1 │   │SPLUNK · .10│ │
│ └────────────┘   └────────────┘   └────────────┘ │
└───────┬──────────────────────────────────────────┘
        │ e1/2 · trust · 10.10.10.0/24
   ┌──────────┐
   │   CLI    │
   │   .50    │
   └──────────┘
syslog UDP/514: PA → 198.51.100.10 · R-EXT `logging host 198.51.100.10`
```
![Splunk Capstone — P4: PA-VM, R-EXT, SPLUNK, CLI](../../diagrams/p4-splunk-capstone.svg)

Reuse the P1 topology; enlarge the PA↔R-EXT link from /30 to **198.51.100.0/24** (PA e1/1 → 198.51.100.2/24, R-EXT Gi0/0 → 198.51.100.1/24) and add the SPLUNK node:
- `ens3` → the untrust L2 segment (`198.51.100.10/24`, gw `198.51.100.2`) — this is where it receives syslog from both PA and R-EXT
- `ens4` → **Cloud pnet0** (a LAN IP, e.g. `192.168.1.91`) — for `apt` downloads and for the Splunk web GUI from your Windows host (or WinSCP the tarball in if pnet0 is unavailable)

## Desired results

- [ ] PAN traffic, threat and system logs arriving in Splunk with sourcetypes `pan:traffic` / `pan:threat`
- [ ] Cisco syslog arriving per-host under `/var/log/network/` and indexed
- [ ] Working searches: blocked sessions by zone pair, threat blocks, top talkers
- [ ] A Splunk alert fires on a defined condition (e.g. >10 denied sessions from one source in 5 min)
- [ ] Controlled attack from Kali followed end-to-end: attack → PAN logs → Splunk alert → timeline write-up (MTTD)

## Build & configure

### Splunk install (SPLUNK node)
> **What's happening:** Splunk is just a tarball — untar + start. First run asks you to accept the license and set admin creds; the web UI then listens on 8000.  **What you should see:** `http://192.168.1.91:8000` loads the login page; the Splunk Home dashboard appears after logging in.

```bash
wget -O /tmp/splunk.tgz <current Splunk Enterprise linux-amd64 tgz link from splunk.com>
sudo tar -xzf /tmp/splunk.tgz -C /opt
sudo /opt/splunk/bin/splunk start --accept-license --answer-yes    # set admin creds
```

Static IPs before starting Splunk — `ens3` for syslog, `ens4` for management:
```bash
sudo ip addr add 198.51.100.10/24 dev ens3   # syslog-facing NIC
sudo ip route add default via 198.51.100.2
sudo ip addr add 192.168.1.91/24 dev ens4   # management NIC (pnet0 side)
```
(Persist via netplan on Debian: `sudo apt install -y netplan.io`, then the YAML form below.)

- Splunk web (from Windows): `http://192.168.1.91:8000`
- Apps → Browse more apps → install **Palo Alto Networks Add-On for Splunk**

### Syslog receiver (rsyslog writes files, Splunk watches)
> **What's happening:** rsyslog listens on UDP 514 and writes each device's messages into its own file; Splunk then monitors that folder. Two hops so you can also read the raw logs with `tail` — useful for comparing what Splunk indexes vs what was actually sent.  **What you should see:** After the next steps send traffic, `/var/log/network/` fills with per-host files (e.g. `PA-VM/pan-*.log`, `R-EXT/*.log`).

```bash
sudo apt install -y rsyslog
sudo mkdir -p /var/log/network
```

`/etc/rsyslog.d/90-network.conf`:

```
$ModLoad imudp
$UDPServerRun 514
$template NetLogs,"/var/log/network/%HOSTNAME%/%PROGRAMNAME%.log"
*.* ?NetLogs
```

```bash
sudo systemctl restart rsyslog
```

Splunk: Settings → Add Data → Files & Directories → monitor `/var/log/network/**` → index `main`.

### Cisco side
> **What's happening:** `logging host` is IOS's syslog forwarder — every informational-level message gets shipped to Splunk's receiver.  **What you should see:** Files appear under `/var/log/network/R-EXT/` as soon as the router has something to log (boot messages, interface flaps).

```
logging host 198.51.100.10
logging trap informational
```
(R-EXT reaches SPLUNK directly on the untrust L2 — same subnet, no routing needed.)

### PAN side (GUI)
> **What's happening:** PAN-OS needs three things to ship logs: a server profile (where to send), log settings (which log types), and a forwarding profile attached to rules (which sessions count). Miss the last one and rules silently log nothing.  **What you should see:** Splunk shows `pan:traffic` / `pan:threat` events after the attack in the last step — if a rule has no forwarding profile, its sessions are absent.

- Device → Server Profiles → **Syslog**: SPLUNK, server `198.51.100.10`, UDP/514, facility LOG_LOCAL0 (PA sends from the dataplane over e1/1 — verify the server IP is routable from the untrust zone)
- Device → Log Settings → System / Configuration → send via that profile
- Objects → **Log Forwarding**: profile `to-splunk` (traffic + threat, all log types) → attach to your security rules

### Controlled attack + detection story
> **What's happening:** You generate deny/scan traffic, then prove the SOC loop: attacker action → firewall log → SIEM index → search → alert. The SPL queries slice the raw events the way a SOC analyst would.  **What you should see:** The `timechart` shows the denial spike; the alert fires within its cron window and lands in Splunk's Alert list. Your notes should contain the full timeline.

```bash
# Kali (or CLI) — port scan and repeated denied connections through the PA
nmap -sT 198.51.100.2
for i in $(seq 1 30); do nc -z 172.16.1.10 22; done    # SSH probes → denies
```

Splunk searches:

```
index=main sourcetype=pan:traffic | stats count by action, src_zone, dst_zone
index=main sourcetype=pan:threat action=block
index=main sourcetype=pan:traffic action=deny src_ip=10.10.10.66 | timechart count
index=main host=SW1 syslog_message="*port-security*"
```

Alert: Save As → Alert → "Denied spike from one source", cron `*/5 * * * *`, condition count > 10.

## Break/fix drills

- Wrong facility on the PAN syslog profile → messages land in unexpected files; find them
- Splunk add-on missing → raw syslog instead of `pan:traffic` fields; compare the field extraction
- Log forwarding profile not attached to a rule → those sessions silently unlogged; audit which rules forward

## Stretch goals

- Dashboard: firewall health (sessions/sec, top rules, threat categories)
- Correlate Cisco syslog + PAN logs in one search (single pane across the lab)
- Write the incident note like a SOC ticket: what/when/who/where + detection gap analysis

## Evidence to keep

`configs/` (rsyslog config, forwarding profiles, Splunk inputs) · `screenshots/` (searches, alert, dashboard) · `notes.md` (the attack timeline: first packet → detection → alert, with timestamps)

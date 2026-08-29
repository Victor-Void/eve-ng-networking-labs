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
| CLI | Linux (Ubuntu) | 1024 MB | trust client |
| SPLUNK | Linux (Ubuntu) | 4096 MB | Splunk Enterprise — 2 NICs (untrust .10 + pnet0) |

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
![Editorial diagram](../../diagrams/p4-splunk-capstone.png) — click to open the [standalone diagram](../../diagrams/p4-splunk-capstone.html)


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

```bash
wget -O /tmp/splunk.tgz <current Splunk Enterprise linux-amd64 tgz link from splunk.com>
sudo tar -xzf /tmp/splunk.tgz -C /opt
sudo /opt/splunk/bin/splunk start --accept-license --answer-yes    # set admin creds
```

Static IPs (netplan) before starting Splunk — `ens3` for syslog, `ens4` for management:
```yaml
# /etc/netplan/01.yaml  →  sudo netplan apply
network:
  version: 2
  ethernets:
    ens3:
      addresses: [198.51.100.10/24]
      routes: [{to: default, via: 198.51.100.2}]
    ens4:
      addresses: [192.168.1.91/24]
      routes: [{to: 192.168.1.0/24, via: 192.168.1.1}]
```

- Splunk web (from Windows): `http://192.168.1.91:8000`
- Apps → Browse more apps → install **Palo Alto Networks Add-On for Splunk**

### Syslog receiver (rsyslog writes files, Splunk watches)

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

```
logging host 198.51.100.10
logging trap informational
```
(R-EXT reaches SPLUNK directly on the untrust L2 — same subnet, no routing needed.)

### PAN side (GUI)

- Device → Server Profiles → **Syslog**: SPLUNK, server `198.51.100.10`, UDP/514, facility LOG_LOCAL0 (PA sends from the dataplane over e1/1 — verify the server IP is routable from the untrust zone)
- Device → Log Settings → System / Configuration → send via that profile
- Objects → **Log Forwarding**: profile `to-splunk` (traffic + threat, all log types) → attach to your security rules

### Controlled attack + detection story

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

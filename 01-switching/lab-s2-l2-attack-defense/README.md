# Lab S2 — L2 Attack & Defense

| | |
|---|---|
| Track | 01 · Switching |
| RAM | ~6 GB (S1 topology + Kali) |
| Prereqs | Lab S1 fully built and working |
| Attacker | Kali Linux node, 2GB RAM |

## Goal

Attack each classic Layer-2 weakness from a Kali box plugged into an access port, apply the Cisco mitigation, and **prove** the mitigation works with show commands and Wireshark captures. Attack → mitigate → prove, four times.

## What it simulates

A hostile device plugged into an office/lobby switch port: MAC flooding to blow up CAM tables, a rogue DHCP server hijacking the default gateway, ARP spoofing for MITM, and double-tag VLAN hopping. This is the hands-on version of your L2 security theory — you stop attacks you actually launched.

## Technologies utilized

- Port security: sticky MAC, maximum, violation modes (restrict vs shutdown)
- DHCP snooping: trust boundaries, rate limiting, binding table
- Dynamic ARP Inspection bound to snooping bindings
- Native VLAN hardening + `switchport nonegotiate` (DTP off) vs double-tagging
- Kali tooling: `macof`, `ettercap`, `isc-dhcp-server`, `scapy`
- Wireshark as evidence for every attack, before and after mitigation

## Topology (addition to Lab S1)

```
   ACC1 Gi0/3 ··· [KALI]   attacker · 10.10.10.66/24 · access vlan 10
```

Everything else stays exactly as built in S1. PC1 (10.10.10.50) is the victim/gateway user.

## Desired results

- [ ] MAC flooding (`macof`) triggers a port-security violation — `show port-security interface gi0/3` shows violations, no CAM overflow
- [ ] Rogue DHCP offers are dropped after `ip dhcp snooping` — PC1 still leases from CORE1; binding table populated (`show ip dhcp snooping binding`)
- [ ] ettercap ARP-MITM fails after DAI — `show ip arp inspection statistics` counts dropped ARPs; PC1's ARP cache stays clean
- [ ] Double-tagged frame from scapy dies at the trunk after native-VLAN hardening — nothing arrives on VLAN 30
- [ ] Wireshark captures saved for each attack: **before mitigation** and **after mitigation**

## Build & configure

Add node **KALI** (Linux template, 2GB) → ACC1 Gi0/3, static IP `10.10.10.66/24`, gw `10.10.10.1`.
Start with mitigations OFF, attack, capture, then mitigate and re-attack.

### 1. MAC flooding

```bash
# Kali
sudo macof -i eth0
```
Mitigate (ACC1):
```
interface gi0/3
 switchport mode access
 switchport access vlan 10
 switchport port-security
 switchport port-security maximum 2
 switchport port-security mac-address sticky
 switchport port-security violation restrict
```
Verify: `show port-security interface gi0/3`, `show port-security address`.

### 2. Rogue DHCP

```bash
# Kali
sudo apt install -y isc-dhcp-server
# configure a pool for 10.10.10.0/24, then:
sudo systemctl start isc-dhcp-server
# victim:
sudo dhclient -r && sudo dhclient    # PC1 gets Kali's offer first
```
Mitigate (all 4 switches — uplinks trusted, access ports untrusted):
```
ip dhcp snooping
ip dhcp snooping vlan 10
interface gi0/0
 ip dhcp snooping trust
```
Verify: `show ip dhcp snooping binding`, PC1 renews → lease from CORE1 only.

### 3. ARP spoofing

```bash
# Kali
sudo ettercap -T -i eth0 -M arp:remote /10.10.10.1// /10.10.10.50//
```
Mitigate (all switches):
```
ip arp inspection vlan 10
interface gi0/0
 ip arp inspection trust
```
Verify: `show ip arp inspection statistics` — dropped ARPs counted; PC1 ARP cache for .1 stays correct.

### 4. VLAN hopping (double-tag)

```python
# Kali — scapy
from scapy.all import send
send(Dot1Q(vlan=99)/Dot1Q(vlan=30)/IP(dst="10.10.30.5")/ICMP())
```
Mitigation (already applied in S1 — verify it everywhere): native VLAN set to unused 99, `switchport nonegotiate`, `switchport mode access` on edge ports. Retest — the frame dies at the first trunk.

## Break/fix drills

- Change violation mode to `shutdown` → err-disable the port; recover with `shutdown`/`no shutdown` + `errdisable recovery`
- Remove `ip dhcp snooping trust` from an uplink → why does legit DHCP break now?
- Enable DAI **without** snooping → what happens and why?

## Stretch goals

- Private VLANs (isolated/promiscuous) for a hotel/guest design
- 802.1X port authentication with FreeRADIUS

## Evidence to keep

`captures/` (each attack before/after mitigation) · `configs/` (hardened switch configs) · `notes.md` (one table: attack → symptom → mitigation → proof command)

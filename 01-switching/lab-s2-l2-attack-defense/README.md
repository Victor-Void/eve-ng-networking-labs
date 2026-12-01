# Lab S2 — L2 Attack & Defense

| | |
|---|---|
| Track | 01 · Switching |
| RAM | ~6 GB (S1 topology + Kali) |
| Prereqs | Lab S1 fully built and working |
| Attacker | Kali Linux node, 2GB RAM |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| ACC1 | Cisco IOSvL2 | 768 MB | from Lab S1 — attacked and hardened |
| PC1 | Linux (Debian) | 1024 MB | from Lab S1 — victim / gateway user |
| KALI | Linux (Kali) | 2048 MB | attacker — added to the S1 topology (eth0) |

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
┌──────────┐
│   ACC1   │
│ (IOSvL2) │
└────┬─────┘
     │
     │ Gi0/3 ···· access vlan 10
     │
┌────┴────────┐
│     KALI    │
│ 10.10.10.66 │
└─────────────┘
```
![L2 Attack & Defense — S2: ACC1, PC1, KALI](../../diagrams/s2-l2-attack-defense.svg)

Everything else stays exactly as built in S1. PC1 (10.10.10.50) is the victim/gateway user.

## Desired results

- [ ] MAC flooding (`macof`) triggers a port-security violation — `show port-security interface gi0/3` shows violations, no CAM overflow
- [ ] Rogue DHCP offers are dropped after `ip dhcp snooping` — PC1 still leases from CORE1; binding table populated (`show ip dhcp snooping binding`)
- [ ] ettercap ARP-MITM fails after DAI — `show ip arp inspection statistics` counts dropped ARPs; PC1's ARP cache stays clean
- [ ] Double-tagged frame from scapy dies at the trunk after native-VLAN hardening — nothing arrives in VLAN 30
- [ ] Wireshark captures saved for each attack: **before mitigation** and **after mitigation**

## Step-by-step procedure

### Step 1 — Add the attacker node
> **What's happening:** You're simulating a hostile/unknown device plugged into an office port — Kali gets a normal user VLAN address so it looks innocent.  **What you should see:** `ping 10.10.10.1` from Kali replies — the attacker has a live position on the LAN.

1. Open the working `S1-Campus` lab.
2. **Object → Node** → template **Linux** (Kali), name `KALI`, RAM 2048.
3. Cable: **ACC1 Gi0/3 ─·─ KALI eth0**.
4. Start KALI, console in, set its static IP:

```bash
sudo ip a                                  # find the NIC (usually eth0)
sudo ip addr add 10.10.10.66/24 dev eth0
sudo ip route add default via 10.10.10.1
ping -c2 10.10.10.1                        # reach the HSRP VIP → you're in
```

### Step 2 — Attack 1: MAC flooding → port security
> **What's happening:** `macof` blasts random source MACs, overflowing the CAM table so the switch starts flooding frames to every port (traffic sniffing + DoS). Port-security then caps the port at 2 MACs and drops the rest.  **What you should see:** Before: `show mac address-table count` explodes into the thousands. After: it stays at 2, and `show port-security interface gi0/3` counts violations.

1. Baseline on ACC1: `show mac address-table count` (note the small number).
2. Start a Wireshark capture on the ACC1↔CORE1 link.
3. Attack from Kali: `sudo macof -i eth0` — let it run ~30s, then Ctrl-C.
4. Observe on ACC1: `show mac address-table count` exploded; CPU pings degrade.
5. Mitigate (ACC1):

```
configure terminal
interface gi0/3
 switchport port-security
 switchport port-security maximum 2
 switchport port-security mac-address sticky
 switchport port-security violation restrict
end
```

6. Re-attack → ✅ `show port-security interface gi0/3` counts violations; the CAM table stays at 2 entries. Save both captures.

### Step 3 — Attack 2: rogue DHCP → DHCP snooping
> **What's happening:** Your rogue DHCP server answers before the real one and hands the victim a gateway of *Kali's* IP — all traffic now goes through the attacker. `ip dhcp snooping` makes the switch ignore DHCP replies from untrusted ports.  **What you should see:** Before: PC1 renews and gets gateway 10.10.10.66. After: only CORE1's offers pass; `show ip dhcp snooping binding` lists PC1's legit lease.

1. Kali — install and arm a rogue DHCP server:

```bash
sudo apt update && sudo apt install -y isc-dhcp-server
# /etc/dhcp/dhcpd.conf:
#   subnet 10.10.10.0 netmask 255.255.255.0 {
#     range 10.10.10.100 10.10.10.200;
#     option routers 10.10.10.66;        ← attacker becomes the gateway
#     option domain-name-servers 1.1.1.1;
#   }
# /etc/default/isc-dhcp-server:
#   INTERFACESv4="eth0"
sudo systemctl restart isc-dhcp-server
```

2. Victim (PC1): `sudo dhclient -r ens3 && sudo dhclient ens3` → `ip a` shows a lease with **router 10.10.10.66** (Kali won the race).
3. Capture the DHCP exchange — note the rogue server-id.
4. Mitigate on **all four switches** (trust only switch-to-switch links):

```
configure terminal
ip dhcp snooping
ip dhcp snooping vlan 10
! ACC1/ACC2 — uplinks to the cores:
interface range gi0/0 - 1
 ip dhcp snooping trust
! CORE1/CORE2 — the Po1 bundle and the downlinks to the ACCs:
interface po1
 ip dhcp snooping trust
interface range gi0/2 - 3
 ip dhcp snooping trust
end
```

5. Re-test: PC1 renews → lease now comes **only from CORE1**.
   ✅ `show ip dhcp snooping binding` on ACC1 shows PC1's legit binding; rogue offers dropped.

### Step 4 — Attack 3: ARP spoofing (MITM) → Dynamic ARP Inspection
> **What's happening:** ettercap poisons PC1's ARP cache so 10.10.10.1 maps to Kali's MAC — every packet to the gateway transits the attacker. DAI validates ARP replies against the DHCP snooping bindings and drops fakes.  **What you should see:** Before: `ip neigh` on PC1 shows the gateway's IP = Kali's MAC. After: `show ip arp inspection statistics` counts the dropped ARPs and the cache stays clean.

1. Kali: `sudo ettercap -T -i eth0 -M arp:remote /10.10.10.1// /10.10.10.50//`
2. PC1: `ip neigh` → the VIP 10.10.10.1 now maps to **Kali's MAC** (MITM live). Capture the poisoned ARPs.
3. Mitigate (all switches — DAI validates against the snooping bindings from Step 3):

```
configure terminal
ip arp inspection vlan 10
! trust the switch-to-switch links (same interfaces as snooping trust):
interface range gi0/0 - 1
 ip arp inspection trust
interface po1
 ip arp inspection trust
interface range gi0/2 - 3
 ip arp inspection trust
end
```

4. Re-attack → ✅ `show ip arp inspection statistics` counts dropped ARPs; PC1's ARP cache for 10.10.10.1 stays correct.

### Step 5 — Attack 4: VLAN hopping (double-tag) → native VLAN hardening
> **What's happening:** The outer 802.1Q tag matches the trunk's native VLAN, so the switch strips it and forwards the *inner* tag as a real VLAN — an L2 path into VLAN 20. With native set to unused 99, the outer tag never matches and the frame is dropped.  **What you should see:** Before: the ICMP frame arrives inside VLAN 20 (visible in Wireshark on the core trunk). After: nothing crosses — the frame dies at the first trunk.

1. **Recreate the vulnerable condition** on CORE1 (temporarily make the native VLAN the user VLAN):

```
configure terminal
interface gi0/2
 switchport trunk native vlan 10
end
```

2. Kali — craft a double-tagged frame (outer = native VLAN, inner = target VLAN 30):

```python
# scapy
from scapy.all import send
send(Dot1Q(vlan=10)/Dot1Q(vlan=30)/IP(dst="10.10.30.2")/ICMP())
```

3. Capture on the CORE1↔CORE2 Po1 link → the ICMP crosses **inside VLAN 30** (outer tag was stripped as "native"). Hop successful.
4. Fix CORE1:

```
configure terminal
interface gi0/2
 switchport trunk native vlan 99
end
```

5. Re-attack → ✅ nothing crosses into VLAN 30 (outer tag 10 no longer matches the native VLAN, so the frame stays double-tagged and is not propagated). Confirm in Wireshark.

## Break/fix drills

- Change violation mode to `shutdown` → err-disable the port; recover with `shutdown`/`no shutdown` + `errdisable recovery`
- Remove `ip dhcp snooping trust` from an uplink → why does legit DHCP break now?
- Enable DAI **without** snooping → what happens and why?

## Stretch goals

- Private VLANs (isolated/promiscuous) for a hotel/guest design
- 802.1X port authentication with FreeRADIUS

## Evidence to keep

`captures/` (each attack before/after mitigation) · `configs/` (hardened switch configs) · `notes.md` (one table: attack → symptom → mitigation → proof command)

# Lab S1 — Campus Core

| | |
|---|---|
| Track | 01 · Switching |
| RAM | ~4 GB (4× IOSvL2 + 1× Ubuntu) |
| Prereqs | Platform ready (`00-platform-setup`) |
| Console | Telnet via EVE-NG client pack |

## Goal

Build a resilient two-tier campus: 2 core + 2 access switches with redundant trunks, an LACP EtherChannel between the cores, deliberate STP root placement, first-hop gateway redundancy (HSRP with interface tracking), OSPF between the cores, and an IOS DHCP service.

## What it simulates

An enterprise HQ campus — users, voice and servers segmented into VLANs, dual core switches for hardware/link failure tolerance, gateway redundancy so a dead core doesn't kill the default gateway, DHCP for clients. Every classic interview topic (STP, EtherChannel, HSRP, trunking) becomes something you built and deliberately broke here.

## Technologies utilized

- VLANs, VTP transparent mode, 802.1Q trunks, allowed-VLAN pruning, unused native VLAN
- LACP EtherChannel (vs PAgP modes)
- Rapid PVST+ → MST conversion, root bridge placement, PortFast, BPDU Guard
- SVIs + inter-VLAN routing, OSPF between cores
- HSRP: priority, preempt, interface tracking decrement
- IOS DHCP server pools
- Wireshark: BPDUs (root ID, flags), LACPDUs, HSRP hellos

## Topology

```
        [CORE1]═══ Po1 (LACP, Gi0/0+Gi0/1) ═══[CORE2]
           │   ╲                          ╱   │
           │     ╲    cross-links      ╱     │
         trunk       ╲ (see cabling) ╱     trunk
           │           ╲            ╱        │
        [ACC1]            ╳                 [ACC2]
           │            (crossing only —      │
          ···            no ACC1↔ACC2 link)  ···
        [PC1]                        (spare → KALI in Lab S2)
```

**Cabling (match exactly):**

```
CORE1 Gi0/0 + Gi0/1  ══  CORE2 Gi0/0 + Gi0/1   Po1 LACP trunk — allowed 10,20,30,99
CORE1 Gi0/2          ──  ACC1  Gi0/0           trunk
CORE1 Gi0/3          ──  ACC2  Gi0/0           trunk
CORE2 Gi0/2          ──  ACC1  Gi0/1           trunk
CORE2 Gi0/3          ──  ACC2  Gi0/1           trunk
ACC1  Gi0/2          ··  PC1                   access vlan 10 (10.10.10.50/24)
ACC1  Gi0/3          ··  KALI (Lab S2 only)    access vlan 10 (10.10.10.66/24)
```

**VLAN plan:** 10 USERS · 20 VOICE · 30 SERVERS · 99 MGMT (also the unused native VLAN).

## Desired results

- [ ] `show etherchannel summary` — Po1 flags `SU/P` (LACP up, in use)
- [ ] All trunks up with VLANs 10,20,30,99 allowed; native VLAN 99 unused
- [ ] CORE1 is STP root for VLANs 10,20,30; CORE2 secondary (`show spanning-tree`)
- [ ] HSRP: CORE1 active / CORE2 standby on all three SVIs (`show standby brief`)
- [ ] OSPF neighbors FULL between the cores; PC1 reaches all SVIs
- [ ] Failure test: continuous ping from PC1 survives CORE1 Gi0/2 shutdown (track fires → CORE2 active); preemption returns CORE1 after recovery
- [ ] MST conversion (Phase 4) keeps full connectivity
- [ ] PC1 receives a DHCP lease from CORE1

## Build & configure

### Phase 1 — VLANs, trunks, EtherChannel (all 4 switches, adjust ports)

```
enable
configure terminal
hostname CORE1
vtp mode transparent
vlan 10
 name USERS
vlan 20
 name VOICE
vlan 30
 name SERVERS
vlan 99
 name MGMT
exit
! Core-core EtherChannel (LACP)
interface range gi0/0 - 1
 description Po1 TO-CORE2
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
 switchport nonegotiate
 channel-group 1 mode active
interface port-channel 1
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
! Downlinks to access switches
interface gi0/2
 description TO-ACC1
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
 switchport nonegotiate
```

Verify: `show etherchannel summary` (`SU/P`), `show interfaces trunk`.

### Phase 2 — STP: root placement + edge protection

```
! CORE1
spanning-tree mode rapid-pvst
spanning-tree vlan 10,20,30 root primary
! CORE2
spanning-tree mode rapid-pvst
spanning-tree vlan 10,20,30 root secondary
! ACC1 & ACC2 — edge ports
interface range gi0/2 - 3
 spanning-tree portfast
 spanning-tree bpduguard enable
```

**Wireshark:** capture a trunk link — find BPDUs, identify root ID, costs, flags (proposal/agreement).
**Failure test:** `ping 10.10.10.3 -t` from PC1, shut CORE1 Gi0/2, count lost pings, restore.

### Phase 3 — L3 gateway: SVIs + HSRP + OSPF

```
! CORE1
ip routing
track 1 interface gi0/2 line-protocol
interface vlan 10
 ip address 10.10.10.2 255.255.255.0
 ip ospf 1 area 0
 standby 10 ip 10.10.10.1
 standby 10 priority 110
 standby 10 preempt
 standby 10 track 1 decrement 20
interface vlan 20
 ip address 10.10.20.2 255.255.255.0
 ip ospf 1 area 0
 standby 20 ip 10.10.20.1
 standby 20 priority 110
 standby 20 preempt
interface vlan 30
 ip address 10.10.30.2 255.255.255.0
 ip ospf 1 area 0
 standby 30 ip 10.10.30.1
 standby 30 priority 110
 standby 30 preempt
router ospf 1
 router-id 1.1.1.1
```

```
! CORE2 — same SVIs with .3 addresses, priority 100, router-id 2.2.2.2
```

PC1 (Ubuntu) static IP — `/etc/netplan/01.yaml` then `sudo netplan apply`:

```yaml
network:
  version: 2
  ethernets:
    ens3:               # EVE virtio NICs usually = ens3 (check with: ip a)
      addresses: [10.10.10.50/24]
      routes: [{to: default, via: 10.10.10.1}]
```

### Phase 4 — MST variant (after rapid-pvst works)

```
spanning-tree mode mst
spanning-tree mst configuration
 name CAMPUS
 revision 1
 instance 1 vlan 10,20
 instance 2 vlan 30
exit
! CORE1
spanning-tree mst 1 root primary
spanning-tree mst 2 root secondary
! CORE2 — the reverse
```

### Phase 5 — DHCP server (needed for Lab S2 rogue-DHCP test)

```
! CORE1
ip dhcp excluded-address 10.10.10.1 10.10.10.9
ip dhcp pool VLAN10
 network 10.10.10.0 255.255.255.0
 default-router 10.10.10.1
 dns-server 1.1.1.1
```

## Break/fix drills

- Set LACP mode `on` on one side only → bundle fails; explain why
- Make CORE2 root primary for VLAN 30 only → watch STP re-converge
- Remove `standby preempt` → after CORE1 recovers, who stays active and why?
- Remove VLAN 10 from a trunk's allowed list → find the symptom from PC1

## Stretch goals

- UDLD, loop guard, storm control
- Routed access design (`no switchport` uplinks, SVIs only at core) — compare convergence

## Evidence to keep

`configs/` (all 4 startup-configs) · `captures/` (BPDU with root ID + flags, LACPDU, HSRP hello, one during failover) · `notes.md` (ping-loss during failover, MST vs RPVST+ observations)

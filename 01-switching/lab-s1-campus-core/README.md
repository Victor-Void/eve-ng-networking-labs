# Lab S1 — Campus Core

| | |
|---|---|
| Track | 01 · Switching |
| RAM | ~4 GB (4× IOSvL2 + 1× Ubuntu) |
| Prereqs | Platform ready (`00-platform-setup`) |
| Console | Telnet via EVE-NG client pack |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| CORE1, CORE2 | Cisco IOSvL2 | 768 MB | campus cores |
| ACC1, ACC2 | Cisco IOSvL2 | 768 MB | access switches |
| PC1 | Linux (Ubuntu) | 1024 MB | test client (ens3) |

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
              Po1 · LACP · Gi0/0+Gi0/1
┌──────────────┐               ┌──────────────┐
│    CORE1     │═══════════════│    CORE2     │
│   (IOSvL2)   │               │   (IOSvL2)   │
└─┬─────────┬──┘               └─┬──────────┬─┘
  │ Gi0/3   │ Gi0/2              │ Gi0/2    │ Gi0/3
  │         │                    │          │
  │         └────────┐        ┌──┘          │
  │                  │        │             │
  │              ┌───┴────────┴─┐           │
  │              │     ACC1     │           │
  │              │   (IOSvL2)   │           │
  │              └──┬────────┬──┘           │
  │               Gi0/2    Gi0/3            │
  │                 │        │              │
  │                 │        │              │
  │            ┌────┴───┐ ┌──┴─────┐        │
  │            │  PC1   │ │  KALI  │        │
  │            │(Ubuntu)│ │ (Kali) │        │
  │            └────────┘ └────────┘        │
  │            (KALI joins in Lab S2)       │
┌─┴────────────────────────────────────────┴─┐
│                    ACC2                    │
│                  (IOSvL2)                  │
└────────────────────────────────────────────┘
```
![Editorial diagram](../../diagrams/s1-campus-core.png) — click to open the [standalone diagram](../../diagrams/s1-campus-core.html)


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
- [ ] MST conversion keeps full connectivity
- [ ] PC1 receives a DHCP lease from CORE1

## Step-by-step procedure

### Step 1 — Create the lab

1. EVE web UI (`http://<EVE-IP>`) → **Add a new lab** (folder icon) → Name `S1-Campus` → Save.
2. Double-click the lab to open the topology canvas.

### Step 2 — Add the nodes (**Object → Node**, one at a time)

| Node | Template | RAM | Notes |
|---|---|---|---|
| CORE1 | Cisco IOSvL2 | 768 MB | 4 interfaces (default) |
| CORE2 | Cisco IOSvL2 | 768 MB | |
| ACC1 | Cisco IOSvL2 | 768 MB | |
| ACC2 | Cisco IOSvL2 | 768 MB | |
| PC1 | Linux (ubuntu) | 1024 MB | boot with the ISO the first time if not installed yet |

### Step 3 — Cable

Use the **Connect node** tool; make exactly the 6 links in the **Cabling** list (2× core-core, 2× CORE1→ACCs, 2× CORE2→ACCs, PC1 to ACC1 Gi0/2).

### Step 4 — Start and console in

1. Select all nodes → **Start**. IOSvL2 takes ~1–2 min each.
2. Double-click each node → PuTTY telnet console. Keep one window per node open.

### Step 5 — Configure CORE1 (L2)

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
interface gi0/2
 description TO-ACC1
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
 switchport nonegotiate
interface gi0/3
 description TO-ACC2
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
 switchport nonegotiate
end
write memory
```

### Step 6 — Configure CORE2 (L2)

Same as Step 5 with: `hostname CORE2`, descriptions `Po1 TO-CORE1` / `TO-ACC1` / `TO-ACC2`.

✅ **Checkpoint (on CORE1):** `show etherchannel summary` → Po1 flags `SU/P`; `show interfaces trunk` lists Po1, Gi0/2, Gi0/3 carrying 10,20,30,99.

### Step 7 — Configure ACC1 and ACC2 (L2)

ACC1:

```
enable
configure terminal
hostname ACC1
vtp mode transparent
vlan 10,20,30,99
exit
interface range gi0/0 - 1
 description UPLINKS
 switchport trunk encapsulation dot1q
 switchport mode trunk
 switchport trunk allowed vlan 10,20,30,99
 switchport nonegotiate
interface range gi0/2 - 3
 description HOSTS
 switchport mode access
 switchport access vlan 10
 spanning-tree portfast
 spanning-tree bpduguard enable
end
write memory
```

ACC2 — identical, but `hostname ACC2` (access ports stay spare; Kali joins ACC1 Gi0/3 in Lab S2).

✅ **Checkpoint (ACC1):** `show interfaces trunk` shows both uplinks; `show spanning-tree` root port faces CORE1.

### Step 8 — STP root placement

CORE1:
```
configure terminal
spanning-tree mode rapid-pvst
spanning-tree vlan 10,20,30 root primary
```
CORE2:
```
configure terminal
spanning-tree mode rapid-pvst
spanning-tree vlan 10,20,30 root secondary
```

✅ **Checkpoint:** `show spanning-tree` on CORE1 → "This bridge is the root" for VLANs 10/20/30. Capture a trunk link in Wireshark and find the BPDU root ID.

### Step 9 — L3: SVIs + HSRP + OSPF

CORE1:
```
configure terminal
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
end
write memory
```

CORE2:
```
configure terminal
ip routing
track 1 interface gi0/2 line-protocol
interface vlan 10
 ip address 10.10.10.3 255.255.255.0
 ip ospf 1 area 0
 standby 10 ip 10.10.10.1
 standby 10 priority 100
 standby 10 preempt
interface vlan 20
 ip address 10.10.20.3 255.255.255.0
 ip ospf 1 area 0
 standby 20 ip 10.10.20.1
 standby 20 priority 100
 standby 20 preempt
interface vlan 30
 ip address 10.10.30.3 255.255.255.0
 ip ospf 1 area 0
 standby 30 ip 10.10.30.1
 standby 30 priority 100
 standby 30 preempt
router ospf 1
 router-id 2.2.2.2
end
write memory
```

✅ **Checkpoint:** `show standby brief` on both cores (CORE1 Active, CORE2 Standby on all three groups); `show ip ospf neighbor` → other core in FULL.

### Step 10 — PC1 addressing + DHCP service

PC1 (Ubuntu) — `/etc/netplan/01.yaml`, then `sudo netplan apply`:

```yaml
network:
  version: 2
  ethernets:
    ens3:               # EVE virtio NICs usually = ens3 (check with: ip a)
      addresses: [10.10.10.50/24]
      routes: [{to: default, via: 10.10.10.1}]
```

CORE1 (DHCP — also needed by Lab S2):

```
configure terminal
ip dhcp excluded-address 10.10.10.1 10.10.10.9
ip dhcp pool VLAN10
 network 10.10.10.0 255.255.255.0
 default-router 10.10.10.1
 dns-server 1.1.1.1
end
```

✅ **Checkpoint:** from PC1 `ping 10.10.10.1`, `ping 10.10.20.1`, `ping 10.10.30.1` — inter-VLAN routing works through the HSRP VIP.

### Step 11 — Failure tests

1. From PC1: `ping 10.10.10.3` (leave running).
2. CORE1: `interface gi0/2` → `shutdown` → HSRP track fires, CORE2 becomes Active; count lost pings.
3. CORE1: `no shutdown` → preemption returns CORE1 to Active.
4. Wireshark on a trunk during both transitions — capture the HSRP hellos changing state.

### Step 12 — MST conversion (after rapid-pvst works)

All four switches:
```
configure terminal
spanning-tree mode mst
spanning-tree mst configuration
 name CAMPUS
 revision 1
 instance 1 vlan 10,20
 instance 2 vlan 30
exit
```
CORE1: `spanning-tree mst 1 root primary` + `spanning-tree mst 2 root secondary`
CORE2: the reverse.

✅ **Checkpoint:** re-run the Step 10 pings and Step 11 failover — everything still works.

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

# Lab R1 — Multi-Area OSPF WAN

| | |
|---|---|
| Track | 02 · Routing |
| RAM | ~2.5 GB (4× IOSv + 1× IOSvL2) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Goal

Build a 3-site enterprise WAN — HQ (area 0), Branch1 (area 1), Branch2 (area 2) — with a WAN router acting as ABR, inter-VLAN routing at HQ via router-on-a-stick, inter-area summarization, MD5 authentication, and passive-interface discipline. Then watch OSPF fail and heal.

## What it simulates

A company with a headquarters and two branch offices connected over a WAN. You own the routing design: which areas exist, what gets summarized where, how fast the network reconverges when a branch link dies, and how the adjacency state machine looks on the wire.

## Technologies utilized

- OSPF multi-area design, ABR behavior, LSA types 1–5/7 (`show ip ospf database`)
- Inter-area summarization (`area range`)
- Per-interface `ip ospf 1 area X` (no broad network statements)
- Passive interfaces, hello/dead timer tuning, MD5 authentication
- Router-on-a-stick subinterfaces (dot1q 10/20/30) — reuses your VLAN knowledge
- IOSvL2 SVIs as simulated hosts
- Wireshark: full adjacency capture (Down → Init → 2Way → ExStart → Exchange → Loading → Full)

## Topology

```
                      ┌──────────┐
      ┌───────────────┤   WAN    ├───────────────┐
      │ 10.0.0.4/30   │  (ABR)   │  10.0.0.8/30  │
      │    area 1     └────┬─────┘     area 2     │
 ┌────┴─────┐              │ 10.0.0.0/30     ┌────┴─────┐
 │  R-BR1   │              │     area 0      │  R-BR2   │
 │ Lo0      │              └────┬─────┘         │ Lo0      │
 │ 10.1.1.1 │                   │               │ 10.2.2.1 │
 └──────────┘              ┌────┴─────┐         └──────────┘
                           │   R-HQ   │
                           └────┬─────┘
                     Gi0/1 trunk (dot1q 10/20/30)
                           ┌────┴─────┐
                           │  SW-HQ   │  SVIs = simulated hosts
                           └──────────┘
```

**Cabling / addressing:**

```
WAN  Gi0/0 ── R-HQ  Gi0/0    10.0.0.0/30   area 0   (WAN .2 / R-HQ .1)
WAN  Gi0/1 ── R-BR1 Gi0/0    10.0.0.4/30   area 1   (WAN .5 / R-BR1 .6)
WAN  Gi0/2 ── R-BR2 Gi0/0    10.0.0.8/30   area 2   (WAN .9 / R-BR2 .10)
R-HQ Gi0/1 ── SW-HQ Gi0/0    trunk dot1q 10,20,30
Loopbacks: R-BR1 Lo0 10.1.1.1/24 (area 1) · R-BR2 Lo0 10.2.2.1/24 (area 2)
```

## Desired results

- [ ] WAN shows 3 neighbors in FULL (`show ip ospf neighbor`)
- [ ] `show ip ospf database` on WAN — you can point at LSA types 1 and 3 per area
- [ ] R-BR1 sees the other branch as one summarized route `10.2.0.0/16` (thanks to `area range`)
- [ ] All loopbacks reachable from SW-HQ SVIs and vice versa
- [ ] MD5 auth on WAN links — removing the key on one side breaks adjacency (tested, then fixed)
- [ ] Link-failure reconvergence timed; re-timed after `hello 3 / dead 9` tuning
- [ ] Wireshark: adjacency capture mapping packets to each OSPF state

## Build & configure

### R-HQ (area 0, router-on-a-stick)

```
interface gi0/0
 ip address 10.0.0.1 255.255.255.252
 ip ospf 1 area 0
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 OSPFKEY1
interface gi0/1.10
 encapsulation dot1Q 10
 ip address 10.10.10.1 255.255.255.0
 ip ospf 1 area 0
interface gi0/1.20
 encapsulation dot1Q 20
 ip address 10.20.20.1 255.255.255.0
 ip ospf 1 area 0
interface gi0/1.30
 encapsulation dot1Q 30
 ip address 10.30.30.1 255.255.255.0
 ip ospf 1 area 0
router ospf 1
 router-id 3.3.3.3
 passive-interface gi0/1.10
 passive-interface gi0/1.20
 passive-interface gi0/1.30
```

### WAN (the ABR)

```
interface gi0/0
 ip address 10.0.0.2 255.255.255.252
 ip ospf 1 area 0
interface gi0/1
 ip address 10.0.0.5 255.255.255.252
 ip ospf 1 area 1
interface gi0/2
 ip address 10.0.0.9 255.255.255.252
 ip ospf 1 area 2
router ospf 1
 router-id 1.1.1.1
 area 1 range 10.1.0.0 255.255.0.0
 area 2 range 10.2.0.0 255.255.0.0
```

### R-BR1 (area 1) — mirror for R-BR2 (area 2, router-id 5.5.5.5)

```
interface loopback0
 ip address 10.1.1.1 255.255.255.0
 ip ospf 1 area 1
interface gi0/0
 ip address 10.0.0.6 255.255.255.252
 ip ospf 1 area 1
router ospf 1
 router-id 4.4.4.4
 passive-interface loopback0
```

### SW-HQ (L2 switch with SVIs as simulated hosts)

```
interface vlan 10
 ip address 10.10.10.10 255.255.255.0
 ip ospf 1 area 0
interface vlan 20
 ip address 10.20.20.10 255.255.255.0
 ip ospf 1 area 0
interface vlan 30
 ip address 10.30.30.10 255.255.255.0
 ip ospf 1 area 0
interface gi0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
ip routing
router ospf 1
 router-id 6.6.6.6
```

## Break/fix drills

- Put SW-HQ's SVIs in area 1 → adjacency/type mismatch; explain the error
- Mismatched MD5 key on one WAN link → adjacency stuck; read the debug
- Remove `area range` → route table explosion; count the difference
- Un-passive a branch LAN → who tries to become neighbors with it?

## Stretch goals

- Virtual links, stubby / totally-stubby areas
- Compare convergence vs EIGRP (Lab R2)

## Evidence to keep

`configs/` (all 5 nodes) · `captures/` (full adjacency, one LSA refresh, MD5-authenticated hello) · `notes.md` (LSA table, reconvergence timings before/after timer tuning)

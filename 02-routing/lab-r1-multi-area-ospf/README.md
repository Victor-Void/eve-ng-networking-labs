# Lab R1 — Multi-Area OSPF WAN

| | |
|---|---|
| Track | 02 · Routing |
| RAM | ~2.5 GB (4× IOSv + 1× IOSvL2) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| WAN, R-HQ, R-BR1, R-BR2 | Cisco IOSv | 512 MB | WAN router is the ABR |
| SW-HQ | Cisco IOSvL2 | 768 MB | HQ switch — SVIs act as simulated hosts |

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
┌──────────────────────────────────────────────────┐
│                    WAN (ABR)                     │
└───────┬─────────────────┬─────────────────┬──────┘
        │                 │                 │
        │ area 1          │ area 0          │ area 2
        │                 │                 │
        │                 │                 │
┌───────┴──────┐  ┌───────┴──────┐  ┌───────┴──────┐
│    R-BR1     │  │     R-HQ     │  │    R-BR2     │
│ Lo0 10.1.1.1 │  │ Gi0/1→SW-HQ  │  │ Lo0 10.2.2.1 │
└──────────────┘  └───────┬──────┘  └──────────────┘
                          │
                          │ Gi0/1 trunk (dot1q 10/20/30)
                  ┌───────┴──────┐
                  │    SW-HQ     │
                  │ SVIs = hosts │
                  └──────────────┘
```
![Multi-Area OSPF WAN — R1: WAN, R-BR1, R-HQ, R-BR2, SW-HQ](../../diagrams/r1-multi-area-ospf.svg)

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

## Step-by-step procedure

### Step 1 — Create the lab

1. EVE web UI → **Add a new lab** → Name `R1-OSPF-WAN` → Save → open it.

### Step 2 — Add the nodes (**Object → Node**)

| Node | Template | RAM |
|---|---|---|
| WAN | Cisco IOSv | 512 MB |
| R-HQ | Cisco IOSv | 512 MB |
| R-BR1 | Cisco IOSv | 512 MB |
| R-BR2 | Cisco IOSv | 512 MB |
| SW-HQ | Cisco IOSvL2 | 768 MB |

### Step 3 — Cable

Exactly the 4 links in the cabling list (WAN↔R-HQ, WAN↔R-BR1, WAN↔R-BR2, R-HQ Gi0/1↔SW-HQ Gi0/0).

### Step 4 — Start and console in

Select all → **Start**. Double-click each node for its console. Save configs with `write memory` as you go.

### Step 5 — Configure WAN (the ABR)
> **What's happening:** Each interface is placed in its area *individually* (`ip ospf 1 area X`) — the WAN router will become the Area Border Router bridging areas 0/1/2.  **What you should see:** Nothing yet — OSPF needs a neighbor to speak to. The hello packets start as soon as you configure the interfaces; you'll see them in the Step-6 capture.

```
enable
configure terminal
hostname WAN
interface gi0/0
 ip address 10.0.0.2 255.255.255.252
 ip ospf 1 area 0
interface gi0/1
 ip address 10.0.0.5 255.255.255.252
 ip ospf 1 area 1
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 OSPFKEY1
interface gi0/2
 ip address 10.0.0.9 255.255.255.252
 ip ospf 1 area 2
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 OSPFKEY1
router ospf 1
 router-id 1.1.1.1
end
write memory
```

### Step 6 — Configure R-HQ — but first, start the adjacency capture
> **What's happening:** You configure R-HQ while Wireshark is recording, so you capture the FULL OSPF handshake: routers discover each other (Hello → 2-Way), elect a DR/BDR, exchange database descriptions (ExStart/Exchange), then sync link-state databases (Loading → Full).  **What you should see:** The capture shows the states in order: Down → Init → 2Way → ExStart → Exchange → Loading → Full. On WAN: `show ip ospf neighbor` shows R-HQ FULL.

1. **Before** configuring R-HQ: right-click the WAN↔R-HQ link → **Start capture**. You are about to record a full OSPF adjacency forming.
2. R-HQ console:

```
enable
configure terminal
hostname R-HQ
interface gi0/0
 ip address 10.0.0.1 255.255.255.252
 ip ospf 1 area 0
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 OSPFKEY1
interface gi0/1
 no shutdown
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
end
write memory
```

✅ **Checkpoint:** on WAN `show ip ospf neighbor` → R-HQ in FULL. Open the capture: map packets to Down → Init → 2Way → ExStart → Exchange → Loading → Full (DBD exchange, LSR/LSU, hellos after).

### Step 7 — Configure the branches
> **What's happening:** Each branch advertises its loopback (its "LAN") into its area. Loopbacks get `passive-interface` so OSPF announces them without trying to form neighbors on them.  **What you should see:** WAN shows all 3 neighbors FULL with the right area numbers. R-BR1 now sees HQ routes as inter-area (O IA).

R-BR1:
```
enable
configure terminal
hostname R-BR1
interface loopback0
 ip address 10.1.1.1 255.255.255.0
 ip ospf 1 area 1
interface gi0/0
 ip address 10.0.0.6 255.255.255.252
 ip ospf 1 area 1
 ip ospf authentication message-digest
 ip ospf message-digest-key 1 md5 OSPFKEY1
router ospf 1
 router-id 4.4.4.4
 passive-interface loopback0
end
write memory
```

R-BR2 — same pattern with: hostname `R-BR2`, router-id `5.5.5.5`, Lo0 `10.2.2.1/24` in **area 2**, Gi0/0 `10.0.0.10/30` in **area 2** — including the same two MD5 auth lines on Gi0/0.

✅ **Checkpoint:** WAN `show ip ospf neighbor` → 3 neighbors FULL, correct areas.

### Step 8 — Configure SW-HQ (simulated hosts)
> **What's happening:** Instead of real PCs, the HQ switch uses SVIs (VLAN interfaces) as pretend hosts that participate in OSPF — the routing domain now extends to the "end users".  **What you should see:** WAN learns 10.10.10.0/24, 10.20.20.0/24, 10.30.30.0/24 as area-0 routes.

```
enable
configure terminal
hostname SW-HQ
interface gi0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
interface vlan 10
 ip address 10.10.10.10 255.255.255.0
 ip ospf 1 area 0
interface vlan 20
 ip address 10.20.20.10 255.255.255.0
 ip ospf 1 area 0
interface vlan 30
 ip address 10.30.30.10 255.255.255.0
 ip ospf 1 area 0
ip routing
router ospf 1
 router-id 6.6.6.6
end
write memory
```

### Step 9 — Verify the routing design
> **What's happening:** You inspect the link-state database — the map every router builds — and confirm summarization compressed two /24s into one /16 on the far side of the ABR.  **What you should see:** `show ip ospf database` lists LSA type 1 (router) and type 3 (summary). On R-BR1: the other branch shows as ONE route `10.2.0.0/16` — that's the `area range` doing its job.

1. WAN: `show ip ospf database` — identify LSA types 1 and 3 per area (and router LSAs).
2. R-BR1: `show ip route ospf` — the other branch appears as **one** inter-area route `10.2.0.0/16` (thanks to `area range`). Remove the range on WAN and count the difference.
3. End-to-end: from SW-HQ `ping 10.1.1.1` and `ping 10.2.2.1`; from R-BR1 `ping 10.30.30.10`.

### Step 10 — Failure test + tuning
> **What's happening:** Killing the link forces the network to converge: routers detect the dead neighbor (Dead timer), flood LSAs, recompute SPF, and re-route. Shorter hello/dead timers detect failure faster (3s vs 10s).  **What you should see:** Pings drop for a few seconds, then recover. Compare the outage length before vs after timer tuning — that's your convergence measurement.

1. From R-BR1: `ping 10.2.2.1` (leave running). WAN: `interface gi0/1` → `shutdown` → watch route removal, count lost pings, `no shutdown`.
2. Speed it up on both ends of the WAN↔R-BR1 link: `ip ospf hello-interval 3` + `ip ospf dead-interval 9` → repeat the failure test and compare timings.
3. Auth drill: on R-BR1 change the key to `WRONGKEY` → adjacency drops (WAN side uses MD5) → restore.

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

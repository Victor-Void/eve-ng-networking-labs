# Lab R2 — EIGRP ↔ OSPF Redistribution

| | |
|---|---|
| Track | 02 · Routing |
| RAM | ~2 GB (4× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| R-E1, R-E2, R-O1, R-O2 | Cisco IOSv | 512 MB | EIGRP/OSPF domains, two boundaries |

## Goal

Run EIGRP and OSPF side by side as two separate domains, redistribute between them through **two** boundary routers, create a routing loop on purpose, then fix it with route tags and route-maps.

## What it simulates

A company merger or platform migration: the acquired network runs EIGRP, yours runs OSPF, and both must interoperate during the transition. Redistribution is where routing loops are born — this lab makes you create one and kill it.

## Technologies utilized

- EIGRP named mode (address families), successor vs feasible successor, `variance`
- OSPF process 1, external routes (`EX`, `O E2`)
- Two-way redistribution with seed metrics (what breaks without them)
- Route tagging + route-map deny/permit chains for loop prevention
- Prefix-lists / distribute-lists for filtering
- Loopback interfaces as simulated LANs

## Topology

```
   ┌────────┐ 10.0.12.0/30   ┌────────┐
   │  R-E1  │────────────────│  R-E2  │ EIGRP AS 100
   └────┬───┘                └────┬───┘
        │                         │
        │ 10.0.13.0/30            │ 10.0.24.0/30
   ┌────┴───┐ 10.0.23.0/30   ┌────┴───┐
   │  R-O1  ├────────────────┤  R-O2  │ OSPF 1
   └────────┘                └────────┘
Boundaries: R-E1↔R-O1 · R-E2↔R-O2
```
![EIGRP ↔ OSPF Redistribution — R2: R-E1, R-E2, R-O1, R-O2](../../diagrams/r2-redistribution.svg)

**Cabling:**

```
R-E1 Gi0/0 ── R-E2 Gi0/0   10.0.12.0/30   (E1 .1 / E2 .2)
R-E1 Gi0/1 ── R-O1 Gi0/0   10.0.13.0/30   (E1 .1 / O1 .2)
R-E2 Gi0/1 ── R-O2 Gi0/0   10.0.24.0/30   (E2 .1 / O2 .2)
R-O1 Gi0/1 ── R-O2 Gi0/1   10.0.23.0/30   (O1 .1 / O2 .2)
Loopbacks: R-E1 Lo0 10.1.1.1/24 · R-E2 Lo0 10.1.2.1/24
           R-O1 Lo0 10.2.1.1/24 · R-O2 Lo0 10.2.2.1/24
```

## Desired results

- [ ] EIGRP and OSPF neighborships all FULL/UP
- [ ] Redistribution live in both directions on both boundaries
- [ ] Tags 100/200 visible on external routes (`show ip route` — `EX` / `O E2`)
- [ ] **Documented loop:** traceroute between R-E1 and R-O2 loopbacks bounces between boundaries before the fix
- [ ] After tags: same traceroute takes a clean path, no loop
- [ ] `show route-map` confirms matches; `show ip protocol` shows redistribution sources

## Build & configure

### EIGRP side (R-E1)
> **What's happening:** Named-mode EIGRP wraps everything under `router eigrp CORP` → address-family. `network 10.0.0.0 0.255.255.255` enables EIGRP on all interfaces in that range.  **What you should see:** `show ip eigrp neighbors` lists the peer with a valid hold timer. `show ip route eigrp` shows `D` routes for the other side.

```
router eigrp CORP
 address-family ipv4 unicast autonomous-system 100
  eigrp router-id 1.1.1.1
  network 10.0.0.0 0.255.255.255
interface loopback0
 ip address 10.1.1.1 255.255.255.0
```

### OSPF side (R-O1)
> **What's happening:** A second routing protocol on the same box — this is what makes redistribution necessary: two protocols can't share routes on their own.  **What you should see:** `show ip ospf neighbor` FULL. `show ip route ospf` shows `O` (intra-area) routes.

```
router ospf 1
 router-id 3.3.3.3
 network 10.0.0.0 0.255.255.255 area 0
interface loopback0
 ip address 10.2.1.1 255.255.255.0
 ip ospf 1 area 0
```

### Redistribution with tag loop prevention (R-E1 — mirror on R-E2)
> **What's happening:** Redistribution copies routes BETWEEN protocols, and tags label them with a number so the other boundary router can tell "this came from me" — the deny clauses stop a route from being re-advertised back into its own protocol, killing the loop. Without it, E1 and E2 keep re-announcing each other's routes forever.  **What you should see:** After the fix: `show ip route` shows `EX` (EIGRP external) and `O E2` (OSPF external) routes with correct next hops; a traceroute across both boundaries completes without bouncing. The loop you created first bounces endlessly between the boundaries.

```
route-map OSPF2EIGRP deny 5
 match tag 200
route-map OSPF2EIGRP permit 10
 set tag 100
route-map EIGRP2OSPF deny 5
 match tag 100
route-map EIGRP2OSPF permit 10
 set tag 200
!
router eigrp CORP
 address-family ipv4 unicast autonomous-system 100
  topology base
   redistribute ospf 1 metric 1000000 10 255 1 1500 route-map OSPF2EIGRP
router ospf 1
 redistribute eigrp 100 subnets route-map EIGRP2OSPF
```

**Method:** configure plain redistribution FIRST (no tags) → observe the loop between R-E1 and R-O1 with traceroute → apply the tagged route-maps → verify the loop is gone. Write down both routing tables.

## Break/fix drills

- Redistribute without seed metrics on the EIGRP side → routes silently missing; why?
- Change one tag value → the deny stops matching; find the new loop
- Add `distribute-list` on R-O1 filtering a branch prefix → prove filtering with `show ip prefix-list` detail

## Stretch goals

- Leak-maps for controlled specific routes
- `passive-interface default` everywhere + explicit `no passive-interface`
- Unequal-cost load balancing with `variance` in EIGRP

## Evidence to keep

`configs/` · `notes.md` (loop traceroute before/after fix, tag table, seed-metric explanation) · `captures/` (optional: EIGRP hellos vs OSPF hellos on the boundary link)

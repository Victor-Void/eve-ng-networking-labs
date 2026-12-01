# Lab R3 — BGP: Dual-Homed Enterprise

| | |
|---|---|
| Track | 02 · Routing |
| RAM | ~2 GB (4× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| ISP1, ISP2, ENT1, ENT2 | Cisco IOSv | 512 MB | two ISPs + enterprise pair |

## Goal

Connect an enterprise (AS 65000) to two fake ISPs (AS 65001, AS 65002) with eBGP, run iBGP inside the enterprise, and deliberately control **outbound** traffic with local-preference and **inbound** traffic with AS-path prepending — then fail over and back.

## What it simulates

A company paying two ISPs for redundancy. You decide which ISP carries outbound traffic, which one the Internet uses to reach you, and everything keeps working when an upstream dies. This is the design behind every real dual-homed edge.

## Technologies utilized

- eBGP and iBGP peering, `next-hop-self`
- Advertising prefixes with `network` + static-to-null0
- Local-preference (outbound policy), AS-path prepend (inbound policy)
- Prefix-lists + route-maps (no route leaks, ever)
- BGP best-path decision — documenting which of the 13 steps you manipulated
- Loopbacks as router-IDs and BGP networks

## Topology

```
   ┌──────────┐ 10.0.12.0/30   ┌──────────┐
   │   ISP1   ├────────────────┤   ISP2   │
   │ AS65001  │                │ AS65002  │
   └────┬─────┘                └────┬─────┘
        │ 10.0.13.0/30              │ 10.0.24.0/30
        │ eBGP                      │ eBGP
        │       10.0.34.0/30 (iBGP) │
   ┌────┴─────┐                ┌────┴─────┐
   │   ENT1   ├────────────────┤   ENT2   │
   │ AS65000  │                │ AS65000  │
   └──────────┘                └──────────┘
Loopbacks (router-ids): ISP1 1.1.1.1 · ISP2 2.2.2.2 · ENT1 3.3.3.3 · ENT2 4.4.4.4
```
![Dual-Homed BGP — R3: ISP1, ISP2, ENT1, ENT2](../../diagrams/r3-bgp-dual-homed.svg)

**Cabling / addressing:**

```
ISP1 Gi0/0 ── ISP2 Gi0/0   10.0.12.0/30   (ISP1 .1 / ISP2 .2)
ISP1 Gi0/1 ── ENT1 Gi0/0   10.0.13.0/30   (ISP1 .1 / ENT1 .2)
ISP2 Gi0/1 ── ENT2 Gi0/0   10.0.24.0/30   (ISP2 .1 / ENT2 .2)
ENT1 Gi0/1 ── ENT2 Gi0/1   10.0.34.0/30   (ENT1 .1 / ENT2 .2)
Loopbacks (router-ids): ISP1 1.1.1.1 · ISP2 2.2.2.2 · ENT1 3.3.3.3 · ENT2 4.4.4.4
Advertised nets: ISP1 203.0.113.0/24 · ISP2 198.51.100.0/24 · ENT 198.18.0.0/16
```

## Desired results

- [ ] All four peerings Established (`show bgp summary`)
- [ ] Outbound from ENT prefers ISP1 (local-pref 200) — traceroute to ISP networks proves it
- [ ] Inbound to the enterprise prefers ENT1 — AS-path prepend visible on the ISP side (`show bgp`)
- [ ] Shut the ISP1–ENT1 session: outbound AND inbound fail over, then recover
- [ ] Prefix-lists on both enterprise edges — nothing leaks in or out
- [ ] Write-up: which BGP best-path steps you used (local-pref, AS-path) and where they sit in the decision order

## Build & configure

### ISP1 (AS 65001)
> **What's happening:** The ISP's own ASN (65001) peers with your enterprise AS and the other ISP. `network 203.0.113.0 mask 255.255.255.0` + a null0 route tells BGP to advertise that prefix — null0 guarantees the route stays "in the table" (and discards any loop traffic).  **What you should see:** `show bgp summary` — neighbor sessions come up after TCP + OPEN: state `1` (Established).

```
router bgp 65001
 bgp router-id 1.1.1.1
 neighbor 10.0.12.2 remote-as 65002
 neighbor 10.0.13.2 remote-as 65000
 network 203.0.113.0 mask 255.255.255.0
ip route 203.0.113.0 255.255.255.0 null0
```

### ISP2 (AS 65002) — mirror
> **What's happening:** Same idea with the second provider so the enterprise has two independent paths.  **What you should see:** Second Established session; `show ip bgp` shows the ISP's own prefix reachable via this peer.

```
router bgp 65002
 bgp router-id 2.2.2.2
 neighbor 10.0.12.1 remote-as 65001
 neighbor 10.0.24.2 remote-as 65000
 network 198.51.100.0 mask 255.255.255.0
ip route 198.51.100.0 255.255.255.0 null0
```

### ENT1 (AS 65000) — outbound steering via local-pref
> **What's happening:** Local-preference is applied to routes learned FROM ISP1 — a higher local-pref (200 vs default 100) makes your routers pick ISP1 for ALL outbound traffic. `next-hop-self` rewrites the next-hop on iBGP-learned routes so the internal routers can reach it.  **What you should see:** `show ip bgp` on ENT1: the ISP1-learned routes show `localpref 200`; on ENT2 the iBGP routes show it too. Traceroute to the internet exits via ISP1.

```
router bgp 65000
 bgp router-id 3.3.3.3
 neighbor 10.0.13.1 remote-as 65001
 neighbor 10.0.34.2 remote-as 65000
 neighbor 10.0.34.2 next-hop-self
 network 198.18.0.0 mask 255.255.0.0
 neighbor 10.0.13.1 route-map FROM-ISP1 in
 neighbor 10.0.13.1 prefix-list ONLY-ISP1-NETS in
ip route 198.18.0.0 255.255.0.0 null0
ip prefix-list ONLY-ISP1-NETS seq 5 permit 203.0.113.0/24
route-map FROM-ISP1 permit 10
 set local-preference 200
```

### ENT2 (AS 65000) — inbound steering via prepend
> **What's happening:** You can't control what the ISPs choose, but you can make ISP2's path look worse: `set as-path prepend 65000 65000 65000` pads the path with your own ASN three times, so ISP1 (shorter path) is preferred by outside routers coming to you.  **What you should see:** On ISP2: `show ip bgp 198.18.0.0/16` shows `65000 65000 65000 65000` as the AS path — longer than the one via ISP1. Fail the ISP1 session and traffic shifts to ISP2.

```
router bgp 65000
 bgp router-id 4.4.4.4
 neighbor 10.0.24.1 remote-as 65002
 neighbor 10.0.34.1 remote-as 65000
 neighbor 10.0.34.1 next-hop-self
 network 198.18.0.0 mask 255.255.0.0
 neighbor 10.0.24.1 prefix-list ONLY-ISP2-NETS in
 neighbor 10.0.24.1 route-map PREPEND-OUT out
ip route 198.18.0.0 255.255.0.0 null0
ip prefix-list ONLY-ISP2-NETS seq 5 permit 198.51.100.0/24
route-map PREPEND-OUT permit 10
 set as-path prepend 65000 65000 65000
```

## Break/fix drills

- Remove `next-hop-self` between ENT1/ENT2 → iBGP routes unusable; explain the next-hop problem
- Delete the prepend → inbound traffic flips to ENT2; verify from ISP side
- Make a prefix-list too strict → enterprise prefix blackholed; find it with `show bgp regex`

## Stretch goals

- BGP communities for tagging routes
- Route reflector on ENT1 (kill the iBGP full mesh)
- `show bgp regexp` path hunting; MED as the alternative inbound knob

## Evidence to keep

`configs/` · `notes.md` (best-path walk-through, before/after failover `show bgp` outputs) · `captures/` (optional: OPEN + UPDATE messages of a session coming up)

# Lab V2 — DMVPN Hub-and-Spoke (Phase 1 → 3)

| | |
|---|---|
| Track | 03 · VPN |
| RAM | ~2 GB (4× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`); IPsec profile from Lab V1 |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| R-HUB, R-S1, R-S2, R-INET | Cisco IOSv | 512 MB | DMVPN hub/spokes + internet sim |

## Goal

Build a DMVPN: mGRE + NHRP on a hub, spokes registering to it, IPsec protection on top, EIGRP running through it. Walk the design through Phase 1 (all traffic via hub) → Phase 2 (dynamic spoke-to-spoke) → Phase 3 (NHRP redirect/shortcut), verifying the traffic path change at every step.

## What it simulates

The classic enterprise WAN overlay: many branches, one hub, and the requirement that branch-to-branch traffic shouldn't hairpin through the data center. Phases 1→3 are the evolution story you'll be asked to explain in interviews.

## Technologies utilized

- mGRE (`tunnel mode gre multipoint`) — one tunnel interface, many peers
- NHRP: authentication, network-id, mapping, multicast-dynamic, server/registration, redirect/shortcut
- EIGRP over DMVPN: split-horizon and next-hop-self behavior per phase
- IPsec profile protecting the mGRE tunnel (from Lab V1)
- Wireshark: NHRP registration and resolution request/reply
- Loopbacks as simulated branch LANs

## Topology

```
UNDERLAY (physical):
┌────────┐       ┌──────────┐       ┌────────┐
│ R-HUB  ├───────│  R-INET  │───────┤  R-S1  │
│ (IOSv) │       │  (IOSv)  │       │ (IOSv) │
└────────┘       └─────┬────┘       └────────┘
198.51.100.0/30        │            203.0.113.0/30
                       │ 203.0.114.0/30
                       │
                 ┌─────┴────┐
                 │   R-S2   │
                 │  (IOSv)  │
OVERLAY (mGRE tunnels, NHRP net-id 1, EIGRP 100):
      ┌────────────┐
      │   R-HUB    │
      │Tu0 .1 (NHS)│
      └──┬────────┬┘
         │        │
         │        │
 ┌───────┴┐   ┌───┴────┐
 │  R-S1  │   │  R-S2  │
 │ Tu0 .2 │   │ Tu0 .3 │
 └────────┘   └────────┘
Phase 2/3: S1 ⇢ S2 directly (dynamic NHRP shortcut)
```
![DMVPN Hub-and-Spoke — V2: R-INET, R-HUB, R-S1, R-S2](../../diagrams/v2-dmvpn.svg)

**Cabling / addressing:**

```
R-HUB  Gi0/0 ── R-INET Gi0/0   198.51.100.0/30  (HUB .1 / INET .2)
R-INET Gi0/1 ── R-S1   Gi0/0   203.0.113.0/30  (INET .1 / S1 .2)
R-INET Gi0/2 ── R-S2   Gi0/0   203.0.114.0/30  (INET .1 / S2 .2)
Overlay: HUB Tu0 172.16.0.1 · S1 Tu0 172.16.0.2 · S2 Tu0 172.16.0.3
LANs (loopbacks): HUB 10.0.0.1/24 · S1 10.1.1.1/24 · S2 10.2.2.1/24
```

## Desired results

- [ ] Spokes register with the hub (`show ip nhrp` on hub shows both spoke mappings)
- [ ] Phase 1: S1→S2 traceroute goes **through the hub**
- [ ] Phase 2: `no ip split-horizon` + `no ip next-hop-self eigrp 100` on hub → traceroute S1→S2 goes **directly**
- [ ] Phase 3: `ip nhrp redirect` (hub) + `ip nhrp shortcut` (spokes) → direct path with shortcut routes (`show ip route nhrp`)
- [ ] All tunnel traffic encrypted (`show crypto ipsec sa` counters on the mGRE)
- [ ] Wireshark: NHRP registration + resolution captured

## Build & configure

### R-HUB
> **What's happening:** The hub runs one mGRE interface (multipoint = many peers on one tunnel) and acts as the NHRP server: spokes register their real addresses with it, and `map multicast dynamic` lets dynamic spokes receive EIGRP multicasts.  **What you should see:** `show ip nhrp` lists the spokes that have registered — an empty table means spokes aren't up yet.

```
interface tunnel0
 ip address 172.16.0.1 255.255.255.0
 ip nhrp authentication NHRPAUTH
 ip nhrp map multicast dynamic
 ip nhrp network-id 1
 tunnel source gi0/0
 tunnel mode gre multipoint
 tunnel protection ipsec profile IPSP
router eigrp 100
 network 172.16.0.0 0.0.0.255
 network 10.0.0.0
```

### R-S1 (mirror on R-S2 with 172.16.0.3 and its own public IP)
> **What's happening:** Spokes map the hub's tunnel IP to its physical address (`ip nhrp map`) so they know where to register, and `ip nhrp server` points at the hub's tunnel IP. The tunnel is GRE multipoint but on the spoke it's effectively hub-only until NHRP resolves more.  **What you should see:** On the hub: `show ip nhrp` shows both spokes with their physical (public) addresses.

```
interface tunnel0
 ip address 172.16.0.2 255.255.255.0
 ip nhrp authentication NHRPAUTH
 ip nhrp network-id 1
 ip nhrp map 172.16.0.1 198.51.100.1
 ip nhrp map multicast 198.51.100.1
 ip nhrp server 172.16.0.1
 tunnel source gi0/0
 tunnel mode gre multipoint
 tunnel protection ipsec profile IPSP
router eigrp 100
 network 172.16.0.0 0.0.0.255
 network 10.0.0.0
```

### Phase transitions
> **What's happening:** Phase 1: every spoke→spoke packet rides through the hub (EIGRP split-horizon + next-hop-self force it). Phase 2: you lift those two limits so spokes learn the *real* next hop and build direct tunnels. Phase 3 adds NHRP redirect/shortcut so the hub just points spokes at each other.  **What you should see:** Traceroute S1→S2: Phase 1 shows three hops (S1→hub→S2), Phase 2/3 shows two — the direct spoke-to-spoke path.

- **Phase 1:** default EIGRP behavior — verify hub-transit traceroute
- **Phase 2:** on hub: `no ip split-horizon eigrp 100` + `no ip next-hop-self eigrp 100` → direct spoke-to-spoke
- **Phase 3:** hub: `ip nhrp redirect` · spokes: `ip nhrp shortcut` → compare routing tables (`show ip route nhrp`)

## Break/fix drills

- Wrong NHRP network-id on one spoke → registration fails; read `show ip nhrp`
- Spoke behind NAT (double-NAT on R-INET) → observe NAT-T carrying the tunnel
- Remove `multicast dynamic` on hub → EIGRP hellos never reach spokes

## Stretch goals

- Run BGP over DMVPN instead of EIGRP
- Add a second hub for redundancy; compare NHS behavior

## Evidence to keep

`configs/` · `captures/` (NHRP registration/resolution, ESP-protected GRE) · `notes.md` (traceroute per phase + explanation of next-hop processing in each)

# Lab V1 — Site-to-Site IPsec (IKEv2), Two Ways

| | |
|---|---|
| Track | 03 · VPN |
| RAM | ~1.5 GB (3× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| R-A, R-B, R-INET | Cisco IOSv | 512 MB | branches + internet sim |

## Goal

Build the same branch-to-branch IPsec VPN twice: once with a classic **crypto map + interesting-traffic ACL**, once with a modern **VTI (tunnel interface)**. Verify SAs, watch IKEv2 negotiation and ESP on the wire, break the tunnel on purpose (proposal mismatch, wrong PSK, NAT between peers), and observe NAT-T.

## What it simulates

Two branch offices connected over an ISP: encrypted LAN-to-LAN traffic across untrusted transit. VTI is what you'd deploy today; crypto maps are what you'll still meet in legacy environments and exams.

## Technologies utilized

- IKEv2 proposal / policy / keyring / profile
- IPsec transform sets (`esp-gcm 256`), IPsec profile vs crypto map
- VTI (`tunnel mode ipsec ipv4` + `tunnel protection`)
- Interesting-traffic ACLs vs routing-driven tunnel selection
- NAT-T (ESP inside UDP/4500) when a NAT device sits between peers
- Wireshark: readable IKEv2 handshake vs unreadable ESP

## Topology

```
┌────────┐       ┌──────────┐       ┌────────┐
│  R-A   ├───────┤  R-INET  ├───────┤  R-B   │
│ (IOSv) │       │  (IOSv)  │       │ (IOSv) │
└────────┘       └──────────┘       └────────┘
         198.51.100.0/30    203.0.113.0/30
Lo0 10.1.1.1/24 (LAN A)             Lo0 10.2.2.1/24 (LAN B)

Overlay: R-A Tu0 172.16.12.1 ⇄ R-B Tu0 172.16.12.2
```
![Site-to-Site IPsec (IKEv2) — V1: R-A, R-INET, R-B](../../diagrams/v1-ipsec-ikev2.svg)

**Cabling / addressing:**

```
R-A    Gi0/0 ── R-INET Gi0/0    198.51.100.0/30   (R-A .2 / INET .1)
R-INET Gi0/1 ── R-B    Gi0/0    203.0.113.0/30    (INET .1 / R-B .2)
Loopbacks: R-A Lo0 10.1.1.1/24 · R-B Lo0 10.2.2.1/24
Overlay:  R-A Tu0 172.16.12.1/30  ⇄  R-B Tu0 172.16.12.2/30
```

## Desired results

- [ ] IKEv2 SA and IPsec SA up (`show crypto ikev2 sa`, `show crypto ipsec sa`)
- [ ] Loopback-to-loopback ping works through **both** the VTI and the crypto map
- [ ] Encrypt/decrypt counters increment on both peers (`show crypto ipsec sa`)
- [ ] Wireshark: IKEv2 negotiation readable (both phases), ESP unreadable — screenshots of both
- [ ] Break/fix documented: mismatched proposal → SA fails → fixed; wrong PSK → fails → fixed
- [ ] NAT on R-INET enabled → tunnel still up via **NAT-T**, ESP now inside UDP/4500 (seen in Wireshark)

## Build & configure

### Method A — VTI (build this first)
> **What's happening:** IKEv2 setup in four pieces: a PROPOSAL (encryption/integrity/group — the "what we can use"), a KEYRING (the PSK and who it belongs to), a PROFILE (ties identity+auth+keyring together), and the transform set for the actual ESP encryption. The tunnel interface then behaves like a normal router interface — the VPN is "just a link".  **What you should see:** `show crypto ikev2 sa` → state READY. `show crypto ipsec sa` → up, and after a ping the encrypt/decrypt counters grow. `ping 10.2.2.1` from R-A succeeds — that's the tunnel carrying traffic.

```
! R-A (mirror on R-B with its own addresses)
crypto ikev2 proposal PROP
 encryption aes-gcm-256
 prf sha384
 group 19
crypto ikev2 policy POL
 match fvrf any
 proposal PROP
crypto ikev2 keyring KEY
 peer R-B
  address 203.0.113.2
  pre-shared-key SuperSecret123
crypto ikev2 profile PROF
 match fvrf any
 match identity remote address 203.0.113.2 255.255.255.255
 authentication local pre-share
 authentication remote pre-share
 keyring local KEY
crypto ipsec transform-set TS esp-gcm 256
 mode tunnel
crypto ipsec profile IPSP
 set transform-set TS
 set ikev2-profile PROF
interface tunnel0
 ip address 172.16.12.1 255.255.255.252
 tunnel source gi0/0
 tunnel destination 203.0.113.2
 tunnel mode ipsec ipv4
 tunnel protection ipsec profile IPSP
ip route 10.2.2.0 255.255.255.0 tunnel0
ip route 203.0.113.0 255.255.255.252 198.51.100.1
```

### Method B — Crypto map (comparison)
> **What's happening:** The legacy way: an ACL lists "interesting traffic" (10.1.1.0 → 10.2.2.0) and the crypto map encrypts exactly that. No tunnel interface — the VPN lives inside the physical interface.  **What you should see:** Same `show crypto ipsec sa` proof, but note the difference: VTI = routes decide, crypto map = ACL decides. Break/fix each to feel the troubleshooting difference.

> **Before Method B, tear down Method A** or both will fight over the same traffic (the VTI's tunnel route and the crypto-map ACL both match LAN-to-LAN):
> ```
> no interface tunnel0
> no ip route 10.2.2.0 255.255.255.0 tunnel0
> clear crypto sa
> clear crypto ikev2 sa
> ```
> Rebuild Method A afterward if you want to compare them live.

```
crypto map CMAP 10 ipsec-isakmp
 set peer 203.0.113.2
 set transform-set TS
 match address 100
access-list 100 permit ip 10.1.1.0 0.0.0.255 10.2.2.0 0.0.0.255
interface gi0/0
 crypto map CMAP
```

### NAT on R-INET (for the NAT-T test)
> **What's happening:** A NAT device in the middle normally breaks ESP (it can't map the protocol), so IKE detects it and wraps ESP inside UDP 4500 — NAT Traversal.  **What you should see:** Wireshark shows ESP packets now inside **UDP port 4500** — that's NAT-T active.

```
interface gi0/0
 ip nat inside
interface gi0/1
 ip nat outside
access-list 10 permit any
ip nat inside source list 10 interface gi0/1 overload
```
(Adjust inside/outside to match which interfaces carry the VPN peers.)

### Optional weave-in — WireGuard equivalent

Build the same branch-to-branch overlay license-free on Linux (full instructions in Lab V3): put two Debian nodes where R-A/R-B sit, give them the `198.51.100.x` / `203.0.113.x` roles, create a `wg-quick` tunnel with `AllowedIPs = 10.x.0.0/24` on each side, enable `ip_forward`, and route the loopback LANs through it. Then compare in your notes: IKEv2/VTI vs WireGuard config size, handshake visibility, rekey behavior, NAT-T vs UDP-in-one-port, and multicast/routing-protocol support (VTI wins).

## Break/fix drills

- Change one side's proposal to `aes-cbc-128` → SA fails; read `show crypto ikev2 sa detail` and debug
- Change one PSK → notify/verify failure; fix
- Remove `tunnel protection` → traffic crosses in cleartext GRE; spot it in Wireshark

## Stretch goals

- Rebuild with **certificate** authentication instead of PSK (ties to your PKI knowledge)
- IKEv1 vs IKEv2 side-by-side config comparison sheet

## Evidence to keep

`configs/` · `captures/` (IKEv2 SA_INIT/AUTH exchange, ESP capture, NAT-T capture) · `notes.md` (VTI vs crypto map comparison table: ACL management, multicast support, troubleshooting)

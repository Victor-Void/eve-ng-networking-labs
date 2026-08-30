# Networking Labs — EVE-NG on VMware (32GB RAM)

Hands-on lab repo covering **Switching · Routing · VPNs · Palo Alto**.
Platform: EVE-NG Community Edition inside VMware Workstation on a 32GB Windows host.
Images are license-free in use (Cisco IOSv/IOSvL2, Palo Alto PA-VM eval, Debian, Kali, Splunk dev).

## Repo map

```
networking-labs/
├── README.md                        ← you are here (order, budget, progress)
├── 00-platform-setup/               ← build the EVE-NG VM + load images (do once)
├── 01-switching/
│   ├── lab-s1-campus-core/          ← VLANs, STP, EtherChannel, HSRP, OSPF
│   └── lab-s2-l2-attack-defense/    ← Kali attacks + port-security/snooping/DAI
├── 02-routing/
│   ├── lab-r1-multi-area-ospf/      ← 3-site WAN, LSA types, summarization
│   ├── lab-r2-redistribution/       ← EIGRP↔OSPF, tags, loop prevention
│   └── lab-r3-bgp-dual-homed/       ← eBGP/iBGP, local-pref, prepend
├── 03-vpn/
│   ├── lab-v1-ipsec-ikev2/          ← VTI vs crypto map, NAT-T
│   ├── lab-v2-dmvpn/                ← mGRE/NHRP phases 1→3
│   └── lab-v3-openvpn-wireguard/    ← remote access, PKI, comparison
├── 04-palo-alto/
│   ├── lab-p1-pavm-build/           ← zones, NAT, security policy
│   ├── lab-p2-appid-userid/         ← App-ID, User-ID, SSL decryption
│   ├── lab-p3-pa-vpns/              ← PA↔Cisco IPsec + GlobalProtect (+ WireGuard bonus)
│   └── lab-p4-splunk-capstone/      ← syslog → Splunk detection story
└── 05-attacks/
    ├── lab-a1-l2-attack-matrix/     ← rogue DHCP, ARP MITM, STP hijack, VLAN hop
    ├── lab-a2-l3-l4-attack-matrix/  ← recon, IP spoofing, floods + uRPF (WireGuard remote ops)
    └── lab-a3-l7-attack-matrix/     ← MITM proxy, DNS spoof, brute force + detection
```

## How to use a lab

1. Read the lab README top section: **Goal → What it simulates → Technologies → Topology → Desired results**
2. Build in EVE-NG, cabling **exactly** per the Cabling list
3. Configure per **Build & configure**
4. Tick every checkbox in **Desired results** — those are the definition of done
5. Do the **Break/fix** drills (this is where learning sticks)
6. Save evidence inside the lab folder: `configs/`, `captures/`, `notes.md`

## Suggested order (≈ 15 weeks part-time)

| Weeks | Lab | Track |
|---|---|---|
| 1–2 | S1 campus core + R1 multi-area OSPF | Switching + Routing |
| 3–4 | S2 L2 attack/defense + R2 redistribution | Switching + Routing |
| 5 | R3 BGP dual-homed | Routing |
| 6 | (buffer / review) | — |
| 7–8 | V1 IPsec + V2 DMVPN | VPN |
| 9 | V3 OpenVPN/WireGuard | VPN |
| 10–11 | P1 PA build + P2 App/User-ID | Palo Alto |
| 12 | P3 PA VPNs + P4 Splunk capstone | Palo Alto |
| 13 | A1 L2 attack matrix | Attacks |
| 14 | A2 L3/L4 attack matrix (WireGuard remote ops) | Attacks |
| 15 | A3 L7 attack matrix + detection | Attacks |

## Progress

- [ ] 00 — platform ready (EVE-NG up, images loaded, KVM verified)
- [ ] S1 — campus core
- [ ] S2 — L2 attack & defense
- [ ] R1 — multi-area OSPF
- [ ] R2 — EIGRP↔OSPF redistribution
- [ ] R3 — BGP dual-homed
- [ ] V1 — site-to-site IPsec
- [ ] V2 — DMVPN
- [ ] V3 — OpenVPN/WireGuard
- [ ] P1 — PA-VM build
- [ ] P2 — App-ID / User-ID / decryption
- [ ] P3 — PA VPNs
- [ ] P4 — Splunk capstone
- [ ] A1 — L2 attack matrix
- [ ] A2 — L3/L4 attack matrix
- [ ] A3 — L7 attack matrix + detection

## RAM budget (32GB host)

Windows + VMware ≈ 5GB → **EVE-NG VM: 24GB RAM, 8 vCPU, VT-x/EPT enabled**.
Keep running node RAM ≤ 18GB — the largest lab (P4) uses ~12GB. Stop labs you're not using.

| Lab | Approx node RAM |
|---|---|
| S1 | ~4 GB |
| S2 (S1 + Kali) | ~6 GB |
| R1 | ~2.5 GB |
| R2 / R3 | ~2 GB each |
| V1 / V2 | ~1.5–2 GB |
| V3 | ~4 GB |
| P1 / P2 / P3 | ~9–11 GB |
| P4 | ~12 GB |
| A1 | ~5.5 GB |
| A2 | ~7.5 GB |
| A3 | ~6 GB |

## Diagram legend (used in every lab README)

- **Node boxes:** `┌─┐` `│ │` `└─┘` — routers, switches, firewalls and hosts all use the same box
- **Links:** `───` trunk/routed · `═══` EtherChannel · `···` access
- **Stubs:** `┴` link lands on a box's **top** edge · `┬` link leaves a box's **bottom** edge · `├`/`┤` link enters/leaves the **side**
- **Shared L2 segments** (rails/clouds) are drawn as a wide box holding the nodes on that segment
- Diagrams are **orthogonal only** (no diagonals); every line is one cable, corners (`└ ┐ ┘ ┌`) are turns
- Every lab has a **Cabling** list with exact interfaces — cable exactly as listed

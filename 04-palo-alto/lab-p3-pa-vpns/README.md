# Lab P3 — Palo Alto VPNs: Site-to-Site + GlobalProtect

| | |
|---|---|
| Track | 04 · Palo Alto |
| RAM | ~9 GB (PA-VM 6G + 2× IOSv + Ubuntu) |
| Prereqs | Lab P1 fully working; IKEv2 concepts from Lab V1 |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| PA-VM | Palo Alto PA-VM | 6144 MB | from P1 |
| R-EXT, R-CISCO | Cisco IOSv | 512 MB | internet sim / IPsec peer |
| CLI | Linux (Ubuntu) | 1024 MB | GlobalProtect client (openconnect) |
| WG-GW (bonus) | Linux (Ubuntu) | 1024 MB | WireGuard variant — 2 NICs |

## Goal

Build a **multi-vendor site-to-site IPsec tunnel** (Palo Alto ↔ Cisco IOS, IKEv2) and a **GlobalProtect remote-access VPN** with split tunneling and HIP checks — then push both through NAT and break/fix the IKE negotiation.

## What it simulates

A hybrid enterprise: a branch running Cisco gear connects to a Palo-Alto-protected data center, while remote workers connect via GlobalProtect. Multi-vendor VPN troubleshooting is a daily reality in network security jobs.

## Technologies utilized

- PAN IKE Gateways (IKEv2) + IPsec Tunnels + tunnel interfaces + proxy IDs
- Cisco IKEv2 proposal/policy/keyring/profile + VTI (from Lab V1)
- Static routes / PBF steering traffic into tunnels
- GlobalProtect portal + gateway, local auth, agent config, split tunnel, HIP checks
- `openconnect --protocol=gp` as the free Linux GP client
- NAT-T through an intermediate NAT; `show vpn flow`, `show ike sa`, `show crypto ikev2 sa`

## Topology

```
            ┌────────────┐
    ┌───────┤   R-EXT    ├──────┘
    │       │   (IOSv)   │      │
    │       └────────────┘      │
    │ e1/1 untrust              │ Gi0/0
    │                           │
┌───┴──────┐                ┌───┴────────┐
│  PA-VM   │                │  R-CISCO   │
│ (PA-VM)  │                │   (IOSv)   │
└─────┬────┘                └────────────┘
      │                     Lo0 10.200.200.1/24 (its LAN)
      │ e1/2 · trust · 10.10.10.0/24
      │
 ┌────┴─────┐
 │   CLI    │
 │GP client │
 └──────────┘
```
![Editorial diagram](../../diagrams/p3-pa-vpns.png) — click to open the [standalone diagram](../../diagrams/p3-pa-vpns.html)


**Cabling / addressing:**

```
PA e1/1 ── R-EXT Gi0/0      198.51.100.0/30  (PA .2 / R-EXT .1)
R-EXT Gi0/1 ── R-CISCO Gi0/0 203.0.113.0/30  (R-EXT .1 / R-CISCO .2)
PA e1/2 ── CLI ens3          10.10.10.0/24   (PA .1 / CLI .50)
R-CISCO Lo0 10.200.200.1/24 — its "LAN"
```

## Desired results

- [ ] Site-to-site tunnel up: `show ike sa` + `show vpn flow` (PAN) and `show crypto ikev2 sa` (Cisco) agree
- [ ] Trust LAN (10.10.10.0/24) reaches 10.200.200.1 and vice versa
- [ ] Proxy-ID mismatch or DH-group mismatch created on purpose → failure read in **both** vendors' logs, then fixed
- [ ] GlobalProtect: CLI connects with `openconnect --protocol=gp`; split-tunnel routes installed; corporate targets reachable
- [ ] Full-tunnel vs split-tunnel behavior verified on the client route table
- [ ] HIP check based policy tested (e.g. require an antivirus field) and observed in gateway logs
- [ ] Both tunnel types verified through the NAT device (NAT-T, UDP/4500)

## Build & configure

### Site-to-site — PAN side (GUI)

- **Network → IKE Gateways:** name `GW-CISCO`, version IKEv2, peer 203.0.113.2, PSK, IKE crypto AES-256/SHA-384/DH19, local id 198.51.100.2
- **Network → IPsec Tunnels:** `TUN-CISCO`, gateway GW-CISCO, tunnel interface `tunnel.1` (VR default, zone `vpn`)
- **Proxy IDs:** local 10.10.10.0/24, remote 10.200.200.0/24
- Static route 10.200.200.0/24 → tunnel.1 · Security rule trust → vpn allow

### Site-to-site — Cisco side

```
crypto ikev2 proposal PROP
 encryption aes-gcm-256
 prf sha384
 group 19
crypto ikev2 policy POL
 proposal PROP
crypto ikev2 keyring KEY
 peer PAN
  address 198.51.100.2
  pre-shared-key SuperSecret123
crypto ikev2 profile PROF
 match identity remote address 198.51.100.2 255.255.255.255
 authentication local pre-share
 authentication remote pre-share
 keyring local KEY
crypto ipsec transform-set TS esp-gcm 256
crypto ipsec profile IPSP
 set transform-set TS
 set ikev2-profile PROF
interface tunnel1
 ip address 172.16.99.2 255.255.255.252
 tunnel source gi0/0
 tunnel destination 198.51.100.2
 tunnel protection ipsec profile IPSP
ip route 10.10.10.0 255.255.255.0 tunnel1
```

### GlobalProtect — PAN side (GUI)

- Device → Authentication Profile (local database) → user `gpuser`
- **Network → GlobalProtect → Gateway:** external interface e1/1, IP pool 10.99.0.0/24, split-tunnel include routes 10.10.10.0/24, optional HIP check object
- **Portal:** same external interface, auth profile from above, agent config referencing the gateway
- Client (CLI, free path):

```bash
sudo apt install -y openconnect
sudo openconnect --protocol=gp https://198.51.100.2
# login as gpuser → routes installed → ping 10.10.10.1
```

- Verify: `show global-protect-gateway current-user`; gateway/portal logs

### Bonus — WireGuard remote-access variant (weave-in from Lab V3)

Stand up a free, non-PAN remote-access path next to GlobalProtect and compare them honestly.

1. Add node **WG-GW** (Linux Ubuntu, 1GB): `ens3` → a new R-EXT Gi0/2 link (public 203.0.114.0/24, WG-GW `.10`, R-EXT `.1`), `ens4` → the trust L2 (`10.10.10.254/24`).
2. WireGuard server on WG-GW (full config from Lab V3): listen `51820`, tunnel `10.99.0.1/24`, `sysctl net.ipv4.ip_forward=1`.
3. Client on **CLI**: peer `Endpoint = 203.0.114.10:51820`, `AllowedIPs = 10.10.10.0/24` (split tunnel).
4. Test: `wg show`, then `ping 10.10.10.1` from CLI — traffic enters the trust segment via WG-GW.
5. Document the design trade-off: this path **bypasses PA policy** (no App-ID/threat inspection on WG traffic) — a real decision point in enterprises.
6. Comparison notes: GP agent + auth profiles + HIP checks vs WG native kernel + keypairs; split-tunnel control; handshake visibility (openconnect TLS vs silent UDP); config effort; per-user identity.

## Break/fix drills

- Change the DH group on one side only → IKE fails; find the reason in both logs
- Wrong proxy-ID on the PAN side (Cisco VTI needs none) → tunnel up but no traffic; explain proxy-ID vs VTI selectors
- Remove split-tunnel include routes → client gets full tunnel; notice the difference

## Stretch goals

- Certificate-based GlobalProtect auth + pre-logon
- Second IPsec tunnel + tunnel monitoring failover between them

## Evidence to keep

`configs/` (PAN export + Cisco startup-config) · `captures/` (IKE handshake, GP session) · `notes.md` (multi-vendor knob mapping table: proposal↔IKE crypto, transform-set↔IPsec crypto, proxy-ID vs VTI)

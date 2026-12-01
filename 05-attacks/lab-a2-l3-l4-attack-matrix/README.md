# Lab A2 — L3/L4 Attack Matrix (remote attacker via WireGuard)

| | |
|---|---|
| Track | 05 · Attacks |
| RAM | ~7.5 GB (3× IOSv + 4× Debian + Kali) |
| Prereqs | Lab V3 (WireGuard) helpful; V1 concepts optional |
| Attacker | Kali — **remote**, NAT'd "home" + WireGuard pivot to a staging VPS |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| R-INET, R-HOME, R-EDGE | Cisco IOSv | 512 MB | internet / home NAT / target edge |
| SRV-STAGE, SRV-WEB, SRV-DB, PC-ADMIN | Linux (Debian) | 1024 MB | WG VPS / targets (ens3) |
| KALI | Linux (Kali) | 2048 MB | attacker behind home NAT (eth0) |

## Goal

Operate like a real remote assessor: connect to the lab internet through a **WireGuard tunnel to a staging server**, run Layer-3/4 attacks (recon, IP spoofing, SYN/ICMP floods, fragmentation tricks, Land) against an edge router and its services — then apply the classic network defenses (uRPF/BCP38, ACLs, rate limiting, SYN cookies, exposure mapping).

## What it simulates

An internet-facing attack against a small data center edge. You play both sides: the attacker working from a NAT'd home connection pivoting through a rented VPS (the standard operator pattern), and the defender hardening the edge router and servers.

## Technologies utilized

- **WireGuard** remote operations (NAT traversal, AllowedIPs routing, pivoting)
- nmap: host discovery, SYN/version/OS scans, fragmentation (`-f`), decoys
- scapy: IP spoofing, Land, crafted fragments
- hping3: SYN floods, ICMP floods
- Defenses: uRPF (`ip verify unicast source reachable-via rx`) / BCP38, extended ACLs, CAR rate limiting, `tcp_syncookies`, DNAT exposure mapping
- Logging: `show ip nat translations`, interface drop counters, nginx logs

## Topology

```
"wan" L2 · 203.0.114.0/24 (shared segment)
┌──────────────────────────────────────────────────────────────────┐
│┌────────────┐  ┌────────────────┐  ┌────────────┐  ┌────────────┐│
││R-INET · .1 │  │SRV-STAGE · .10 │  │R-HOME · .66│  │R-EDGE · .2 ││
│└────────────┘  └────────────────┘  └────────────┘  └────────────┘│
└──────────────────────────────────────────┬───────────────┬───────┘
R-INET Lo0 8.8.8.8 = attack target         │               │
                                           │               │
                                           │               │
                                           │               │
                               ┌───────────┴────────────┐  │
                               │KALI · .66 (behind NAT) │  │
                               └────────────────────────┘  │
                                             ┌─────────────┴────────────┐
                                             │ SRV-WEB .10 · SRV-DB .20 │
                                             │       PC-ADMIN .50       │
                                             └──────────────────────────┘
KALI → WireGuard → SRV-STAGE (.10) · WG server = 10.99.0.1
```
![L3/L4 Attack Matrix — A2: R-INET, SRV-STAGE, R-HOME, R-EDGE, KALI, SRV-WEB, SRV-DB, PC-ADMIN](../../diagrams/a2-l3-l4-attack-matrix.svg)

**Cabling / addressing:**

```
wan L2 (one EVE network): R-INET Gi0/1 (.1) · R-EDGE Gi0/0 (.2) ·
                          SRV-STAGE ens3 (.10) · R-HOME Gi0/0 (.66)
upstream L2: R-INET Gi0/0 (nothing attached — Lo0 8.8.8.8/32 is the target)
home L2:     R-HOME Gi0/1 (.1) · KALI eth0 (.66)   ← KALI is behind NAT
inside L2:   R-EDGE Gi0/1 (.1) · SRV-WEB ens3 (.10, nginx :80 + ssh :22) ·
             SRV-DB ens3 (.20, ssh only) · PC-ADMIN ens3 (.50)
```

## Desired results

- [ ] WireGuard tunnel KALI↔STAGE up (`wg show`); KALI's direct attacks appear as 203.0.114.66 (home NAT), pivoted attacks as 203.0.114.10 (STAGE) — visible in `show ip nat translations`
- [ ] Recon map documented: only :80 and :22 forwarded on the edge; SRV-DB unreachable from the internet
- [ ] Spoofed SYN (src 8.8.8.8) shows in nginx logs **before** uRPF; dropped with rising drop counters **after**
- [ ] SYN flood degrades the service; SYN cookies + CAR rate limit keep `curl` working
- [ ] Land / teardrop / oversized pings handled by modern stacks — explained in notes
- [ ] Exposure memo: NAT rules + ACLs that define exactly what the internet can reach

## Step-by-step procedure

### Step 1 — Build and base-configure
> **What's happening:** You're building the victim network AND the attacker's home network on the same lab: KALI sits behind its own NAT (R-HOME) — just like a real home user.  **What you should see:** KALI can reach the internet sim (`ping 8.8.8.8`); R-EDGE serves the DNAT'd services.

1. New lab `A2-L3L4-Matrix`. Nodes: R-INET/R-HOME/R-EDGE (IOSv 512MB), SRV-STAGE/SRV-WEB/SRV-DB/PC-ADMIN (Debian 1GB), KALI (2GB).
2. Cable per the list; start everything.
3. R-EDGE — NAT + DNAT exposure:
```
interface gi0/0
 ip address 203.0.114.2 255.255.255.0
 ip nat outside
interface gi0/1
 ip address 10.40.0.1 255.255.255.0
 ip nat inside
ip nat inside source list 10 interface gi0/0 overload
access-list 10 permit 10.40.0.0 0.0.0.255
ip nat inside source static tcp 10.40.0.10 80 203.0.114.2 80
ip nat inside source static tcp 10.40.0.10 22 203.0.114.2 22
ip route 0.0.0.0 0.0.0.0 203.0.114.1
```
4. R-HOME — the attacker's home NAT:
```
interface gi0/0
 ip address 203.0.114.66 255.255.255.0
 ip nat outside
interface gi0/1
 ip address 192.168.99.1 255.255.255.0
 ip nat inside
ip nat inside source list 10 interface gi0/0 overload
access-list 10 permit 192.168.99.0 0.0.0.255
ip route 0.0.0.0 0.0.0.0 203.0.114.1
```
5. R-INET — the internet:
```
interface gi0/0
 ip address 100.64.0.1 255.255.255.252    ! upstream (empty)
interface gi0/1
 ip address 203.0.114.1 255.255.255.0
interface loopback0
 ip address 8.8.8.8 255.255.255.255
```
6. Hosts: SRV-WEB `10.40.0.10/24` (+ nginx + openssh), SRV-DB `10.40.0.20/24` (+ openssh only), PC-ADMIN `10.40.0.50/24`, SRV-STAGE `203.0.114.10/24` gw `.1`, KALI `192.168.99.66/24` gw `192.168.99.1`.
✅ Checkpoint: PC-ADMIN → `curl 203.0.114.2` hits nginx (DNAT works); KALI → `ping 8.8.8.8` (home NAT works).

### Step 2 — WireGuard remote operations (the weave-in)
> **What's happening:** The operator pattern: KALI tunnels to a VPS (SRV-STAGE) and attacks FROM there, so targets see the VPS's address, not the attacker's. AllowedIPs on the client tells the kernel which networks go through the tunnel.  **What you should see:** `wg show` shows the handshake; `show ip nat translations` on R-HOME proves KALI's traffic exits via NAT; attacks launched from STAGE appear as 203.0.114.10.

On SRV-STAGE (the "VPS"):
```bash
sudo apt install -y wireguard
wg genkey | tee server.key | wg pubkey > server.pub
```
`/etc/wireguard/wg0.conf`:
```
[Interface]
Address = 10.99.0.1/24
ListenPort = 51820
PrivateKey = <server.key>

[Peer]
PublicKey = <kali public key>
AllowedIPs = 10.99.0.2/32
```
```bash
sudo sysctl -w net.ipv4.ip_forward=1
sudo wg-quick up wg0
```
On KALI (peer): keys + `wg0.conf`:
```
[Interface]
Address = 10.99.0.2/24
PrivateKey = <kali.key>

[Peer]
PublicKey = <server.pub>
Endpoint = 203.0.114.10:51820
AllowedIPs = 10.99.0.0/24, 203.0.114.0/24
PersistentKeepalive = 25
```
```bash
sudo wg-quick up wg0 && sudo wg show
```
✅ Handshake counted. Note the **NAT traversal**: the tunnel crosses R-HOME's NAT without port forwarding (UDP keepalives pin the mapping).

### Step 3 — Recon
> **What's happening:** Discovery phase: find what's reachable, what ports are open, what's hidden. The private scan fails because RFC1918 space isn't routable from the internet side.  **What you should see:** Only :80 and :22 on 203.0.114.2 answer; `nmap 10.40.0.20` times out — that's your exposure map.

```bash
# KALI — direct (exits via home NAT, 203.0.114.66)
nmap -Pn -sS -sV -p 80,22,443,3389 203.0.114.2
nmap -O 203.0.114.2
nmap -sS 10.40.0.20              # private target → unroutable (good)
```
```bash
# KALI — pivoted (exits via STAGE, 203.0.114.10)
ssh user@10.99.0.1               # hop onto the VPS
nmap -Pn -sS -p 80,22 203.0.114.2
```
✅ On R-EDGE: `show ip nat translations` distinguishes `.66` (direct) vs `.10` (pivoted) sources. Document: only :80/:22 exposed; DB invisible.

### Step 4 — IP spoofing → uRPF (BCP38)
> **What's happening:** A crafted packet with a fake source address proves nobody validates sources (spoofed SYN shows up as "8.8.8.8" in nginx logs). uRPF on the ISP edge drops packets whose source isn't reachable back via that interface — BCP38 in one command.  **What you should see:** Before: nginx logs show a request from 8.8.8.8. After: `show ip interface gi0/1 | include verify` shows drops and the log stays clean.

1. Pivot to STAGE (`ssh 10.99.0.1`), then spoof **before** any defense:
```python
# scapy on STAGE
from scapy.all import send
send(IP(src="8.8.8.8", dst="203.0.114.2")/TCP(dport=80, flags="S"))
```
2. On SRV-WEB: `sudo tail /var/log/nginx/access.log` → a request from **8.8.8.8** (or at least the SYN logged) — spoofing "works".
3. Prove the asymmetry: a spoofed SYN gets a SYN/ACK to nowhere — no handshake is possible with spoofed TCP (why spoofed TCP DoS ≠ spoofed login).
4. Defend on R-INET (the provider edge — BCP38 source validation):
```
interface gi0/1
 ip verify unicast source reachable-via rx
```
5. Repeat the spoofed send.
✅ `show ip interface gi0/1 | include verify` shows drops; nginx logs stay clean.

### Step 5 — Floods → SYN cookies + rate limiting
> **What's happening:** SYN flood fills the server's connection backlog so legit clients starve. SYN cookies (default on Linux) + CAR rate-limiting on the router keep the queue survivable.  **What you should see:** Before: `curl` from PC-ADMIN stalls. After: `show interfaces gi0/0 rate-limit` shows drops and curl completes.

1. From STAGE: `sudo hping3 -S --flood -p 80 203.0.114.2`
2. From PC-ADMIN: `curl -m 3 203.0.114.2` → stalls. On SRV-WEB: `netstat -s | grep -i listen` (SYN backlog overflow; `sysctl net.ipv4.tcp_syncookies` = 1).
3. Mitigate on R-EDGE (CAR on the inside→outside direction for TCP/80 SYNs):
```
access-list 150 permit tcp any host 203.0.114.2 eq 80
interface gi0/0
 rate-limit input access-group 150 64000 8000 16000 conform-action transmit exceed-action drop
```
4. Repeat the flood → `show interfaces gi0/0 rate-limit` shows drops; `curl` keeps working.
✅ Document: SYN cookies (default) + CAR + nginx `worker_connections` limits as the layered defense.

### Step 6 — Odd & legacy L3/L4 attacks
> **What's happening:** Land, teardrop, oversized pings — classics that modern stacks just drop or reassemble. The point is seeing WHY they're dead (kernel hardening, reassembly) rather than assuming they still work.  **What you should see:** Nothing breaks; Wireshark shows the malformed/oversized packets being discarded. Document each one.

```python
# scapy on STAGE — Land (src=dst, sport=dport)
send(IP(src="203.0.114.2", dst="203.0.114.2")/TCP(sport=80, dport=80, flags="S"))
# teardrop-style overlapping fragments
send(IP(src="10.9.9.9", dst="203.0.114.2", frag=0, flags="MF")/b"AAAA")
send(IP(src="10.9.9.9", dst="203.0.114.2", frag=1)/b"BBBB")
```
```bash
# oversized/fragmented ping + fast ICMP
ping -s 60000 203.0.114.2
hping3 --icmp --flood 203.0.114.2
```
✅ All survive — modern kernels/routers drop or reassemble correctly. Inspect each in Wireshark (fragment offsets, MF flag, identical src/dst) and write why each is dead in 2026 (and what replaced the risk).

### Step 7 — Defender wrap-up
> **What's happening:** The blue-team pass: tighten exposure, add logging, and write the memo describing exactly what the internet can reach and why.  **What you should see:** `show access-lists` shows hits on your DB restriction; the exposure memo is complete and defensible.

- Tighten exposure: remove any DNAT you don't need; ACL inside→DB (`access-list 120 permit tcp host 10.40.0.50 host 10.40.0.20 eq 22` + deny ip any host 10.40.0.20 on Gi0/1 in).
- `logging buffered 64000 debugging` — watch spoof drops and rate-limit hits.
- Write the exposure memo: what the internet can reach, through which NAT rule, with which log evidence.

## Break/fix drills

- Remove the `:22` DNAT → pivot path dies; find why with `nmap` and NAT table
- uRPF in `any` (loose) vs `rx` (strict) mode — when does loose make sense (asymmetric upstreams)?
- CAR threshold too low → your own curls get dropped; tune burst values

## Stretch goals

- nmap decoy scans (`-D`) — then detect them in logging
- WireGuard vs IPsec: rebuild the KALI↔STAGE tunnel with strongswan and compare (ties to Lab V1)
- Add Splunk (Lab P4 pattern) and alert on uRPF drop counters

## Evidence to keep

`captures/` (spoofed SYN pre/post uRPF, flood vs rate-limit) · `configs/` (R-EDGE + R-INET) · `notes.md` (recon map, exposure memo, NAT-source attribution table .66 vs .10)

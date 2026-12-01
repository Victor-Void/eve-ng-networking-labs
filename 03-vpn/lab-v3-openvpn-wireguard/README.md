# Lab V3 — Remote-Access VPN: OpenVPN + WireGuard

| | |
|---|---|
| Track | 03 · VPN |
| RAM | ~4 GB (2× Debian + 1× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`) |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| SRV | Linux (Debian) | 2048 MB | VPN server — 2 NICs |
| CLI | Linux (Debian) | 1024 MB | remote-worker client |
| R-INET | Cisco IOSv | 512 MB | routes inet/corp, Lo0 = target |

## Goal

Build remote-access VPNs yourself on Linux — OpenVPN with your own PKI (certificate-based) and WireGuard (key-based) — configure split vs full tunnel, inspect both handshakes in Wireshark, and compare them. Later, Lab P3 recreates the same use case on Palo Alto GlobalProtect for comparison.

## What it simulates

A remote worker connecting over the Internet into the corporate LAN. You control the VPN server, the certificates/keys, the routing pushed to the client, and the NAT — the full remote-access stack without vendor magic.

## Technologies utilized

- OpenVPN: tun device, server config, pushed routes, tls-auth
- easy-rsa: CA, server/client certificates, DH params — direct application of your PKI knowledge
- WireGuard: keypairs, `wg0.conf`, AllowedIPs semantics, PersistentKeepalive
- Linux routing: `net.ipv4.ip_forward`, iptables MASQUERADE
- Wireshark: TLS handshake (OpenVPN) vs silent UDP Noise handshake (WireGuard)

## Topology

```
┌──────────────┐      ┌────────────┐     ┌────────────┐
│     SRV      ├──────┤   R-INET   ├─────┤    CLI     │
│  VPN server  │      │   (IOSv)   │     │remote user │
└──────────────┘      └────────────┘     └────────────┘
ens4 · 203.0.113.10   Gi0/0 · 203.0.113.1 ens3 · 203.0.113.20
ens3 · 10.20.0.254    Gi0/1 · 10.20.0.1
"corp" L2 · 10.20.0.0/24 (SRV ens3 ↔ R-INET Gi0/1)
                      Lo0 10.20.1.1/24 = corporate target
```
![OpenVPN & WireGuard Remote Access — V3: SRV, R-INET, CLI](../../diagrams/v3-openvpn-wireguard.svg)

**Cabling:**

```
SRV ens4 ── R-INET Gi0/0 ── CLI ens3   (single L2 network "inet")
SRV ens3 ── R-INET Gi0/1              (L2 network "corp")
R-INET: Lo0 10.20.1.1/24 as an extra corporate target behind it
```

## Desired results

- [ ] OpenVPN client connects; server shows the client in `openvpn-status.log`
- [ ] CLI reaches `10.20.0.254` (SRV corp iface) and `10.20.1.1` (R-INET Lo0) through the tunnel
- [ ] Split vs full tunnel behavior verified (`ip route` on client in both modes)
- [ ] WireGuard peer handshake visible (`wg show`), same reachability test passes
- [ ] Wireshark on "inet": OpenVPN TLS handshake readable, WireGuard handshake is opaque UDP — screenshots of both
- [ ] Server hardened: TLS 1.3 ciphers only (OpenVPN), forwarding + NAT verified, no unwanted default routes leaked

## Build & configure

### OpenVPN — server (SRV)
> **What's happening:** You're building your own small PKI: a CA, then a server certificate signed by it (plus a client cert later). `easyrsa gen-dh` creates the Diffie-Hellman params for key exchange. The server.conf turns the machine into a VPN endpoint: pushes the corporate route to clients, uses TLS-auth as an extra handshake key.  **What you should see:** `systemctl status openvpn-server@server` active; `tail /var/log/openvpn-status.log` shows the connected client list once Step 2's client connects.

```bash
sudo apt update && sudo apt install -y openvpn easy-rsa
make-cadir ~/easy-rsa && cd ~/easy-rsa
./easyrsa init-pki
./easyrsa build-ca nopass
./easyrsa gen-req server nopass && ./easyrsa sign-req server server
./easyrsa gen-req client1 nopass && ./easyrsa sign-req client client1
./easyrsa gen-dh
openvpn --genkey secret /etc/openvpn/tls-auth.key
```

`/etc/openvpn/server/server.conf`:

```
port 1194
proto udp
dev tun
ca /root/easy-rsa/pki/ca.crt
cert /root/easy-rsa/pki/issued/server.crt
key /root/easy-rsa/pki/private/server.key
dh /root/easy-rsa/pki/dh.pem
tls-auth /etc/openvpn/tls-auth.key 0
server 10.8.0.0 255.255.255.0
push "route 10.20.0.0 255.255.255.0"
push "route 10.20.1.0 255.255.255.0"
keepalive 10 60
cipher AES-256-GCM
user nobody
group nogroup
persist-key
persist-tun
status /var/log/openvpn-status.log
log-append /var/log/openvpn.log
verb 3
```

```bash
sudo sysctl -w net.ipv4.ip_forward=1      # persist in /etc/sysctl.conf
sudo iptables -t nat -A POSTROUTING -s 10.8.0.0/24 -o ens3 -j MASQUERADE
sudo systemctl enable --now openvpn-server@server
```

### OpenVPN — client (CLI)
> **What's happening:** The client only needs the four files (CA, cert, key, tls-auth key) and a `remote` line pointing at the server — it authenticates itself with its certificate.  **What you should see:** `ip addr` shows a new `tun0` interface with 10.8.0.x; `ping 10.20.0.254` and `10.20.1.1` work — those routes were pushed by the server.

Copy `ca.crt`, `client1.crt`, `client1.key`, `tls-auth.key` (WinSCP), then:

```
client
dev tun
proto udp
remote 203.0.113.10 1194
ca ca.crt
cert client1.crt
key client1.key
tls-auth tls-auth.key 1
cipher AES-256-GCM
verb 3
```

```bash
sudo openvpn --config client1.ovpn
```

### WireGuard — server (SRV)
> **What's happening:** WireGuard's model is different: each peer gets a public/private keypair, and the config lists exactly which IPs each peer may use (`AllowedIPs`) — no handshake negotiation, just static keys. `PostUp` runs the NAT rule when the interface comes up.  **What you should see:** `wg show` lists the peer and — after the client connects — a `latest handshake` timestamp and transfer counters.

```bash
sudo apt install -y wireguard
wg genkey | tee server.key | wg pubkey > server.pub
```

`/etc/wireguard/wg0.conf`:

```
[Interface]
Address = 10.9.0.1/24
ListenPort = 51820
PrivateKey = <contents of server.key>
PostUp = iptables -t nat -A POSTROUTING -s 10.9.0.0/24 -o ens3 -j MASQUERADE

[Peer]
PublicKey = <client public key>
AllowedIPs = 10.9.0.2/32
```

```bash
sudo wg-quick up wg0 && sudo wg show
```

Client mirrors it: Address `10.9.0.2/24`, peer = server public key, endpoint `203.0.113.10:51820`, `AllowedIPs = 10.9.0.0/24, 10.20.0.0/23`, `PersistentKeepalive = 25`.

### Tunnel mode tests

- **Split tunnel** (default config): client routes only 10.20.x — Internet traffic untouched
- **Full tunnel:** push/allow `0.0.0.0/0` → all client traffic rides the VPN; observe the route table change and the NAT on SRV

## Break/fix drills

- Expire/replace the CA → OpenVPN client fails cert validation; regenerate and recover
- Wrong AllowedIPs on WireGuard → traffic blackholed; reason it out
- Remove `ip_forward` on SRV → tunnel up but no LAN access; classic

## Stretch goals

- TLS 1.3-only cipher config for OpenVPN; audit with `nmap --script ssl-enum-ciphers`
- Second client + client-to-client isolation policy

## Evidence to keep

`configs/` (server/client configs, certs fingerprint) · `captures/` (OpenVPN TLS handshake, WireGuard handshake) · `notes.md` (OpenVPN vs WireGuard comparison table)

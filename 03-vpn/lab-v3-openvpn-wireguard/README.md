# Lab V3 — Remote-Access VPN: OpenVPN + WireGuard

| | |
|---|---|
| Track | 03 · VPN |
| RAM | ~4 GB (2× Ubuntu + 1× IOSv) |
| Prereqs | Platform ready (`00-platform-setup`) |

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
┌──────────────┐            ┌──────────────┐            ┌──────────────┐
│     SRV      │            │    R-INET    │            │     CLI      │
│  Ubuntu 2GB  │            │    IOSv      │            │  Ubuntu 1GB  │
│  VPN server  │            │              │            │ remote user  │
└──┬──────┬────┘            └──┬──────┬────┘            └──────┬───────┘
 ens4    ens3                Gi0/1  Gi0/0                    ens3
   │       │                  │      │                        │
   │       └──────────────────┘      │                        │
   │        "corp" rail · 10.20.0.0/24                        │
   │        (SRV ens3 .254 ↔ R-INET Gi0/1 .1)                 │
   │                                                          │
   └──────────────────────────────┴───────────────────────────┘
        "inet" rail · 203.0.113.0/24
        (SRV ens4 .10 · R-INET Gi0/0 .1 · CLI .20)
        R-INET Lo0 10.20.1.1/24 = extra corporate target
```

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

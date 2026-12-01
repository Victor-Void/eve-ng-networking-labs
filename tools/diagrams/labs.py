"""Topology facts for all 15 labs — the single source of truth for the diagrams.

Every entry mirrors the lab README's *Cabling / addressing* block: same node
names, same interfaces, same subnets. If a README changes, change it here and
rerun build.py; the SVGs in eve-ng-networking-labs/diagrams and
eve-ng-networking-portfolio/assets/topology are generated, never hand-edited.
"""

from __future__ import annotations

from render import Lab, Link, Node, Row

DATA, TUN, ATK, BUNDLE = "solid", "dashed", "attack", "bundle"

LABS: list[Lab] = [
    # ---------------------------------------------------------------- S1
    Lab(
        id="s1-campus-core",
        uniform=True,
        code="EVE-NG LAB · SWITCHING · S1",
        title="Campus Core — S1",
        subtitle="Two-tier campus · LACP core bundle · STP roots · HSRP gateway · OSPF between cores",
        nodes=[
            Node("core1", "CORE1", "switch", ["IOSvL2", "STP root · HSRP active"]),
            Node("core2", "CORE2", "switch", ["IOSvL2", "STP secondary · HSRP standby"]),
            Node("acc1", "ACC1", "switch", ["IOSvL2", "access VLAN 10 · 20 hosts"]),
            Node("acc2", "ACC2", "switch", ["IOSvL2", "spare ports"]),
            Node("pc1", "PC1", "host", ["Debian · 10.10.10.50"]),
            Node("kali", "KALI", "attacker", ["Kali · 10.10.10.66"], ghost=True),
        ],
        rows=[
            Row(["core1", "core2"], band="CORE TIER", gap=260),
            Row(["acc1", "acc2"], band="ACCESS TIER", gap=260),
            Row(["pc1", "kali"], band="VLAN 10 · 10.10.10.0/24", gap=44, center_on="acc1", dx=6),
        ],
        links=[
            Link("core1", "core2", "Po1 · LACP 2×1G", style=BUNDLE, a_side="e", b_side="w"),
            Link("core1", "acc1", "Gi0/2", a_side="s", b_side="n", a_t=0.30, b_t=0.30),
            Link("core2", "acc2", "Gi0/2", a_side="s", b_side="n", a_t=0.70, b_t=0.70),
            Link("core1", "acc2", "Gi0/3", a_side="s", b_side="n", a_t=0.72, b_t=0.30, channel=-16),
            Link("core2", "acc1", "Gi0/3", a_side="s", b_side="n", a_t=0.28, b_t=0.70, channel=16),
            Link("acc1", "pc1", "Gi0/2 · VLAN 10", a_side="s", b_side="n", a_t=0.50),
            Link("acc1", "kali", "Gi0/3 · Lab S2", a_side="s", b_side="n", a_t=0.80, style=TUN),
        ],
        legend=[(DATA, "802.1Q TRUNK"), (BUNDLE, "ETHERCHANNEL"), (TUN, "ADDED IN LAB S2")],
    ),
    # ---------------------------------------------------------------- S2
    Lab(
        id="s2-l2-attack-defense",
        uniform=True,
        code="EVE-NG LAB · SWITCHING · S2",
        title="L2 Attack & Defense — S2",
        subtitle="One Kali access port, four attacks — then port-security, DHCP snooping and DAI prove them dead",
        nodes=[
            Node("acc1", "ACC1", "switch", ["IOSvL2", "port-security · snooping · DAI"]),
            Node("pc1", "PC1", "host", ["Debian · 10.10.10.50", "victim / gateway user"]),
            Node("kali", "KALI", "attacker", ["Kali · 10.10.10.66", "attacker access port"]),
        ],
        rows=[
            Row(["acc1"], band="ACCESS TIER"),
            Row(["pc1", "kali"], band="VLAN 10 · 10.10.10.0/24", gap=60, center_on="acc1"),
        ],
        links=[
            Link("acc1", "pc1", "Gi0/2 · victim", a_side="s", b_side="n", a_t=0.50),
            Link("acc1", "kali", "Gi0/3 · attacker", a_side="s", b_side="n", a_t=0.68),
        ],
        legend=[(DATA, "ACCESS PORT"), (ATK, "ATTACK SOURCE")],
    ),
    # ---------------------------------------------------------------- R1
    Lab(
        id="r1-multi-area-ospf",
        code="EVE-NG LAB · ROUTING · R1",
        title="Multi-Area OSPF WAN — R1",
        subtitle="Three sites on a transit WAN · areas 0/1/2 · LSA types · summarisation · MD5 auth",
        nodes=[
            Node("wan", "WAN", "router", ["ABR", "3 × /30 transit"]),
            Node("br1", "R-BR1", "router", ["Lo0 10.1.1.1", "area 1"]),
            Node("hq", "R-HQ", "router", ["area 0", "ABR → SW-HQ"]),
            Node("br2", "R-BR2", "router", ["Lo0 10.2.2.1", "area 2"]),
            Node("sw", "SW-HQ", "switch", ["IOSvL2", "SVIs = host VLANs"]),
        ],
        rows=[
            Row(["wan"], band="TRANSIT"),
            Row(["br1", "hq", "br2"], band="OSPF AREAS", gap=44),
            Row(["sw"], band="SITE HQ", center_on="hq"),
        ],
        links=[
            Link("wan", "br1", "10.0.0.4/30", a_side="s", b_side="n", a_t=0.22),
            Link("wan", "hq", "10.0.0.0/30", a_side="s", b_side="n"),
            Link("wan", "br2", "10.0.0.8/30", a_side="s", b_side="n", a_t=0.78),
            Link("hq", "sw", "Gi0/1 · trunk dot1q 10/20/30", a_side="s", b_side="n"),
        ],
        legend=[(DATA, "OSPF-ENABLED LINK")],
    ),
    # ---------------------------------------------------------------- R2
    Lab(
        id="r2-redistribution",
        uniform=True,
        code="EVE-NG LAB · ROUTING · R2",
        title="EIGRP ↔ OSPF Redistribution — R2",
        subtitle="Two domains, two boundaries · route tags stop the feedback loop — loop created, then killed",
        nodes=[
            Node("e1", "R-E1", "router", ["Lo0 10.1.1.1", "AS 100 · boundary"]),
            Node("e2", "R-E2", "router", ["Lo0 10.1.2.1", "AS 100 · boundary"]),
            Node("o1", "R-O1", "router", ["Lo0 10.2.1.1", "OSPF 1"]),
            Node("o2", "R-O2", "router", ["Lo0 10.2.2.1", "OSPF 1"]),
        ],
        rows=[
            Row(["e1", "e2"], band="EIGRP AS 100", gap=300),
            Row(["o1", "o2"], band="OSPF PROCESS 1", gap=300),
        ],
        links=[
            Link("e1", "e2", "10.0.12.0/30", a_side="e", b_side="w"),
            Link("e1", "o1", "10.0.13.0/30", a_side="s", b_side="n", a_t=0.30, b_t=0.30, style=TUN),
            Link("e2", "o2", "10.0.24.0/30", a_side="s", b_side="n", a_t=0.70, b_t=0.70, style=TUN),
            Link("o1", "o2", "10.0.23.0/30", a_side="e", b_side="w"),
        ],
        legend=[(DATA, "INTERNAL LINK"), (TUN, "REDISTRIBUTION BOUNDARY")],
    ),
    # ---------------------------------------------------------------- R3
    Lab(
        id="r3-bgp-dual-homed",
        uniform=True,
        code="EVE-NG LAB · ROUTING · R3",
        title="Dual-Homed BGP — R3",
        subtitle="Two ISPs, two eBGP sessions, one iBGP pair · local-pref, AS-path prepend, clean failover",
        nodes=[
            Node("isp1", "ISP1", "router", ["AS65001 · 1.1.1.1", "203.0.113.0/24"]),
            Node("isp2", "ISP2", "router", ["AS65002 · 2.2.2.2", "198.51.100.0/24"]),
            Node("ent1", "ENT1", "router", ["AS65000 · 3.3.3.3"]),
            Node("ent2", "ENT2", "router", ["AS65000 · 4.4.4.4"]),
        ],
        rows=[
            Row(["isp1", "isp2"], band="TRANSIT PROVIDERS", gap=300),
            Row(["ent1", "ent2"], band="ENTERPRISE AS 65000", gap=300),
        ],
        links=[
            Link("isp1", "isp2", "10.0.12.0/30", a_side="e", b_side="w"),
            Link("isp1", "ent1", "10.0.13.0/30 · eBGP", a_side="s", b_side="n", a_t=0.30, b_t=0.30),
            Link("isp2", "ent2", "10.0.24.0/30 · eBGP", a_side="s", b_side="n", a_t=0.70, b_t=0.70),
            Link("ent1", "ent2", "10.0.34.0/30 · iBGP", a_side="e", b_side="w"),
        ],
        legend=[(DATA, "eBGP / iBGP SESSION")],
    ),
    # ---------------------------------------------------------------- V1
    Lab(
        id="v1-ipsec-ikev2",
        code="EVE-NG LAB · VPN · V1",
        title="Site-to-Site IPsec (IKEv2) — V1",
        subtitle="VTI versus crypto map over one internet router · IKEv2 · NAT-T seen in Wireshark",
        nodes=[
            Node("ra", "R-A", "router", ["IOSv · 198.51.100.2", "Lo0 10.1.1.1/24"]),
            Node("inet", "R-INET", "router", ["IOSv · transit", "198.51.100.1 · 203.0.113.1"]),
            Node("rb", "R-B", "router", ["IOSv · 203.0.113.2", "Lo0 10.2.2.1/24"]),
        ],
        rows=[Row(["ra", "inet", "rb"], band="UNDERLAY · PUBLIC TRANSPORT", gap=210)],
        links=[
            Link("ra", "inet", "198.51.100.0/30", a_side="e", b_side="w"),
            Link("inet", "rb", "203.0.113.0/30", a_side="e", b_side="w"),
            Link("ra", "rb", "Tu0 · 172.16.12.0/30 · ESP", a_side="s", b_side="s", channel=74, style=TUN),
        ],
        legend=[(DATA, "PHYSICAL / UNDERLAY"), (TUN, "IPSEC TUNNEL")],
    ),
    # ---------------------------------------------------------------- V2
    Lab(
        id="v2-dmvpn",
        code="EVE-NG LAB · VPN · V2",
        title="DMVPN Hub-and-Spoke — V2",
        subtitle="mGRE + NHRP + EIGRP 100 · phase 1 via the hub, phases 2–3 shortcut spoke-to-spoke",
        nodes=[
            Node("inet", "R-INET", "router", ["Gi0/0 198.51.100.1/30", "Gi0/1 203.0.113.1/30", "Gi0/2 203.0.114.1/30"]),
            Node("hub", "R-HUB", "router", ["Tu0 172.16.0.1 · NHS · phase 1", "Lo0 10.0.0.1/24"]),
            Node("s1", "R-S1", "router", ["Tu0 172.16.0.2", "Lo0 10.1.1.1/24"]),
            Node("s2", "R-S2", "router", ["Tu0 172.16.0.3", "Lo0 10.2.2.1/24"]),
        ],
        rows=[
            Row(["inet"], band="UNDERLAY · PHYSICAL TRANSPORT"),
            Row(["s1", "hub", "s2"], band="OVERLAY · mGRE + NHRP · EIGRP 100", gap=140),
        ],
        links=[
            Link("inet", "hub", "", a_side="s", b_side="n"),
            Link("inet", "s1", "", a_side="s", b_side="n", a_t=0.2),
            Link("inet", "s2", "", a_side="s", b_side="n", a_t=0.8),
            Link("hub", "s1", "", a_side="w", b_side="e", style=TUN),
            Link("hub", "s2", "", a_side="e", b_side="w", style=TUN),
            Link("s1", "s2", "phase 2/3 · NHRP shortcut", a_side="s", b_side="s", channel=62, style=TUN),
        ],
        legend=[(DATA, "PHYSICAL / UNDERLAY"), (TUN, "mGRE TUNNEL")],
    ),
    # ---------------------------------------------------------------- V3
    Lab(
        id="v3-openvpn-wireguard",
        code="EVE-NG LAB · VPN · V3",
        title="OpenVPN & WireGuard Remote Access — V3",
        subtitle="Own PKI on a Debian server, compared with a WireGuard peer · split versus full tunnel",
        nodes=[
            Node("srv", "SRV", "server", ["VPN server", "ens4 203.0.113.10", "ens3 10.20.0.254"]),
            Node("inet", "R-INET", "router", ["IOSv · transit", "Gi0/0 203.0.113.1 · Gi0/1 10.20.0.1", "Lo0 10.20.1.1 · corp target"]),
            Node("cli", "CLI", "host", ["remote user", "ens3 203.0.113.20"]),
        ],
        rows=[Row(["srv", "inet", "cli"], band="inet L2 · 203.0.113.0/24", segment=True, gap=44)],
        links=[
            Link("srv", "inet", "corp L2 · 10.20.0.0/24 · ens3 ↔ Gi0/1", a_side="s", b_side="s", channel=64, style=TUN),
        ],
        legend=[(TUN, "SECOND L2 · CORP")],
    ),
    # ---------------------------------------------------------------- P1
    Lab(
        id="p1-pavm-build",
        uniform=True,
        code="EVE-NG LAB · PALO ALTO · P1",
        title="PA-VM Build — P1",
        subtitle="Zones, NAT and app-based policy on a single PA-VM · trust, untrust and DMZ",
        nodes=[
            Node("rext", "R-EXT", "router", ["IOSv", "Lo0 8.8.8.8 · test target"]),
            Node("pa", "PA-VM", "firewall", ["PAN-OS 11.x", "mgmt → pnet0"]),
            Node("cli", "CLI", "host", ["ens3 · 10.10.10.50"]),
            Node("web", "WEB-DMZ", "server", ["ens3 · 172.16.1.10"]),
        ],
        rows=[
            Row(["rext"], band="UNTRUST"),
            Row(["pa"], band="PERIMETER"),
            Row(["cli", "web"], band="TRUST · 10.10.10.0/24 | DMZ · 172.16.1.0/24", gap=230),
        ],
        links=[
            Link("rext", "pa", "198.51.100.0/30 · e1/1 untrust", a_side="s", b_side="n"),
            Link("pa", "cli", "e1/2 · 10.10.10.0/24", a_side="s", b_side="n", a_t=0.28),
            Link("pa", "web", "e1/3 · 172.16.1.0/24", a_side="s", b_side="n", a_t=0.72),
        ],
        legend=[(DATA, "SECURITY-ZONE LINK")],
    ),
    # ---------------------------------------------------------------- P2
    Lab(
        id="p2-appid-userid",
        code="EVE-NG LAB · PALO ALTO · P2",
        title="App-ID, User-ID & SSL Decryption — P2",
        subtitle="Identity- and application-aware policy · Samba AD realm CORP.LAB · SSL forward proxy",
        nodes=[
            Node("pa", "PA-VM", "firewall", ["e1/2 · trust", "SSL forward proxy"]),
            Node("cli", "CLI", "host", ["ens3 · 10.10.10.50"]),
            Node("dc", "DC", "server", ["Samba AD · 10.10.10.5", "realm CORP.LAB"]),
        ],
        rows=[Row(["pa", "cli", "dc"], band="trust L2 · 10.10.10.0/24", segment=True, gap=48)],
        links=[
            Link("pa", "dc", "User-ID · LDAP + Kerberos", a_side="s", b_side="s", channel=58, style=TUN),
        ],
        legend=[(TUN, "USER-ID PROBE")],
    ),
    # ---------------------------------------------------------------- P3
    Lab(
        id="p3-pa-vpns",
        uniform=True,
        code="EVE-NG LAB · PALO ALTO · P3",
        title="PA VPNs: Multi-Vendor IPsec + GlobalProtect — P3",
        subtitle="PA ↔ Cisco IKEv2 interop plus a GlobalProtect client · compared against WireGuard",
        nodes=[
            Node("rext", "R-EXT", "router", ["IOSv · internet sim"]),
            Node("pa", "PA-VM", "firewall", ["IPsec + GlobalProtect"]),
            Node("rcisco", "R-CISCO", "router", ["IOSv", "Lo0 10.200.200.1/24"]),
            Node("cli", "CLI", "host", ["GlobalProtect client", "ens3 · 10.10.10.50"]),
        ],
        rows=[
            Row(["rext"], band="UNTRUST"),
            Row(["pa", "rcisco"], band="IPsec PEERS", gap=250),
            Row(["cli"], band="TRUST · 10.10.10.0/24", center_on="pa"),
        ],
        links=[
            Link("rext", "pa", "198.51.100.0/30 · e1/1", a_side="s", b_side="n", a_t=0.30),
            Link("rext", "rcisco", "203.0.113.0/30 · Gi0/1", a_side="s", b_side="n", a_t=0.74),
            Link("pa", "rcisco", "IPsec IKEv2", a_side="e", b_side="w", style=TUN),
            Link("pa", "cli", "e1/2 · 10.10.10.0/24", a_side="s", b_side="n"),
        ],
        legend=[(TUN, "IPSEC TUNNEL / TUNNEL-MODE")],
    ),
    # ---------------------------------------------------------------- P4
    Lab(
        id="p4-splunk-capstone",
        code="EVE-NG LAB · PALO ALTO · P4",
        title="Splunk Capstone — P4",
        subtitle="Firewall and network syslog into Splunk · one attack followed end-to-end to an alert",
        nodes=[
            Node("pa", "PA-VM", "firewall", ["e1/1 · 198.51.100.2", "log forwarding profile"]),
            Node("rext", "R-EXT", "router", ["Gi0/0 · 198.51.100.1", "logging host"]),
            Node("splunk", "SPLUNK", "siem", ["198.51.100.10", "pan:traffic · pan:threat"]),
            Node("cli", "CLI", "host", ["ens3 · 10.10.10.50"]),
        ],
        rows=[
            Row(["pa", "rext"], band="untrust L2 · 198.51.100.0/24", segment=True, gap=210),
            Row(["cli"], band="TRUST · 10.10.10.0/24", center_on="pa"),
            Row(["splunk"], band="SIEM · LOG COLLECTOR", center_on="rext"),
        ],
        links=[
            Link("pa", "cli", "e1/2 · 10.10.10.0/24", a_side="s", b_side="n"),
            Link("pa", "splunk", "syslog UDP/514", a_side="s", b_side="n", a_t=0.90, b_t=0.22,
                 style=TUN, elbow="near_a"),
            Link("rext", "splunk", "syslog UDP/514", a_side="s", b_side="n", b_t=0.74,
                 style=TUN, elbow="near_a"),
        ],
        legend=[(DATA, "USER TRAFFIC"), (TUN, "SYSLOG / LOG FLOW")],
    ),
    # ---------------------------------------------------------------- A1
    Lab(
        id="a1-l2-attack-matrix",
        uniform=True,
        code="EVE-NG LAB · ATTACKS · A1",
        title="L2 Attack Matrix — A1",
        subtitle="Rogue DHCP, gateway ARP MITM, STP root hijack and a VLAN hop — from one access port",
        nodes=[
            Node("re", "R-EDGE", "router", ["DHCP server + gateway"]),
            Node("sw1", "SW1", "switch", ["IOSvL2", "trunk dot1q 10,20"]),
            Node("sw2", "SW2", "switch", ["IOSvL2", "server branch"]),
            Node("pc1", "PC1", "host", ["ens3 · 10.30.10.50"]),
            Node("kali", "KALI", "attacker", ["eth0 · 10.30.10.66"]),
            Node("srv", "SRV", "server", ["ens3 · 10.30.20.10"]),
        ],
        rows=[
            Row(["re"], band="EDGE · DHCP + GATEWAY"),
            Row(["sw1", "sw2"], band="L2 · native VLAN 99", gap=250),
            Row(["pc1", "kali", "srv"], band="VLAN 10 · 10.30.10.0/24 | VLAN 20 · 10.30.20.0/24",
                gap=60, center_on="sw1", dx=10),
        ],
        links=[
            Link("re", "sw1", "Gi0/0 · trunk", a_side="s", b_side="n", b_t=0.30),
            Link("sw1", "sw2", "Gi0/0 · trunk", a_side="e", b_side="w"),
            Link("sw1", "pc1", "Gi0/1 · VLAN 10", a_side="s", b_side="n", a_t=0.32),
            Link("sw1", "kali", "Gi0/2 · VLAN 10", a_side="s", b_side="n", a_t=0.72),
            Link("sw2", "srv", "Gi0/1 · VLAN 20", a_side="s", b_side="n"),
        ],
        legend=[(DATA, "TRUNK"), (DATA, "ACCESS PORT")],
    ),
    # ---------------------------------------------------------------- A2
    Lab(
        id="a2-l3-l4-attack-matrix",
        code="EVE-NG LAB · ATTACKS · A2",
        title="L3/L4 Attack Matrix — A2",
        subtitle="Remote attacker tunnelled in over WireGuard · spoofing and floods against uRPF / BCP38",
        nodes=[
            Node("rinet", "R-INET", "router", ["Gi0/1 · 203.0.114.1", "Lo0 8.8.8.8 · target"]),
            Node("stage", "SRV-STAGE", "server", ["ens3 · 203.0.114.10", "WireGuard 10.99.0.1"]),
            Node("rhome", "R-HOME", "router", ["Gi0/0 · 203.0.114.66", "NAT overload"]),
            Node("redge", "R-EDGE", "router", ["Gi0/0 · 203.0.114.2", "uRPF + BCP38"]),
            Node("kali", "KALI", "attacker", ["eth0 · 10.99.0.66", "behind NAT"]),
            Node("web", "SRV-WEB", "server", ["10.40.0.10", "nginx :80 · ssh :22"]),
            Node("db", "SRV-DB", "server", ["10.40.0.20", "ssh only"]),
            Node("admin", "PC-ADMIN", "host", ["10.40.0.50"]),
        ],
        rows=[
            Row(["rinet", "stage", "rhome", "redge"], band="wan L2 · 203.0.114.0/24", segment=True, gap=200),
            Row(["kali"], band="home L2 · 203.0.114.64/26", center_on="rhome"),
            Row(["web", "db", "admin"], band="inside L2 · 10.40.0.0/24", gap=44, center_on="redge"),
        ],
        links=[
            Link("stage", "rinet", "attack source", a_side="w", b_side="e", style=ATK),
            Link("rhome", "stage", "", a_side="e", b_side="w", style=TUN),
            Link("rhome", "kali", "NAT", a_side="s", b_side="n"),
            Link("redge", "web", "DNAT :80", a_side="s", b_side="n", a_t=0.28),
            Link("redge", "db", "DNAT :22", a_side="s", b_side="n", a_t=0.58),
            Link("redge", "admin", "", a_side="s", b_side="n", a_t=0.85),
        ],
        legend=[(ATK, "ATTACK PATH"), (TUN, "WIREGUARD TUNNEL"), (DATA, "DATA LINK")],
    ),
    # ---------------------------------------------------------------- A3
    Lab(
        id="a3-l7-attack-matrix",
        uniform=True,
        code="EVE-NG LAB · ATTACKS · A3",
        title="L7 Attack Matrix + Detection — A3",
        subtitle="On-path MITM, DNS spoof and credential brute force on one flat VLAN — every one detected",
        nodes=[
            Node("redge", "R-EDGE", "router", ["DHCP + NAT", "Lo0 100.64.0.1"]),
            Node("sw1", "SW1", "switch", ["IOSvL2", "flat VLAN 10"]),
            Node("pc1", "PC1", "host", ["ens3 · 10.50.10.50"]),
            Node("kali", "KALI", "attacker", ["eth0 · 10.50.10.66"]),
            Node("web", "SRV-WEB", "server", ["ens3 · 10.50.10.10", "HTTP + SSH target"]),
        ],
        rows=[
            Row(["redge"], band="EDGE · DHCP + NAT"),
            Row(["sw1"], band="L2 · VLAN 10"),
            Row(["pc1", "kali", "web"], band="VLAN 10 · 10.50.10.0/24 — on-path", gap=44, center_on="sw1"),
        ],
        links=[
            Link("redge", "sw1", "Gi0/0 · 10.50.10.1/24", a_side="s", b_side="n"),
            Link("sw1", "pc1", "Gi0/0", a_side="s", b_side="n", a_t=0.25),
            Link("sw1", "kali", "Gi0/1", a_side="s", b_side="n", a_t=0.50, style=ATK),
            Link("sw1", "web", "Gi0/2", a_side="s", b_side="n", a_t=0.78),
        ],
        legend=[(DATA, "ACCESS PORT"), (ATK, "ATTACKER PORT")],
    ),
]

BY_ID = {lab.id: lab for lab in LABS}

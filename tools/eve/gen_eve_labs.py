#!/usr/bin/env python3
"""Generate importable EVE-NG `.unl` topologies for all 15 labs.

    python3 tools/eve/gen_eve_labs.py                  # write eve-labs/*.unl
    python3 tools/eve/gen_eve_labs.py --check          # data self-consistency only
    python3 tools/eve/gen_eve_labs.py --out /opt/unetlab/labs/EVE-NG\\ Labs --fix-perms
    python3 tools/eve/gen_eve_labs.py --only s1,a1

Each lab's node/interface table below mirrors that lab README's *Cabling /
addressing* block — same node names, same interfaces, same subnets. The READMEs
stay the contract; this file is what turns them into something EVE-NG can open.
Output is deterministic: UUIDs are derived from the lab and node name, so
re-running never changes a file, and EVE-NG keeps each node's state across
regenerations.

Every link carries an EVE-NG text object (interface pair + subnet/VLAN/area),
colour-coded by kind:
  l2 = VLAN/trunk/LACP (blue) | l3 = IP/IGP/BGP (green) | zone = firewall zone (orange)
  vpn = tunnel/overlay (purple) | mgmt = management (grey) | note = legend/loopback (red)

Label positions are chosen greedily: each label tries a list of spots beside its wire /
node and takes the first one that does not collide with a node or another label. The
build prints a collision report, so "is it readable" is verified rather than hoped.

Three EVE-NG behaviours this file works around (all verified against EVE-NG 6.x):

1. `__lab.php` divides a string by an int for any node with `template="linux"`
   that has no `firstmac` attribute -> PHP fatal, the lab will not open in the
   GUI. Every linux node here emits one.
2. `checkNodeImage()` only accepts an image name starting with `<template>-`.
   The PA-VM image ships as `pavm-11.1.2`, which the template `paloalto`
   silently drops -> node with no disk. The image must be renamed on the EVE box
   to `paloalto-11.1.2` (see tools/eve/README.md).
3. `__node.php` numbers paloalto interfaces as index 0 = `mgmt`, index N =
   `eth1/N`. `ifname()` below mirrors that exactly.
"""

from __future__ import annotations

import argparse
import base64
import collections
import math
import os
import subprocess
import sys
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
LABS_REPO = HERE.parent.parent

# Deployment default: the folder shown in the EVE-NG GUI file manager.
EVE_LABS = "/opt/unetlab/labs/EVE-NG Labs"

# UUID namespace — fixed forever. Changing it orphans every node's saved state.
NS = uuid.UUID("6e5c1f7a-2b1e-5a4d-9c3f-0d7e8a1b2c34")

IOSV_OPT = "-machine type=pc,accel=kvm -serial mon:stdio -nographic -no-user-config -nodefaults -rtc base=utc -cpu host"
LINUX_OPT = "-machine type=pc,accel=kvm -vga std -usbdevice tablet -boot order=cd -cpu host"
PA_OPT = "-machine type=pc,accel=kvm -nographic -rtc base=utc -cpu host"

TPL = {
    "vios":   dict(template="vios",   console="telnet", cpu=1, qv="2.4.0",  opts=IOSV_OPT,
                   icon="Router-2D-Gen-White-S.svg", image="vios-adventerprisek9-m-15.9", eth=4),
    "viosl2": dict(template="viosl2", console="telnet", cpu=1, qv="2.4.0",  opts=IOSV_OPT,
                   icon="Switch-2D-L2-Generic-S.svg", image="viosl2-adventerprisek9-m-15.2", eth=8),
    "deb":    dict(template="linux",  console="vnc",    cpu=2, qv="2.12.0", opts=LINUX_OPT,
                   nic="virtio-net-pci", icon="Server-2D-Linux-S.svg", image="linux-debian-10", eth=1),
    "kal":    dict(template="linux",  console="vnc",    cpu=2, qv="2.12.0", opts=LINUX_OPT,
                   nic="virtio-net-pci", icon="PC-2D-Desktop-Linux-S.svg", image="linux-kali", eth=1),
    "pa":     dict(template="paloalto", console="vnc",  cpu=2, qv="2.12.0", opts=PA_OPT,
                   icon="Firewall-2D-PA-S.svg", image="paloalto-11.1.2", eth=4),
}

COLORS = {
    "l2":   (0, 80, 200),
    "l3":   (0, 130, 0),
    "zone": (200, 90, 0),
    "vpn":  (140, 0, 160),
    "mgmt": (90, 90, 90),
    "note": (180, 0, 0),
}

COL_SP = 520          # horizontal node spacing
ROW_SP = 380          # vertical node spacing
ORIGIN = (640, 240)
FONT_PX = 11
CHAR_W = 7.4
PAD_W = 56
LINE_H = 15
PAD_H = 20
NODE_W, NODE_H = 96, 108
GAP = 8               # required clearance between boxes


def ifname(kind, i):
    if kind == "vios":
        return "Gi0/%d" % i
    if kind == "viosl2":
        return "Gi0/%d" % i if i < 4 else "Gi1/%d" % (i - 4)
    if kind == "pa":
        return "mgmt" if i == 0 else "eth1/%d" % i
    if kind == "deb":
        return "ens%d" % (3 + i)
    return "eth%d" % i


def node_uuid(lab, node):
    """Deterministic per-node UUID so regeneration never orphans EVE state."""
    return str(uuid.uuid5(NS, "node/%s/%s" % (lab, node)))


def lab_uuid(lab):
    return str(uuid.uuid5(NS, "lab/%s" % lab))


# ---------------------------------------------------------------- lab data
S1_NODES = [("CORE1", "viosl2", 768), ("CORE2", "viosl2", 768),
            ("ACC1", "viosl2", 768), ("ACC2", "viosl2", 768), ("PC1", "deb", 1024)]
S1_LINKS = [
    [("CORE1", 0), ("CORE2", 0)],
    [("CORE1", 1), ("CORE2", 1)],
    [("CORE1", 2), ("ACC1", 0)],
    [("CORE1", 3), ("ACC2", 0)],
    [("CORE2", 2), ("ACC1", 1)],
    [("CORE2", 3), ("ACC2", 1)],
    [("ACC1", 2), ("PC1", 0)],
]
S1_LABELS = [
    ("l2", "Po1 LACP MEMBER 1\nCORE1 Gi0/0 - CORE2 Gi0/0"),
    ("l2", "Po1 LACP MEMBER 2\nCORE1 Gi0/1 - CORE2 Gi0/1"),
    ("l2", "TRUNK 10,20,30\nCORE1 Gi0/2 - ACC1 Gi0/0"),
    ("l2", "TRUNK 10,20,30\nCORE1 Gi0/3 - ACC2 Gi0/0"),
    ("l2", "TRUNK 10,20,30\nCORE2 Gi0/2 - ACC1 Gi0/1"),
    ("l2", "TRUNK 10,20,30\nCORE2 Gi0/3 - ACC2 Gi0/1"),
    ("l2", "VLAN 10 | IP ADD 10.10.10.50/24\nACC1 Gi0/2 - PC1"),
]
S1_NOTES = [
    ("CANVAS", (70, 60), "note",
     "VLAN PLAN\n10 USERS | 20 VOICE\n30 SERVERS | 99 MGMT (UNUSED NATIVE)\n"
     "HSRP ON CORES | OSPF BETWEEN CORES"),
]

P1_NODES = [("PA-VM", "pa", 6144), ("R-EXT", "vios", 512),
            ("CLI", "deb", 1024), ("WEB-DMZ", "deb", 1024)]
P1_LINKS = [
    [("PA-VM", 1), ("R-EXT", 0)],
    [("PA-VM", 2), ("CLI", 0)],
    [("PA-VM", 3), ("WEB-DMZ", 0)],
]
P1_LABELS = [
    ("zone", "UNTRUST | IP ADD 198.51.100.0/30\ne1/1 PA .2 - R-EXT .1"),
    ("zone", "TRUST | IP ADD 10.10.10.0/24\ne1/2 PA .1 - CLI .50"),
    ("zone", "DMZ | IP ADD 172.16.1.0/24\ne1/3 PA .1 - WEB .10"),
]
P1_NOTES = [
    ("R-EXT", (60, 90), "note", "LO0 8.8.8.8/32\n(TEST TARGET)"),
    ("PA-VM", (-330, -60), "mgmt", "MGMT -> PNET0\nGUI: https://PA-IP\nadmin / admin"),
]

LABS = [
    ("S1 Campus Core", S1_NODES, S1_LINKS, [("pnet0", [("PC1", 1)])]),

    ("S2 L2 Attack Defense",
     S1_NODES + [("KALI", "kal", 2048)],
     S1_LINKS + [[("ACC1", 3), ("KALI", 0)]],
     [("pnet0", [("PC1", 1)])]),

    ("R1 Multi-Area OSPF",
     [("WAN", "vios", 512), ("R-HQ", "vios", 512), ("R-BR1", "vios", 512),
      ("R-BR2", "vios", 512), ("SW-HQ", "viosl2", 768)],
     [[("WAN", 0), ("R-HQ", 0)],
      [("WAN", 1), ("R-BR1", 0)],
      [("WAN", 2), ("R-BR2", 0)],
      [("R-HQ", 1), ("SW-HQ", 0)]],
     []),

    ("R2 Redistribution",
     [("R-E1", "vios", 512), ("R-E2", "vios", 512),
      ("R-O1", "vios", 512), ("R-O2", "vios", 512)],
     [[("R-E1", 0), ("R-E2", 0)],
      [("R-E1", 1), ("R-O1", 0)],
      [("R-E2", 1), ("R-O2", 0)],
      [("R-O1", 1), ("R-O2", 1)]],
     []),

    ("R3 BGP Dual-Homed",
     [("ISP1", "vios", 512), ("ISP2", "vios", 512),
      ("ENT1", "vios", 512), ("ENT2", "vios", 512)],
     [[("ISP1", 0), ("ISP2", 0)],
      [("ISP1", 1), ("ENT1", 0)],
      [("ISP2", 1), ("ENT2", 0)],
      [("ENT1", 1), ("ENT2", 1)]],
     []),

    ("V1 IPsec IKEv2",
     [("R-A", "vios", 512), ("R-INET", "vios", 512), ("R-B", "vios", 512)],
     [[("R-A", 0), ("R-INET", 0)],
      [("R-INET", 1), ("R-B", 0)]],
     []),

    ("V2 DMVPN",
     [("R-HUB", "vios", 512), ("R-INET", "vios", 512),
      ("R-S1", "vios", 512), ("R-S2", "vios", 512)],
     [[("R-HUB", 0), ("R-INET", 0)],
      [("R-INET", 1), ("R-S1", 0)],
      [("R-INET", 2), ("R-S2", 0)]],
     []),

    ("V3 OpenVPN WireGuard",
     [("SRV", "deb", 2048), ("CLI", "deb", 1024), ("R-INET", "vios", 512)],
     [[("SRV", 1), ("R-INET", 0), ("CLI", 0)],
      [("SRV", 0), ("R-INET", 1)]],
     []),

    ("P1 PA-VM Build", P1_NODES, P1_LINKS, [("pnet0", [("PA-VM", 0)])]),

    ("P2 App-ID User-ID",
     P1_NODES + [("DC", "deb", 1024)],
     [[("PA-VM", 1), ("R-EXT", 0)],
      [("PA-VM", 2), ("CLI", 0), ("DC", 0)],
      [("PA-VM", 3), ("WEB-DMZ", 0)]],
     [("pnet0", [("PA-VM", 0)])]),

    ("P3 PA VPNs",
     [("PA-VM", "pa", 6144), ("R-EXT", "vios", 512),
      ("R-CISCO", "vios", 512), ("CLI", "deb", 1024)],
     [[("PA-VM", 1), ("R-EXT", 0)],
      [("R-EXT", 1), ("R-CISCO", 0)],
      [("PA-VM", 2), ("CLI", 0)]],
     [("pnet0", [("PA-VM", 0)])]),

    ("P4 Splunk Capstone",
     [("PA-VM", "pa", 6144), ("R-EXT", "vios", 512),
      ("CLI", "deb", 1024), ("SPLUNK", "deb", 4096)],
     [[("PA-VM", 1), ("R-EXT", 0), ("SPLUNK", 0)],
      [("PA-VM", 2), ("CLI", 0)]],
     [("pnet0", [("PA-VM", 0), ("SPLUNK", 1)])]),

    ("A1 L2 Attack Matrix",
     [("R-EDGE", "vios", 512), ("SW1", "viosl2", 768), ("SW2", "viosl2", 768),
      ("SRV", "deb", 1024), ("PC1", "deb", 1024), ("KALI", "kal", 2048)],
     [[("R-EDGE", 0), ("SW1", 3)],
      [("SW1", 0), ("SW2", 0)],
      [("SW1", 1), ("PC1", 0)],
      [("SW1", 2), ("KALI", 0)],
      [("SW2", 1), ("SRV", 0)]],
     []),

    ("A2 L3-L4 Attack Matrix",
     [("R-INET", "vios", 512), ("R-HOME", "vios", 512), ("R-EDGE", "vios", 512),
      ("SRV-STAGE", "deb", 1024), ("SRV-WEB", "deb", 1024),
      ("SRV-DB", "deb", 1024), ("PC-ADMIN", "deb", 1024), ("KALI", "kal", 2048)],
     [[("R-INET", 1), ("R-EDGE", 0), ("SRV-STAGE", 0), ("R-HOME", 0)],
      [("R-HOME", 1), ("KALI", 0)],
      [("R-EDGE", 1), ("SRV-WEB", 0), ("SRV-DB", 0), ("PC-ADMIN", 0)]],
     []),

    ("A3 L7 Attack Matrix",
     [("R-EDGE", "vios", 512), ("SW1", "viosl2", 768),
      ("SRV-WEB", "deb", 1024), ("PC1", "deb", 1024), ("KALI", "kal", 2048)],
     [[("R-EDGE", 0), ("SW1", 3)],
      [("SW1", 0), ("PC1", 0)],
      [("SW1", 1), ("KALI", 0)],
      [("SW1", 2), ("SRV-WEB", 0)]],
     []),
]

# ---------------------------------------------------------------- labels
LABELS = {
    "S1 Campus Core": dict(links=S1_LABELS,
                           clouds=[("mgmt", "MANAGEMENT\nPNET0 (LAN)\nPC1 OUT-OF-BAND")],
                           notes=S1_NOTES),

    "S2 L2 Attack Defense": dict(
        links=S1_LABELS + [("l2", "VLAN 10 | IP ADD 10.10.10.66/24\nACC1 Gi0/3 - KALI (ATTACKER)")],
        clouds=[("mgmt", "MANAGEMENT\nPNET0 (LAN)")],
        notes=S1_NOTES + [
            ("KALI", (60, 90), "note", "ATTACKER TOOLBOX\nMACOF | ETTERCAP\nROGUE DHCP | DOUBLE-TAGGING")]),

    "R1 Multi-Area OSPF": dict(links=[
        ("l3", "AREA 0 | IP ADD 10.0.0.0/30\nWAN Gi0/0 .2 - R-HQ Gi0/0 .1"),
        ("l3", "AREA 1 | IP ADD 10.0.0.4/30\nWAN Gi0/1 .5 - R-BR1 Gi0/0 .6"),
        ("l3", "AREA 2 | IP ADD 10.0.0.8/30\nWAN Gi0/2 .9 - R-BR2 Gi0/0 .10"),
        ("l2", "TRUNK dot1q 10,20,30\nR-HQ Gi0/1 - SW-HQ Gi0/0")],
        clouds=[],
        notes=[("WAN", (-320, -60), "note", "WAN = ABR\nAREA 0 / 1 / 2"),
               ("R-BR1", (60, 90), "note", "LO0 10.1.1.1/24\n(AREA 1)"),
               ("R-BR2", (60, 90), "note", "LO0 10.2.2.1/24\n(AREA 2)")]),

    "R2 Redistribution": dict(links=[
        ("l3", "EIGRP | IP ADD 10.0.12.0/30\nR-E1 Gi0/0 .1 - R-E2 Gi0/0 .2"),
        ("l3", "REDISTRIBUTION | IP ADD 10.0.13.0/30\nR-E1 Gi0/1 .1 - R-O1 Gi0/0 .2"),
        ("l3", "REDISTRIBUTION | IP ADD 10.0.24.0/30\nR-E2 Gi0/1 .1 - R-O2 Gi0/0 .2"),
        ("l3", "OSPF | IP ADD 10.0.23.0/30\nR-O1 Gi0/1 .1 - R-O2 Gi0/1 .2")],
        clouds=[],
        notes=[("R-E1", (-330, -60), "note", "EIGRP DOMAIN\nLO0 10.1.1.1/24"),
               ("R-O1", (-330, -60), "note", "OSPF DOMAIN\nLO0 10.2.1.1/24"),
               ("R-E2", (60, -90), "note", "LO0 10.1.2.1/24"),
               ("R-O2", (60, -90), "note", "LO0 10.2.2.1/24")]),

    "R3 BGP Dual-Homed": dict(links=[
        ("l3", "IP ADD 10.0.12.0/30\nISP1 Gi0/0 .1 - ISP2 Gi0/0 .2"),
        ("l3", "eBGP | IP ADD 10.0.13.0/30\nISP1 Gi0/1 .1 - ENT1 Gi0/0 .2"),
        ("l3", "eBGP | IP ADD 10.0.24.0/30\nISP2 Gi0/1 .1 - ENT2 Gi0/0 .2"),
        ("l3", "iBGP | IP ADD 10.0.34.0/30\nENT1 Gi0/1 .1 - ENT2 Gi0/1 .2")],
        clouds=[],
        notes=[("ISP1", (-320, -60), "note", "LO0 1.1.1.1\nADV 203.0.113.0/24"),
               ("ISP2", (60, -90), "note", "LO0 2.2.2.2\nADV 198.51.100.0/24"),
               ("ENT1", (-320, -60), "note", "LO0 3.3.3.3\nADV 198.18.0.0/16"),
               ("ENT2", (60, -90), "note", "LO0 4.4.4.4")]),

    "V1 IPsec IKEv2": dict(links=[
        ("l3", "IP ADD 198.51.100.0/30\nR-A Gi0/0 .2 - R-INET Gi0/0 .1"),
        ("l3", "IP ADD 203.0.113.0/30\nR-INET Gi0/1 .1 - R-B Gi0/0 .2")],
        clouds=[],
        notes=[("R-INET", (-330, -60), "vpn", "INTERNET SIM\nNAT-T BETWEEN SITES"),
               ("R-A", (60, 90), "vpn", "LO0 10.1.1.1/24\nTu0 172.16.12.1/30"),
               ("R-B", (60, 90), "vpn", "LO0 10.2.2.1/24\nTu0 172.16.12.2/30")]),

    "V2 DMVPN": dict(links=[
        ("l3", "IP ADD 198.51.100.0/30\nR-HUB Gi0/0 .1 - R-INET Gi0/0 .2"),
        ("l3", "IP ADD 203.0.113.0/30\nR-INET Gi0/1 .1 - R-S1 Gi0/0 .2"),
        ("l3", "IP ADD 203.0.114.0/30\nR-INET Gi0/2 .1 - R-S2 Gi0/0 .2")],
        clouds=[],
        notes=[("R-HUB", (60, 90), "vpn", "mGRE Tu0 172.16.0.1\nLAN LO0 10.0.0.1/24"),
               ("R-S1", (60, 90), "vpn", "Tu0 172.16.0.2\nLAN LO0 10.1.1.1/24"),
               ("R-S2", (60, 90), "vpn", "Tu0 172.16.0.3\nLAN LO0 10.2.2.1/24")]),

    "V3 OpenVPN WireGuard": dict(links=[
        ("l3", "INTERNET L2 (ONE SEGMENT)\nSRV ens4 / R-INET Gi0/0 / CLI ens3"),
        ("l3", "CORP L2\nSRV ens3 - R-INET Gi0/1")],
        clouds=[],
        notes=[("R-INET", (-340, -60), "vpn", "LO0 10.20.1.1/24\n= CORP TARGET"),
               ("SRV", (60, 90), "note", "VPN SERVER (DEBIAN)\nuser / Test123"),
               ("CLI", (60, 90), "note", "REMOTE WORKER\nopenconnect / wg-quick")]),

    "P1 PA-VM Build": dict(links=P1_LABELS,
                           clouds=[("mgmt", "MANAGEMENT\nPNET0 (YOUR LAN)\nPA GUI ACCESS")],
                           notes=P1_NOTES),

    "P2 App-ID User-ID": dict(links=[
        ("zone", "UNTRUST | IP ADD 198.51.100.0/30\ne1/1 PA .2 - R-EXT .1"),
        ("zone", "TRUST | IP ADD 10.10.10.0/24 (SHARED L2)\ne1/2 PA .1 | CLI .50 | DC .5"),
        ("zone", "DMZ | IP ADD 172.16.1.0/24\ne1/3 PA .1 - WEB .10")],
        clouds=[("mgmt", "MANAGEMENT\nPNET0 (YOUR LAN)")],
        notes=[("DC", (60, 90), "note", "SAMBA AD DC\nREALM CORP.LAB"),
               ("CLI", (-330, -60), "note", "USER-ID TEST CLIENT"),
               ("PA-VM", (-340, -60), "zone", "APP-ID / USER-ID\nSSL FORWARD PROXY")]),

    "P3 PA VPNs": dict(links=[
        ("zone", "UNTRUST | IP ADD 198.51.100.0/30\ne1/1 PA .2 - R-EXT .1"),
        ("l3", "IP ADD 203.0.113.0/30\nR-EXT Gi0/1 .1 - R-CISCO Gi0/0 .2"),
        ("zone", "TRUST | IP ADD 10.10.10.0/24\ne1/2 PA .1 - CLI .50")],
        clouds=[("mgmt", "MANAGEMENT\nPNET0 (YOUR LAN)")],
        notes=[("R-CISCO", (60, 90), "vpn", "IPsec PEER\nLO0 10.200.200.1/24"),
               ("CLI", (-330, -60), "note", "GLOBALPROTECT CLIENT\nopenconnect"),
               ("PA-VM", (-340, -60), "zone", "PA TO CISCO IPsec\nGLOBALPROTECT PORTAL")]),

    "P4 Splunk Capstone": dict(links=[
        ("zone", "UNTRUST | IP ADD 198.51.100.0/24\ne1/1 PA .2 | R-EXT .1 | SPLUNK .10"),
        ("zone", "TRUST | IP ADD 10.10.10.0/24\ne1/2 PA .1 - CLI .50")],
        clouds=[("mgmt", "MANAGEMENT\nPNET0 - PA GUI\nSPLUNK 8000")],
        notes=[("SPLUNK", (60, 90), "note", "SPLUNK ENTERPRISE\nSYSLOG UDP/514 -> .10"),
               ("R-EXT", (-300, -60), "note", "logging host\n198.51.100.10"),
               ("PA-VM", (-340, -60), "note", "SYSLOG -> .10")]),

    "A1 L2 Attack Matrix": dict(links=[
        ("l2", "TRUNK dot1q 10,20\nSUBIF .10 .20\nR-EDGE Gi0/0 - SW1 Gi0/3"),
        ("l2", "TRUNK dot1q 10,20\nSW1 Gi0/0 - SW2 Gi0/0"),
        ("l2", "VLAN 10 | IP ADD 10.30.10.50/24\nSW1 Gi0/1 - PC1 ens3"),
        ("l2", "VLAN 10 | IP ADD 10.30.10.66/24\nSW1 Gi0/2 - KALI eth0"),
        ("l2", "VLAN 20 | IP ADD 10.30.20.10/24\nSW2 Gi0/1 - SRV ens3")],
        clouds=[],
        notes=[("SW1", (-340, -130), "note", "NATIVE VLAN 99 ON EVERY TRUNK\nNONEGOTIATE FROM DAY ONE")]),

    "A2 L3-L4 Attack Matrix": dict(links=[
        ("l3", "WAN L2 (ONE SEGMENT)\nR-INET Gi0/1 .1 | R-EDGE Gi0/0 .2\n"
               "SRV-STAGE ens3 .10 | R-HOME Gi0/0 .66"),
        ("l3", "HOME L2 (BEHIND NAT)\nR-HOME Gi0/1 .1 - KALI eth0 .66"),
        ("l3", "INSIDE L2\nR-EDGE Gi0/1 .1 | SRV-WEB .10\nSRV-DB .20 | PC-ADMIN .50")],
        clouds=[],
        notes=[("R-INET", (-330, -60), "note", "LO0 8.8.8.8/32 = TARGET\nGi0/0 UNATTACHED"),
               ("SRV-WEB", (60, 90), "note", "NGINX :80 + SSH :22"),
               ("SRV-DB", (60, 90), "note", "SSH ONLY"),
               ("KALI", (60, 90), "note", "ATTACKER\nBEHIND HOME NAT")]),

    "A3 L7 Attack Matrix": dict(links=[
        ("l2", "VLAN 10 | IP ADD 10.50.10.1/24\nR-EDGE Gi0/0 - SW1 Gi0/3"),
        ("l2", "IP ADD 10.50.10.50/24\nDHCP .100-.150\nSW1 Gi0/0 - PC1 ens3"),
        ("l2", "IP ADD 10.50.10.66/24\nSW1 Gi0/1 - KALI eth0"),
        ("l2", "IP ADD 10.50.10.10/24\nSW1 Gi0/2 - SRV-WEB ens3")],
        clouds=[],
        notes=[("R-EDGE", (-330, -130), "note", "LO0 100.64.0.1/32 = NAT TARGET"),
               ("SW1", (60, -130), "note", "FLAT ACCESS SWITCH")]),
}


# explicit rows per lab: hand-placed so the topology reads like the lab diagram
ROWS = {
    "S1 Campus Core": [["CORE1", "CORE2"], ["ACC1", "ACC2"], ["PC1"]],
    "S2 L2 Attack Defense": [["CORE1", "CORE2"], ["ACC1", "ACC2"], ["PC1", "KALI"]],
    "R1 Multi-Area OSPF": [["R-BR1", "WAN", "R-BR2"], ["R-HQ"], ["SW-HQ"]],
    "R2 Redistribution": [["R-E1", "R-E2"], ["R-O1", "R-O2"]],
    "R3 BGP Dual-Homed": [["ISP1", "ISP2"], ["ENT1", "ENT2"]],
    "V1 IPsec IKEv2": [["R-A", "R-INET", "R-B"]],
    "V2 DMVPN": [["R-HUB"], ["R-INET"], ["R-S1", "R-S2"]],
    "V3 OpenVPN WireGuard": [["SRV", "R-INET", "CLI"]],
    "P1 PA-VM Build": [["PA-VM"], ["R-EXT", "CLI", "WEB-DMZ"]],
    "P2 App-ID User-ID": [["PA-VM"], ["R-EXT", "CLI", "WEB-DMZ", "DC"]],
    "P3 PA VPNs": [["PA-VM"], ["R-EXT", "CLI"], ["R-CISCO"]],
    "P4 Splunk Capstone": [["PA-VM"], ["R-EXT", "CLI", "SPLUNK"]],
    "A1 L2 Attack Matrix": [["SW1"], ["R-EDGE", "SW2", "PC1", "KALI"], ["SRV"]],
    "A2 L3-L4 Attack Matrix": [["R-INET", "R-EDGE", "SRV-STAGE", "R-HOME"],
                              ["KALI", "SRV-WEB", "SRV-DB", "PC-ADMIN"]],
    "A3 L7 Attack Matrix": [["R-EDGE"], ["SW1"], ["PC1", "KALI", "SRV-WEB"]],
}
# Template NIC ceilings. Exceeding one produces a node whose extra cables
# simply cannot exist — a real failure mode worth catching at build time.
MAX_ETH = {"vios": 4, "viosl2": 8, "pa": 4}


def bfs_rows(nodes, links):
    """Fallback tiering for a lab with no hand-written ROWS entry."""
    adj = collections.defaultdict(set)
    for ln in links:
        for a, b in zip(ln, ln[1:]):
            adj[a[0]].add(b[0])
            adj[b[0]].add(a[0])
    order = [n[0] for n in nodes]
    start = max(order, key=lambda n: len(adj[n]))
    level = {start: 0}
    q = collections.deque([start])
    while q:
        cur = q.popleft()
        for nb in sorted(adj[cur]):
            if nb not in level:
                level[nb] = level[cur] + 1
                q.append(nb)
    for n in order:
        level.setdefault(n, 0)
    rows = collections.defaultdict(list)
    for n in order:
        rows[level[n]].append(n)
    return [rows[k] for k in sorted(rows)]


def layout(nodes, links, name=None):
    """Explicit rows when defined, else BFS rows. Wide spacing, positive coordinates."""
    names = [n[0] for n in nodes]
    if name in ROWS:
        rows = [list(r) for r in ROWS[name]]
        placed_names = {x for r in rows for x in r}
        unknown = placed_names - set(names)
        if unknown:
            raise ValueError("%s: ROWS names not in node list: %s"
                             % (name, ", ".join(sorted(unknown))))
        missing = [n for n in names if n not in placed_names]
        if missing:
            raise ValueError("%s: nodes missing from ROWS: %s"
                             % (name, ", ".join(missing)))
    else:
        rows = bfs_rows(nodes, links)

    pos = {}
    for lv, row in enumerate(rows):
        span = (len(row) - 1) * COL_SP
        for i, n in enumerate(row):
            pos[n] = (ORIGIN[0] + i * COL_SP - span // 2, ORIGIN[1] + lv * ROW_SP)

    minx = min(p[0] for p in pos.values())
    miny = min(p[1] for p in pos.values())
    dx, dy = 280 - minx, 300 - miny
    return {n: (x + dx, y + dy) for n, (x, y) in pos.items()}


def text_size(text):
    lines = text.split("\n")
    return (max(len(l) for l in lines) * CHAR_W + PAD_W, len(lines) * LINE_H + PAD_H)


def hits(box, others):
    x, y, w, h = box
    if x < 20 or y < 20:
        return True
    for ob in others:
        ox, oy, ow, oh = ob
        if not (x + w + GAP <= ox or ox + ow + GAP <= x or
                y + h + GAP <= oy or oy + oh + GAP <= y):
            return True
    return False


def wire_candidates(x1, y1, x2, y2, w, h):
    """Spots beside a link, closest to the wire first."""
    dx, dy = x2 - x1, y2 - y1
    length = max(1.0, (dx * dx + dy * dy) ** 0.5)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux                     # unit perpendicular
    out = []
    for dist in (h // 2 + 26, h // 2 + 70, h // 2 + 120):
        for t in (0.5, 0.34, 0.66, 0.22, 0.78):
            mx, my = x1 + dx * t, y1 + dy * t
            for s in (1, -1):
                out.append((mx + px * dist * s - w / 2, my + py * dist * s - h / 2))
    return out


def node_candidates(px, py, w, h):
    """Spots around a node, closest first, then wider rings."""
    out = []
    near = [(60, 80), (-w - 60, 80), (-w // 2, h + 110), (-w // 2, -h - 120),
            (60, -h - 110), (-w - 60, -h - 110),
            (60, 80 + h), (-w - 60, 80 + h), (-w // 2, h + 130 + h),
            (-w // 2, -h - 140 - h), (60 + w, 80), (-2 * w - 60, 80),
            (60 + w, -h - 110), (-2 * w - 60, -h - 110)]
    out.extend((px + dx, py + dy) for dx, dy in near)
    for ring in (200, 280, 360, 460, 580):
        for ang in range(0, 360, 30):
            out.append((px + ring * math.cos(math.radians(ang)) - w / 2,
                        py + ring * math.sin(math.radians(ang)) - h / 2))
    return out


def textobj(idx, kind, text, x, y):
    r, g, b = COLORS[kind]
    w, h = text_size(text)
    inner = "<br>".join(text.split("\n"))
    html = (
        '<div id="customText%d" class="customShape customText context-menu jtk-draggable '
        'ui-selectee ui-resizable dragstopped" data-path="%d" style="display: inline; '
        'position: absolute; left: %dpx; top: %dpx; cursor: move; z-index: 1001; '
        'height: %dpx; width: %dpx;">'
        '<p align="center" style="margin: 0px; padding: 3px 6px; vertical-align: top; '
        'color: rgb(%d, %d, %d); background-color: rgb(255, 255, 255); '
        'border: 2px solid rgb(%d, %d, %d); border-radius: 5px; '
        'font-size: %dpx; font-weight: bold; line-height: %dpx;">%s</p>'
        '<div class="ui-resizable-handle ui-resizable-e" style="z-index: 90;"></div>'
        '<div class="ui-resizable-handle ui-resizable-s" style="z-index: 90;"></div>'
        '<div class="ui-resizable-handle ui-resizable-se ui-icon '
        'ui-icon-gripsmall-diagonal-se" style="z-index: 90;"></div></div>'
        % (idx, idx, int(x), int(y), h, w, r, g, b, r, g, b, FONT_PX, LINE_H, inner))
    data = base64.b64encode(html.encode("utf-8")).decode("ascii")
    return ('      <textobject id="%d" name="txt %d" type="text">\n'
            '        <data>%s</data>\n      </textobject>' % (idx, idx, data))


def build(name, nodes, links, clouds):
    lab = LABELS.get(name, {})
    llabels = lab.get("links", [])
    clabels = lab.get("clouds", [])
    notes = lab.get("notes", [])

    warns = []
    if llabels and len(llabels) != len(links):
        warns.append("%s: %d links but %d link labels" % (name, len(links), len(llabels)))
    if clabels and len(clabels) != len(clouds):
        warns.append("%s: %d clouds but %d cloud labels" % (name, len(clouds), len(clabels)))

    pos = layout(nodes, links, name)
    ni = {n[0]: i + 1 for i, n in enumerate(nodes)}

    netid = 0
    nets = []
    ifaces = collections.defaultdict(list)
    claimed = {}           # (node, iface index) -> network id; one NIC, one segment
    placed = []            # boxes already taken (nodes + texts)
    texts = []             # (kind, text, x, y, w, h)

    def claim(node, idx, nid):
        prev = claimed.get((node, idx))
        if prev is not None and prev != nid:
            raise ValueError("%s/%s: interface %d is wired to networks %d and %d — "
                             "one NIC cannot be on two segments"
                             % (name, node, idx, prev, nid))
        claimed[(node, idx)] = nid
        ifaces[node].append((idx, nid))

    for n in pos:
        placed.append((pos[n][0] - NODE_W // 2, pos[n][1] - NODE_H // 2, NODE_W, NODE_H))

    def take(kind, text, cands):
        w, h = text_size(text)
        for cx, cy in cands:
            box = (cx, cy, w, h)
            if not hits(box, placed):
                placed.append(box)
                texts.append((kind, text, cx, cy, w, h))
                return 0
        print("   UNPLACED ->", text.replace("\n", " / "))
        cx, cy = cands[0]
        placed.append((cx, cy, w, h))
        texts.append((kind, text, cx, cy, w, h))
        return 1

    fails = 0
    for k, ln in enumerate(links):
        netid += 1
        for node, idx in ln:
            claim(node, idx, netid)
        xs = [pos[n][0] for n, _ in ln]
        ys = [pos[n][1] for n, _ in ln]
        x, y = sum(xs) // len(xs), sum(ys) // len(ys)
        nets.append((netid, "bridge", "Net-%d" % netid, x, y + 110))
        if k < len(llabels):
            kind, label = llabels[k]
            w, h = text_size(label)
            fails += take(kind, label, wire_candidates(xs[0], ys[0], xs[-1], ys[-1], w, h))

    for k, (ptype, members) in enumerate(clouds):
        netid += 1
        for node, idx in members:
            claim(node, idx, netid)
        xs = [pos[n][0] for n, _ in members]
        ys = [pos[n][1] for n, _ in members]
        x, y = sum(xs) // len(xs), sum(ys) // len(ys)
        nets.append((netid, ptype, ptype.upper(), x, y - 170))
        if k < len(clabels):
            kind, label = clabels[k]
            w, h = text_size(label)
            fails += take(kind, label, node_candidates(x, y - 170, w, h))

    for node, (ddx, ddy), kind, text in notes:
        if node == "CANVAS":
            w, h = text_size(text)
            cands = [(70, 60)] + [(70, 60 + i * 120) for i in range(1, 8)] + \
                    [(70 + i * 470, 60) for i in range(1, 4)] + \
                    [(70, 60 + i * 120) for i in range(8, 14)]
            fails += take(kind, text, cands)
        elif node in pos:
            w, h = text_size(text)
            primary = (pos[node][0] + ddx, pos[node][1] + ddy)
            fails += take(kind, text, [primary] + node_candidates(pos[node][0],
                                                                  pos[node][1], w, h))

    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<lab name="%s" id="%s" version="1" scripttimeout="300" lock="0">' %
           (name, lab_uuid(name)),
           '  <topology>', '    <nodes>']

    for nname, nkind, ram in nodes:
        t = TPL[nkind]
        used = ifaces[nname]
        eth = max([t["eth"]] + [i + 1 for i, _ in used])
        x, y = pos[nname]
        attrs = [
            ('id', ni[nname]), ('name', nname), ('type', 'qemu'), ('template', t["template"]),
            ('image', t["image"]), ('console', t["console"]), ('cpu', t["cpu"]),
            ('cpulimit', '1'), ('ram', str(ram)), ('ethernet', str(eth)),
            ('uuid', node_uuid(name, nname)), ('qemu_options', t["opts"]),
            ('qemu_version', t["qv"]), ('qemu_arch', 'x86_64'),
        ]
        if "nic" in t:
            attrs.append(('qemu_nic', t["nic"]))
        # EVE-NG __lab.php divides a string by an int for any template="linux"
        # node without firstmac -> PHP fatal, lab will not open. Keyed on the
        # EVE template, not our own node kind, so a new linux image stays safe.
        if t["template"] == "linux":
            attrs.append(("firstmac", "50:00:00:%02x:00:%02x" % (ni[nname], 0x10)))
        attrs += [('delay', '0'), ('icon', t["icon"]), ('config', '0'),
                  ('left', str(x)), ('top', str(y))]
        out.append('      <node ' + ' '.join('%s="%s"' % a for a in attrs) + '>')
        for idx, nid in sorted(used):
            out.append('        <interface id="%d" name="%s" type="ethernet" network_id="%d"/>'
                       % (idx, ifname(nkind, idx), nid))
        out.append('      </node>')

    out += ['    </nodes>', '    <networks>']
    for nid, ntype, nname, x, y in nets:
        icon = "01-Cloud-Default.svg" if ntype.startswith("pnet") else "lan.png"
        vis = "1" if ntype.startswith("pnet") else "0"
        out.append('      <network id="%d" type="%s" name="%s" left="%d" top="%d" '
                   'visibility="%s" icon="%s"/>' % (nid, ntype, nname, x, y, vis, icon))
    out += ['    </networks>', '  </topology>',
            '  <objects>', '    <textobjects>']
    for i, (kind, text, x, y, w, h) in enumerate(texts):
        if "<" in text or "&" in text:
            raise ValueError("%s: label contains HTML, would be injected raw: %r"
                             % (name, text))
        out.append(textobj(i + 1, kind, text, max(20, x), max(20, y)))
    out += ['    </textobjects>', '  </objects>', '</lab>']
    return "\n".join(out) + "\n", fails, warns


def check_data():
    """Structural self-check of the tables below. No EVE-NG needed."""
    problems = []
    seen = set()
    for name, nodes, links, clouds in LABS:
        names = [n[0] for n in nodes]
        if name in seen:
            problems.append("%s: duplicate lab name" % name)
        seen.add(name)

        for n in nodes:
            if n[1] not in TPL:
                problems.append("%s/%s: unknown kind %r" % (name, n[0], n[1]))
        for dup in [n for n, c in collections.Counter(names).items() if c > 1]:
            problems.append("%s: duplicate node %s" % (name, dup))

        known = set(names)
        for ln in links:
            for node, idx in ln:
                if node not in known:
                    problems.append("%s: link references unknown node %s" % (name, node))
                    continue
                kind = next(n[1] for n in nodes if n[0] == node)
                ceiling = MAX_ETH.get(kind)
                if ceiling is not None and idx >= ceiling:
                    problems.append("%s/%s: interface %d exceeds the %s ceiling of %d"
                                    % (name, node, idx, kind, ceiling))
        for ptype, members in clouds:
            for m_node, m_idx in members:
                if m_node not in known:
                    problems.append("%s: cloud references unknown node %s" % (name, m_node))

        lab = LABELS.get(name)
        if lab is None:
            continue
        if len(lab.get("links", [])) not in (0, len(links)):
            problems.append("%s: %d links, %d labels" % (name, len(links),
                                                        len(lab.get("links", []))))
        if len(lab.get("clouds", [])) not in (0, len(clouds)):
            problems.append("%s: %d clouds, %d labels" % (name, len(clouds),
                                                          len(lab.get("clouds", []))))
        for note in lab.get("notes", []):
            if note[0] != "CANVAS" and note[0] not in known:
                problems.append("%s: note references unknown node %s" % (name, note[0]))

    problems.extend(check_repo())
    return problems


def check_repo():
    """Cross-check node names against tools/diagrams/labs.py, the diagram source."""
    try:
        sys.path.insert(0, str(HERE.parent / "diagrams"))
        from labs import LABS as DIAGRAM_LABS  # noqa: E402
    except Exception:
        return []          # diagrams tooling absent — nothing to cross-check
    known = {n.name.upper() for lab in DIAGRAM_LABS for n in lab.nodes}
    out = []
    for name, nodes, _links, _clouds in LABS:
        for nname, _kind, _ram in nodes:
            if nname.upper() not in known:
                out.append("%s: node %s is not in any diagram in labs.py" % (name, nname))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Generate EVE-NG .unl topologies.")
    ap.add_argument("--out", default=str(LABS_REPO / "eve-labs"),
                    help="output directory (default: <repo>/eve-labs); "
                         "use /opt/unetlab/labs/EVE-NG Labs to deploy")
    ap.add_argument("--only", default="", help="comma-separated lab prefixes, e.g. s1,a1")
    ap.add_argument("--check", action="store_true",
                    help="only run the data self-check, write nothing")
    ap.add_argument("--dry-run", action="store_true", help="build and report, write nothing")
    ap.add_argument("--fix-perms", action="store_true",
                    help="chown www-data + chmod 640 after writing (deploying as root)")
    args = ap.parse_args(argv)

    problems = check_data()
    for p in problems:
        print("PROBLEM:", p, file=sys.stderr)
    if args.check:
        print("%d problem(s)" % len(problems))
        return 1 if problems else 0
    if problems:
        return 1

    only = [s.strip().lower() for s in args.only.split(",") if s.strip()]
    out_dir = Path(args.out)
    total = 0
    for name, nodes, links, clouds in LABS:
        if only and not any(name.lower().startswith(o) or
                            name.lower().split()[0] == o for o in only):
            continue
        xml, fails, warns = build(name, nodes, links, clouds)
        for w in warns:
            print("  WARN:", w, file=sys.stderr)
        total += fails
        if not args.dry_run:
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / (name + ".unl")).write_text(xml, encoding="utf-8")
        print("%-26s %2d nodes %2d texts   %s" %
              (name, len(nodes), xml.count("<textobject id="),
               "all placed clean" if not fails else "%d UNPLACED" % fails))

    print("\nTOTAL UNPLACED: %d" % total)
    if args.dry_run:
        return 1 if total else 0

    if args.fix_perms:
        if os.geteuid() != 0:
            print("--fix-perms needs root", file=sys.stderr)
            return 1
        subprocess.run(["chown", "-R", "www-data:www-data", str(out_dir)], check=True)
        for f in out_dir.glob("*.unl"):
            f.chmod(0o640)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())

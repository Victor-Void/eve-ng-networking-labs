# Lab P2 — App-ID, User-ID & SSL Decryption

| | |
|---|---|
| Track | 04 · Palo Alto |
| RAM | ~11 GB (P1 topology + Samba-AD node) |
| Prereqs | Lab P1 fully working |
| Optional | Windows Server 2022 eval (in VMware, not EVE) instead of Samba |

## Devices

| Device | EVE-NG template | RAM | Notes |
|---|---|---|---|
| PA-VM | Palo Alto PA-VM | 4096 MB | from Lab P1 — trust zone, SSL forward proxy |
| DC | Linux (Debian) | 1024 MB | Samba AD DC — added to P1 trust side |
| CLI | Linux (Debian) | 1024 MB | from Lab P1 — test user |

## Goal

Make the firewall identity- and application-aware: enforce policy per **application** (block a sub-app while allowing the parent), per **user/group** (Active Directory integration via User-ID), and gain visibility into TLS with **forward proxy decryption**.

## What it simulates

A real enterprise edge: marketing can watch videos but can't upload, only IT may SSH to servers, and the security team can inspect encrypted traffic without breaking it. These are the three pillars that make a firewall "next-gen".

## Technologies utilized

- App-ID: app browser, app-dependency chain, sub-app blocking, custom application signatures
- User-ID: AD/LDAP server profile, group mapping, IP-user mapping, user-based security rules
- Samba AD DC (free) as the directory — or Windows Server eval
- SSL forward proxy: forward-trust CA generation, decryption policy, client CA trust
- Wireshark before/after decryption — what App-ID and Threat Prevention actually see

## Topology (addition to Lab P1)

```
┌──────────┐  ┌────────────────┐
│   CLI    │  │       DC       │
│(from P1) │  │  Samba AD DC   │
└──────────┘  └────────────────┘
10.10.10.50     10.10.10.5
both on trust L2 · 10.10.10.0/24 (PA e1/2) · realm CORP.LAB
```
![App-ID, User-ID & SSL Decryption — P2: PA-VM, CLI, DC](../../diagrams/p2-appid-userid.svg)

All P1 cabling unchanged. The DC node joins the trust-side network.

## Desired results

- [ ] Sub-app blocked: parent app allowed (e.g. youtube OK) but its posting/uploading sub-app denied — proven in traffic logs
- [ ] Custom application created (simple TCP signature) and matched on live traffic — visible in ACC and logs
- [ ] User-ID: `show user ip-user-mapping all` shows CLI's user after login; group mapping pulls `CORP\IT` from the DC
- [ ] User-based rule enforced: only the mapped group reaches the restricted target; other users denied with the rule name in the log
- [ ] Decryption: browser certs on CLI now issued by your forward-trust CA; decryption logs show decrypted sessions
- [ ] Wireshark proof: TLS payload readable with decryption enabled, unreadable without

## Build & configure

### 1. App-ID
> **What's happening:** Instead of port numbers, rules now match the APPLICATION (identified from traffic patterns). Sub-apps split one app into behaviors — you can allow watching but block uploading.  **What you should see:** Traffic logs show the actual app name (e.g. `youtube-base` vs `youtube-posting`) and which rule matched; the blocked sub-app appears as `deny` in Monitor.

- Policies → edit rules with the **App browser**; inspect dependencies via CLI: `show app name youtube`
- Add a deny rule above the allow rule blocking a sub-app (e.g. `youtube-posting`); commit; test from CLI
- Create a **custom application** (Objects → Applications) with a simple TCP signature on a port you choose; generate matching traffic; confirm match in logs

### 2. User-ID with Samba AD (free path)
> **What's happening:** User-ID maps IP addresses to usernames by watching AD logins (via LDAP group mapping). Once the firewall knows "who", rules can say "only IT may SSH".  **What you should see:** `show user ip-user-mapping all` lists CLI's IP → CORP\\alice after she logs in. The user-based rule allows alice and denies everyone else — check the deny in traffic logs.

On the DC node (Debian):

```bash
sudo apt install -y samba
sudo samba-tool domain provision --realm=CORP.LAB --domain CORP --server-role=dc
sudo samba-tool user create alice Passw0rd! --given-name=Alice
sudo samba-tool group add IT && sudo samba-tool group addmembers IT alice
```

On the PAN (GUI):

- Device → User Identification → **Server Profile** (Active Directory/LDAP → point at 10.10.10.5, realm CORP.LAB)
- **Group Mapping** (LDAP): base `dc=corp,dc=lab`
- Security rule with Source User `CORP\IT` for the restricted target (e.g. server VLAN SSH)
- Test: `show user ip-user-mapping all`; authenticate from CLI and re-check

*(Alternative: Windows Server 2022 eval as a separate VMware VM on the same LAN — identical PAN steps, real AD.)*

### 3. SSL forward proxy
> **What's happening:** The firewall generates its own CA, then re-signs HTTPS certificates on the fly so it can inspect encrypted traffic. Clients must trust that CA or they'll see cert warnings.  **What you should see:** Browsing HTTPS from CLI now shows "Lab-Forward-CA" as issuer (no warning, because you imported the CA). Decryption logs show the session as decrypted; Wireshark can follow the HTTP stream.

- Device → Certificate Management → Certificates: generate CA `Lab-Forward-CA` (forward trust type), export it
- On CLI: drop the CA into `/usr/local/share/ca-certificates/lab.crt` → `sudo update-ca-certificates`
- Policies → **Decryption**: rule trust→untrust (exclude banking/health URL categories if you add them), action **decrypt**, profile **forward-proxy**
- Commit → browse HTTPS from CLI → certificate issuer is now `Lab-Forward-CA`
- Wireshark on the trust side: follow the HTTP stream (readable now) — save the with/without pair

## Break/fix drills

- Try to block `youtube` while a rule allows its dependency app → read the app-dependency warning; explain the chain
- Wrong LDAP base DN → group mapping empty; read the user-id debug
- Decryption rule that also catches the PAN's own update traffic → funny failures; scope rules properly

## Stretch goals

- Custom URL categories + block page
- Data Filtering profile (DLP-style pattern match) on outbound traffic

## Evidence to keep

`configs/` (exported PAN config) · `captures/` (decrypted vs encrypted TLS) · `notes.md` (app-dependency chain, user mapping flow, decryption trust chain)

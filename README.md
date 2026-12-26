<p align="right"><strong>English</strong> · <a href="./README.es.md">Español</a></p>

# Mini-VPC Linux Hardening Lab

Infrastructure and defensive security lab replicating a cloud-style **Public/Private Subnet (VPC)** architecture locally, featuring VLSM routing, NAT, resilient LVM storage, and layered defense-in-depth across **Ubuntu 26.04** (`bastion-gw`) and **Rocky Linux 9.9** (`app-priv-01`).

> **Scope note:** Built and hardened manually to verify each Linux subsystem first-hand (networking, storage, MAC, `systemd`, firewalling, and forensics). Every exported config lives under `configs/`, and every control is backed by *Before vs. After* outputs and adversarial test evidence under `evidence/`.

## Network Architecture (Non-Overlapping VLSM)

```mermaid
flowchart LR
    ADMIN["Admin Host (Windows)<br/>10.10.0.33/28"] -->|"SSH TCP/2222 (ed25519)<br/>ProxyJump / -L :8080"| BASTION
    subgraph EDGE["edge-net: 10.10.0.32/28 (Public-facing)"]
        BASTION["bastion-gw (Ubuntu 26.04)<br/>ens33: 10.10.0.35/28<br/>ens34: 10.10.0.1/27<br/>ip_forward=1 · nftables NAT"]
    end
    subgraph PRIV["private-net: 10.10.0.0/27 (Isolated)"]
        APP["app-priv-01 (Rocky Linux 9.9)<br/>ens160: 10.10.0.10/27 · GW: 10.10.0.1<br/>ops-api on 127.0.0.1:8080 (uid 997)"]
        LVM["NVMe 10 GiB (GPT → vg_srv)<br/>lv_app_data (4G XFS) → /srv/app-data<br/>lv_app_logs (2G XFS) → /var/log/journal<br/>snap_pre_hardening (1G CoW)"]
        APP --- LVM
    end
    BASTION -->|"Internal SSH / Forwarded traffic"| APP
    BASTION -->|"SNAT Masquerade"| INET["Internet / Package Repos"]
```

## Verifiable Results (Before vs. After)

| Security Control | Baseline (`Before` — Phase 0) | Hardened (`After` — Phase 6) | Evidence |
| :--- | :--- | :--- | :--- |
| **Lynis Index (`bastion-gw`)** | `58 / 100` (257 tests, 1 warning, 47 suggestions) | `64 / 100` (258 tests) — **`+6` pts** | [before](./evidence/00-baseline/bastion-gw/lynis-before.txt) · [after](./evidence/01-after/bastion-gw/lynis-report.txt) |
| **Lynis Index (`app-priv-01`)** | `67 / 100` (244 tests) | `71 / 100` (244 tests) — **`+4` pts** | [before](./evidence/00-baseline/app-priv-01/lynis-before.txt) · [after](./evidence/01-after/app-priv-01/lynis-report.txt) |
| **Exposed Ports (`bastion-gw`)** | `22/TCP` open; `8080` & `2222` closed (`Connection refused` on `2222`) | Only `2222/TCP` open; `22` & `8080` silently dropped (`drop`) | [scan-before](./evidence/00-baseline/bastion-gw/portscan-before.txt) · [2222-before](./evidence/00-baseline/bastion-gw/ssh2222-refused-before.txt) · [scan-after](./evidence/02-adversarial-tests/03-portscan.txt) · [tcpdump](./evidence/02-adversarial-tests/03-tcpdump-bastion.txt) |
| **SSH Access** | Port `22`, password auth enabled, unhardened | `ed25519` key + `ProxyJump`; `root` and password rejected | [root-denied](./evidence/02-adversarial-tests/01-ssh-root-denied.txt) · [password-denied](./evidence/02-adversarial-tests/01-ssh-password-denied.txt) |
| **`ops-api` (`:8080`)** | N/A | Bound to `127.0.0.1:8080` (`uid: 997`); reachable only via `-L` tunnel | [tunnel-ok](./evidence/02-adversarial-tests/01-ssh-tunnel-ok.txt) |
| **SSH Brute Force (simulated)** | No mitigation (`fail2ban` absent) | `@ssh_denylist` blocked from the 4th attempt (9 `timed out`); `fail2ban` + `nftables` | [client-log](./evidence/02-adversarial-tests/02-bruteforce-client.txt) · [fail2ban-ban](./evidence/02-adversarial-tests/02-fail2ban-ban.txt) · [nft-denylist](./evidence/02-adversarial-tests/02-nft-denylist.txt) |
| **Firewall & Kernel** | `bastion-gw`: `nftables` (`policy accept`) + NAT; `app-priv-01`: base `firewalld` | Stateful `nftables` (`policy drop` on `input`/`forward`) + persistent `sysctl` | [net-before](./evidence/00-baseline/bastion-gw/network.txt) · [sockets-before](./evidence/00-baseline/app-priv-01/sockets-services-before.txt) · [phase4-test](./evidence/02-tests/phase4-firewall-and-sysctl.txt) |
| **Local Isolation & Permissions** | Basic DAC | Granular `sudoers`, POSIX ACLs, SGID/Sticky Bit, `chattr +i` | [isolation](./evidence/02-adversarial-tests/04-permissions-isolation.txt) · [iam-test](./evidence/02-tests/phase2-iam-and-permissions.txt) |
| **Forensics & MAC** | No custom `auditd` rules | `auditd` (`ausearch` tracking `auid`/`uid`), persistent `journald` on LVM, SELinux `Enforcing` / AppArmor | [auditd-rules](./evidence/02-adversarial-tests/05-auditd-rules.txt) · [ausearch](./evidence/02-adversarial-tests/05-ausearch-forensics.txt) · [phase5-test](./evidence/02-tests/phase5-defense-in-depth.txt) |
| **LVM Recovery** | No dedicated volume or rollback test | Intact CoW rollback verified via SHA-256 after simulated corruption | [rollback-log](./evidence/02-adversarial-tests/06-lvm-rollback-log.txt) · [hash-before](./evidence/02-adversarial-tests/06-lvm-hash-before.txt) · [hash-after](./evidence/02-adversarial-tests/06-lvm-hash-after.txt) · [summary](./evidence/02-adversarial-tests/06-lvm-summary.txt) |

> **Methodology:** *Before* baselines were captured against a clean Phase 0 state (initial `bastion-gw` snapshot with `99-router.conf` + `nftables-nat-base.conf`, and a temporary identical `Rocky Linux 9.9 Minimal` VM inside `private-net`). `bastion-gw` scores lower than `app-priv-01` due to a different test battery, the requirement to keep `net.ipv4.ip_forward = 1` for routing/NAT, and additional local controls on `app-priv-01` (`auditd`, SELinux `Enforcing`, dedicated LVM layout). Because the Lynis index only evaluates local host controls, perimeter defense, network isolation, and recovery are validated separately via `evidence/02-adversarial-tests/`.

## Key Decisions & Trade-offs

* **`ProxyJump` over key copying / agent forwarding:** Private keys stay on the admin workstation, eliminating credential exposure if the bastion is compromised (client template in [`configs/client/ssh-config.example`](./configs/client/ssh-config.example)).
* **Custom SSH port (`2222/TCP`) via `systemd` socket override:** Treated strictly as noise reduction, not a security boundary; actual access control relies on `ed25519` keys, disabled root/password auth, `nftables` `policy drop`, and `fail2ban`. On Ubuntu 26.04, the listening port is overridden cleanly via [`ssh-socket-override.conf`](./configs/bastion-gw/systemd/ssh-socket-override.conf) to respect socket-activated SSH.
* **Standalone stateful `nftables` with default `drop`:** Single, explicit ruleset for filtering and NAT (`masquerade`) on both hosts instead of mixing wrappers (`firewalld` replaced by [`nftables.conf`](./configs/app-priv-01/nftables/nftables.conf) on `app-priv-01`).
* **Dedicated `lv_app_logs` on LVM:** Isolating `/var/log/journal` prevents log spikes from exhausting the root filesystem, while `UUID` mounts in `/etc/fstab` avoid device-name drift across reboots.
* **Loopback-only `ops-api` (`127.0.0.1:8080`):** Keeps the service off `private-net` altogether; administrative access happens strictly through SSH local port forwarding (`-L`), avoiding extra firewall rules or reverse-proxy exposure.
* **Mixed-distro lab (Ubuntu + Rocky Linux 9):** Deliberately exercises both Debian/AppArmor and RHEL/SELinux operational models (`dnf-automatic`, `auditd`, `SELinux Enforcing`) in one topology.

## Implementation Summary

* **Phase 0 — Networking:** VLSM subnets (`10.10.0.32/28`, `10.10.0.0/27`), `ip_forward=1`, and `nftables` SNAT masquerade on `bastion-gw`.
* **Phase 1 — Storage:** GPT partitioning (`parted`), LVM (`vg_srv`, `lv_app_data`, `lv_app_logs` with XFS), persistent `UUID` mounts in `/etc/fstab`, persistent `journald`, and CoW snapshot `snap_pre_hardening`.
* **Phase 2 — IAM & Service Hardening:** Security-only `dnf-automatic`, `umask 027`, RBAC and granular `sudoers` for `deploy`, SGID/Sticky Bit, inherited POSIX ACLs, `chattr +i`, sandboxed `ops-api.service` with `cgroups` (`MemoryMax`/`CPUQuota`), and `ops-healthcheck.timer`.
* **Phase 3 — Remote Access:** SSH hardening (`ed25519`, `ProxyJump`, `-L` tunnels).
* **Phase 4 — Perimeter & Kernel:** `nftables` default `drop` policy and persistent `sysctl` hardening.
* **Phase 5 — Detection & Confinement:** `fail2ban` integrated with `nftables` (`@ssh_denylist`), custom `auditd` rules, and `SELinux Enforcing`.
* **Phase 6 — Validation:** *Before vs. After* Lynis benchmarks, adversarial testing, and SHA-256-verified LVM rollback.

## Repository Layout

```text
.
├── app/                              # Demo service & healthcheck deployed on app-priv-01
│   ├── app.conf
│   ├── ops-api.py
│   └── ops-healthcheck.sh
├── configs/
│   ├── app-priv-01/                  # auditd, dnf, fstab, nftables, profile.d, ssh, sudoers, sysctl, systemd
│   ├── bastion-gw/                   # fail2ban, nftables, ssh, sysctl, systemd + Phase 0 baseline router/NAT files
│   └── client/
│       └── ssh-config.example        # Sanitized ProxyJump & local port-forwarding template
└── evidence/
    ├── 00-baseline/                  # Phase 0 captures (app-priv-01/ and bastion-gw/)
    ├── 01-after/                     # Post-hardening Lynis reports
    ├── 02-tests/                     # Functional checks per phase (Phases 2–5)
    └── 02-adversarial-tests/         # SSH denial, brute force, port scans, ACL isolation, forensics, LVM rollback
```

## Known Limitations

* **LVM snapshot retention:** `snap_pre_hardening` (1 GiB CoW) is strictly for short-lived rollback windows during maintenance; in production it should be merged or removed once validated to avoid CoW I/O overhead or snapshot invalidation if it fills up.

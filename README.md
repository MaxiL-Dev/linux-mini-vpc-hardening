# Mini-VPC Linux Hardening Lab (Ubuntu 26.04 Bastion + Rocky Linux 9.9)

Laboratorio de infraestructura y seguridad defensiva que replica localmente una arquitectura **Public/Private Subnet** (patrón VPC en Cloud) con enrutamiento, NAT, almacenamiento resiliente con LVM y defensa en profundidad por capas.

## Arquitectura de Red (VLSM sin colisiones)

```mermaid
flowchart LR
    ADMIN["Host Admin (Windows)<br/>10.10.0.33/28"] -->|"SSH / ProxyJump"| BASTION
    subgraph EDGE["edge-net: 10.10.0.32/28"]
        BASTION["bastion-gw (Ubuntu 26.04)<br/>ens33: 10.10.0.35/28<br/>ens34: 10.10.0.1/27<br/>ip_forward=1 + nftables NAT"]
    end
    subgraph PRIV["private-net: 10.10.0.0/27 (Aislada)"]
        APP["app-priv-01 (Rocky Linux 9.9)<br/>ens160: 10.10.0.10/27<br/>GW: 10.10.0.1"]
        LVM["NVMe 10 GiB (GPT -> vg_srv)<br/>lv_app_data (4G XFS) -> /srv/app-data<br/>lv_app_logs (2G XFS) -> /var/log/journal<br/>snap_pre_hardening (1G CoW)"]
        APP --- LVM
    end
    BASTION -->|"Tráfico interno"| APP
    BASTION -->|"SNAT Masquerade"| INET["Internet / Repositorios"]
```

## Resultados Verificables (Before vs. After)

| Indicador de Seguridad | Baseline (`Before` — Fase 0) | Hardened (`After` — Fase 6) | Evidencia en Repo |
| :--- | :--- | :--- | :--- |
| **Lynis Hardening Index (`bastion-gw` — Ubuntu 26.04)** | `58 / 100` (257 tests, 1 warning, 47 sugerencias) | `64 / 100` (258 tests) — **`+6` pts** | `evidence/00-baseline/bastion-gw-lynis-before.txt`, `evidence/01-after/bastion-gw/lynis-report.txt` |
| **Lynis Hardening Index (`app-priv-01` — Rocky Linux 9.9)** | `67 / 100` (244 tests) | `71 / 100` (244 tests) — **`+4` pts** | `evidence/00-baseline/app-priv-01-lynis-before.txt`, `evidence/01-after/app-priv-01/lynis-report.txt` |
| **Puertos expuestos al exterior (`bastion-gw`)** | `22/TCP` abierto; `8080` y `2222` cerrados (`Connection refused` en `2222`) | Solo `2222/TCP` abierto; `22` y `8080` descartados en silencio (`drop`) | `evidence/00-baseline/bastion-gw-portscan-before.txt`, `bastion-gw-ssh2222-refused-before.txt`, `evidence/02-adversarial-tests/03-portscan.txt`, `03-tcpdump-bastion.txt` |
| **Acceso SSH** | Puerto `22`, autenticación por contraseña habilitada, sin hardening | Clave `ed25519` + `ProxyJump`; `root` y contraseña rechazados | `evidence/02-adversarial-tests/01-ssh-root-denied.txt`, `01-ssh-password-denied.txt` |
| **Acceso a `ops-api` (`:8080`)** | N/A | Bind en `127.0.0.1:8080` (`uid: 997`), acceso exclusivo vía túnel `-L` | `evidence/02-adversarial-tests/01-ssh-tunnel-ok.txt` |
| **Fuerza bruta SSH (simulada)** | Sin mitigación (`fail2ban` no instalado) | `@ssh_denylist` cortó desde el 4.º intento (9 `timed out`); `fail2ban` integrado con `nftables` | `evidence/02-adversarial-tests/02-bruteforce-client.txt`, `02-nft-denylist.txt` |
| **Firewall y kernel** | `bastion-gw`: `nftables` (`policy accept`) + NAT; `app-priv-01`: `firewalld` base | `nftables` stateful (`policy drop` en `input`/`forward`) + `sysctl` persistente | `evidence/00-baseline/bastion-gw-network.txt`, `app-priv-01-sockets-services-before.txt`, `evidence/02-tests/phase4-firewall-and-sysctl.txt` |
| **Aislamiento local y permisos** | DAC básico | `sudoers` granular, ACLs POSIX, SGID/Sticky Bit y `chattr +i` | `evidence/02-adversarial-tests/04-permissions-isolation.txt` |
| **Auditoría forense y MAC** | Sin reglas `auditd` personalizadas | `auditd` (`ausearch` con `auid`/`uid`), `journald` persistente en LVM, SELinux `Enforcing` / AppArmor | `evidence/02-adversarial-tests/05-ausearch-forensics.txt`, `evidence/02-tests/phase5-defense-in-depth.txt` |
| **Recuperación operativa (LVM)** | Sin volumen dedicado ni prueba de reversión | Rollback CoW íntegro verificado con SHA-256 tras corrupción simulada | `evidence/02-adversarial-tests/06-lvm-rollback-log.txt`, `06-lvm-summary.txt` |

> *Nota metodológica:* Las mediciones *Before* se reconstruyeron sobre el estado limpio de Fase 0 (snapshot inicial de `bastion-gw` con `99-router.conf` + `nftables-nat-base.conf`, y una VM temporal `Rocky Linux 9.9 Minimal` idéntica en `private-net`). `bastion-gw` puntúa por debajo de `app-priv-01` por la distinta batería de pruebas, por mantener `net.ipv4.ip_forward = 1` (obligatorio para su rol de router/NAT) y porque `app-priv-01` concentra controles locales adicionales (`auditd`, SELinux `Enforcing` y almacenamiento LVM dedicado). Asimismo, el índice numérico de `lynis` refleja únicamente controles locales del host; la defensa perimetral, el aislamiento de red y la capacidad de recuperación se validan mediante las pruebas adversarias de `evidence/02-adversarial-tests/`.

## Progreso por Fases

- [x] **Fase 0:** Segmentación VLSM (`10.10.0.32/28` y `10.10.0.0/27`), `ip_forward=1` y `masquerade` con `nftables` en `bastion-gw`.
- [x] **Fase 1:** Particionado GPT (`parted`), LVM (`vg_srv`, `lv_app_data`, `lv_app_logs` en XFS), montaje persistente por `UUID` en `/etc/fstab`, `journald` en disco y snapshot CoW `snap_pre_hardening`.
- [x] **Fase 2:** `dnf-automatic` (solo seguridad), `umask 027`, RBAC y `sudoers` granular para `deploy`, permisos especiales (`SGID`/`Sticky Bit`), ACLs POSIX con herencia, `chattr +i`, servicio `ops-api.service` con sandboxing + `cgroups` (`MemoryMax`/`CPUQuota`) y `ops-healthcheck.timer`.
- [x] **Fase 3:** Endurecimiento SSH (`ed25519`, `ProxyJump`, túneles `-L`).
- [x] **Fase 4:** Firewall `nftables` con `policy drop` y hardening de kernel (`sysctl`).
- [x] **Fase 5:** Detección activa y confinamiento (`fail2ban`, `auditd`, `SELinux Enforcing`).
- [x] **Fase 6:** Auditoría `Before vs. After` (`lynis`), pruebas adversarias y prueba de rollback LVM.

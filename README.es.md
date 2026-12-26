<p align="right"><a href="https://github.com/MaxiL-Dev/linux-mini-vpc-hardening">English</a> · <strong>Español</strong></p>

# Mini-VPC Linux Hardening Lab

Laboratorio de infraestructura y seguridad defensiva que replica localmente una arquitectura **Public/Private Subnet (VPC)** al estilo Cloud, con enrutamiento VLSM, NAT, almacenamiento resiliente con LVM y defensa en profundidad por capas sobre **Ubuntu 26.04** (`bastion-gw`) y **Rocky Linux 9.9** (`app-priv-01`).

> **Nota de alcance:** Construido y endurecido de forma manual para verificar cada subsistema de Linux de primera mano (redes, almacenamiento, MAC, `systemd`, firewall y forense). Todas las configuraciones exportadas viven en `configs/`, y cada control está respaldado por mediciones *Before vs. After* y pruebas adversarias en `evidence/`.

## Arquitectura de Red (VLSM sin colisiones)

```mermaid
flowchart LR
    ADMIN["Host Admin (Windows)<br/>10.10.0.33/28"] -->|"SSH TCP/2222 (ed25519)<br/>ProxyJump / -L :8080"| BASTION
    subgraph EDGE["edge-net: 10.10.0.32/28 (Externa)"]
        BASTION["bastion-gw (Ubuntu 26.04)<br/>ens33: 10.10.0.35/28<br/>ens34: 10.10.0.1/27<br/>ip_forward=1 · nftables NAT"]
    end
    subgraph PRIV["private-net: 10.10.0.0/27 (Aislada)"]
        APP["app-priv-01 (Rocky Linux 9.9)<br/>ens160: 10.10.0.10/27 · GW: 10.10.0.1<br/>ops-api en 127.0.0.1:8080 (uid 997)"]
        LVM["NVMe 10 GiB (GPT → vg_srv)<br/>lv_app_data (4G XFS) → /srv/app-data<br/>lv_app_logs (2G XFS) → /var/log/journal<br/>snap_pre_hardening (1G CoW)"]
        APP --- LVM
    end
    BASTION -->|"SSH interno / Tráfico reenviado"| APP
    BASTION -->|"SNAT Masquerade"| INET["Internet / Repositorios"]
```

## Resultados Verificables (Before vs. After)

| Indicador de Seguridad | Baseline (`Before` — Fase 0) | Hardened (`After` — Fase 6) | Evidencia |
| :--- | :--- | :--- | :--- |
| **Índice Lynis (`bastion-gw`)** | `58 / 100` (257 tests, 1 warning, 47 sugerencias) | `64 / 100` (258 tests) — **`+6` pts** | [before](./evidence/00-baseline/bastion-gw/lynis-before.txt) · [after](./evidence/01-after/bastion-gw/lynis-report.txt) |
| **Índice Lynis (`app-priv-01`)** | `67 / 100` (244 tests) | `71 / 100` (244 tests) — **`+4` pts** | [before](./evidence/00-baseline/app-priv-01/lynis-before.txt) · [after](./evidence/01-after/app-priv-01/lynis-report.txt) |
| **Puertos expuestos (`bastion-gw`)** | `22/TCP` abierto; `8080` y `2222` cerrados (`Connection refused` en `2222`) | Solo `2222/TCP` abierto; `22` y `8080` descartados en silencio (`drop`) | [scan-before](./evidence/00-baseline/bastion-gw/portscan-before.txt) · [2222-before](./evidence/00-baseline/bastion-gw/ssh2222-refused-before.txt) · [scan-after](./evidence/02-adversarial-tests/03-portscan.txt) · [tcpdump](./evidence/02-adversarial-tests/03-tcpdump-bastion.txt) |
| **Acceso SSH** | Puerto `22`, autenticación por contraseña habilitada, sin hardening | Clave `ed25519` + `ProxyJump`; `root` y contraseña rechazados | [root-denied](./evidence/02-adversarial-tests/01-ssh-root-denied.txt) · [password-denied](./evidence/02-adversarial-tests/01-ssh-password-denied.txt) |
| **`ops-api` (`:8080`)** | N/A | Bind en `127.0.0.1:8080` (`uid: 997`); acceso exclusivo vía túnel `-L` | [tunnel-ok](./evidence/02-adversarial-tests/01-ssh-tunnel-ok.txt) |
| **Fuerza bruta SSH (simulada)** | Sin mitigación (`fail2ban` ausente) | `@ssh_denylist` cortó desde el 4.º intento (9 `timed out`); `fail2ban` + `nftables` | [client-log](./evidence/02-adversarial-tests/02-bruteforce-client.txt) · [fail2ban-ban](./evidence/02-adversarial-tests/02-fail2ban-ban.txt) · [nft-denylist](./evidence/02-adversarial-tests/02-nft-denylist.txt) |
| **Firewall y kernel** | `bastion-gw`: `nftables` (`policy accept`) + NAT; `app-priv-01`: `firewalld` base | `nftables` stateful (`policy drop` en `input`/`forward`) + `sysctl` persistente | [net-before](./evidence/00-baseline/bastion-gw/network.txt) · [sockets-before](./evidence/00-baseline/app-priv-01/sockets-services-before.txt) · [phase4-test](./evidence/02-tests/phase4-firewall-and-sysctl.txt) |
| **Aislamiento local y permisos** | DAC básico | `sudoers` granular, ACLs POSIX, SGID/Sticky Bit y `chattr +i` | [isolation](./evidence/02-adversarial-tests/04-permissions-isolation.txt) · [iam-test](./evidence/02-tests/phase2-iam-and-permissions.txt) |
| **Auditoría forense y MAC** | Sin reglas `auditd` personalizadas | `auditd` (`ausearch` con `auid`/`uid`), `journald` persistente en LVM, SELinux `Enforcing` / AppArmor | [auditd-rules](./evidence/02-adversarial-tests/05-auditd-rules.txt) · [ausearch](./evidence/02-adversarial-tests/05-ausearch-forensics.txt) · [phase5-test](./evidence/02-tests/phase5-defense-in-depth.txt) |
| **Recuperación (LVM)** | Sin volumen dedicado ni prueba de reversión | Rollback CoW íntegro verificado con SHA-256 tras corrupción simulada | [rollback-log](./evidence/02-adversarial-tests/06-lvm-rollback-log.txt) · [hash-before](./evidence/02-adversarial-tests/06-lvm-hash-before.txt) · [hash-after](./evidence/02-adversarial-tests/06-lvm-hash-after.txt) · [summary](./evidence/02-adversarial-tests/06-lvm-summary.txt) |

> **Nota metodológica:** Las mediciones *Before* se reconstruyeron sobre el estado limpio de Fase 0 (snapshot inicial de `bastion-gw` con `99-router.conf` + `nftables-nat-base.conf`, y una VM temporal `Rocky Linux 9.9 Minimal` idéntica en `private-net`). `bastion-gw` puntúa por debajo de `app-priv-01` por la distinta batería de pruebas, por mantener `net.ipv4.ip_forward = 1` (obligatorio para su rol de router/NAT) y porque `app-priv-01` concentra controles locales adicionales (`auditd`, SELinux `Enforcing` y almacenamiento LVM dedicado). Asimismo, el índice numérico de `lynis` refleja únicamente controles locales del host; la defensa perimetral, el aislamiento de red y la capacidad de recuperación se validan mediante las pruebas adversarias de `evidence/02-adversarial-tests/`.

## Decisiones clave y trade-offs

* **`ProxyJump` en lugar de copiar llaves o usar *agent forwarding*:** Las llaves privadas permanecen en la estación de administración, eliminando la exposición de credenciales si el bastión se ve comprometido (plantilla en [`configs/client/ssh-config.example`](./configs/client/ssh-config.example)).
* **Puerto SSH personalizado (`2222/TCP`) vía *override* de socket en `systemd`:** Tratado estrictamente como reducción de ruido, no como límite de seguridad; el control real recae en claves `ed25519`, deshabilitación de `root` y contraseñas, `nftables` con `policy drop` y `fail2ban`. En Ubuntu 26.04 el puerto se redefine mediante [`ssh-socket-override.conf`](./configs/bastion-gw/systemd/ssh-socket-override.conf) para respetar *socket activation*.
* **`nftables` stateful independiente con política `drop` por defecto:** Conjunto de reglas único y explícito para filtrado y NAT (`masquerade`) en ambos hosts en lugar de mezclar *wrappers* (`firewalld` reemplazado por [`nftables.conf`](./configs/app-priv-01/nftables/nftables.conf) en `app-priv-01`).
* **`lv_app_logs` dedicado en LVM:** Aislar `/var/log/journal` evita que picos de logs llenen el sistema de archivos raíz, mientras que los montajes por `UUID` en `/etc/fstab` previenen cambios en el nombre de dispositivo tras reinicios.
* **`ops-api` solo en loopback (`127.0.0.1:8080`):** Mantiene el servicio completamente fuera de `private-net`; el acceso administrativo ocurre únicamente mediante *local port forwarding* SSH (`-L`), evitando reglas de firewall adicionales o exponer un proxy inverso.
* **Laboratorio mixto (Ubuntu + Rocky Linux 9):** Ejercita de forma deliberada tanto el modelo Debian/AppArmor como RHEL/SELinux (`dnf-automatic`, `auditd`, `SELinux Enforcing`) dentro de una misma topología.

## Resumen de implementación

* **Fase 0 — Redes:** Subredes VLSM (`10.10.0.32/28` y `10.10.0.0/27`), `ip_forward=1` y `masquerade` con `nftables` en `bastion-gw`.
* **Fase 1 — Almacenamiento:** Particionado GPT (`parted`), LVM (`vg_srv`, `lv_app_data`, `lv_app_logs` en XFS), montaje persistente por `UUID` en `/etc/fstab`, `journald` en disco y snapshot CoW `snap_pre_hardening`.
* **Fase 2 — IAM y hardening de servicios:** `dnf-automatic` (solo seguridad), `umask 027`, RBAC y `sudoers` granular para `deploy`, permisos especiales (`SGID`/`Sticky Bit`), ACLs POSIX con herencia, `chattr +i`, servicio `ops-api.service` con sandboxing + `cgroups` (`MemoryMax`/`CPUQuota`) y `ops-healthcheck.timer`.
* **Fase 3 — Acceso remoto:** Endurecimiento SSH (`ed25519`, `ProxyJump`, túneles `-L`).
* **Fase 4 — Perímetro y kernel:** Firewall `nftables` con `policy drop` y hardening de kernel (`sysctl`).
* **Fase 5 — Detección y confinamiento:** `fail2ban` integrado con `nftables` (`@ssh_denylist`), reglas `auditd` personalizadas y `SELinux Enforcing`.
* **Fase 6 — Validación:** Auditoría `Before vs. After` (`lynis`), pruebas adversarias y prueba de rollback LVM verificada con SHA-256.

## Estructura del repositorio

```text
.
├── app/                              # Servicio demo y healthcheck desplegados en app-priv-01
│   ├── app.conf
│   ├── ops-api.py
│   └── ops-healthcheck.sh
├── configs/
│   ├── app-priv-01/                  # auditd, dnf, fstab, nftables, profile.d, ssh, sudoers, sysctl, systemd
│   ├── bastion-gw/                   # fail2ban, nftables, ssh, sysctl, systemd + archivos base de router/NAT (Fase 0)
│   └── client/
│       └── ssh-config.example        # Plantilla sanitizada de ProxyJump y port forwarding local
└── evidence/
    ├── 00-baseline/                  # Capturas de Fase 0 (app-priv-01/ y bastion-gw/)
    ├── 01-after/                     # Reportes de Lynis post-hardening
    ├── 02-tests/                     # Validaciones funcionales por fase (Fases 2–5)
    └── 02-adversarial-tests/         # Rechazo SSH, fuerza bruta, escaneo de puertos, ACLs, forense y rollback LVM
```

## Limitaciones conocidas

* **Retención del snapshot LVM:** `snap_pre_hardening` (1 GiB CoW) es estrictamente para ventanas cortas de rollback durante mantenimiento; en producción debe fusionarse o eliminarse una vez validado para evitar penalización de I/O o invalidación del snapshot si se llena.
# Mini-VPC Linux Hardening Lab (Ubuntu 24.04 Bastion + Rocky Linux 9)

Laboratorio de infraestructura y seguridad defensiva que replica localmente una arquitectura **Public/Private Subnet** (patrón VPC en Cloud) con enrutamiento, NAT, almacenamiento resiliente con LVM y defensa en profundidad por capas.

## Arquitectura de Red (VLSM sin colisiones)

```mermaid
flowchart LR
    ADMIN["Host Admin (Windows)<br/>10.10.0.33/28"] -->|"SSH / ProxyJump"| BASTION
    subgraph EDGE["edge-net: 10.10.0.32/28"]
        BASTION["bastion-gw (Ubuntu 24.04)<br/>ens33: 10.10.0.35/28<br/>ens34: 10.10.0.1/27<br/>ip_forward=1 + nftables NAT"]
    end
    subgraph PRIV["private-net: 10.10.0.0/27 (Aislada)"]
        APP["app-priv-01 (Rocky Linux 9)<br/>ens160: 10.10.0.10/27<br/>GW: 10.10.0.1"]
        LVM["NVMe 10 GiB (GPT -> vg_srv)<br/>lv_app_data (4G XFS) -> /srv/app-data<br/>lv_app_logs (2G XFS) -> /var/log/journal<br/>snap_pre_hardening (1G CoW)"]
        APP --- LVM
    end
    BASTION -->|"Tráfico interno"| APP
    BASTION -->|"SNAT Masquerade"| INET["Internet / Repositorios"]
```

## Progreso por Fases

- [x] **Fase 0:** Segmentación VLSM (`10.10.0.32/28` y `10.10.0.0/27`), `ip_forward=1` y `masquerade` con `nftables` en `bastion-gw`.
- [x] **Fase 1:** Particionado GPT (`parted`), LVM (`vg_srv`, `lv_app_data`, `lv_app_logs` en XFS), montaje persistente por `UUID` en `/etc/fstab`, `journald` en disco y snapshot CoW `snap_pre_hardening`.
- [x] **Fase 2:** `dnf-automatic` (solo seguridad), `umask 027`, RBAC y `sudoers` granular para `deploy`, permisos especiales (`SGID`/`Sticky Bit`), ACLs POSIX con herencia, `chattr +i`, servicio `ops-api.service` con sandboxing + `cgroups` (`MemoryMax`/`CPUQuota`) y `ops-healthcheck.timer`.
- [x] **Fase 3:** Endurecimiento SSH (`ed25519`, `ProxyJump`, túneles `-L`).
- [x] **Fase 4:** Firewall `nftables` con `policy drop` y hardening de kernel (`sysctl`).
- [x] **Fase 5:** Detección activa y confinamiento (`fail2ban`, `auditd`, `SELinux Enforcing`).
- [ ] **Fase 6:** Auditoría `Before vs. After` (`lynis`) y prueba de rollback LVM.


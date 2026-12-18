# Roadmap

**Goal:** take over Warewulf administration on Sol (Warewulf **4.6.2**, Rocky 8 + Rocky 9, iPXE, Slurm, Ansible-managed) with confidence in day-2 ops, images/overlays, and boot troubleshooting.

**Budget:** 24 sessions × 30–60 min (aim ~45), 3–4 sessions/week → **~6–8 weeks**.

**Labs:**

| Phase | Where | Arch | Why |
|---|---|---|---|
| A (weeks 1–4) | MacBook M3 Pro → one Lima Rocky 9 VM with nested KVM; Warewulf server + libvirt node VMs inside it | aarch64 | Zero hardware, snapshot-able, fast reset |
| B (week 5) | UM890 Pro = server (2 NICs), G3 Plus = diskless node, 2.5G switch | x86_64 | Matches Sol: real firmware PXE, real NICs |
| C (week 6+) | Sol (read-only recon) + lab | both | Map what you learned onto production |

> Warewulf's behavior is identical on aarch64 and x86_64 — only the iPXE binary (`arm64-efi/snponly.efi` vs `ipxe-snponly-x86_64.efi`) and image platform differ. Nothing from Phase A is wasted.

---

## Session plan

| # | Module | Session | Done when… |
|---|---|---|---|
| [1](modules/01-mac-lab/s01.md) | [01](modules/01-mac-lab/index.md) | Create the Lima VM, prove `/dev/kvm` | `virt-host-validate qemu` passes KVM checks |
| [2](modules/01-mac-lab/s02.md) | 01 | Libvirt isolated network + empty PXE VM | Node VM console shows a PXE/DHCP attempt timing out |
| [3](modules/02-install/s03.md) | [02](modules/02-install/index.md) | Install Warewulf 4.6.2, edit `warewulf.conf`, `wwctl configure --all` | `dhcpd`, `tftp`, `warewulfd` all active |
| [4](modules/02-install/s04.md) | 02 | Import Rocky 9 image, add n1, first boot | `ssh n1` as root works |
| [5](modules/02-install/s05.md) | 02 | Anatomy tour: where every file lives | You can draw the boot chain from memory |
| [6](modules/03-nodes-images/s06.md) | [03](modules/03-nodes-images/index.md) | Nodes & profiles: ranges, `--all`, edit/export | n1–n3 defined, you can explain each field's source |
| [7](modules/03-nodes-images/s07.md) | 03 | Image shell/exec, packages, excludes, rebuild | A package you added is on n1 after reboot |
| [8](modules/03-nodes-images/s08.md) | 03 | Kernels + a Rocky 8 image side by side | n1 on Rocky 9, n2 on Rocky 8 |
| [9](modules/04-overlays/s09.md) | [04](modules/04-overlays/index.md) | Overlay tour: distro vs site, `--render` | You can render any overlay file for any node |
| [10](modules/04-overlays/s10.md) | 04 | Write a template overlay + tags + a `site` profile | Per-node motd shows tag-driven content |
| [11](modules/04-overlays/s11.md) | 04 | Slurm/munge overlay, ownership, UID sync | `munge -n \| ssh n1 unmunge` succeeds |
| [12](modules/04-overlays/s12.md) | 04 | Runtime overlays & wwclient | A change lands on a running node with no reboot |
| [13](modules/05-troubleshooting/s13.md) | [05](modules/05-troubleshooting/index.md) | Boot chain + tools (tcpdump, journal, curl, node status) | You know which tool answers which stage |
| [14](modules/05-troubleshooting/s14.md) | 05 | Break/fix round 1 (DHCP, TFTP, firewall) | Diagnosed each fault from symptoms only |
| [15](modules/05-troubleshooting/s15.md) | 05 | Break/fix round 2 (warewulfd, node identity, image, overlay) | Same |
| [16](modules/05-troubleshooting/s16.md) | 05 | Node-side debugging: manual iPXE, `rdinit=/bin/sh` | You booted a node by hand from the iPXE shell |
| [17](modules/06-pc-lab/s17.md) | [06](modules/06-pc-lab/index.md) | Rocky 9 on UM890 Pro, dual-NIC networking | Cluster NIC at 10.0.0.1, isolated switch |
| [18](modules/06-pc-lab/s18.md) | 06 | Install Warewulf + x86_64 image | Speed-run of sessions 3–4 in < 45 min |
| [19](modules/06-pc-lab/s19.md) | 06 | G3 Plus firmware + `--discoverable` boot | Real PC boots diskless |
| [20](modules/06-pc-lab/s20.md) | 06 | Real-hardware gotchas + rebuild drill | You've rebuilt the server from notes |
| [21](modules/07-day2-sol/s21.md) | [07](modules/07-day2-sol/index.md) | Day-2 runbook: add/replace node, kernel rollout, rollback | Kernel update canaried and rolled back |
| [22](modules/07-day2-sol/s22.md) | 07 | Backup/restore + upgrade 4.6.2 → newer 4.6.x | `wwctl upgrade` done in lab, diffs understood |
| [23](modules/07-day2-sol/s23.md) | 07 | Sol recon (read-only) + Ansible mapping | Filled-in "Sol fact sheet" |
| [24](modules/07-day2-sol/s24.md) | 07 | Capstone: rebuild lab via your own Ansible/runbook | Lab comes up hands-off |

**Tip:** each session page has a **Notes** box at the bottom. End every session with three lines: *what I did / what surprised me / open question for the current admin.*

---
## Mental model (memorize this)

```
Firmware PXE ──DHCP──▶ dhcpd (warewulf.conf + nodes.conf → dhcpd.conf)
      │                    "next-server 10.0.0.1, filename = iPXE binary"
      └──TFTP──▶ /var/lib/tftpboot/warewulf/<ipxe binary>
iPXE ──DHCP again──▶ chain http://10.0.0.1:9873/provision/<MAC>?stage=ipxe
      └──HTTP──▶ warewulfd serves: kernel │ image (rootfs) │ system overlay │ runtime overlay
Kernel + initramfs(=image+overlays) ──▶ wwinit (/warewulf/…) sets up root (tmpfs/initramfs)
      └──▶ systemd ──▶ wwclient pulls runtime overlay every ~60s
```

Everything you configure maps to one box above:

| You edit | Lands in |
|---|---|
| `/etc/warewulf/warewulf.conf` | server IP, DHCP range, TFTP/iPXE map, NFS exports |
| `/etc/warewulf/nodes.conf` (via `wwctl node/profile`) | per-node identity, image, overlays, kernel args |
| `/var/lib/warewulf/chroots/<image>/rootfs` | node OS (via `wwctl image shell/exec`) |
| `/var/lib/warewulf/overlays/<name>` (site) | files/templates layered over the image |
| `/var/lib/warewulf/provision/` | built artifacts warewulfd serves (never edit by hand) |

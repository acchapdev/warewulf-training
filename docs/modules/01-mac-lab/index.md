# Mac lab

**Design:** one Rocky 9 (aarch64) Lima VM = the "head node". Inside it, libvirt runs node VMs on an **isolated** bridge (`virbr-ww`, 10.0.0.0/22) that the Warewulf server owns. Your Mac/home network never sees the cluster's DHCP.

```
macOS (M3 Pro, macOS 15+)
└── Lima VM "ww" (Rocky 9, vz, nestedVirtualization)   eth0 → internet (Lima NAT)
    ├── warewulfd / dhcpd / tftp / nfs  on virbr-ww = 10.0.0.1/22
    └── libvirt/KVM:  n1 (52:54:00:00:00:01)  n2 (…:02)  n3 (…:03)   ← PXE, diskless
```

**Why not Lima for the nodes?** Lima VMs boot cloud images via Apple's Virtualization.framework, which has no PXE. Nested KVM sidesteps that: the nodes are ordinary QEMU/KVM guests with UEFI PXE.

---

## Sessions

- [Session 1 — Create the VM and prove KVM](s01.md) · ~40 min
- [Session 2 — Isolated network + an empty PXE node](s02.md) · ~40 min

<div class="ww-module" data-module="01-mac-lab"></div>

---

## Notes / gotchas

- **Memory:** a diskless node's root lives in RAM. Rocky 9 base image needs ~1–1.5 GB; 3 GB per VM leaves room. Three nodes + server fit in 16 GB.
- **Console output:** aarch64 `virt` machines use the PL011 serial port. Kernel messages show on `virsh console` only with `console=ttyAMA0` in kernel args (set in Module 02).
- **Architecture:** these nodes are aarch64, so Warewulf will hand them `arm64-efi/snponly.efi` (DHCP arch code `00:0B`). On the PCs and on Sol it'll be the x86_64 EFI binary (`00:07`/`00:09`).

# Physical x86_64 lab

| Role | Box | Why |
|---|---|---|
| **Server** | MINISFORUM UM890 Pro (Ryzen 9 8945HS, 32 GB, 2× 2.5G RJ45) | Two NICs: one to home LAN (internet), one dedicated to the cluster |
| **Node** | GMKtec G3 Plus (N150, 16 GB) | Single wired NIC → PXE, diskless (leave its SSD untouched) |
| **Fabric** | 2.5G switch | **Cluster only.** Never uplink it to the home LAN |

```
Home LAN ── NIC1 (DHCP from router) ┐
                                    UM890 Pro  (Rocky 9 x86_64, Warewulf 4.6.2)
2.5G switch ── NIC2 10.0.0.1/22 ────┘
     └── G3 Plus (PXE)  → n10 = 10.0.2.10
```

> ⚠️ **Rogue DHCP warning:** Warewulf's dhcpd will happily answer every device on its segment. If the cluster switch touches your home network, you'll hand out addresses to the family's phones. Keep it physically isolated, and bind dhcpd to the cluster interface only (below).

---

## Sessions

- [Session 17 — Server OS & networking](s17.md) · ~50 min
- [Session 18 — Speed-run install](s18.md) · ~45 min
- [Session 19 — First real PXE boot with discovery](s19.md) · ~45 min
- [Session 20 — Real-hardware gotchas + rebuild drill](s20.md) · ~50 min

<div class="ww-module" data-module="06-pc-lab"></div>

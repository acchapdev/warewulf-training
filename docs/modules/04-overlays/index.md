# Overlays

Overlays are where most real-world Warewulf customization lives — and probably where most of Sol's site knowledge is encoded.

**Key ideas**

- An overlay is a directory tree laid over the image at boot. Files ending in `.ww` are **Go templates** rendered per node (the `.ww` suffix is dropped).
- **System overlays** are delivered once at boot. **Runtime overlays** are delivered at boot *and* re-fetched by `wwclient` periodically (~60 s) while the node runs.
- **Distribution overlays** ship with Warewulf (`/usr/share/warewulf/overlays/`). **Site overlays** are yours (`/var/lib/warewulf/overlays/`). A site overlay with the same name wins; editing a distribution overlay via `wwctl` makes a site copy.
- Setting `--system-overlays` / `--runtime-overlays` **replaces** that list on the profile/node. Overlays from multiple profiles are **appended**. → Put site overlays in their own profile instead of rewriting `default`'s list.

---

## Sessions

- [Session 9 — Overlay tour](s09.md) · ~40 min
- [Session 10 — Your first template overlay](s10.md) · ~45 min
- [Session 11 — Slurm/munge overlay, ownership & UIDs](s11.md) · ~50 min
- [Session 12 — Runtime overlays & wwclient](s12.md) · ~40 min

<div class="ww-module" data-module="04-overlays"></div>

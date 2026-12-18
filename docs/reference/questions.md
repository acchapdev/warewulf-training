# Questions for the current admin

1. Which host is the Warewulf server, and is it Rocky 8 or 9? Why are there both?
2. Is Ansible the source of truth for `warewulf.conf` / `nodes.conf` / overlays — or only for initial install? Is it ever safe to `wwctl node set` on prod by hand?
3. Where do node images come from (ghcr base + Ansible? Dockerfiles? built in place with `image shell`)? Is there a test image / canary node convention?
4. Which overlays are site-custom (`/var/lib/warewulf/overlays`) and who owns each?
5. Kernel/driver story: IB/OFED, GPU drivers — built into images how, and how often?
6. Root type (`initramfs` vs `tmpfs`), any provision-to-disk, any two-stage/dracut boot?
7. Change process: maintenance windows, rolling reboots via Slurm (`scontrol reboot`), rollback plan.

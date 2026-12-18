# Command cheat sheet (4.6.x)

```bash
# server
wwctl version
wwctl configure --all            # regenerate dhcp, tftp, hosts, nfs, ssh
systemctl status warewulfd dhcpd tftp.socket
journalctl -u warewulfd -f

# nodes / profiles
wwctl node list                   # summary
wwctl node list --all n1          # every field + which profile it came from
wwctl node list --net n[1-4]
wwctl node add n[2-4] --ipaddr=10.0.2.2   # IPs auto-increment
wwctl node set n1 --hwaddr=AA:BB:..  # change a field; UNDEF / UNSET clears (check --help)
wwctl node edit n1                # YAML in $EDITOR
wwctl node status                 # last provisioning stage seen per node
wwctl profile list --all default

# images
wwctl image list --long
wwctl image kernels
wwctl image shell <img>           # rebuilds on exit
wwctl image exec <img> -- dnf -y install htop
wwctl image copy <src> <dst>
wwctl image build <img>

# overlays
wwctl overlay list --all <ov>
wwctl overlay show <ov> <file> --render=n1
wwctl overlay create|edit|import|chown|chmod ...
wwctl overlay build

# upgrades
wwctl upgrade config --output-path=-          # preview
wwctl upgrade nodes  --output-path=-
```

Docs (bookmark the **v4.6.x** set, not `main`): <https://warewulf.org/docs/v4.6.x/>

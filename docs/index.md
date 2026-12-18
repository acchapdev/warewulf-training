---
title: Start here
---

# Warewulf 4.6 for the Incoming Admin

A hands-on series of 24 sessions for the people taking over **Warewulf 4.6.2** administration on Sol. Each session takes 30–60 minutes, and the whole course runs about 6–8 weeks at 3–4 sessions a week.

<div class="ww-learner-panel"></div>

## How this site works

- **Pick your name** in the box above (or the badge at the top right of every page). Progress is stored **per learner** on this server, so several people can share one instance.
- Every **step heading** in a session has a checkbox. Tick it as you go.
- At the bottom of each session, the **Done when** box tells you the exit criterion. When you've met it, click **Mark session complete**.
- Each session has a **Notes** box (autosaved). Use it for *what I did / what surprised me / open question for the current admin*.
- The [Dashboard](dashboard.md) shows your progress and the team's. The [Scoreboard](scoreboard.md) logs your break/fix drill times.
- **Export** your notes and progress as Markdown from the Dashboard at any time.

## Where to start

1. Read the [Roadmap](roadmap.md): labs, the session plan, and the boot-chain mental model.
2. Start [Session 1](modules/01-mac-lab/s01.md).
3. Keep the [cheat sheet](reference/cheatsheet.md) open in another tab.

!!! note "About the lab hardware"
    The labs were written around an Apple Silicon Mac (M3 or newer, macOS 15+, for nested KVM) and two spare mini PCs. If your hardware differs, the Warewulf parts are identical. Only Module 01 (the VM setup) and Module 06 (the physical lab) need adapting.

!!! warning "Production safety"
    Nothing in Sessions 1–22 touches Sol. Session 23 is **read-only** reconnaissance. Don't run `wwctl` commands that change things on Sol until you've agreed the change process with the current admin.

---
title: Gauntlet SEC CPU
sdk: docker
app_port: 7860
---
# Gauntlet-SEC public CPU verifier

Submission owner Khamir Desai, team member Daksh Rathod. Open the [interactive factory](https://khamirdesai.github.io/Gauntlet-SEC/prototype/#factory).

This free CPU service runs the generator's feature and security tests on two fixed implementations and one deliberately faulty control against the pinned Click sources. It accepts only bounded seeds and three modes. No submitted code, remote URLs, Docker socket, API keys or inference. Full Harbor and upstream regression controls are separate in [GitHub Actions](https://github.com/khamirdesai/Gauntlet-SEC/actions/workflows/hosted-harbor.yml).

Build the staging directory with `python -m hosted_cpu.stage work/space` in the main repository. The Docker Space runs only the staged files. It can sleep between visits.

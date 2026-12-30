# nix-dev-env

A shared Nix development shell for Linux (x86-64 and ARM64) and macOS
(Apple silicon). Keep everyday tools here, project dependencies in each
project’s flake, and personal tools like editors and AI clients on the host.

## Get started

[Install Nix for Linux or macOS](https://nixos.org/download/), open a new
terminal, and run `nix --version`. If you already have Nix with flakes
enabled, go straight to [Open the shell](#open-the-shell).

To enable flakes for your user, add this line to `~/.config/nix/nix.conf`.
Create the directory and file if needed.

```ini
extra-experimental-features = nix-command flakes
```

## Open the shell

Run this from any directory, without cloning the repository.

```sh
nix develop github:plasma-penguin/nix-dev-env
```

In a local checkout, use `nix develop` to test your changes. Both commands
open Bash with a Git-aware prompt, tab completion, shared history, and
`ll`, `la`, and `l` aliases. Type `exit` to leave.

- The shell includes Go, Python, Node.js, Git, and GitHub CLI. It adds
  `$GOBIN` to your path and enables mouse support in tmux unless your
  configuration overrides it.
- Use `uv` to manage Python projects and `uvx` to run Python tools in isolation.
- Use `sqlite3` for SQLite files or `psql` to connect to PostgreSQL. The
  PostgreSQL server tools are included. You choose when to start the server.

## Install the tools in your regular terminal

For persistent access to the tools, install the package from GitHub once.

```sh
nix profile add github:plasma-penguin/nix-dev-env
```

This leaves your regular shell and prompt in place. The installed profile
stays pinned until you pull in the latest tested version.

```sh
nix profile upgrade nix-dev-env
```

## Switch projects with `cd`

The interactive shell started by `nix develop` already enables `direnv`
and uses the bundled `nix-direnv` cache unless you have your own configuration.

If you installed the profile, enable the hook in your regular shell.

| Shell | File | Line to add |
| --- | --- | --- |
| Bash | `~/.bashrc` | `eval "$(direnv hook bash)"` |
| Zsh | `~/.zshrc` | `eval "$(direnv hook zsh)"` |

For caching, add the following line to `~/.config/direnv/direnvrc` unless
you already use `nix-direnv`. Restart your shell after setup.

```sh
source "$HOME/.nix-profile/share/nix-direnv/direnvrc"
```

### Set up each project once

1. Add `use flake` to the project’s `.envrc` beside `flake.nix`.
2. Review both files. If you trust them, run `direnv allow` in the project
   root. Review and approve `.envrc` again whenever it changes.
3. Commit `.envrc` and add `.direnv/` to the project’s `.gitignore`.

Entering the directory now loads its default dev shell. Leaving restores
your previous environment.

## Host tools and AI agents

Install Claude Code, Codex, or your preferred agent separately using the
vendor’s official installer. The shell uses your existing `PATH` for these
tools, SSH, editors, pagers, and utilities such as `curl`, `zip`, and `unzip`.

From a project with a trusted flake, run `nix develop -c claude` or
`nix develop -c codex` to start the agent you installed. In non-interactive
shells, `cd` alone doesn’t trigger `direnv`. Use `direnv exec . npm test`
to run a command with the approved environment.

`nix develop` adds Nix’s standard build tools, so `ls`, `sed`, `make`, and
`cc` can resolve to Nix versions. Use `type -a` to check which command runs.

## Maintenance

Edit [flake.nix](flake.nix) in a local Git checkout. From the repository
root, run `nix fmt` and `nix flake check`. The formatter uses Git to find
the files to format. To try a newer nixpkgs locally, run `nix flake update`
before checking.

CI builds and tests the shell on each supported platform. It also opens
an interactive terminal to verify the prompt, Bash aliases and direnv hook.

Every Sunday at 06:00 UTC, the [weekly workflow](.github/workflows/weekly-update.yml)
updates [flake.lock](flake.lock) from `nixpkgs-unstable`. If the lockfile
changes, the workflow runs [CI](.github/workflows/ci.yml) on a temporary
branch. It fast-forwards `main` to that exact commit only if all three
platforms pass and `main` hasn’t moved. A failed run leaves `main` untouched.
You can retry from **Actions → Weekly Update → Run workflow** on `main`.

Dependabot groups GitHub Actions updates into weekly pull requests.
CI requests auto-merge only for tested Dependabot changes to workflow files.
If the branch is behind `main`, CI updates it and tests the new commit once.
If `main` moves again, the PR stays open. Comment `@dependabot rebase` on
the PR to request another refresh.

Keep **Allow auto-merge** enabled and require **Linux checks (amd64)**,
**Linux checks (arm64)**, and **macOS checks** on `main`. Weekly updates
need permission to fast-forward `main` after these checks pass.

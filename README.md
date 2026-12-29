# nix-dev-env

A Nix development shell for Linux (x86-64 or ARM64) and macOS (Apple silicon).

With `nix-command` and `flakes` enabled in Nix, open the shell from the repo root.

```sh
nix develop
```

This opens Bash with a Git-aware prompt, tab completion, shared history, and
`ll`, `la`, and `l` aliases. Type `exit` to leave.

The shell includes Go, Python, Node.js, Git, and GitHub CLI. It adds
`$GOBIN` to your path and enables mouse support in tmux unless your
configuration overrides it.

Use `sqlite3` for SQLite files or `psql` to connect to PostgreSQL. The shell
includes the PostgreSQL server tools and leaves startup to you.

Claude Code, Antigravity CLI, Codex, Grok, and the OpenCode 2 preview
(`opencode2`) use their normal permission settings.

## Switch projects with `cd`

`nix develop` enables `direnv` in Bash. Entering a project loads its default
dev shell’s tools and environment variables. Leaving restores your previous
environment. The bundled `nix-direnv` caches the shell for later visits unless
you already have your own direnv configuration.

1. Add a line containing `use flake` to the project’s `.envrc` beside `flake.nix`.
2. Review both files. If you trust them, run `direnv allow` in the project
   root. Review and approve `.envrc` again whenever it changes.
3. Commit `.envrc` and add `.direnv/` to the project’s `.gitignore`.

### Use direnv in your regular terminal

To use the same tools outside `nix develop`, run `nix profile add .` from
this repo. Add the hook for your shell at the end of its configuration file.

| Shell | File | Line to add |
| --- | --- | --- |
| Bash | `~/.bashrc` | `eval "$(direnv hook bash)"` |
| Zsh | `~/.zshrc` | `eval "$(direnv hook zsh)"` |

To enable caching, include the following line in `~/.config/direnv/direnvrc`
unless you already use `nix-direnv`. Restart your shell after setup.

```sh
source "$HOME/.nix-profile/share/nix-direnv/direnvrc"
```

## Host tools

The shell uses your existing `PATH` for SSH, editors, pagers, and utilities
such as `curl`, `zip`, and `unzip`. Install them on the host if you need them.
Keep project-specific dependencies in each project’s own `flake.nix`.

`nix develop` also adds Nix’s standard build tools, so commands like `ls`,
`sed`, `make`, and `cc` can still resolve to Nix versions. Run `type -a ssh`
or `type -a ls` to see which command Bash finds first.

## Other ways to use the tools

- `nix develop -c go version` runs one command with the shell settings.
- `nix shell . -c go version` runs a tool without loading the shell settings.

## Maintenance

Edit the package list in [flake.nix](flake.nix), then run `nix fmt` and
`nix flake check`. The [weekly update](.github/workflows/weekly-update.yml)
checks Numtide’s source hashes for all five agents on every supported platform
before committing [flake.lock](flake.lock). If verification fails or a release
is unavailable, the update stops.

The [verifier](.github/scripts/verify_agent_sources.py) checks Anthropic’s
signed Claude Code manifest, npm’s registry signatures for OpenCode, and
release checksums or official downloads for Antigravity and Grok. It hashes
the tagged Codex source tree and checks its V8 downloads against GitHub’s
release digests. These checks cover upstream downloads. Using the binary
cache still means trusting Numtide’s builds.

To run the same verification locally, use Python 3.11+, curl, GnuPG and OpenSSL.

```sh
nix flake update
python3 .github/scripts/verify_agent_sources.py
nix flake check
```

## Optional binary cache

To speed up the first build of the coding agents, add Numtide’s cache to
`/etc/nix/nix.conf` for a multi-user install or `~/.config/nix/nix.conf`
for a single-user install.

```conf
extra-substituters = https://cache.numtide.com
extra-trusted-public-keys = niks3.numtide.com-1:DTx8wZduET09hRmMtKdQDxNNthLQETkc/yaX7M4qK0g=
```

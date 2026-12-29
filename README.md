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

Use `uv` to manage Python projects and `uvx` to run Python tools, including
MCP servers, in isolated environments.

Use `sqlite3` for SQLite files or `psql` to connect to PostgreSQL. The shell
includes the PostgreSQL server tools and leaves startup to you.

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
this repo. Later changes to the flake won’t update that profile automatically.

Add the hook for your shell at the end of its configuration file.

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

Keep shared development tools in this flake and project-specific dependencies
in each project’s own `flake.nix`.

Install AI coding tools on your host using each vendor’s official installer.
The shell uses your existing `PATH` for these tools, SSH, editors, pagers,
and utilities such as `curl`, `zip`, and `unzip`.

`nix develop` also adds Nix’s standard build tools, so commands like `ls`,
`sed`, `make`, and `cc` can still resolve to Nix versions. Run `type -a ssh`
or `type -a ls` to see which command Bash finds first.

### Run an AI agent in a project

From a project root with a trusted `flake.nix`, run `nix develop -c claude`
to start Claude Code in the project’s dev shell. Replace `claude` with
your agent’s command.

When an agent changes directories in a non-interactive shell, `cd` alone
doesn’t trigger `direnv`. From the project root, `direnv exec . npm test`
runs `npm test` with the project’s approved `.envrc` loaded.

## Other ways to use the tools

- `nix develop -c go version` runs one command with the shell settings.
- `nix shell . -c go version` runs a tool without loading the shell settings.

## Maintenance

Edit the package list in [flake.nix](flake.nix), then run `nix fmt` and
`nix flake check`.

The [weekly workflow](.github/workflows/weekly-update.yml) updates nixpkgs
and runs the checks before committing [flake.lock](flake.lock). To update
locally, run `nix flake update` followed by `nix flake check`.

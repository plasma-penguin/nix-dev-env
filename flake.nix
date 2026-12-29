{
  description = "Development shell for Linux and macOS";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    llm-agents.url = "github:numtide/llm-agents.nix";
    llm-agents.inputs.nixpkgs.follows = "nixpkgs";
  };

  outputs =
    {
      self,
      nixpkgs,
      llm-agents,
    }:
    let
      forAllSystems = nixpkgs.lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
        "aarch64-darwin"
      ];
    in
    {
      devShells = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          default = pkgs.mkShell {
            name = "nix-dev-env";
            packages = [ self.packages.${system}.default ];
            PLAYWRIGHT_BROWSERS_PATH = pkgs.playwright-driver.browsers;
            PLAYWRIGHT_SKIP_VALIDATE_HOST_REQUIREMENTS = "true";

            shellHook = ''
              export GOPATH="''${GOPATH:-$HOME/go}"
              export GOBIN="''${GOBIN:-$GOPATH/bin}"
              [[ ":$PATH:" == *":$GOBIN:"* ]] || export PATH="$PATH:$GOBIN"

              export SSL_CERT_FILE="''${SSL_CERT_FILE:-${pkgs.cacert}/etc/ssl/certs/ca-bundle.crt}"
              export SSL_CERT_DIR="''${SSL_CERT_DIR:-${pkgs.cacert}/etc/ssl/certs}"

              CHROME_PATH=$(node -p "require('${pkgs.playwright-driver}').chromium.executablePath()")
              export CHROME_PATH

              if [[ $- == *i* ]]; then
                source ${pkgs.bash-completion}/share/bash-completion/bash_completion
                source ${pkgs.git}/share/git/contrib/completion/git-prompt.sh
                shopt -s histappend cmdhist checkwinsize
                HISTSIZE=100000
                HISTFILESIZE=200000
                HISTCONTROL=ignoredups:erasedups
                PROMPT_COMMAND="history -a; history -n; ''${PROMPT_COMMAND:-}"

                GIT_PS1_SHOWDIRTYSTATE=1
                GIT_PS1_SHOWUPSTREAM=auto
                PS1='\[\e[34m\][nix-dev] \[\e[32m\]\u@\h\[\e[0m\]:\[\e[33m\]\w'
                PS1+='\[\e[36m\]$(__git_ps1 " (%s)")\[\e[0m\]\$ '

                alias ls='ls --color=auto'
                alias grep='grep --color=auto'
                alias ll='ls -alF'
                alias la='ls -A'
                alias l='ls -CF'
              fi
            '';
          };
        }
      );

      packages = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};

          # Load our default first so system and user settings still win.
          tmuxConfig = pkgs.writeTextDir "tmux.conf" ''
            set -g mouse on
            source-file -q /etc/tmux.conf
          '';
          tmuxWithMouse = pkgs.tmux.overrideAttrs (old: {
            configureFlags = nixpkgs.lib.remove "--sysconfdir=/etc" old.configureFlags ++ [
              "--sysconfdir=${tmuxConfig}"
            ];
          });
        in
        {
          default = pkgs.buildEnv {
            name = "nix-dev-env";
            pathsToLink = [
              "/bin"
              "/share"
            ];
            paths =
              (with pkgs; [
                # Shell and utilities
                bash
                bash-completion
                cacert
                coreutils
                gnugrep
                gnused
                gawk
                file
                less
                watch
                man
                ncurses
                which
                tmuxWithMouse
                htop
                vim
                nano
                tree
                jq
                yq
                zip
                unzip
                gnutar
                gnupg
                xz
                ripgrep
                fd
                bat
                fzf
                delta
                eza
                ffmpeg

                # Networking
                openssh
                curl
                wget
                netcat
                bind
                nmap
                lsof
                tcpdump
                iftop

                # Development
                git
                gh
                git-lfs
                gnumake
                shellcheck
                gcc
                go
                golangci-lint
                gopls
                delve
                python3
                python3Packages.pip
                python3Packages.flake8
                python3Packages.black
                nodejs
                tailwindcss_4
                playwright-test
                postgresql
                sqlite
                doctl
              ])
              ++ (with llm-agents.packages.${system}; [
                claude-code
                antigravity-cli
                codex
                grok
                opencode
              ])
              ++ nixpkgs.lib.optionals pkgs.stdenv.hostPlatform.isLinux (
                with pkgs;
                [
                  procps
                  traceroute
                  iputils
                  iproute2
                ]
              );
          };
        }
      );

      formatter = forAllSystems (system: nixpkgs.legacyPackages.${system}.nixfmt-tree);

      checks = forAllSystems (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          tools = self.packages.${system}.default;
          devShell = self.devShells.${system}.default;
        in
        {
          formatting = pkgs.runCommand "check-formatting" { } ''
            ${pkgs.nixfmt}/bin/nixfmt --check ${./flake.nix}
            touch "$out"
          '';

          shell =
            pkgs.runCommand "check-dev-shell"
              {
                nativeBuildInputs = [ tools ];
                inherit (devShell) PLAYWRIGHT_BROWSERS_PATH;
              }
              ''
                export HOME="$TMPDIR"
                unset SSL_CERT_FILE SSL_CERT_DIR
                ${devShell.shellHook}

                for tool in bash git gh gpg ffmpeg tmux go node python playwright claude agy codex grok opencode; do
                  test -x "${tools}/bin/$tool"
                done
                test -x "$CHROME_PATH"
                test -r "$SSL_CERT_FILE"
                test -d "$SSL_CERT_DIR"
                test "$GOBIN" = "$HOME/go/bin"
                [[ ":$PATH:" == *":$GOBIN:"* ]]

                export TMUX_TMPDIR="$TMPDIR"
                test "$(tmux -L default new-session -d \; show-options -gv mouse \; kill-server)" = on
                echo "set -g mouse off" > "$HOME/.tmux.conf"
                test "$(tmux -L override new-session -d \; show-options -gv mouse \; kill-server)" = off
                touch "$out"
              '';
        }
      );
    };
}

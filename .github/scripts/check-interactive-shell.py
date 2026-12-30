"""Exercise the actual interactive nix develop startup on Linux and macOS."""

import os
import pty
import subprocess

# Bash checks stdin and stderr for a terminal. Capture stdout separately so
# echoed input cannot satisfy the success check.
master, slave = pty.openpty()
probe = b"""
[[ $- == *i* && $PS1 == *'[nix-dev]'* ]] || { echo 'Missing interactive prompt'; exit 1; }
alias ll la l || { echo 'Missing aliases'; exit 1; }
declare -F _direnv_hook && [[ $PROMPT_COMMAND == *'_direnv_hook'* ]] || { echo 'Missing direnv hook'; exit 1; }
echo shell-ok
exit
"""
os.write(master, probe)
result = subprocess.run(
    ["nix", "develop", "--no-update-lock-file"],
    stdin=slave,
    stderr=slave,
    stdout=subprocess.PIPE,
    env={**os.environ, "HISTFILE": os.devnull},
    text=True,
    timeout=60,
)
print(result.stdout, end="")
result.check_returncode()
if "shell-ok" not in result.stdout.splitlines():
    raise SystemExit("Interactive shell checks did not run")

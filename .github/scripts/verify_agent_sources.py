"""Verify the shell's locked agent sources before the weekly update can commit."""

import base64
import hashlib
import json
import re
import subprocess
import tempfile
import tomllib
from pathlib import Path

# Read the actual fetchers selected by the shell, including Codex's prebuilt V8.
SOURCES = """
builtins.mapAttrs (_: packages:
  let
    package = name:
      let matches = builtins.filter (p: p.pname or "" == name) packages.default.paths;
      in if builtins.length matches == 1 then builtins.head matches
         else throw "Expected exactly one ${name} in the shell";
    source = s: { inherit (s) urls outputHash outputHashMode; };
    agent = name: let p = package name; in (source p.src) // { inherit (p) version; };
    codex = package "codex";
  in {
    claude = agent "claude-code";
    agy = agent "antigravity-cli";
    grok = agent "grok";
    opencode = agent "opencode2";
    codex = agent "codex";
    v8 = source codex.RUSTY_V8_ARCHIVE;
    binding = source codex.RUSTY_V8_SRC_BINDING_PATH;
  }
)
"""

# Each system's Claude/OpenCode, Grok, and Rust release targets.
PLATFORMS = {
    "x86_64-linux": ("linux-x64", "linux-x86_64", "x86_64-unknown-linux-gnu"),
    "aarch64-linux": ("linux-arm64", "linux-aarch64", "aarch64-unknown-linux-gnu"),
    "aarch64-darwin": ("darwin-arm64", "macos-aarch64", "aarch64-apple-darwin"),
}
GCS = "https://storage.googleapis.com"
# https://code.claude.com/docs/en/setup
CLAUDE_SIGNER = "31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE"
# https://registry.npmjs.org/-/npm/v1/keys
NPM_KEY = base64.b64decode(
    "MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEY6Ya7W++7aUPzvMTrezH6Ycx3c+H"
    "OKYCcNGybJZSCJq/fd7Qa8uuAKtdIkUQtQiEKERhAmE5lMMJhP8OkDOa2g=="
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def download(url, path=None):
    curl = ["curl", "-qfsSL", "--proto", "=https", "--retry", "2", "--max-time", "300"]
    if path is not None:
        curl.extend(["--output", path])
    return subprocess.check_output([*curl, url])


def digest(url, algorithm, integrity=None):
    # Hash large artifacts on disk. Never execute a downloaded binary.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, "artifact")
        download(url, path)
        if integrity is not None:
            with path.open("rb") as file:
                actual = hashlib.file_digest(file, "sha512").digest()
            require(integrity == sri("sha512", actual), f"npm integrity mismatch for {url}")
        with path.open("rb") as file:
            return hashlib.file_digest(file, algorithm).hexdigest()


def sri(algorithm, raw):
    require(len(raw) == hashlib.new(algorithm).digest_size, f"Invalid {algorithm} checksum")
    return algorithm + "-" + base64.b64encode(raw).decode()


def check(src, url, checksum, algorithm="sha256", mode="flat"):
    require(src["urls"] == [url], f"Unexpected source URL, expected {url}")
    require(src["outputHashMode"] == mode, f"Unexpected hash mode for {url}")
    expected = sri(algorithm, bytes.fromhex(checksum)) if mode == "flat" else checksum
    require(src["outputHash"] == expected, f"Source hash mismatch for {url}")


def claude_manifest(version):
    base = "https://downloads.claude.ai"
    url = f"{base}/claude-code-releases/{version}/manifest.json"
    with tempfile.TemporaryDirectory() as tmp:
        manifest = Path(tmp, "manifest.json")
        sig = Path(tmp, "manifest.json.sig")
        key = Path(tmp, "signer.gpg")
        download(url, manifest)
        download(url + ".sig", sig)
        subprocess.run(
            ["gpg", "--no-options", "--batch", "--homedir", tmp, "--dearmor", "-o", key],
            input=download(base + "/keys/claude-code.asc"),
            check=True,
        )
        gpgv = ["gpgv", "--homedir", tmp, "--status-fd", "1", "--keyring", key]
        status = subprocess.check_output([*gpgv, sig, manifest], text=True)
        signers = [
            line.split()[-1]
            for line in status.splitlines()
            if line.startswith("[GNUPG:] VALIDSIG ")
        ]
        require(
            "[GNUPG:] GOODSIG " in status and signers == [CLAUDE_SIGNER],
            "Unexpected Claude Code signer or invalid signature",
        )
        data = json.loads(manifest.read_bytes())
        require(data["version"] == version, "Wrong Claude Code manifest version")
        return data["platforms"]


def release_number(version):
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version), "Invalid release number")
    return tuple(map(int, version.split(".")))


def antigravity(src, platform):
    target, filename = {
        "linux-x64": ("linux_amd64", "linux-x64/cli_linux_x64.tar.gz"),
        "linux-arm64": ("linux_arm64", "linux-arm/cli_linux_arm64.tar.gz"),
        "darwin-arm64": ("darwin_arm64", "darwin-arm/cli_mac_arm64.tar.gz"),
    }[platform]
    base = "https://antigravity-cli-auto-updater-974169037036.us-central1.run.app"
    manifest = json.loads(download(f"{base}/manifests/{target}.json"))
    version = src["version"]
    (url,) = src["urls"]
    prefix = f"{GCS}/antigravity-public/antigravity-cli/{version}-"
    require(
        re.fullmatch(re.escape(prefix) + r"[0-9]+/" + re.escape(filename), url),
        "Unexpected Antigravity archive URL",
    )
    if manifest["version"] == version:
        require(manifest["url"] == url, "Wrong Antigravity release URL")
        checksum = manifest["sha512"]
    else:
        # Google publishes only the current manifest. Hash older Google archives directly.
        require(
            release_number(manifest["version"]) > release_number(version),
            "Antigravity pin is ahead of the official release",
        )
        checksum = digest(url, "sha512")
    check(src, url, checksum, "sha512")


def grok(src, target):
    version = src["version"]
    base = f"{GCS}/grok-build-public-artifacts/cli"
    if version.startswith("1."):
        url = f"{base}/grok-{version}-{target}"
        checksum = digest(url, "sha256")
    else:
        url = f"{base}/unified/agent-host-{version}-{target}"
        checksum = download(url + ".sha256").decode().split()[0]
    check(src, url, checksum)


def verify_npm_signature(name, version, dist):
    # https://docs.npmjs.com/about-registry-signatures/
    message = f"{name}@{version}:{dist['integrity']}".encode()
    with tempfile.TemporaryDirectory() as tmp:
        key = Path(tmp, "npm.der")
        key.write_bytes(NPM_KEY)
        sig = Path(tmp, "signature")
        verify = [
            "openssl",
            "dgst",
            "-sha256",
            "-keyform",
            "DER",
            "-verify",
            key,
            "-signature",
            sig,
        ]
        for signature in dist["signatures"]:
            sig.write_bytes(base64.b64decode(signature["sig"], validate=True))
            result = subprocess.run(verify, input=message, capture_output=True)
            if result.returncode == 0:
                return
    raise ValueError(f"Invalid npm registry signature for {name}@{version}")


def opencode(src, platform):
    version = src["version"]
    scope = "@opencode-ai" if version.startswith("0.0.0-beta-") else "@opencode"
    name = f"{scope}/cli-{platform}"
    base = "https://registry.npmjs.org"
    url = f"{base}/{name}/-/cli-{platform}-{version}.tgz"
    metadata = json.loads(download(f"{base}/{scope}%2fcli-{platform}/{version}"))
    dist = metadata["dist"]
    require(
        (metadata["name"], metadata["version"], dist["tarball"]) == (name, version, url),
        f"Unexpected npm release for {name}",
    )
    verify_npm_signature(name, version, dist)
    # npm signs SHA-512, while the Nix fetcher pins SHA-256 of the same tarball.
    check(src, url, digest(url, "sha256", dist["integrity"]))


def codex(sources, version):
    # Nix hashes the unpacked source tree, not GitHub's compressed archive.
    url = f"https://github.com/openai/codex/archive/refs/tags/rust-v{version}.tar.gz"
    prefetch = ["nix", "store", "prefetch-file", "--json", "--unpack", "--name", "source", url]
    tree = json.loads(subprocess.check_output(prefetch))
    for pins in sources.values():
        check(pins["codex"], url, tree["hash"], mode="recursive")

    with Path(tree["storePath"], "codex-rs/Cargo.lock").open("rb") as file:
        packages = tomllib.load(file)["package"]
    (v8,) = [p["version"] for p in packages if p["name"] == "v8"]
    tag = f"rusty-v8-v{v8}"
    release = json.loads(download(f"https://api.github.com/repos/openai/codex/releases/tags/{tag}"))
    require(release["tag_name"] == tag, "Wrong Codex V8 release")
    assets = {asset["name"]: asset for asset in release["assets"]}
    for system, pins in sources.items():
        _, _, target = PLATFORMS[system]
        suffix = f"ptrcomp_sandbox_release_{target}"
        filenames = {"v8": f"librusty_v8_{suffix}.a.gz", "binding": f"src_binding_{suffix}.rs"}
        for name, filename in filenames.items():
            asset = assets[filename]
            url = f"https://github.com/openai/codex/releases/download/{tag}/{filename}"
            require(
                asset["browser_download_url"] == url and asset["digest"].startswith("sha256:"),
                f"Unexpected Codex V8 asset {filename}",
            )
            check(pins[name], url, asset["digest"].removeprefix("sha256:"))


def main():
    nix = ["nix", "eval", "--json", "--no-update-lock-file", "--no-allow-import-from-derivation"]
    sources = json.loads(subprocess.check_output([*nix, ".#packages", "--apply", SOURCES]))
    require(sources.keys() == PLATFORMS.keys(), "Update the verifier for the shell's platforms")
    versions = {}
    for name in ("claude", "agy", "grok", "opencode", "codex"):
        releases = {pins[name]["version"] for pins in sources.values()}
        require(len(releases) == 1, f"Inconsistent {name} versions across platforms")
        version = releases.pop()
        require(
            re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-beta-[0-9]+)?", version),
            f"Unexpected {name} version",
        )
        versions[name] = version
        print(f"Checking {name} {version}", flush=True)

    claude = claude_manifest(versions["claude"])
    base = f"{GCS}/claude-code-dist-86c565f3-f756-42ad-8dfa-d59b1c096819/claude-code-releases"
    for system, pins in sources.items():
        print(f"Verifying agent downloads for {system}", flush=True)
        platform, grok_target, _ = PLATFORMS[system]
        url = f"{base}/{versions['claude']}/{platform}/claude"
        check(pins["claude"], url, claude[platform]["checksum"])
        antigravity(pins["agy"], platform)
        grok(pins["grok"], grok_target)
        opencode(pins["opencode"], platform)
    print("Verifying Codex source and V8 assets", flush=True)
    codex(sources, versions["codex"])
    print("Verified agent sources for all shell platforms.")


if __name__ == "__main__":
    main()

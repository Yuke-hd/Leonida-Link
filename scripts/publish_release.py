"""Publish/repair an exact release without replacing existing assets."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

APP = "io.github.yuke-hd.leonidalink"


def run(*args):
    return subprocess.run(args, check=True, text=True, capture_output=True).stdout.strip()


def api(endpoint, *, missing_ok=False):
    result = subprocess.run(["gh", "api", endpoint], text=True, capture_output=True)
    if result.returncode:
        if missing_ok and re.search(r"\(HTTP 404\)\s*$", result.stderr):
            return None
        raise RuntimeError(f"GitHub API {endpoint}: {result.stderr.strip()}")
    return json.loads(result.stdout)


def tag_commit(tag):
    refs = run("git", "ls-remote", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}")
    found = dict((ref, sha) for sha, ref in (line.split() for line in refs.splitlines()))
    return found.get(f"refs/tags/{tag}^{{}}", found.get(f"refs/tags/{tag}"))


def validate(path, version):
    if path.suffix == ".zip":
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None or json.loads(archive.read("manifest.json"))["version"] != version:
                raise ValueError(f"Invalid extension package: {path.name}")
    else:
        if run("dpkg-deb", "-f", str(path), "Package") != APP or run("dpkg-deb", "-f", str(path), "Version") != version:
            raise ValueError(f"Invalid overlay package: {path.name}")
        # Check the packaged app manifest, not just the Debian control metadata.
        data = subprocess.check_output(["dpkg-deb", "--fsys-tarfile", str(path)])
        import io
        import tarfile
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            entry = next(member for member in archive if member.name.lstrip("./") == f"usr/palm/applications/{APP}/appinfo.json")
            info = json.load(archive.extractfile(entry))
        if info["id"] != APP or info["version"] != version:
            raise ValueError(f"Invalid overlay manifest: {path.name}")


def publish(tag, dist):
    if not re.fullmatch(r"v(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})\.(0|[1-9][0-9]{0,4})", tag):
        raise ValueError("Invalid release tag")
    version = tag[1:]
    repo = os.environ["GITHUB_REPOSITORY"]
    endpoint = f"repos/{repo}/releases/tags/{tag}"
    sha = run("git", "rev-parse", "HEAD")
    names = (f"{APP}_{version}_all.ipk", f"leonida-link-extension-{tag}.zip")
    for name in names:
        validate(dist / name, version)
    existing_tag = tag_commit(tag)
    if existing_tag is not None and existing_tag != sha:
        raise RuntimeError(f"{tag} points to a different commit; refusing to publish")
    release = api(endpoint, missing_ok=True)
    if release is None:
        args = ["gh", "release", "create", tag, *(str(dist / n) for n in names),
                "--title", tag, "--generate-notes", "--target", sha]
        if existing_tag:
            args.append("--verify-tag")
        if os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch":
            args.append("--latest=false")
        print(run(*args))
    else:
        if existing_tag != sha or release["tag_name"] != tag or release["draft"] or release["prerelease"]:
            raise RuntimeError("Existing release is not a published stable release for this exact tag")
        assets = {a["name"]: a for a in release["assets"]}
        missing = [name for name in names if name not in assets]
        if missing:
            if release.get("immutable"):
                raise RuntimeError("Cannot repair an immutable release")
            print(run("gh", "release", "upload", tag, *(str(dist / n) for n in missing)))
    # Read back the published release. Never publish a feed for unverified bytes.
    release = api(endpoint)
    if (tag_commit(tag) != sha or release["tag_name"] != tag or release["draft"]
            or release["prerelease"]):
        raise RuntimeError("Release does not match the requested stable source")
    assets = {a["name"]: a for a in release["assets"]}
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            asset = assets[name]
            if asset["state"] != "uploaded":
                raise RuntimeError(f"{name} is not uploaded")
            run("gh", "release", "download", tag, "--pattern", name, "--dir", tmp)
            path = Path(tmp) / name
            size = path.stat().st_size
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if size != asset["size"] or (asset.get("digest") and asset["digest"] != f"sha256:{digest}"):
                raise RuntimeError(f"Hosted asset verification failed: {name}")
            validate(path, version)
            print(f"Verified {name}: {size} bytes, SHA256 {digest}")
            if name.endswith(".ipk"):
                manifest_path = dist / "manifest.json"
                manifest = json.loads(manifest_path.read_text())
                if manifest["version"] != version or manifest["ipkUrl"] != asset["browser_download_url"]:
                    raise RuntimeError("Feed version or download URL mismatch")
                manifest.update(ipkSize=size, ipkHash={"sha256": digest})
                manifest_path.write_text(json.dumps(manifest, ensure_ascii=False))
                apps_path = dist / "apps.json"
                apps = json.loads(apps_path.read_text())
                apps["packages"][0]["manifest"] = manifest
                apps_path.write_text(json.dumps(apps, ensure_ascii=False))
    # Repairing old releases must never replace the latest Homebrew feed.
    latest = api(f"repos/{repo}/releases/latest")
    deploy = latest["id"] == release["id"]
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        print(f"deploy={str(deploy).lower()}", file=output)


if __name__ == "__main__":
    publish(sys.argv[1], Path(sys.argv[2]))

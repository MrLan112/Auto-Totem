#!/usr/bin/env python3
"""Create (or update) an Auto Totem project for another Minecraft version.

The repository keeps every supported Minecraft version as its own branch, and each
branch is a self-contained Gradle project. This script copies the current project,
asks Fabric and Terraformers for the current versions of their libraries, and
rewrites every version-specific file.

Examples:
    python scripts/new_version.py
    python scripts/new_version.py --minecraft 26.5
    python scripts/new_version.py --minecraft 26.5 --output ../AutoTotem-26.5
    python scripts/new_version.py --minecraft 26.5 --in-place

Only the Python standard library is used, so it also works on a clean machine
and in GitHub Actions.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

FABRIC_META = "https://meta.fabricmc.net/v2"
FABRIC_MAVEN = "https://maven.fabricmc.net"
TERRAFORMERS_MAVEN = "https://maven.terraformersmc.com/releases"
GRADLE_SERVICES = "https://services.gradle.org"
USER_AGENT = "AutoTotem-version-bot/1.0 (+https://github.com/MrLan112/Auto-Totem)"

SKIP_DIRS = {".git", ".gradle", ".idea", "build", "out", "bin", "run"}
SKIP_FILES = {".DS_Store", "Thumbs.db"}

TEXT_FILES = (
    "README.md",
    "README.ru.md",
    "docs/modrinth-description.md",
    ".github/ISSUE_TEMPLATE/bug_report.md",
)


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def fetch_json(url: str):
    return json.loads(fetch(url).decode("utf-8"))


def fetch_text(url: str) -> str:
    return fetch(url).decode("utf-8")


def numeric_key(value: str) -> tuple[int, ...]:
    """Turn 0.169.3+26.4 into (0, 169, 3, 26, 4) for a stable sort."""
    return tuple(int(part) for part in re.findall(r"\d+", value))


def is_release(value: str) -> bool:
    lowered = value.lower()
    return not any(tag in lowered for tag in ("alpha", "beta", "rc", "snapshot", "pre"))


def latest_stable_minecraft() -> str:
    versions = fetch_json(f"{FABRIC_META}/versions/game")
    for entry in versions:
        if entry.get("stable"):
            return entry["version"]
    raise RuntimeError("Fabric Meta did not report any stable Minecraft version")


def loader_version(minecraft: str) -> str:
    entries = fetch_json(f"{FABRIC_META}/versions/loader/{minecraft}")
    if not entries:
        raise RuntimeError(f"No Fabric Loader found for Minecraft {minecraft}")
    return entries[0]["loader"]["version"]


def latest_maven_version(metadata_url: str, suffix: str | None = None) -> str:
    xml = fetch_text(metadata_url)
    versions = re.findall(r"<version>(.*?)</version>", xml)
    if suffix is not None:
        versions = [version for version in versions if version.endswith(suffix)]
    if not versions:
        raise RuntimeError(f"No matching version in {metadata_url}")
    # Metadata is ordered oldest to newest; keep that order.
    return versions[-1]


def fabric_api_version(minecraft: str) -> str:
    return latest_maven_version(
        f"{FABRIC_MAVEN}/net/fabricmc/fabric-api/fabric-api/maven-metadata.xml",
        suffix=f"+{minecraft}",
    )


def component_key(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", value.split("-")[0]))


def release_key(value: str) -> tuple:
    """Sort final releases above rc, rc above beta, and so on."""
    lowered = value.lower()
    rank = 5
    for index, tag in enumerate(("snapshot", "alpha", "beta", "pre", "rc")):
        if tag in lowered:
            rank = index
            break
    return component_key(value) + (rank, numeric_key(value)[len(component_key(value)):])


def allows_minecraft(constraint: str, minecraft: str) -> bool:
    """Small SemVer range check, enough for Mod Menu's dependency string."""
    target = component_key(minecraft)
    for part in (constraint or "").split():
        part = part.strip()
        if not part or part == "*":
            continue
        if part.startswith(">="):
            if target < component_key(part[2:].rstrip("-")):
                return False
        elif part.startswith(">"):
            if target <= component_key(part[1:].rstrip("-")):
                return False
        elif part.startswith("<="):
            if target > component_key(part[2:].rstrip("-")):
                return False
        elif part.startswith("<"):
            if target >= component_key(part[1:].rstrip("-")):
                return False
        elif part[0] in "~^":
            base = component_key(part[1:].rstrip("-"))
            if target[: len(base)] != base and target < base:
                return False
        elif component_key(part) != target:
            return False
    return True


def modmenu_version(minecraft: str) -> str:
    metadata_url = f"{TERRAFORMERS_MAVEN}/com/terraformersmc/modmenu/maven-metadata.xml"
    xml = fetch_text(metadata_url)
    versions = re.findall(r"<version>(.*?)</version>", xml)
    candidates = [
        version for version in versions
        if not any(tag in version.lower() for tag in ("alpha", "snapshot", "pre"))
    ]
    candidates.sort(key=release_key, reverse=True)

    for version in candidates[:20]:
        url = f"{TERRAFORMERS_MAVEN}/com/terraformersmc/modmenu/{version}/modmenu-{version}.jar"
        try:
            with zipfile.ZipFile(io.BytesIO(fetch(url))) as jar:
                metadata = json.loads(jar.read("fabric.mod.json"))
        except Exception:
            continue
        constraint = metadata.get("depends", {}).get("minecraft", "")
        if allows_minecraft(constraint, minecraft):
            return version
    raise RuntimeError(f"No Mod Menu build accepts Minecraft {minecraft}")


def latest_loom_version(fallback: str) -> str:
    try:
        xml = fetch_text(f"{FABRIC_MAVEN}/net/fabricmc/fabric-loom/maven-metadata.xml")
    except Exception:
        return fallback
    versions = [version for version in re.findall(r"<version>(.*?)</version>", xml) if is_release(version)]
    if not versions:
        return fallback
    return max(versions, key=release_key)


def latest_gradle_version(fallback: str) -> str:
    try:
        return fetch_json(f"{GRADLE_SERVICES}/versions/current")["version"]
    except Exception:
        return fallback


def version_range(minecraft: str) -> str:
    parts = minecraft.split(".")
    if parts[0] == "1":
        return f"~{minecraft}"
    return f">={minecraft} <{int(parts[0]) + 1}"


def read_property(path: Path, key: str) -> str:
    match = re.search(rf"(?m)^{re.escape(key)}=(.*)$", path.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else ""


def current_loom_version(path: Path) -> str:
    match = re.search(r"fabric-loom' version '([^']+)'", path.read_text(encoding="utf-8"))
    return match.group(1) if match else "1.20.1"


def set_property(text: str, key: str, value: str) -> str:
    pattern = rf"(?m)^{re.escape(key)}=.*$"
    if re.search(pattern, text):
        return re.sub(pattern, f"{key}={value}", text)
    return text.rstrip() + f"\n{key}={value}\n"


def replace_in_file(path: Path, old: str, new: str) -> None:
    if not path.exists():
        return
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace(old, new), encoding="utf-8")


def copy_project(source: Path, target: Path, force: bool) -> None:
    if target.exists():
        if not force:
            raise SystemExit(f"{target} already exists; pass --force to overwrite it")
        shutil.rmtree(target)

    def ignore(directory: str, names: list[str]) -> set[str]:
        return {name for name in names if name in SKIP_DIRS or name in SKIP_FILES}

    shutil.copytree(source, target, ignore=ignore)


def update_project(target: Path, minecraft: str, loader: str, fabric_api: str,
                   modmenu: str, loom: str, gradle: str) -> None:
    properties_path = target / "gradle.properties"
    properties = properties_path.read_text(encoding="utf-8")
    properties = set_property(properties, "minecraft_version", minecraft)
    properties = set_property(properties, "loader_version", loader)
    properties = set_property(properties, "fabric_version", fabric_api)
    properties = set_property(properties, "modmenu_version", modmenu)
    properties = set_property(properties, "archives_base_name", f"autototem-{minecraft}")
    properties = re.sub(
        r"(?m)^# Minecraft .* is not obfuscated, so there are no mappings to configure\.$",
        f"# Minecraft {minecraft} is not obfuscated, so there are no mappings to configure.",
        properties,
    )
    properties_path.write_text(properties, encoding="utf-8")

    build_path = target / "build.gradle"
    if build_path.exists():
        build = build_path.read_text(encoding="utf-8")
        build = re.sub(
            r"(id 'net\.fabricmc\.fabric-loom' version ')[^']+(')",
            rf"\g<1>{loom}\g<2>",
            build,
        )
        build_path.write_text(build, encoding="utf-8")

    wrapper_path = target / "gradle/wrapper/gradle-wrapper.properties"
    if wrapper_path.exists():
        wrapper = wrapper_path.read_text(encoding="utf-8")
        wrapper = re.sub(
            r"(distributionUrl=https\\?://services\.gradle\.org/distributions/gradle-)[^-]+(-bin\.zip)",
            rf"\g<1>{gradle}\g<2>",
            wrapper,
        )
        wrapper_path.write_text(wrapper, encoding="utf-8")

    mod_json_path = target / "src/main/resources/fabric.mod.json"
    mod_json = json.loads(mod_json_path.read_text(encoding="utf-8"))
    mod_json.setdefault("depends", {})["minecraft"] = version_range(minecraft)
    mod_json["depends"]["fabricloader"] = f">={loader}"
    mod_json_path.write_text(json.dumps(mod_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def update_support_table(text: str, old_minecraft: str, new_minecraft: str) -> str:
    text = re.sub(
        r"(?m)^(\| )[^|\n]+(\+ \| \[`main`\])",
        rf"\g<1>{new_minecraft}\g<2>",
        text,
        count=1,
    )
    if old_minecraft != new_minecraft and f"[`{old_minecraft}`]" not in text:
        row = (
            f"| {old_minecraft} | [`{old_minecraft}`]"
            f"(https://github.com/MrLan112/Auto-Totem/tree/{old_minecraft}) |\n"
        )
        text = re.sub(
            r"(?m)^(\| [^|\n]+\+ \| \[`main`\].*\n)",
            rf"\g<1>{row}",
            text,
            count=1,
        )
    return text


def update_docs(target: Path, old_minecraft: str, new_minecraft: str,
                loader: str, fabric_api: str, modmenu: str, loom: str, gradle: str) -> None:
    for relative in TEXT_FILES:
        path = target / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        text = update_support_table(text, old_minecraft, new_minecraft)
        text = text.replace(f"Minecraft: **{old_minecraft}**", f"Minecraft: **{new_minecraft}**")
        text = text.replace(
            f"Версия Minecraft: **{old_minecraft}**",
            f"Версия Minecraft: **{new_minecraft}**",
        )
        text = text.replace(f"- Minecraft: {old_minecraft}", f"- Minecraft: {new_minecraft}")
        text = re.sub(
            rf"(?m)^(Minecraft ){re.escape(old_minecraft)}(?=,| \(|$)",
            rf"\g<1>{new_minecraft}",
            text,
        )
        path.write_text(text, encoding="utf-8")

    changelog_path = target / "CHANGELOG.md"
    if changelog_path.exists():
        changelog = changelog_path.read_text(encoding="utf-8")
        heading = f"## 2.1.0 (Minecraft {new_minecraft})"
        if heading not in changelog:
            entry = (
                f"{heading}\n\n"
                f"- Ported to Minecraft {new_minecraft}.\n"
                f"- Fabric Loader {loader}, Fabric API {fabric_api}, Mod Menu {modmenu}.\n"
                f"- Build tooling: Gradle {gradle}, Fabric Loom {loom}.\n\n"
            )
            changelog = re.sub(r"(?m)^# Changelog\s*\n\s*", f"# Changelog\n\n{entry}", changelog, count=1)
            changelog_path.write_text(changelog, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--minecraft", help="target Minecraft version (default: latest stable)")
    parser.add_argument("--output", type=Path, help="target folder (default: sibling AutoTotem-<version>)")
    parser.add_argument("--in-place", action="store_true", help="update this project instead of copying it")
    parser.add_argument("--force", action="store_true", help="overwrite the target folder if it exists")
    args = parser.parse_args()

    source = Path(__file__).resolve().parent.parent
    minecraft = args.minecraft or latest_stable_minecraft()
    old_minecraft = read_property(source / "gradle.properties", "minecraft_version")
    if not old_minecraft:
        raise SystemExit(f"Could not read minecraft_version from {source / 'gradle.properties'}")

    print(f"Source:      {source}")
    print(f"Minecraft:   {old_minecraft} -> {minecraft}")
    loader = loader_version(minecraft)
    fabric_api = fabric_api_version(minecraft)
    modmenu = modmenu_version(minecraft)
    loom = latest_loom_version(current_loom_version(source / "build.gradle"))
    gradle = latest_gradle_version("9.9.4")
    print(f"Loader:      {loader}")
    print(f"Fabric API:  {fabric_api}")
    print(f"Mod Menu:    {modmenu}")
    print(f"Loom:        {loom}")
    print(f"Gradle:      {gradle}")

    if args.in_place:
        target = source
    else:
        target = args.output or source.parent / f"AutoTotem-{minecraft}"
        copy_project(source, target, args.force)
    print(f"Target:      {target}")

    update_project(target, minecraft, loader, fabric_api, modmenu, loom, gradle)
    update_docs(target, old_minecraft, minecraft, loader, fabric_api, modmenu, loom, gradle)

    print()
    print("Done. Next steps:")
    print(f"  cd {target}")
    print("  ./gradlew build")
    print(f"  git switch -c {minecraft}   # if this folder becomes its own branch")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Create (or update) an Auto Totem project for another Minecraft version.

The repository keeps every supported Minecraft version on its own branch, and
each branch is a self-contained Gradle project. This script copies the current
project, asks Fabric and Mod Menu for the library versions that match the
target Minecraft release, and rewrites every version-specific file.

It only moves between API-compatible Minecraft releases of the same era
(for example 26.4 -> 26.4.2 or 1.21.11 -> 1.21.12). Releases that changed the
client API or the build style have their own source variants in the
multi-version generator; crossing one of those boundaries is refused with a
message instead of producing a project that does not compile.

Examples:
    python scripts/new_version.py
    python scripts/new_version.py --minecraft 26.4.2
    python scripts/new_version.py --minecraft 26.4.2 --output ../AutoTotem-26.4.2
    python scripts/new_version.py --minecraft 26.4.2 --in-place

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
TERRAFORMERS_MAVEN = "https://maven.terraformersmc.com"
USER_AGENT = "AutoTotem-version-bot/2.1.1 (+https://github.com/MrLan112/Auto-Totem)"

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


def version_tuple(value: str) -> tuple[int, ...]:
    return tuple(int(part) for part in re.findall(r"\d+", value))


def numeric_key(value: str) -> tuple[int, ...]:
    """Turn 0.169.3+26.4 into (0, 169, 3, 26, 4) for a stable sort."""
    return version_tuple(value)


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
    for entry in entries:
        if entry.get("loader", {}).get("stable"):
            return entry["loader"]["version"]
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

    for version in candidates:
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


def config_group(minecraft: str) -> str:
    """Minecraft releases inside one group share identical mod bytecode and one jar."""
    t = version_tuple(minecraft)
    if t <= (1, 20, 1):
        return "1.20-1.20.1"
    if t <= (1, 20, 4):
        return "1.20.2-1.20.4"
    if t <= (1, 20, 6):
        return "1.20.5-1.20.6"
    if t <= (1, 21, 4):
        return "1.21-1.21.4"
    if t == (1, 21, 5):
        return "1.21.5"
    if t <= (1, 21, 8):
        return "1.21.6-1.21.8"
    if t <= (1, 21, 10):
        return "1.21.9-1.21.10"
    if t == (1, 21, 11):
        return "1.21.11"
    if t <= (26, 1, 2):
        return "26.1-26.1.2"
    if t == (26, 2):
        return "26.2"
    if t == (26, 3):
        return "26.3"
    return "26.4+"


def is_obfuscated(minecraft: str) -> bool:
    return version_tuple(minecraft) <= (1, 21, 11)


def java_release(minecraft: str) -> int:
    t = version_tuple(minecraft)
    if t <= (1, 20, 4):
        return 17
    if t <= (1, 21, 11):
        return 21
    return 25


def mixin_level(minecraft: str) -> str:
    return f"JAVA_{java_release(minecraft)}"


def toolchain_for(minecraft: str) -> tuple[str, str]:
    """Return (Fabric Loom, Gradle) versions for the Minecraft release."""
    t = version_tuple(minecraft)
    if t <= (1, 21, 11):
        return "1.13.3", "9.2.1"
    if t < (26, 4):
        return "1.17-SNAPSHOT", "9.6.0"
    return "1.20.1", "9.9.4"


def read_property(path: Path, key: str) -> str:
    match = re.search(rf"(?m)^{re.escape(key)}=(.*)$", path.read_text(encoding="utf-8"))
    return match.group(1).strip() if match else ""


def set_property(text: str, key: str, value: str) -> str:
    pattern = rf"(?m)^{re.escape(key)}=.*$"
    if re.search(pattern, text):
        return re.sub(pattern, f"{key}={value}", text)
    return text.rstrip() + f"\n{key}={value}\n"


def set_sub(text: str, pattern: str, replacement: str) -> str:
    return re.sub(pattern, replacement, text, flags=re.MULTILINE)


def copy_project(source: Path, target: Path, force: bool) -> None:
    if target.exists():
        if not force:
            raise SystemExit(f"{target} already exists; pass --force to overwrite it")
        shutil.rmtree(target)

    def ignore(directory: str, names: list[str]) -> set[str]:
        return {name for name in names if name in SKIP_DIRS or name in SKIP_FILES}

    shutil.copytree(source, target, ignore=ignore)


def update_project(target: Path, minecraft: str, loader: str, fabric_api: str,
                   modmenu: str, loom: str, gradle: str, java: int) -> None:
    properties_path = target / "gradle.properties"
    properties = properties_path.read_text(encoding="utf-8")
    group = config_group(minecraft)
    archive_label = f"26.4-{minecraft}" if group == "26.4+" else group
    properties = set_property(properties, "minecraft_version", minecraft)
    properties = set_property(properties, "loader_version", loader)
    properties = set_property(properties, "fabric_version", fabric_api)
    properties = set_property(properties, "modmenu_version", modmenu)
    properties = set_property(properties, "archives_base_name", f"autototem-{archive_label}")
    properties = re.sub(
        r"(?m)^# Minecraft .* is not obfuscated, so there are no mappings to configure\.$",
        f"# Minecraft {minecraft} is not obfuscated, so there are no mappings to configure.",
        properties,
    )
    properties_path.write_text(properties, encoding="utf-8")

    build_path = target / "build.gradle"
    if build_path.exists():
        build = build_path.read_text(encoding="utf-8")
        if is_obfuscated(minecraft):
            build = set_sub(build, r"(id 'fabric-loom' version ')[^']+(')", rf"\g<1>{loom}\g<2>")
        else:
            build = set_sub(build, r"(id 'net\.fabricmc\.fabric-loom' version ')[^']+(')", rf"\g<1>{loom}\g<2>")
        build = set_sub(build, r"(it\.options\.release = )\d+", rf"\g<1>{java}")
        build = set_sub(build, r"JavaVersion\.VERSION_\d+", f"JavaVersion.VERSION_{java}")
        build_path.write_text(build, encoding="utf-8")

    wrapper_path = target / "gradle/wrapper/gradle-wrapper.properties"
    if wrapper_path.exists():
        wrapper = wrapper_path.read_text(encoding="utf-8")
        wrapper = set_sub(
            wrapper,
            r"(distributionUrl=https\\?://services\.gradle\.org/distributions/gradle-)[^-]+(-bin\.zip)",
            rf"\g<1>{gradle}\g<2>",
        )
        wrapper_path.write_text(wrapper, encoding="utf-8")

    mixins_path = target / "src/main/resources/autototem.mixins.json"
    if mixins_path.exists():
        mixins = json.loads(mixins_path.read_text(encoding="utf-8"))
        mixins["compatibilityLevel"] = mixin_level(minecraft)
        mixins_path.write_text(json.dumps(mixins, indent=2) + "\n", encoding="utf-8")

    mod_json_path = target / "src/main/resources/fabric.mod.json"
    mod_json = json.loads(mod_json_path.read_text(encoding="utf-8"))
    depends = mod_json.setdefault("depends", {})
    current_range = str(depends.get("minecraft", ""))
    depends["minecraft"] = extend_minecraft_range(current_range, minecraft)
    depends["fabricloader"] = f">={loader}"
    depends["java"] = f">={java}"
    mod_json_path.write_text(json.dumps(mod_json, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def extend_minecraft_range(current: str, minecraft: str) -> str:
    """Keep a range's lower bound; move the upper bound up when targeting a newer patch."""
    parts = current.split()
    lower = next((p for p in parts if p.startswith(">=")), None)
    upper = next((p for p in parts if p.startswith("<=")), None)
    if lower is None:
        return minecraft
    if upper is not None and version_tuple(minecraft) > version_tuple(upper[2:]):
        upper = f"<={minecraft}"
    return f"{lower} {upper}" if upper else lower


def update_docs(target: Path, old_minecraft: str, new_minecraft: str,
                loader: str, fabric_api: str, modmenu: str, loom: str, gradle: str,
                java: int) -> None:
    for relative in TEXT_FILES:
        path = target / relative
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        for pattern, replacement in (
            (rf"Minecraft: \*\*{re.escape(old_minecraft)}\*\*", f"Minecraft: **{new_minecraft}**"),
            (rf"Версия Minecraft: \*\*{re.escape(old_minecraft)}\*\*", f"Версия Minecraft: **{new_minecraft}**"),
            (rf"- Minecraft: {re.escape(old_minecraft)}", f"- Minecraft: {new_minecraft}"),
            (rf"targets Minecraft \*\*{re.escape(old_minecraft)}\*\*", f"targets Minecraft **{new_minecraft}**"),
            (rf"рассчитана на Minecraft {re.escape(old_minecraft)}", f"рассчитана на Minecraft {new_minecraft}"),
            (rf"Minecraft {re.escape(old_minecraft)}(?=,| \(|\n|$)", f"Minecraft {new_minecraft}"),
        ):
            text = re.sub(pattern, replacement, text)
        path.write_text(text, encoding="utf-8")

    version_file = target / "VERSIONS.md"
    if version_file.exists():
        versions = version_file.read_text(encoding="utf-8")
        key = "J" if version_tuple(new_minecraft) >= (26, 3) else "O"
        row = f"| {new_minecraft} | {java} | {fabric_api} | {gradle} | {key} |"
        if f"| {new_minecraft} |" not in versions:
            marker = "\nEach branch is a complete Gradle project"
            if marker in versions:
                versions = versions.replace(marker, f"{row}\n{marker}", 1)
                version_file.write_text(versions, encoding="utf-8")

    changelog_path = target / "CHANGELOG.md"
    if changelog_path.exists():
        changelog = changelog_path.read_text(encoding="utf-8")
        mod_version = read_property(target / "gradle.properties", "mod_version") or "2.1.1"
        heading = f"## {mod_version} (Minecraft {new_minecraft})"
        if heading not in changelog:
            entry = (
                f"{heading}\n\n"
                f"- Ported to Minecraft {new_minecraft}.\n"
                f"- Fabric Loader {loader}, Fabric API {fabric_api}, Mod Menu {modmenu}.\n"
                f"- Build tooling: Gradle {gradle}, Fabric Loom {loom}, Java {java}.\n\n"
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

    if config_group(old_minecraft) != config_group(minecraft):
        raise SystemExit(
            f"Minecraft {minecraft} is not API-compatible with {old_minecraft} "
            f"({config_group(old_minecraft)} vs {config_group(minecraft)}).\n"
            "That release needs another source variant; generate it from the "
            "multi-version generator instead of updating this project in place."
        )

    loader = loader_version(minecraft)
    fabric_api = fabric_api_version(minecraft)
    modmenu = modmenu_version(minecraft)
    loom, gradle = toolchain_for(minecraft)
    java = java_release(minecraft)
    print(f"Loader:      {loader}")
    print(f"Fabric API:  {fabric_api}")
    print(f"Mod Menu:    {modmenu}")
    print(f"Java:        {java}")
    print(f"Loom:        {loom}")
    print(f"Gradle:      {gradle}")

    if args.in_place:
        target = source
    else:
        target = args.output or source.parent / f"AutoTotem-{minecraft}"
        copy_project(source, target, args.force)
    print(f"Target:      {target}")

    update_project(target, minecraft, loader, fabric_api, modmenu, loom, gradle, java)
    update_docs(target, old_minecraft, minecraft, loader, fabric_api, modmenu, loom, gradle, java)

    print()
    print("Done. Next steps:")
    print(f"  cd {target}")
    print("  ./gradlew build")
    print(f"  git switch -c v2.1.1-mc{minecraft}   # if this folder becomes its own branch")
    return 0


if __name__ == "__main__":
    sys.exit(main())

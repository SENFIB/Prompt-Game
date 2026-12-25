"""Signature-based NFS HPR installation discovery and fingerprinting.

No game file is opened for writing here.  A PE timestamp and SHA-256 identify a
local build; they are not a universal version number and are not used to guess
an undocumented resource format.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from .constants import (
    GAME_DATA_SIGNATURES,
    GAME_ENGINE_REPORTED,
    GAME_ENGINE_VERIFIED_FROM_LOCAL_FILES,
    GAME_ROOT_SIGNATURE,
    GAME_VERSION_UNKNOWN,
    STEAM_APP_SUBPATH,
)


class GameDetectionError(RuntimeError):
    """Raised when a directory is not a verified HPR game root."""


def sha256_file(path: str | os.PathLike[str]) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _pe_timestamp(path: Path) -> int | None:
    """Read the COFF timestamp without executing or modifying the executable."""
    try:
        with path.open("rb") as handle:
            dos = handle.read(64)
            if len(dos) < 64 or dos[:2] != b"MZ":
                return None
            pe_offset = struct.unpack_from("<I", dos, 0x3C)[0]
            handle.seek(pe_offset)
            header = handle.read(24)
            if len(header) < 24 or header[:4] != b"PE\0\0":
                return None
            # PE signature (4), Machine (2), NumberOfSections (2), then
            # TimeDateStamp (4).
            return struct.unpack_from("<I", header, 8)[0]
    except (OSError, struct.error):
        return None


def _pe_version_info(path: Path) -> dict[str, str]:
    """Read PE version strings when the optional pefile parser is available.

    A missing version resource is normal for some builds.  In that case the
    executable fingerprint remains the authoritative local identifier.
    """
    try:
        import pefile
    except ImportError:
        return {}
    try:
        pe = pefile.PE(str(path), fast_load=True)
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
        )
        result: dict[str, str] = {}
        for file_info in getattr(pe, "FileInfo", []):
            for entry in file_info:
                if getattr(entry, "Key", None) != b"StringFileInfo":
                    continue
                for string_table in getattr(entry, "StringTable", []):
                    for raw_key, raw_value in getattr(string_table, "entries", {}).items():
                        key = raw_key.decode("ascii", "replace") if isinstance(raw_key, bytes) else str(raw_key)
                        if key not in {"FileVersion", "ProductVersion", "CompanyName", "OriginalFilename"}:
                            continue
                        value = raw_value.decode("utf-8", "replace") if isinstance(raw_value, bytes) else str(raw_value)
                        result[key] = value.strip("\x00 ")
        pe.close()
        return result
    except Exception:
        # Version metadata is advisory; malformed or protected PE resources
        # must not prevent hash-based detection.
        return {}


def _find_named_file(root: Path, name: str) -> Path | None:
    exact = root / name
    if exact.is_file() and not exact.is_symlink():
        return exact
    # Windows filesystems are case-insensitive; mirror that behavior when the
    # tools are tested on Linux without recursively scanning the installation.
    try:
        for child in root.iterdir():
            if child.name.lower() == name.lower() and child.is_file() and not child.is_symlink():
                return child
    except OSError:
        pass
    return None


@dataclass(frozen=True)
class GameInstallation:
    root: Path
    executable: Path
    executable_sha256: str
    executable_size: int
    pe_timestamp: int | None
    data_signatures: tuple[str, ...]
    version: str = GAME_VERSION_UNKNOWN
    file_version: str | None = None
    product_version: str | None = None

    @property
    def layout_verified(self) -> bool:
        """Whether at least one public HPR data signature was also found."""
        return bool(self.data_signatures)

    @property
    def fingerprint(self) -> str:
        timestamp = "none" if self.pe_timestamp is None else f"{self.pe_timestamp:08X}"
        return f"{self.executable.name}:{self.executable_size}:{timestamp}:{self.executable_sha256}"

    def as_dict(self) -> dict:
        return {
            "root": str(self.root),
            "executable": self.executable.name,
            "executable_sha256": self.executable_sha256,
            "executable_size": self.executable_size,
            "pe_timestamp": None if self.pe_timestamp is None else f"{self.pe_timestamp:08X}",
            "version": self.version,
            "file_version": self.file_version,
            "product_version": self.product_version,
            "data_signatures": list(self.data_signatures),
            "layout_verified": self.layout_verified,
            "engine_reported": GAME_ENGINE_REPORTED,
            "engine_verified_from_local_files": GAME_ENGINE_VERIFIED_FROM_LOCAL_FILES,
            "warning": "Fingerprint identification only; no resource format is assumed.",
        }


def detect_game(root: str | os.PathLike[str]) -> GameInstallation:
    """Detect an HPR root using the executable and public data signatures.

    A missing data signature is reported as ``layout_verified=False`` rather
    than silently accepting an arbitrary directory containing an executable.
    """
    root_path = Path(root).expanduser().resolve()
    if not root_path.is_dir():
        raise GameDetectionError(f"Game root is not a directory: {root_path}")
    executable = _find_named_file(root_path, GAME_ROOT_SIGNATURE)
    if executable is None:
        raise GameDetectionError(
            f"NFS11Remastered.exe was not found in {root_path}; "
            "select the folder containing the game executable."
        )
    signatures = tuple(
        name
        for name in GAME_DATA_SIGNATURES
        if (root_path / name).exists() and not (root_path / name).is_symlink()
    )
    version_info = _pe_version_info(executable)
    file_version = version_info.get("FileVersion")
    product_version = version_info.get("ProductVersion")
    return GameInstallation(
        root=root_path,
        executable=executable,
        executable_sha256=sha256_file(executable),
        executable_size=executable.stat().st_size,
        pe_timestamp=_pe_timestamp(executable),
        data_signatures=signatures,
        version=file_version or product_version or GAME_VERSION_UNKNOWN,
        file_version=file_version,
        product_version=product_version,
    )


def verify_fingerprint(installation: GameInstallation, expected_sha256: str) -> None:
    if installation.executable_sha256.lower() != expected_sha256.lower():
        raise GameDetectionError(
            "The game executable changed since the manifest was created; "
            "refusing to apply an unverified installation."
        )


def _steam_library_roots(steam_path: Path) -> Iterable[Path]:
    """Yield steamapps/common from a Steam installation and library VDF."""
    apps = steam_path / "steamapps"
    yield apps / "common"
    vdf = apps / "libraryfolders.vdf"
    try:
        text = vdf.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    # VDF paths are quoted strings.  This intentionally handles the common
    # "path" "D:\\SteamLibrary" form without evaluating the file.
    for match in re.finditer(r'"path"\s+"((?:\\.|[^"\\])*)"', text, re.IGNORECASE):
        raw = match.group(1).replace("\\\\", "\\")
        yield Path(raw) / "steamapps" / "common"


def discover_game_roots() -> list[Path]:
    """Return likely HPR roots without scanning arbitrary drives."""
    candidates: list[Path] = []
    explicit = os.environ.get("NFSHPR_GAME_ROOT")
    if explicit:
        candidates.append(Path(explicit).expanduser())

    if os.name == "nt":
        try:
            import winreg

            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"
            ) as key:
                steam_path = Path(winreg.QueryValueEx(key, "SteamPath")[0])
            candidates.extend(_steam_library_roots(steam_path))
        except (OSError, ImportError):
            pass
        for drive in ("C", "D", "E", "F"):
            candidates.append(
                Path(f"{drive}:\\Program Files (x86)\\Steam\\steamapps\\common")
                / STEAM_APP_SUBPATH
            )
            candidates.append(
                Path(f"{drive}:\\SteamLibrary\\steamapps\\common") / STEAM_APP_SUBPATH
            )
        for base in (
            r"C:\Program Files\EA Games",
            r"C:\Program Files (x86)\EA Games",
            r"C:\Program Files\Origin Games",
            r"D:\Games\EA",
        ):
            candidates.append(Path(base) / "Need for Speed Hot Pursuit Remastered")

    found: list[Path] = []
    seen: set[str] = set()
    for candidate in candidates:
        # Steam candidates already point at steamapps/common; add the game
        # folder as well as the explicitly constructed EA paths.
        possibilities = [candidate, candidate / STEAM_APP_SUBPATH]
        for possibility in possibilities:
            try:
                resolved = possibility.expanduser().resolve()
                key = str(resolved).casefold()
                if key in seen or not resolved.is_dir():
                    continue
                if _find_named_file(resolved, GAME_ROOT_SIGNATURE) is not None:
                    seen.add(key)
                    found.append(resolved)
            except OSError:
                continue
    return found


def write_detection_report(installation: GameInstallation, path: str | os.PathLike[str]) -> Path:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        json.dump(installation.as_dict(), handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    return destination

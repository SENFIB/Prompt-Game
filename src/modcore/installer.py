"""Safe, manifest-driven, reversible file installation.

The transaction code is format-agnostic.  It never parses or writes a game
resource itself: a caller must supply an explicit manifest whose targets have
been verified for the detected game build.  Mod-owned files may be staged
without a game fingerprint; any other target requires a fingerprint and a
known HPR data signature.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any, Mapping

from .game import GameInstallation, detect_game, sha256_file, verify_fingerprint
from .constants import MOD_BACKUP_DIRNAME, MOD_FOLDER_NAME

RECEIPT_FILENAME = "install_manifest.json"
UNINSTALL_REPORT_FILENAME = "uninstall_report.json"
SCHEMA_VERSION = 1


class InstallError(RuntimeError):
    """Raised for an unsafe or failed installation transaction."""


def _relative_path(value: object, label: str) -> Path:
    if not isinstance(value, str) or not value.strip():
        raise InstallError(f"{label} must be a non-empty relative path")
    # Manifests use portable slash notation; accept Windows separators too.
    normalized = value.replace("\\", "/")
    pure = PurePosixPath(normalized)
    if pure.is_absolute() or not pure.parts or any(part in {"", ".", ".."} for part in pure.parts):
        raise InstallError(f"Unsafe {label}: {value!r}")
    if pure.parts[0].endswith(":") or ":" in pure.parts[0]:
        raise InstallError(f"Unsafe drive-qualified {label}: {value!r}")
    return Path(*pure.parts)


def _hash_value(value: object, label: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdefABCDEF" for c in value):
        raise InstallError(f"{label} must be a 64-character hexadecimal SHA-256")
    return value.lower()


def _inside(path: Path, directory: Path) -> bool:
    try:
        path.relative_to(directory)
        return True
    except ValueError:
        return False


def _safe_resolved_path(base: Path, relative: Path, label: str) -> Path:
    """Resolve a relative path while rejecting symlinked path components."""
    base = base.resolve()
    current = base
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise InstallError(f"Symlink is not allowed in {label}: {current}")
    resolved = current.resolve()
    if not _inside(resolved, base):
        raise InstallError(f"Path escapes its allowed root: {label}")
    return resolved


def _atomic_copy(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=destination.parent,
            prefix=destination.name + ".",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
        shutil.copy2(source, temporary_name)
        os.replace(temporary_name, destination)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


def _write_json_atomic(path: Path, value: Mapping[str, Any]) -> None:
    destination = path
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_name: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=destination.name + ".",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_name = handle.name
            json.dump(value, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_name, destination)
    finally:
        if temporary_name and os.path.exists(temporary_name):
            os.unlink(temporary_name)


@dataclass(frozen=True)
class FileOperation:
    source: Path
    target: Path
    relative_target: Path
    source_sha256: str
    backup: Path
    originally_existed: bool
    reuse_backup: bool = False


@dataclass(frozen=True)
class InstallPlan:
    installation: GameInstallation
    operations: tuple[FileOperation, ...]
    receipt: Path
    backup_root: Path
    manifest_sha256: str


def _load_manifest(manifest_path: Path) -> Mapping[str, Any]:
    try:
        with manifest_path.open("r", encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"Cannot read install manifest: {exc}") from exc
    if not isinstance(value, Mapping) or value.get("schema_version") != SCHEMA_VERSION:
        raise InstallError("Install manifest has an unsupported schema_version")
    if not isinstance(value.get("files"), list) or not value["files"]:
        raise InstallError("Install manifest files must be a non-empty list")
    return value


def plan_install(manifest_path: str | os.PathLike[str], game_root: str | os.PathLike[str]) -> InstallPlan:
    manifest_path = Path(manifest_path).resolve()
    manifest = _load_manifest(manifest_path)
    installation = detect_game(game_root)
    game_root_path = installation.root
    mod_root = game_root_path / MOD_FOLDER_NAME
    receipt = mod_root / RECEIPT_FILENAME
    if receipt.exists():
        raise InstallError("An installation receipt already exists; uninstall it first")

    game_metadata = manifest.get("game")
    if game_metadata is not None:
        if not isinstance(game_metadata, Mapping):
            raise InstallError("Manifest game metadata must be an object")
        expected_game_hash = _hash_value(game_metadata.get("sha256"), "manifest game.sha256")
        if expected_game_hash is None:
            raise InstallError("Manifest game.sha256 is required")
        verify_fingerprint(installation, expected_game_hash)

    if mod_root.is_symlink() or receipt.is_symlink():
        raise InstallError("The mod folder or install receipt must not be a symlink")
    backup_root = _safe_resolved_path(
        game_root_path,
        Path(MOD_FOLDER_NAME) / MOD_BACKUP_DIRNAME / manifest_path.stem,
        "backup root",
    )
    operations: list[FileOperation] = []
    seen_targets: set[Path] = set()
    for index, raw in enumerate(manifest["files"]):
        if not isinstance(raw, Mapping):
            raise InstallError(f"Manifest file entry {index} must be an object")
        source_relative = _relative_path(raw.get("source"), f"files[{index}].source")
        target_relative = _relative_path(raw.get("target"), f"files[{index}].target")
        source = _safe_resolved_path(
            manifest_path.parent, source_relative, f"files[{index}].source"
        )
        if not source.is_file():
            raise InstallError(f"Source is missing or not a regular file: {source}")
        target = _safe_resolved_path(
            game_root_path, target_relative, f"files[{index}].target"
        )
        if target in seen_targets:
            raise InstallError(f"Duplicate target: {target_relative}")
        seen_targets.add(target)
        if target == receipt or _inside(target, mod_root / MOD_BACKUP_DIRNAME):
            raise InstallError("Refusing to install over an install receipt or backup")
        if target.exists() and (target.is_dir() or target.is_symlink()):
            raise InstallError(f"Target is not a regular file: {target}")

        mod_only = _inside(target, mod_root)
        if not mod_only and game_metadata is None:
            raise InstallError(
                f"Refusing unverified game-file target {target_relative}; "
                "add the detected executable SHA-256 to manifest.game"
            )
        if not mod_only and not installation.layout_verified:
            raise InstallError(
                "No known HPR data signature was found; refusing a game-file replacement"
            )

        source_hash = sha256_file(source)
        expected_source_hash = _hash_value(raw.get("sha256"), f"files[{index}].sha256")
        if expected_source_hash is not None and expected_source_hash != source_hash.lower():
            raise InstallError(f"Source hash mismatch for {source_relative}")
        target_hash = sha256_file(target).lower() if target.exists() else None
        expected_target_hash = _hash_value(
            raw.get("target_sha256"), f"files[{index}].target_sha256"
        )
        if expected_target_hash is not None:
            if target_hash is None:
                raise InstallError(f"Expected original target is missing: {target_relative}")
            if expected_target_hash != target_hash:
                raise InstallError(f"Target changed before installation: {target_relative}")

        backup = _safe_resolved_path(backup_root, target_relative, "backup path")
        reuse_backup = False
        if backup.exists():
            # A retained backup is reusable only when both the current
            # original and the backup still have the expected original hash.
            # Never overwrite a backup or reuse one after user modifications.
            if target_hash is None or not backup.is_file():
                raise InstallError(f"Retained backup is unsafe or original is missing: {backup}")
            backup_hash = sha256_file(backup).lower()
            if backup_hash != target_hash:
                raise InstallError(f"Retained backup does not match current original: {backup}")
            if expected_target_hash is not None and backup_hash != expected_target_hash:
                raise InstallError(f"Retained backup hash mismatch: {backup}")
            reuse_backup = True
        operations.append(
            FileOperation(
                source=source,
                target=target,
                relative_target=target_relative,
                source_sha256=source_hash,
                backup=backup,
                originally_existed=target.exists(),
                reuse_backup=reuse_backup,
            )
        )

    return InstallPlan(
        installation=installation,
        operations=tuple(operations),
        receipt=receipt,
        backup_root=backup_root,
        manifest_sha256=sha256_file(manifest_path),
    )


def install(plan: InstallPlan) -> Mapping[str, Any]:
    """Apply a preflighted plan, rolling back files and receipt on error."""
    completed: list[FileOperation] = []
    try:
        for operation in plan.operations:
            if operation.originally_existed:
                if operation.reuse_backup:
                    # Recheck immediately before writing: a retained backup is
                    # never overwritten and is reused only for the same original.
                    if sha256_file(operation.backup).lower() != sha256_file(operation.target).lower():
                        raise InstallError(f"Retained backup changed before reinstall: {operation.backup}")
                else:
                    operation.backup.parent.mkdir(parents=True, exist_ok=True)
                    _atomic_copy(operation.target, operation.backup)
            # Track the operation before the replacement so even an unusual
            # post-replace I/O error is covered by rollback.
            completed.append(operation)
            _atomic_copy(operation.source, operation.target)

        receipt_value = {
            "schema_version": SCHEMA_VERSION,
            "manifest_sha256": plan.manifest_sha256,
            "game_fingerprint": plan.installation.fingerprint,
            "game_executable_sha256": plan.installation.executable_sha256,
            "files": [
                {
                    "target": operation.relative_target.as_posix(),
                    "source_sha256": operation.source_sha256,
                    "installed_sha256": sha256_file(operation.target),
                    "originally_existed": operation.originally_existed,
                    "original_sha256": sha256_file(operation.backup)
                    if operation.originally_existed
                    else None,
                    "backup": operation.backup.relative_to(plan.installation.root).as_posix(),
                }
                for operation in plan.operations
            ],
        }
        _write_json_atomic(plan.receipt, receipt_value)
        return receipt_value
    except Exception as exc:
        rollback_errors: list[str] = []
        if plan.receipt.exists():
            try:
                plan.receipt.unlink()
            except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                rollback_errors.append(str(rollback_exc))
        for operation in reversed(completed):
            try:
                if operation.originally_existed:
                    _atomic_copy(operation.backup, operation.target)
                elif operation.target.exists():
                    operation.target.unlink()
            except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                rollback_errors.append(str(rollback_exc))
        raise InstallError(f"Installation failed; rollback errors: {rollback_errors}: {exc}") from exc


def uninstall(game_root: str | os.PathLike[str]) -> Mapping[str, Any]:
    """Restore files from an install receipt, preserving the backup archive."""
    installation = detect_game(game_root)
    mod_root = installation.root / MOD_FOLDER_NAME
    receipt_path = mod_root / RECEIPT_FILENAME
    if mod_root.is_symlink() or receipt_path.is_symlink():
        raise InstallError("The mod folder or install receipt must not be a symlink")
    if not receipt_path.is_file():
        raise InstallError("No install receipt was found")
    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"Cannot read install receipt: {exc}") from exc
    if not isinstance(receipt, Mapping) or receipt.get("schema_version") != SCHEMA_VERSION:
        raise InstallError("Unsupported install receipt")
    if receipt.get("game_executable_sha256") != installation.executable_sha256:
        raise InstallError("Game executable changed; refusing an unsafe uninstall")
    files = receipt.get("files")
    if not isinstance(files, list):
        raise InstallError("Install receipt files must be a list")

    # Preflight all targets and backups before restoring anything.
    prepared: list[tuple[Path, Path | None, bool, str, str | None]] = []
    backup_root = (mod_root / MOD_BACKUP_DIRNAME).resolve()
    for raw in files:
        if not isinstance(raw, Mapping):
            raise InstallError("Invalid file entry in install receipt")
        relative = _relative_path(raw.get("target"), "receipt target")
        target = _safe_resolved_path(installation.root, relative, "receipt target")
        installed_hash = _hash_value(raw.get("installed_sha256"), "receipt installed_sha256")
        originally_existed = raw.get("originally_existed")
        if not isinstance(originally_existed, bool):
            raise InstallError("Receipt entry has invalid originally_existed")
        if target.exists():
            if target.is_dir() or installed_hash is None or sha256_file(target).lower() != installed_hash:
                raise InstallError(f"Target changed after installation: {relative}")
        elif originally_existed:
            # A newly-created mod file may legitimately be absent in a mode
            # which does not use it (or may already have been removed by the
            # user).  An originally existing game file may never disappear
            # silently during uninstall preflight.
            raise InstallError(f"Original target is missing after installation: {relative}")
        backup_value = raw.get("backup")
        backup = None
        original_hash = _hash_value(raw.get("original_sha256"), "receipt original_sha256")
        if originally_existed:
            if not isinstance(backup_value, str) or original_hash is None:
                raise InstallError("Receipt entry has no backup path or original hash")
            backup_relative = _relative_path(backup_value, "backup path")
            backup = _safe_resolved_path(installation.root, backup_relative, "backup path")
            if not _inside(backup, backup_root) or not backup.is_file():
                raise InstallError(f"Backup is missing or unsafe: {backup_value}")
            if sha256_file(backup).lower() != original_hash.lower():
                raise InstallError(f"Backup hash mismatch: {backup_value}")
        prepared.append((target, backup, originally_existed, installed_hash, original_hash))

    restored: list[str] = []
    for target, backup, originally_existed, _, original_hash in reversed(prepared):
        if originally_existed:
            if backup is None or original_hash is None:
                raise InstallError("Missing backup during uninstall")
            _atomic_copy(backup, target)
            if sha256_file(target).lower() != original_hash.lower():
                raise InstallError(f"Restored file failed hash verification: {target}")
        elif target.exists():
            target.unlink()
        restored.append(str(target.relative_to(installation.root)))

    report = {
        "schema_version": SCHEMA_VERSION,
        "status": "uninstalled",
        "game_executable_sha256": installation.executable_sha256,
        "restored_files": restored,
        "backup_retained": True,
        "backup_root": (mod_root / MOD_BACKUP_DIRNAME).as_posix(),
    }
    _write_json_atomic(mod_root / UNINSTALL_REPORT_FILENAME, report)
    receipt_path.unlink()
    return report

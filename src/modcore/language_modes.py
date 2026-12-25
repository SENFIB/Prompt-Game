"""Transactional switching between four independent text/audio states.

A language-mode manifest describes *only* files that may be replaced.  In
particular, dialogue audio entries are individual SPS files; music, engine
sounds, and environmental SFX are not implicitly included.  The original
bytes of every managed target are backed up once and can be restored by the
existing ``installer.uninstall`` transaction.

The manifest is deliberately data-only.  It does not attempt to encode audio
or claim that a replacement is compatible with HPR; package producers must
supply verified variants and hashes.
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

from .constants import MOD_BACKUP_DIRNAME, MOD_FOLDER_NAME
from .game import GameInstallation, detect_game, sha256_file, verify_fingerprint
from .installer import (
    RECEIPT_FILENAME,
    SCHEMA_VERSION,
    InstallError,
    _atomic_copy,
    _hash_value,
    _inside,
    _relative_path,
    _safe_resolved_path,
    _write_json_atomic,
)
from .settings import LanguageSettings

MODE_MANIFEST_KIND = "hpr-language-modes"
MODE_IDS = ("en_en", "fa_en", "en_fa_dub", "fa_fa_dub")


@dataclass(frozen=True)
class ModeFile:
    source: Path
    relative_target: Path
    source_sha256: str
    expected_target_sha256: str | None


@dataclass(frozen=True)
class LanguageMode:
    mode_id: str
    settings: LanguageSettings
    files: Mapping[Path, ModeFile]


@dataclass(frozen=True)
class ManagedTarget:
    target: Path
    relative_target: Path
    backup: Path
    originally_existed: bool
    original_sha256: str | None
    current_sha256: str | None


@dataclass(frozen=True)
class LanguageModePlan:
    installation: GameInstallation
    manifest_path: Path
    modes: Mapping[str, LanguageMode]
    selected_mode: LanguageMode
    targets: tuple[ManagedTarget, ...]
    receipt: Path
    backup_root: Path
    manifest_sha256: str


def _expected_modes() -> dict[str, LanguageSettings]:
    return {
        "en_en": LanguageSettings("en", "en"),
        "fa_en": LanguageSettings("fa", "en"),
        "en_fa_dub": LanguageSettings("en", "fa_dub"),
        "fa_fa_dub": LanguageSettings("fa", "fa_dub"),
    }


def _read_json(path: Path, label: str) -> Mapping[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise InstallError(f"Cannot read {label}: {exc}") from exc
    if not isinstance(value, Mapping):
        raise InstallError(f"{label} must contain a JSON object")
    return value


def _load_manifest(
    manifest_path: Path, installation: GameInstallation
) -> tuple[Mapping[str, Any], dict[str, LanguageMode], dict[Path, str | None]]:
    manifest = _read_json(manifest_path, "language-mode manifest")
    if manifest.get("schema_version") != SCHEMA_VERSION:
        raise InstallError("Language-mode manifest has an unsupported schema_version")
    if manifest.get("kind") != MODE_MANIFEST_KIND:
        raise InstallError(f"Language-mode manifest kind must be {MODE_MANIFEST_KIND!r}")

    game = manifest.get("game")
    if not isinstance(game, Mapping):
        raise InstallError("Language-mode manifest game must be an object")
    expected_game_hash = _hash_value(game.get("sha256"), "manifest game.sha256")
    if expected_game_hash is None:
        raise InstallError("Language-mode manifest requires game.sha256")
    verify_fingerprint(installation, expected_game_hash)
    if not installation.layout_verified:
        raise InstallError("No known HPR data signature was found; refusing game-file replacement")

    raw_modes = manifest.get("modes")
    if not isinstance(raw_modes, list):
        raise InstallError("Language-mode manifest modes must be a list")
    expected = _expected_modes()
    modes: dict[str, LanguageMode] = {}
    expected_target_hashes: dict[Path, str | None] = {}
    for index, raw_mode in enumerate(raw_modes):
        if not isinstance(raw_mode, Mapping):
            raise InstallError(f"Mode entry {index} must be an object")
        mode_id = raw_mode.get("id")
        if mode_id not in expected:
            raise InstallError(f"Unknown or duplicate language mode: {mode_id!r}")
        if mode_id in modes:
            raise InstallError(f"Duplicate language mode: {mode_id}")
        settings = expected[mode_id]
        if raw_mode.get("text_lang") != settings.text_lang or raw_mode.get("audio_lang") != settings.audio_lang:
            raise InstallError(f"Mode {mode_id} has inconsistent text_lang/audio_lang")
        raw_files = raw_mode.get("files")
        if not isinstance(raw_files, list):
            raise InstallError(f"Mode {mode_id} files must be a list")
        files: dict[Path, ModeFile] = {}
        for file_index, raw_file in enumerate(raw_files):
            if not isinstance(raw_file, Mapping):
                raise InstallError(f"Mode {mode_id} file {file_index} must be an object")
            source_relative = _relative_path(
                raw_file.get("source"), f"mode {mode_id} files[{file_index}].source"
            )
            target_relative = _relative_path(
                raw_file.get("target"), f"mode {mode_id} files[{file_index}].target"
            )
            if target_relative.parts[0] == MOD_FOLDER_NAME:
                raise InstallError("Language-mode targets cannot be inside the mod-owned folder")
            if target_relative in files:
                raise InstallError(f"Duplicate target in mode {mode_id}: {target_relative}")
            source = _safe_resolved_path(
                manifest_path.parent, source_relative, f"mode {mode_id} source"
            )
            if not source.is_file():
                raise InstallError(f"Source is missing or not a regular file: {source}")
            source_hash = _hash_value(raw_file.get("sha256"), "mode source sha256")
            if source_hash is None:
                raise InstallError(f"Mode {mode_id} source requires sha256: {source_relative}")
            if sha256_file(source).lower() != source_hash:
                raise InstallError(f"Source hash mismatch: {source_relative}")
            expected_target_hash = _hash_value(
                raw_file.get("target_sha256"), "mode target_sha256"
            )
            previous = expected_target_hashes.get(target_relative)
            if previous is not None and expected_target_hash is not None and previous != expected_target_hash:
                raise InstallError(f"Conflicting original hashes for {target_relative}")
            expected_target_hashes[target_relative] = previous or expected_target_hash
            files[target_relative] = ModeFile(
                source=source,
                relative_target=target_relative,
                source_sha256=source_hash,
                expected_target_sha256=expected_target_hash,
            )
        modes[mode_id] = LanguageMode(mode_id, settings, files)
    if set(modes) != set(expected):
        missing = sorted(set(expected) - set(modes))
        raise InstallError(f"Language-mode manifest must contain all four modes; missing {missing}")
    if not expected_target_hashes:
        raise InstallError("Language-mode manifest manages no files")
    return manifest, modes, expected_target_hashes


def _receipt_entries(
    plan_root: Path,
    receipt: Path,
    backup_root: Path,
    union_targets: set[Path],
    installation: GameInstallation,
    manifest_sha256: str,
) -> dict[Path, ManagedTarget]:
    value = _read_json(receipt, "install receipt")
    if value.get("kind") != MODE_MANIFEST_KIND:
        raise InstallError("An existing non-mode installation was found; uninstall it first")
    if value.get("mode_manifest_sha256") != manifest_sha256:
        raise InstallError("The language-mode manifest changed; restore the original first")
    if value.get("game_executable_sha256") != installation.executable_sha256:
        raise InstallError("Game executable changed; refusing to switch modes")
    raw_files = value.get("files")
    if not isinstance(raw_files, list):
        raise InstallError("Install receipt files must be a list")
    entries: dict[Path, Mapping[str, Any]] = {}
    for raw in raw_files:
        if not isinstance(raw, Mapping):
            raise InstallError("Invalid file entry in install receipt")
        relative = _relative_path(raw.get("target"), "receipt target")
        if relative in entries:
            raise InstallError(f"Duplicate receipt target: {relative}")
        entries[relative] = raw
    if set(entries) != union_targets:
        raise InstallError("Install receipt targets do not match the language-mode manifest")

    result: dict[Path, ManagedTarget] = {}
    for relative in sorted(union_targets, key=lambda p: p.as_posix()):
        raw = entries[relative]
        target = _safe_resolved_path(installation.root, relative, "receipt target")
        if target.is_symlink() or (target.exists() and target.is_dir()):
            raise InstallError(f"Target is not a regular file: {relative}")
        originally_existed = raw.get("originally_existed")
        if not isinstance(originally_existed, bool):
            raise InstallError("Receipt entry has invalid originally_existed")
        original_hash = _hash_value(raw.get("original_sha256"), "receipt original_sha256")
        installed_hash = _hash_value(raw.get("installed_sha256"), "receipt installed_sha256")
        backup: Path | None = None
        if originally_existed:
            if original_hash is None or not isinstance(raw.get("backup"), str):
                raise InstallError("Receipt entry has no original hash or backup")
            backup = _safe_resolved_path(
                installation.root, _relative_path(raw["backup"], "receipt backup"), "receipt backup"
            )
            if not _inside(backup, backup_root) or not backup.is_file():
                raise InstallError(f"Backup is missing or unsafe: {raw['backup']}")
            if sha256_file(backup).lower() != original_hash:
                raise InstallError(f"Backup hash mismatch: {raw['backup']}")
        elif raw.get("backup") is not None:
            raise InstallError("A new target receipt must not have a backup")
        current_hash = sha256_file(target).lower() if target.exists() else None
        if current_hash != installed_hash:
            raise InstallError(f"Target changed after installation: {relative}")
        if originally_existed and current_hash is None:
            raise InstallError(f"Original target is missing: {relative}")
        result[relative] = ManagedTarget(
            target=target,
            relative_target=relative,
            backup=backup if backup is not None else _safe_resolved_path(
                installation.root,
                Path(MOD_FOLDER_NAME) / MOD_BACKUP_DIRNAME / "unused" / relative,
                "unused backup",
            ),
            originally_existed=originally_existed,
            original_sha256=original_hash,
            current_sha256=current_hash,
        )
    return result


def plan_mode_install(
    manifest_path: str | os.PathLike[str],
    game_root: str | os.PathLike[str],
    mode_id: str,
) -> LanguageModePlan:
    """Preflight a mode switch without writing any game file.

    On the first call, existing targets and any retained backups are checked
    against the manifest.  On later calls, the receipt is used to reject
    user-modified files before another variant is installed.
    """
    manifest_path = Path(manifest_path).resolve()
    installation = detect_game(game_root)
    manifest, modes, expected_hashes = _load_manifest(manifest_path, installation)
    if mode_id not in modes:
        raise InstallError(f"Unknown language mode {mode_id!r}; expected one of {MODE_IDS}")
    mod_root = installation.root / MOD_FOLDER_NAME
    receipt = mod_root / RECEIPT_FILENAME
    if mod_root.is_symlink() or receipt.is_symlink():
        raise InstallError("The mod folder or install receipt must not be a symlink")
    backup_root = _safe_resolved_path(
        installation.root,
        Path(MOD_FOLDER_NAME) / MOD_BACKUP_DIRNAME / manifest_path.stem,
        "backup root",
    )
    union_targets = set(expected_hashes)
    for mode in modes.values():
        union_targets.update(mode.files)
    if not union_targets:
        raise InstallError("Language-mode manifest manages no files")
    manifest_sha256 = sha256_file(manifest_path)

    if receipt.exists():
        targets = _receipt_entries(
            installation.root, receipt, backup_root, union_targets, installation, manifest_sha256
        )
    else:
        targets_by_relative: dict[Path, ManagedTarget] = {}
        for relative in sorted(union_targets, key=lambda p: p.as_posix()):
            target = _safe_resolved_path(installation.root, relative, "mode target")
            if target.is_symlink() or (target.exists() and target.is_dir()):
                raise InstallError(f"Target is not a regular file: {relative}")
            expected_hash = expected_hashes.get(relative)
            current_hash = sha256_file(target).lower() if target.exists() else None
            if current_hash is not None:
                if expected_hash is None:
                    raise InstallError(f"target_sha256 is required for existing target {relative}")
                if current_hash != expected_hash:
                    raise InstallError(f"Target changed before installation: {relative}")
            elif expected_hash is not None:
                raise InstallError(f"Expected original target is missing: {relative}")
            backup = _safe_resolved_path(
                installation.root,
                Path(MOD_FOLDER_NAME) / MOD_BACKUP_DIRNAME / manifest_path.stem / relative,
                "backup path",
            )
            if backup.exists():
                if not backup.is_file() or expected_hash is None or current_hash is None:
                    raise InstallError(f"Unexpected or unsafe retained backup: {backup}")
                if sha256_file(backup).lower() != expected_hash:
                    raise InstallError(f"Retained backup hash mismatch: {backup}")
            targets_by_relative[relative] = ManagedTarget(
                target=target,
                relative_target=relative,
                backup=backup,
                originally_existed=current_hash is not None,
                original_sha256=current_hash,
                current_sha256=current_hash,
            )
        targets = targets_by_relative

    return LanguageModePlan(
        installation=installation,
        manifest_path=manifest_path,
        modes=modes,
        selected_mode=modes[mode_id],
        targets=tuple(targets[relative] for relative in sorted(union_targets, key=lambda p: p.as_posix())),
        receipt=receipt,
        backup_root=backup_root,
        manifest_sha256=manifest_sha256,
    )


def _desired_file(plan: LanguageModePlan, target: ManagedTarget) -> tuple[Path | None, str | None]:
    mode_file = plan.selected_mode.files.get(target.relative_target)
    if mode_file is not None:
        return mode_file.source, mode_file.source_sha256
    if target.originally_existed:
        return target.backup, target.original_sha256
    return None, None


def _receipt_value(plan: LanguageModePlan) -> dict[str, Any]:
    files: list[dict[str, Any]] = []
    for target in plan.targets:
        source, source_hash = _desired_file(plan, target)
        backup_value = None
        if target.originally_existed:
            backup_value = target.backup.relative_to(plan.installation.root).as_posix()
        files.append(
            {
                "target": target.relative_target.as_posix(),
                "source_sha256": source_hash,
                "installed_sha256": source_hash if source is not None else None,
                "originally_existed": target.originally_existed,
                "original_sha256": target.original_sha256,
                "backup": backup_value,
            }
        )
    settings = plan.selected_mode.settings
    return {
        "schema_version": SCHEMA_VERSION,
        "kind": MODE_MANIFEST_KIND,
        "mode_manifest_sha256": plan.manifest_sha256,
        "current_mode": plan.selected_mode.mode_id,
        "text_lang": settings.text_lang,
        "audio_lang": settings.audio_lang,
        "manifest_sha256": plan.manifest_sha256,
        "game_fingerprint": plan.installation.fingerprint,
        "game_executable_sha256": plan.installation.executable_sha256,
        "files": files,
    }


def apply_mode(plan: LanguageModePlan) -> Mapping[str, Any]:
    """Apply a preflighted mode switch with file and receipt rollback."""
    desired = [(target, *_desired_file(plan, target)) for target in plan.targets]
    receipt_existed = plan.receipt.exists()
    receipt_bytes = plan.receipt.read_bytes() if receipt_existed else None
    with tempfile.TemporaryDirectory(prefix="hpr-language-modes-") as temporary:
        snapshot_root = Path(temporary)
        snapshots: dict[Path, Path | None] = {}
        created_backups: list[Path] = []
        try:
            for index, (target, _, _) in enumerate(desired):
                actual_hash = sha256_file(target.target).lower() if target.target.exists() else None
                if actual_hash != target.current_sha256:
                    raise InstallError(f"Target changed while preparing mode switch: {target.relative_target}")
                if target.target.exists():
                    snapshot = snapshot_root / f"target-{index}"
                    shutil.copy2(target.target, snapshot)
                    snapshots[target.target] = snapshot
                else:
                    snapshots[target.target] = None

            # Back up each original exactly once.  A retained backup from a
            # previous uninstall is reused only after plan_mode_install has
            # verified its hash and the current original target.
            for target, _, _ in desired:
                if target.originally_existed and not target.backup.exists():
                    target.backup.parent.mkdir(parents=True, exist_ok=True)
                    _atomic_copy(target.target, target.backup)
                    created_backups.append(target.backup)
                    if sha256_file(target.backup).lower() != target.original_sha256:
                        raise InstallError(f"Backup hash verification failed: {target.backup}")

            for target, source, source_hash in desired:
                if source is not None and sha256_file(source).lower() != source_hash:
                    raise InstallError(f"Source changed during mode switch: {source}")
                if source is None:
                    if target.target.exists():
                        target.target.unlink()
                    continue
                if not target.target.exists() or sha256_file(target.target).lower() != source_hash:
                    _atomic_copy(source, target.target)
                if sha256_file(target.target).lower() != source_hash:
                    raise InstallError(f"Installed file failed hash verification: {target.relative_target}")
            value = _receipt_value(plan)
            _write_json_atomic(plan.receipt, value)
            return value
        except Exception as exc:
            rollback_errors: list[str] = []
            if receipt_existed and receipt_bytes is not None:
                try:
                    plan.receipt.write_bytes(receipt_bytes)
                except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                    rollback_errors.append(str(rollback_exc))
            elif plan.receipt.exists():
                try:
                    plan.receipt.unlink()
                except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                    rollback_errors.append(str(rollback_exc))
            for target, snapshot in snapshots.items():
                try:
                    if snapshot is None:
                        if target.exists():
                            target.unlink()
                    else:
                        _atomic_copy(snapshot, target)
                except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                    rollback_errors.append(str(rollback_exc))
            for backup in reversed(created_backups):
                try:
                    if backup.exists():
                        backup.unlink()
                except Exception as rollback_exc:  # pragma: no cover - catastrophic I/O
                    rollback_errors.append(str(rollback_exc))
            raise InstallError(f"Mode switch failed; rollback errors: {rollback_errors}: {exc}") from exc


def switch_mode(
    manifest_path: str | os.PathLike[str],
    game_root: str | os.PathLike[str],
    mode_id: str,
    *,
    apply: bool = False,
) -> Mapping[str, Any]:
    """Dry-run or apply one of the four independent language combinations."""
    plan = plan_mode_install(manifest_path, game_root, mode_id)
    if not apply:
        actions = []
        for target in plan.targets:
            source, source_hash = _desired_file(plan, target)
            if source is None:
                action = "remove" if target.current_sha256 is not None else "unchanged"
            elif target.current_sha256 != source_hash:
                action = "replace"
            else:
                action = "unchanged"
            actions.append({"target": target.relative_target.as_posix(), "action": action})
        return {
            "status": "dry_run",
            "mode": mode_id,
            "text_lang": plan.selected_mode.settings.text_lang,
            "audio_lang": plan.selected_mode.settings.audio_lang,
            "files": actions,
        }
    return apply_mode(plan)


__all__ = [
    "MODE_IDS",
    "MODE_MANIFEST_KIND",
    "LanguageMode",
    "LanguageModePlan",
    "ManagedTarget",
    "ModeFile",
    "apply_mode",
    "plan_mode_install",
    "switch_mode",
]

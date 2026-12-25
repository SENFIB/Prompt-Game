"""Shared, dependency-free constants for the Persian localization project.

Important compatibility rule
----------------------------
Public references identify the 2020 *Hot Pursuit Remastered* PC game as a
Chameleon-engine title.  They do **not** establish the Frostbite
``Data/Win32/Loc`` layout used by some other games.  This module therefore
keeps build detection and package metadata separate from research notes about
Frostbite tools.  No binary resource format is assumed here.

The constants are intentionally platform-independent so the same settings,
validation, and packaging code can be tested on Windows and Linux.
"""

from __future__ import annotations

import os

# ---------------------------------------------------------------------------
# Mod identity
# ---------------------------------------------------------------------------
MOD_NAME = "NFS Hot Pursuit Remastered — Persian Localization & Dual-Audio Mod"
MOD_ID = "nfshpr_fa_mod"
MOD_VERSION = "0.1.0"  # foundation/tools release; not an in-game-tested release
MOD_AUTHOR = "Arena.ai localization engineering (fan-made; not affiliated with EA)"
MOD_LICENSE = (
    "Source code: MIT. Bundled font: SIL Open Font License 1.1 (Vazirmatn). "
    "No original game assets are distributed."
)

# ---------------------------------------------------------------------------
# Independent language axes
# ---------------------------------------------------------------------------
# These are mod-internal codes, not claims about a game locale directory.
TEXT_LANG_PERSIAN = "fa"
TEXT_LANG_ENGLISH = "en"
AUDIO_LANG_PERSIAN_DUB = "fa_dub"
AUDIO_LANG_ENGLISH = "en"

VALID_TEXT_LANGS = (TEXT_LANG_PERSIAN, TEXT_LANG_ENGLISH)
VALID_AUDIO_LANGS = (AUDIO_LANG_PERSIAN_DUB, AUDIO_LANG_ENGLISH)

DEFAULT_TEXT_LANG = TEXT_LANG_PERSIAN
DEFAULT_AUDIO_LANG = AUDIO_LANG_ENGLISH
SETTINGS_SCHEMA_VERSION = 1

LANG_DISPLAY = {
    TEXT_LANG_PERSIAN: "فارسی (Persian)",
    TEXT_LANG_ENGLISH: "English (Original)",
    AUDIO_LANG_PERSIAN_DUB: "دوبله فارسی (Persian Dub)",
    AUDIO_LANG_ENGLISH: "English (Original)",
}

# ---------------------------------------------------------------------------
# Game build signatures — signatures only, never format assumptions
# ---------------------------------------------------------------------------
GAME_TITLE = "Need for Speed Hot Pursuit Remastered"
GAME_ENGINE_REPORTED = "Chameleon"
GAME_ENGINE_VERIFIED_FROM_LOCAL_FILES = False
GAME_EXECUTABLE_NAMES = (
    "NFS11Remastered.exe",  # executable named by public HPR mod projects
    "Launcher.exe",         # possible launcher; never treated as the game exe
)
CANDIDATE_EXE_NAMES = GAME_EXECUTABLE_NAMES  # backwards-compatible alias
GAME_ROOT_SIGNATURE = "NFS11Remastered.exe"
GAME_DATA_SIGNATURES = (
    "GAMELOGIC",
    "CHARACTERS",
    "VEHICLES",
    "UI",
)
GAME_BUNDLE_SUFFIXES = (".BNDL", ".BUNDLE")  # observed in public mod projects
GAME_VERSION_UNKNOWN = "unknown"  # retained as a readable sentinel

# Steam's commonly used folder name is a search hint, not a detection proof.
STEAM_APP_SUBPATH = os.path.join("Need For Speed Hot Pursuit Remastered")
EA_APP_SUBPATH = os.path.join("Need for Speed Hot Pursuit Remastered")
STEAM_APP_ID = "1328660"

# Registry/search hints are only used after an explicit user-supplied root or
# a signature match.  They are not a source of binary format knowledge.
REGISTRY_STEAM_PATH = (
    r"HKEY_CURRENT_USER\Software\Valve\Steam",
    "SteamPath",
)
EA_COMMON_ROOTS = (
    r"C:\Program Files\EA Games",
    r"C:\Program Files (x86)\EA Games",
    r"C:\Program Files\Origin Games",
    r"C:\Program Files (x86)\Origin Games",
    r"D:\Games\EA",
)

# ---------------------------------------------------------------------------
# Mod-owned deployment and settings
# ---------------------------------------------------------------------------
MOD_FOLDER_NAME = "NFSMods_Persian"
MOD_BACKUP_DIRNAME = "backup"
MOD_TEXT_DIRNAME = "text"
MOD_AUDIO_DIRNAME = "audio"
MOD_FONT_DIRNAME = "font"
SETTINGS_FILENAME = "persian_mod_settings.json"
INSTALL_MANIFEST_FILENAME = "install_manifest.json"

# ---------------------------------------------------------------------------
# Font package
# ---------------------------------------------------------------------------
FONT_FAMILY = "Vazirmatn"
FONT_DIR = os.path.join("data", "fonts", "Vazirmatn")
FONT_FILES = [
    "Vazirmatn-Regular.ttf",
    "Vazirmatn-Bold.ttf",
    "Vazirmatn-Medium.ttf",
    "Vazirmatn-SemiBold.ttf",
    "Vazirmatn-Light.ttf",
    "Vazirmatn[wght].ttf",
]
FONT_LICENSE_FILE = "LICENSE_OFL.txt"
FONT_LICENSE = "SIL Open Font License 1.1 (OFL)"

# ---------------------------------------------------------------------------
# Text and dialogue package metadata
# ---------------------------------------------------------------------------
STRINGS_DIR = os.path.join("data", "strings")
FA_TRANSLATION_FILE = os.path.join(STRINGS_DIR, "fa_translation.json")
EN_SOURCE_FILE = os.path.join(STRINGS_DIR, "en_source.json")
PERSIAN_LOCALE_CODE = "fa"  # package code only; not a claimed game folder

TEXT_CATEGORIES = [
    "main_menu",
    "settings",
    "career",
    "race_description",
    "loading_screen",
    "notification",
    "instructions",
    "achievement",
    "statistics",
    "results",
    "police_comms",
    "racer_comms",
    "subtitles",
    "misc",
]
DIALOGUE_CATEGORIES = (
    "police_comms",
    "racer_comms",
    "subtitles",
    "cutscene",
    "notification",
    "other",
)

# ---------------------------------------------------------------------------
# External tools: research references, not bundled or assumed compatible
# ---------------------------------------------------------------------------
# NFSToolHB describes Frostbite locale/histogram chunks.  It is NOT a verified
# HPR 2020 tool.  Keep it visible to researchers without wiring it into the
# installer.
NFSTOOLHB_REPO = "https://github.com/Punpude/NFSToolHB"
NFSTOOLHB_BINARY = "NFSLocaleToolHB.exe"
FROSTY_REPO = "https://github.com/HarGabt/FrostyToolsuite"
FROSTY_MOD_MANAGER = "FrostyModManager.exe"
EA_AUDIO_ENCODER = "Tool.exe"
ASI_LOADER_REPO = "https://github.com/ThirteenAG/Ultimate-ASI-Loader"

# Public references used by docs/FEASIBILITY_REPORT.md.
REFERENCE_URLS = {
    "game_engine": "https://www.pcgamingwiki.com/wiki/Need_for_Speed:_Hot_Pursuit_Remastered",
    "chameleon_engine": "https://www.pcgamingwiki.com/wiki/Engine:Chameleon",
    "frostbite_locale_research": NFSTOOLHB_REPO,
    "frosty_research": FROSTY_REPO,
    "asi_loader_research": ASI_LOADER_REPO,
}

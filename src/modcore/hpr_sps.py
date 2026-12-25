"""Read-only metadata parser for the HPR EA SPS v1 audio container.

This is an inventory aid, not an audio decoder or an encoder.  The field
layout follows the EAAC/SPS v1 header observed in the supplied HPR files and
cross-checked against vgmstream's ``ea_eaac.c`` research source.  No game file
is modified by this module.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


class SpsFormatError(ValueError):
    """Raised when an SPS header is not a supported, bounded EA SPS v1 header."""


@dataclass(frozen=True)
class SpsHeader:
    version: int
    codec_id: int
    codec: str
    channels: int
    sample_rate: int
    stream_type: int
    loop: bool
    num_samples: int
    duration_seconds: float
    header_block_size: int
    data_offset: int


_CODEC_NAMES = {
    0: "none",
    1: "reserved",
    2: "PCM16BE",
    3: "EAXMA",
    4: "XAS1",
    5: "EALayer3 v1",
    6: "EALayer3 v2 PCM",
    7: "EALayer3 v2 spike",
    8: "GCADPCM",
    9: "EASpeex",
    10: "EATrax",
    11: "EMP3",
    12: "EAOpus",
    13: "EAATRAC9",
    14: "EAOpusM",
    15: "EAOpusMU",
}


def read_sps_header(path: str | Path) -> SpsHeader:
    """Read and validate the bounded EA SPS v1 header of one local file.

    The parser deliberately stops at header metadata.  A successful result does
    not prove that the compressed payload decodes or that the game will play it.
    """

    source = Path(path)
    with source.open("rb") as handle:
        size = os.fstat(handle.fileno()).st_size
        data = handle.read(64)
    if size < 12 or len(data) < 12:
        raise SpsFormatError(f"{source}: truncated SPS header")

    block_info = int.from_bytes(data[0:4], "big")
    block_id = (block_info >> 24) & 0xFF
    block_size = block_info & 0x00FFFFFF
    if block_id != 0x48:  # 'H'
        raise SpsFormatError(f"{source}: expected SPS H header block")
    if block_size < 12 or block_size > size:
        raise SpsFormatError(f"{source}: invalid SPS header block size {block_size}")

    header1 = int.from_bytes(data[4:8], "big")
    header2 = int.from_bytes(data[8:12], "big")
    version = (header1 >> 28) & 0x0F
    codec_id = (header1 >> 24) & 0x0F
    channel_config = (header1 >> 18) & 0x3F
    sample_rate = header1 & 0x03FFFF
    stream_type = (header2 >> 30) & 0x03
    loop = bool((header2 >> 29) & 0x01)
    num_samples = header2 & 0x1FFFFFFF

    if version != 1:
        raise SpsFormatError(f"{source}: unsupported EAAC version {version}; expected SPS v1")
    if not 1 <= sample_rate <= 200000:
        raise SpsFormatError(f"{source}: invalid SPS sample rate {sample_rate}")
    if stream_type not in (0, 1):
        # vgmstream also rejects GIGASAMPLE for SPS v1.  Keeping this strict
        # avoids assigning meaning to an unobserved HPR layout.
        raise SpsFormatError(f"{source}: unsupported SPS stream type {stream_type}")

    header_size = 8
    if loop:
        # Optional loop-start field, at absolute offset 12.
        header_size += 4
        if 4 + header_size > block_size or 4 + header_size > len(data):
            raise SpsFormatError(f"{source}: truncated SPS loop header")
        if stream_type == 1:
            # Streamed SPS has an additional loop-offset field at offset 16.
            header_size += 4
            if 4 + header_size > block_size or 4 + header_size > len(data):
                raise SpsFormatError(f"{source}: truncated SPS stream loop header")

    return SpsHeader(
        version=version,
        codec_id=codec_id,
        codec=_CODEC_NAMES.get(codec_id, f"unknown({codec_id})"),
        channels=channel_config + 1,
        sample_rate=sample_rate,
        stream_type=stream_type,
        loop=loop,
        num_samples=num_samples,
        duration_seconds=num_samples / sample_rate,
        header_block_size=block_size,
        data_offset=block_size,
    )


__all__ = ["SpsFormatError", "SpsHeader", "read_sps_header"]

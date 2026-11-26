"""Extract experimentally identified objects and scalar attributes from PFD files."""

import argparse
from collections import Counter
import csv
from enum import Enum, IntEnum
import hashlib
import hmac
import io
import json
import math
from pathlib import Path
import re
import struct
from typing import Any
import unicodedata
import zlib

from cryptography.hazmat.decrepit.ciphers.algorithms import TripleDES
from cryptography.hazmat.primitives.ciphers import Cipher, modes
from VeraGridEngine.IO.dgs.dgs_circuit import DgsCircuit, DgsUnmappedObject
from VeraGridEngine.IO.dgs.dgs_events import DgsEventDeclaration, DgsEventKind, get_dgs_event_kind
from VeraGridEngine.IO.dgs.dgs_objects import ComDpl, ComPython, DGSElement, ElmCabsys, ElmClock, ElmNet, ElmPvsys, ElmRes, ElmSubstat, ElmTerm, IntPrjfolder, IntRunarrange, IntSubset, IntMat, IntQlim, IntQpcurve, IntSym, IntThrating, TypCab, TypCabmult, TypCabsys, VisButton


def des_permute(value: int, size: int, table: tuple[int, ...]) -> int:
    """Apply a DES bit permutation using zero-based positions.

    :param value: Input bits.
    :param size: Number of input bits.
    :param table: Positions to select, most significant bit first.
    :return: Permuted bits.
    """
    result: int = 0
    for position in table:
        result = (result << 1) | ((value >> (size - 1 - position)) & 1)
    return result


class DesCipher:
    """Implement the DES operations needed for legacy PFD decoding."""

    __slots__ = ("initial", "final", "expansion", "subkeys", "spboxes")

    def __init__(self, key: bytes) -> None:
        """Prepare DES keys and substitution-permutation tables.

        :param key: An eight-byte DES key.
        :return: None.
        """
        # These fixed permutation and substitution tables are defined by DES.
        key_selection: tuple[int, ...] = (56, 48, 40, 32, 24, 16, 8, 0, 57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2, 59,
         51, 43, 35, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37, 29, 21, 13, 5, 60, 52, 44, 36, 28,
         20, 12, 4, 27, 19, 11, 3)
        rotations: tuple[int, ...] = (1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1)
        key_compression: tuple[int, ...] = (13, 16, 10, 23, 0, 4, 2, 27, 14, 5, 20, 9, 22, 18, 11, 3, 25, 7, 15, 6, 26, 19, 12, 1, 40, 51,
         30, 36, 46, 54, 29, 39, 50, 44, 32, 47, 43, 48, 38, 55, 33, 52, 45, 41, 49, 35, 28, 31)
        initial: tuple[int, ...] = (57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3, 61, 53, 45, 37, 29, 21, 13, 5,
         63, 55, 47, 39, 31, 23, 15, 7, 56, 48, 40, 32, 24, 16, 8, 0, 58, 50, 42, 34, 26, 18, 10, 2,
         60, 52, 44, 36, 28, 20, 12, 4, 62, 54, 46, 38, 30, 22, 14, 6)
        expansion: tuple[int, ...] = (31, 0, 1, 2, 3, 4, 3, 4, 5, 6, 7, 8, 7, 8, 9, 10, 11, 12, 11, 12, 13, 14, 15, 16, 15, 16, 17,
         18, 19, 20, 19, 20, 21, 22, 23, 24, 23, 24, 25, 26, 27, 28, 27, 28, 29, 30, 31, 0)
        sboxes: tuple[tuple[int, ...], ...] = ((14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7, 0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12,
          11, 9, 5, 3, 8, 4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0, 15, 12, 8, 2, 4, 9, 1,
          7, 5, 11, 3, 14, 10, 0, 6, 13),
         (15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10, 3, 13, 4, 7, 15, 2, 8, 14, 12, 0, 1,
          10, 6, 9, 11, 5, 0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15, 13, 8, 10, 1, 3, 15,
          4, 2, 11, 6, 7, 12, 0, 5, 14, 9),
         (10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8, 13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14,
          12, 11, 15, 1, 13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7, 1, 10, 13, 0, 6, 9, 8,
          7, 4, 15, 14, 3, 11, 5, 2, 12),
         (7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15, 13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12,
          1, 10, 14, 9, 10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4, 3, 15, 0, 6, 10, 1, 13,
          8, 9, 4, 5, 11, 12, 7, 2, 14),
         (2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9, 14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15,
          10, 3, 9, 8, 6, 4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14, 11, 8, 12, 7, 1, 14, 2,
          13, 6, 15, 0, 9, 10, 4, 5, 3),
         (12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11, 10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13,
          14, 0, 11, 3, 8, 9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6, 4, 3, 2, 12, 9, 5, 15,
          10, 11, 14, 1, 7, 6, 0, 8, 13),
         (4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1, 13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5,
          12, 2, 15, 8, 6, 1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2, 6, 11, 13, 8, 1, 4,
          10, 7, 9, 5, 0, 15, 14, 2, 3, 12),
         (13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7, 1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6,
          11, 0, 14, 9, 2, 7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8, 2, 1, 14, 7, 4, 10, 8,
          13, 15, 12, 9, 0, 3, 5, 6, 11))
        permutation: tuple[int, ...] = (15, 6, 19, 20, 28, 11, 27, 16, 0, 14, 22, 25, 4, 17, 30, 9, 1, 7, 23, 13, 31, 26, 2, 8, 18,
         12, 29, 5, 21, 10, 3, 24)
        final: tuple[int, ...] = (39, 7, 47, 15, 55, 23, 63, 31, 38, 6, 46, 14, 54, 22, 62, 30, 37, 5, 45, 13, 53, 21, 61, 29,
         36, 4, 44, 12, 52, 20, 60, 28, 35, 3, 43, 11, 51, 19, 59, 27, 34, 2, 42, 10, 50, 18, 58, 26,
         33, 1, 41, 9, 49, 17, 57, 25, 32, 0, 40, 8, 48, 16, 56, 24)

        # Generate the round keys once for all blocks in the PFD.
        self.initial: tuple[int, ...] = initial
        self.final: tuple[int, ...] = final
        self.expansion: tuple[int, ...] = expansion
        self.subkeys: list[int] = list()
        selected: int = des_permute(int.from_bytes(key, "big"), 64, key_selection)
        left: int = selected >> 28
        right: int = selected & 0xfffffff
        for shift in rotations:
            left = ((left << shift) | (left >> (28 - shift))) & 0xfffffff
            right = ((right << shift) | (right >> (28 - shift))) & 0xfffffff
            self.subkeys.append(des_permute((left << 28) | right, 56, key_compression))

        # Combine each S-box with the following permutation for faster blocks.
        self.spboxes: list[list[int]] = list()
        for box_index in range(8):
            entries: list[int] = list()
            for value in range(64):
                row: int = ((value & 32) >> 4) | (value & 1)
                column: int = (value >> 1) & 15
                substituted: int = sboxes[box_index][row * 16 + column] << (28 - 4 * box_index)
                entries.append(des_permute(substituted, 32, permutation))
            self.spboxes.append(entries)

    def transform(self, block: int, decrypt: bool) -> int:
        """Apply one DES encryption or decryption to a 64-bit block.

        :param block: Input block as a big-endian integer.
        :param decrypt: Use reversed round keys for decryption.
        :return: Transformed block as a big-endian integer.
        """
        value: int = des_permute(block, 64, self.initial)
        left: int = value >> 32
        right: int = value & 0xffffffff
        keys: list[int] = self.subkeys[::-1] if decrypt else self.subkeys
        for key in keys:
            expanded: int = des_permute(right, 32, self.expansion) ^ key
            mixed: int = 0
            for index in range(8):
                mixed |= self.spboxes[index][(expanded >> (42 - 6 * index)) & 63]
            left, right = right, left ^ mixed
        return des_permute((right << 32) | left, 64, self.final)


def decrypt_des_ede2_cbc(data: bytes, key: bytes, iv: bytes) -> bytes:
    """Decrypt and unpad the DES-EDE2 CBC ciphertext in a PFD envelope.

    :param data: Ciphertext consisting of complete eight-byte blocks.
    :param key: Sixteen-byte two-key Triple DES key.
    :param iv: Eight-byte CBC initialization vector.
    :return: Unpadded plaintext.
    """
    # Native DES makes large grid exports practical to decode.
    decryptor = Cipher(TripleDES(key + key[:8]), modes.CBC(iv)).decryptor()
    plaintext: bytes = decryptor.update(data) + decryptor.finalize()
    padding: int = plaintext[-1]
    if not 1 <= padding <= 8 or plaintext[-padding:] != bytes([padding]) * padding:
        raise ValueError("Invalid PFD encryption padding")
    else:
        return bytes(plaintext[:-padding])


def decode_pfd(source: Path) -> bytes:
    """Verify and decompress the supported Crypto++ PFD envelope.

    :param source: Input PowerFactory data file.
    :return: Authenticated and decompressed PFD payload.
    """
    # PowerFactory's reader supplies this phrase to its Crypto++ pipeline.
    phrase: bytes = b"Run language dependent digpf-application within your installation path"
    data: bytes = source.read_bytes()
    if len(data) < 32 or len(data) % 8 != 0:
        raise ValueError("PFD envelope has an invalid length")
    else:
        salt: bytes = data[:8]

    # Derive the DES-EDE2 key and IV using Crypto++'s legacy SHA-1 Mash.
    seed: bytes = phrase + salt
    state: bytes = b"".join(hashlib.sha1(index.to_bytes(2, "big") + seed).digest() for index in (0, 20))
    for iteration in range(199):
        state = b"".join(hashlib.sha1(index.to_bytes(2, "big") + state).digest() for index in (0, 20))
    plaintext: bytes = decrypt_des_ede2_cbc(data[8:], state[:16], state[16:24])

    # Authenticate the compressed bytes before attempting decompression.
    if len(plaintext) < 28 or not hmac.compare_digest(plaintext[:8], hashlib.sha1(seed).digest()[:8]):
        raise ValueError("PFD key check failed")
    else:
        compressed: bytes = plaintext[8:-20]
    mac_key: bytes = hashlib.sha1(b"\x00\x00" + phrase).digest()[:16]
    if not hmac.compare_digest(hmac.digest(mac_key, compressed, "sha1"), plaintext[-20:]):
        raise ValueError("PFD integrity check failed")
    else:
        stream: zlib.Decompress = zlib.decompressobj(31)

    # Require a complete gzip member and reject trailing compressed data.
    payload: bytes = stream.decompress(compressed) + stream.flush()
    if not stream.eof or stream.unused_data:
        raise ValueError("Invalid or incomplete PFD gzip stream")
    else:
        return payload


class Field:
    """Describe one field in the schema embedded in the PFD payload."""

    __slots__ = ("name", "kind", "width", "offset")

    def __init__(self, name: str, kind: int, width: int, offset: int) -> None:
        """Store the schema values.

        :param name: PowerFactory attribute name.
        :param kind: Serialized type code.
        :param width: Declared width.
        :param offset: Offset in the in-memory class layout.
        :return: None.
        """
        self.name: str = name
        self.kind: int = kind
        self.width: int = width
        self.offset: int = offset


class Schema:
    """Describe one class and the ordered fields found in the payload."""

    __slots__ = ("name", "fields")

    def __init__(self, name: str, fields: list[Field]) -> None:
        """Store the class name and fields.

        :param name: PowerFactory class name.
        :param fields: Ordered field descriptions.
        :return: None.
        """
        self.name: str = name
        self.fields: list[Field] = fields


def read_schemas(data: bytes) -> dict[int, Schema]:
    """Find and validate embedded schemas that begin with ``loc_name``.

    :param data: Decompressed PFD bytes.
    :return: Class ID to schema lookup.
    """
    schemas: dict[int, Schema] = dict()
    marker: bytes = b"\x00\x00\x00\x00\x08\x00\x00\x00loc_name"
    # Validate every field so incidental occurrences do not become schemas.
    for match in re.finditer(re.escape(marker), data):
        end: int = match.start() - 12
        for length in range(3, 65):
            start: int = end - length - 4
            if start < 0:
                break
            else:
                name_length: int = struct.unpack_from("<I", data, start)[0]
            if name_length == length:
                name_bytes: bytes = data[start + 4:end]
                if re.fullmatch(rb"[A-Z][A-Za-z0-9_]*", name_bytes):
                    class_id: int
                    record_size: int
                    count: int
                    class_id, record_size, count = struct.unpack_from("<III", data, end)
                    if 0 < class_id < 100000 and 0 < count < 2000 and record_size < 100000:
                        fields: list[Field] = list()
                        position: int = match.start()
                        try:
                            for index in range(count):
                                field_index: int
                                field_length: int
                                field_index, field_length = struct.unpack_from("<II", data, position)
                                position += 8
                                if field_index != index or not 0 < field_length < 100:
                                    raise ValueError("Invalid field descriptor")
                                else:
                                    field_name: str = data[position:position + field_length].decode("ascii")
                                position += field_length
                                kind: int
                                width: int
                                offset: int
                                kind, width, offset = struct.unpack_from("<IIQ", data, position)
                                position += 16
                                if not field_name or kind > 1000 or offset > 100000:
                                    raise ValueError("Invalid field layout")
                                else:
                                    fields.append(Field(field_name, kind, width, offset))
                            if class_id in schemas:
                                raise ValueError("Duplicate class ID")
                            else:
                                schemas[class_id] = Schema(name_bytes.decode("ascii"), fields)
                        except (struct.error, UnicodeDecodeError):
                            pass
                        except ValueError as error:
                            if str(error) == "Duplicate class ID":
                                raise
                            else:
                                pass
                    else:
                        pass
                else:
                    pass
            else:
                pass
    return schemas


def decode_pfd_text(data: bytes) -> str:
    """Decode modern UTF-8 text and retain compatibility with older PFD text.

    :param data: Serialized text bytes.
    :return: Decoded text.
    """
    try:
        result: str = data.decode("utf-8")
    except UnicodeDecodeError:
        result = data.decode("cp1252", errors="replace")
    return result


class PfdShuntConnection(IntEnum):
    """Connection codes verified against native PowerFactory exports."""

    ThreePhaseDelta = 0
    ThreePhaseStar = 1
    ThreePhaseNeutralStar = 2


class PfdShuntNeutral(IntEnum):
    """Native star-point connection codes."""

    Grounded = 0
    Neutral = 1


class PfdCableCoreMaterial(IntEnum):
    """Core material codes verified against the installed native tutorial."""

    Copper = 1
    Aluminium = 2


class PfdCableSheathMaterial(IntEnum):
    """Sheath material codes observed in the installed native tutorial."""

    Aluminium = 5
    Copper = 6


class PfdCableInputMode(IntEnum):
    """Cable input mode observed in the validated native tutorial."""

    ObservedCompactMode = 1


class PfdCableCoreShape(str, Enum):
    """Cable core shape observed in the validated native tutorial."""

    Compact = "cmp"


def pfd_cable_core_properties(material_code: float | None, shape: str | None, input_mode: int | None,
                              custom_resistivity: int | None, diameter: float | None, inner_diameter: float | None,
                              filling_factor: float | None) -> tuple[float, float] | None:
    """Calculate the verified compact-core resistivity and DC resistance.

    :param material_code: Stored conductor material code.
    :param shape: Stored core shape.
    :param input_mode: Stored cable input mode.
    :param custom_resistivity: Stored custom resistivity selection.
    :param diameter: Core outer diameter in millimetres.
    :param inner_diameter: Core inner diameter in millimetres.
    :param filling_factor: Core filling factor in percent.
    :return: Resistivity in micro-ohm centimetres and resistance in ohm per kilometre, or None.
    """
    # shortcut: other materials and layouts remain unresolved until verified against native exports.
    if (shape != PfdCableCoreShape.Compact or input_mode != PfdCableInputMode.ObservedCompactMode
            or custom_resistivity != 0 or inner_diameter != 0 or diameter is None or filling_factor is None
            or not math.isfinite(diameter) or not math.isfinite(filling_factor)
            or diameter <= 0 or not 0 < filling_factor <= 100):
        return None
    elif material_code == PfdCableCoreMaterial.Copper:
        resistivity: float = 1.7241
    elif material_code == PfdCableCoreMaterial.Aluminium:
        resistivity = 2.8264
    else:
        return None
    # The installed cable reference defines Rdc = rho * 10 / (area * filling fraction).
    area: float = math.pi * (diameter / 2.0) ** 2
    return resistivity, resistivity * 10.0 / (area * filling_factor / 100.0)


def pfd_cable_sheath_resistivity(material_code: float | None, stored_resistivity: float | None,
                                  shape: str | None, input_mode: int | None,
                                  custom_resistivity: int | None) -> float | None:
    """Resolve a tutorial-verified sheath material when its stored value agrees.

    :param material_code: Stored sheath material code.
    :param stored_resistivity: Stored sheath resistivity in micro-ohm centimetres.
    :param shape: Stored core shape.
    :param input_mode: Stored cable input mode.
    :param custom_resistivity: Stored custom resistivity selection.
    :return: Verified sheath resistivity, or None for other material settings.
    """
    if (shape != PfdCableCoreShape.Compact or input_mode != PfdCableInputMode.ObservedCompactMode
            or custom_resistivity != 0 or stored_resistivity is None or not math.isfinite(stored_resistivity)):
        return None
    elif material_code == PfdCableSheathMaterial.Aluminium:
        expected: float = 2.84
    elif material_code == PfdCableSheathMaterial.Copper:
        expected = 1.7241
    else:
        return None
    if math.isclose(stored_resistivity, expected, rel_tol=1e-6, abs_tol=1e-7):
        return stored_resistivity
    else:
        return None


def pfd_cable_outer_diameter(attributes: dict[str, Any], insulation: list[float]) -> float | None:
    """Calculate outer diameter for the simple constructions verified in the tutorial.

    :param attributes: Extracted fixed cable fields.
    :param insulation: Stored insulation thicknesses in millimetres.
    :return: Outer diameter in millimetres, or None for an unverified construction.
    """
    # shortcut: other layer configurations need independent native-export comparisons.
    absent: tuple[str, ...] = ("has_arm", "has_scco", "has_scio", "iopt_filler", "iopt_belted", "iopt_screen",
                                "frmOilDct", "frmShtCorrug", "frmScreenTyp", "frmintercl", "numaw", "numat",
                                "numew", "iShtScreen")
    diameter: float | None = attributes.get("diaCon", None)
    inner_diameter: float | None = attributes.get("diaTube", None)
    sheath_thickness: float | None = attributes.get("thSht", None)
    sheath_present: int | None = attributes.get("has_sht", None)
    if (attributes.get("typCon", None) != PfdCableCoreShape.Compact
            or attributes.get("iopt_treated", None) != PfdCableInputMode.ObservedCompactMode
            or attributes.get("has_ins2", None) != 1 or attributes.get("has_ins3", None) != 1
            or any(attributes.get(name, None) != 0 for name in absent)
            or sheath_present not in (0, 1) or inner_diameter != 0 or len(insulation) < 2
            or diameter is None or sheath_thickness is None
            or not all(math.isfinite(value) for value in (diameter, sheath_thickness, insulation[0], insulation[1]))
            or diameter <= 0 or sheath_thickness < 0 or insulation[0] < 0 or insulation[1] < 0):
        return None
    elif sheath_present == 1:
        return diameter + 2.0 * (insulation[0] + sheath_thickness + insulation[1])
    else:
        return diameter + 2.0 * insulation[0]


def pfd_shunt_neutral(ignd: int | None, iintgnd: int | None) -> PfdShuntNeutral | None:
    """Resolve native star-point codes for the verified grounding settings.

    :param ignd: Stored grounding selection.
    :param iintgnd: Stored internal grounding selection.
    :return: DGS star-point code, or None for an unsupported combination.
    """
    if iintgnd == 0 and ignd in (0, 1):
        return PfdShuntNeutral.Grounded
    elif iintgnd == 0 and ignd == 2:
        return PfdShuntNeutral.Neutral
    else:
        return None


def pfd_shunt_connection(systp: int | None, nshph: int | None, capsa: str | None) -> PfdShuntConnection | None:
    """Identify verified three-phase AC connections from stored fields.

    :param systp: Stored system type.
    :param nshph: Stored number of phases.
    :param capsa: Stored winding connection symbol.
    :return: DGS connection code, or None for an unsupported combination.
    """
    if systp == 0 and nshph == 3:
        if capsa == "D":
            return PfdShuntConnection.ThreePhaseDelta
        elif capsa == "Y":
            return PfdShuntConnection.ThreePhaseStar
        elif capsa == "YN":
            return PfdShuntConnection.ThreePhaseNeutralStar
        else:
            return None
    else:
        return None


def pfd_line_to_ground_voltage(systype: int | None, nphase: int | None, uknom: float | None) -> float | None:
    """Compute the nominal phase voltage for an explicit three-phase AC terminal.

    :param systype: PowerFactory system type code.
    :param nphase: Stored number of phases.
    :param uknom: Nominal line-to-line voltage in kV.
    :return: Nominal line-to-ground voltage, or None when it cannot be derived.
    """
    if systype == 0 and nphase == 3 and uknom is not None and math.isfinite(uknom) and uknom > 0.0:
        return uknom / math.sqrt(3.0)
    else:
        return None


def read_objects(data: bytes, schemas: dict[int, Schema]) -> list[dict[str, Any]]:
    """Find record headers and extract fields with verified primitive layouts.

    :param data: Decompressed PFD bytes.
    :param schemas: Embedded class schemas indexed by class ID.
    :return: Objects with scalar attributes and source offsets.
    """
    objects: list[dict[str, Any]] = list()
    current_ids: set[int] = set()
    marker: bytes = b"\xff\xff\xff\xff\x00\x00\x00\x00"
    native_headers: tuple[bytes, ...] = (b"\xd5\x61\x00\x00\x01\x00\x00\x00",
                                         b"\xe5\x5d\x00\x00\x01\x00\x00\x00")
    # Match record headers against a fully validated embedded class schema.
    for match in re.finditer(b"|".join(re.escape(header) for header in (marker, *native_headers)), data):
        position: int = match.start()
        if match.group() != marker:
            position += 24
            if position + 24 <= len(data):
                marker_value: int = struct.unpack_from("<Q", data, position)[0]
                if not 0 < marker_value < 0xffffffff:
                    position = 0
                else:
                    pass
            else:
                position = 0
        else:
            pass
        if position >= 32 and position + 24 <= len(data):
            record_tag: int
            record_flag: int
            record_tag, record_flag = struct.unpack_from("<II", data, position - 24)
            object_id: int = struct.unpack_from("<Q", data, position - 16)[0]
            parent_id: int = struct.unpack_from("<Q", data, position + 8)[0]
            class_id: int
            size: int
            class_id, size = struct.unpack_from("<II", data, position + 16)
            start: int = position + 24
            schema: Schema | None = schemas.get(class_id, None)
            if ((record_flag == 1 or record_tag == 0) and object_id != 0 and schema is not None
                    and 0 < size <= len(data) - start
                    and schema.fields and schema.fields[0].kind == 200
                    and schema.fields[0].offset + schema.fields[0].width + 1 <= size):
                # Variable-length fields shift later data, so stop before the first one.
                attributes: dict[str, Any] = dict()
                for field in schema.fields:
                    if field.kind >= 300:
                        break
                    else:
                        address: int = start + field.offset
                        width: int = 0
                        if field.kind == 200:
                            width = field.width + 1
                        elif field.kind in (101, 102):
                            width = 4
                        elif field.kind in (103, 104):
                            width = 8
                        else:
                            pass
                        if width and address + width <= start + size:
                            value: Any = None
                            if field.kind == 200:
                                value = decode_pfd_text(data[address:address + width].split(b"\x00", 1)[0])
                            elif field.kind == 101:
                                value = struct.unpack_from("<i", data, address)[0]
                            elif field.kind == 102:
                                value = struct.unpack_from("<f", data, address)[0]
                            elif field.kind == 103:
                                value = struct.unpack_from("<d", data, address)[0]
                            elif field.kind == 104:
                                value = struct.unpack_from("<q", data, address)[0]
                            else:
                                pass
                            if isinstance(value, float) and not math.isfinite(value):
                                pass
                            else:
                                attributes[field.name] = value
                        else:
                            pass
                # Consecutive kind-302 fields are length-prefixed byte strings.
                first_variable: int = next((index for index, field in enumerate(schema.fields)
                                            if field.kind >= 300), len(schema.fields))
                if first_variable < len(schema.fields) and schema.fields[first_variable].kind == 302:
                    position: int = start + schema.fields[first_variable].offset
                    for field in schema.fields[first_variable:]:
                        if field.kind == 302 and position + 4 <= start + size:
                            length: int = struct.unpack_from("<I", data, position)[0]
                            position += 4
                            if length <= start + size - position:
                                attributes[field.name] = decode_pfd_text(data[position:position + length])
                                position += length
                            else:
                                break
                        else:
                            break
                else:
                    pass
                name: Any = attributes.get("loc_name", None)
                # Unicode separators such as non-breaking spaces are valid in object names.
                if (isinstance(name, str) and name
                        and (all(char.isprintable() or unicodedata.category(char).startswith("Z") for char in name)
                             or data[start - 48:start - 40] in native_headers)):
                    objects.append(dict(id=object_id, parent_id=parent_id, class_id=class_id,
                                        class_name=schema.name, offset=start, attributes=attributes))
                    if data[start - 24:start - 16] == marker:
                        current_ids.add(object_id)
                    else:
                        pass
                else:
                    pass
            else:
                pass
        else:
            pass
    # A timestamped revision can precede the current sentinel record of the same object.
    return [record for record in objects if (record["id"] not in current_ids
                                              or data[record["offset"] - 24:record["offset"] - 16] == marker)]


def read_pfd_identity_table(data: bytes, start: int, object_ids: set[int], wanted_ids: set[int]) -> dict[int, str] | None:
    """Read selected persistent identities from a fully validated PFD object table.

    :param data: Decoded PFD payload.
    :param start: Offset of the table header.
    :param object_ids: Complete set of extracted object IDs.
    :param wanted_ids: IDs whose persistent identities should be retained.
    :return: Requested identities, or None when the table does not match the objects.
    """
    if start < 0 or start + 12 > len(data) or not object_ids:
        return None
    else:
        tag: int
        flag: int
        count: int
        tag, flag, count = struct.unpack_from("<III", data, start)
        cursor: int = start + 12
    if tag not in (24037, 25045) or flag != 1 or count != len(object_ids) or count > (len(data) - cursor) // 12:
        return None
    else:
        remaining: set[int] = object_ids.copy()
        identities: dict[int, str] = dict()
    for index in range(count):
        if cursor + 12 > len(data):
            return None
        else:
            object_id: int
            length: int
            object_id, length = struct.unpack_from("<QI", data, cursor)
            cursor += 12
        if object_id not in remaining or length > len(data) - cursor:
            return None
        else:
            remaining.remove(object_id)
            if object_id in wanted_ids:
                identities[object_id] = decode_pfd_text(data[cursor:cursor + length])
            else:
                pass
            cursor += length
    if remaining:
        return None
    else:
        return identities


def find_pfd_identity_table(data: bytes, objects: list[dict[str, Any]], wanted_ids: set[int]) -> dict[int, str] | None:
    """Locate and validate the object identity table after the source records.

    :param data: Decoded PFD payload.
    :param objects: Extracted PFD object records.
    :param wanted_ids: IDs whose persistent identities should be retained.
    :return: Requested identities, or None when no matching table is found.
    """
    if not objects:
        return None
    else:
        object_ids: set[int] = {record["id"] for record in objects}
        if len(object_ids) != len(objects):
            return None
        else:
            last_end: int = max(record["offset"] + struct.unpack_from("<I", data, record["offset"] - 4)[0]
                                for record in objects)
    for position in range(last_end, min(last_end + 4096, len(data) - 11)):
        if struct.unpack_from("<I", data, position)[0] in (24037, 25045):
            identities: dict[int, str] | None = read_pfd_identity_table(data, position, object_ids, wanted_ids)
            if identities is not None:
                return identities
            else:
                pass
        else:
            pass
    return None


def match_pfd_library_references(external_references: dict[str, str],
                                 library_objects: list[dict[str, Any]],
                                 library_identities: dict[int, str]) -> set[int]:
    """Match external objects by ID, persistent identity and source hierarchy.

    :param external_references: Project external IDs and PowerFactory paths.
    :param library_objects: Extracted library records with their parent IDs.
    :param library_identities: Validated persistent identities from the library.
    :return: Library object IDs whose identity and full available path agree.
    """
    by_id: dict[int, dict[str, Any]] = {record["id"]: record for record in library_objects}
    matched: set[int] = set()
    for reference, external_path in external_references.items():
        if not reference.isdecimal():
            pass
        else:
            object_id: int = int(reference)
            record: dict[str, Any] | None = by_id.get(object_id, None)
            identity: str | None = library_identities.get(object_id, None)
            identity_prefix: str
            separator: str
            named_path: str
            identity_prefix, separator, named_path = external_path.partition(";")
            parts: list[str] = identity_prefix.split("#")
            if (record is not None and identity is not None and separator and len(parts) == 3
                    and not parts[0] and parts[1] and parts[2] == identity and named_path):
                hierarchy: list[str] = list()
                visited: set[int] = set()
                current: dict[str, Any] | None = record
                while current is not None and current["id"] not in visited:
                    visited.add(current["id"])
                    hierarchy.append(f'{current["attributes"]["loc_name"]}.{current["class_name"]}')
                    current = by_id.get(current["parent_id"], None)
                if current is None:
                    hierarchy.reverse()
                    expected: list[str] = named_path.split("\\")
                    if len(hierarchy) <= len(expected) and expected[-len(hierarchy):] == hierarchy:
                        matched.add(object_id)
                    else:
                        pass
                else:
                    pass
            else:
                pass
    return matched


def collect_pfd_library_subtree(data: bytes, schemas: dict[int, Schema], records_by_id: dict[int, dict[str, Any]],
                                children_by_id: dict[int, list[int]], root_id: int,
                                prohibited_ids: set[int], known_ids: set[int]) -> set[int] | None:
    """Collect a collision-free library definition with closed core block references.

    :param data: Decoded library payload.
    :param schemas: Embedded library schemas.
    :param records_by_id: Library record lookup.
    :param children_by_id: Library child IDs by parent ID.
    :param root_id: Root block-definition ID.
    :param prohibited_ids: IDs that must not be added to the project.
    :param known_ids: IDs valid in the complete library.
    :return: Definition subtree, or None for collisions or unresolved core links.
    """
    selected: set[int] = set()
    pending: list[int] = [root_id]
    while pending:
        object_id: int = pending.pop()
        if object_id in selected:
            pass
        elif object_id in prohibited_ids:
            return None
        else:
            record: dict[str, Any] | None = records_by_id.get(object_id, None)
            if record is None:
                return None
            else:
                selected.add(object_id)
                descendants: list[int] | None = children_by_id.get(object_id, None)
                if descendants is not None:
                    pending.extend(descendants)
                else:
                    pass
    for object_id in selected:
        record = records_by_id[object_id]
        if record["class_name"] in ("BlkDef", "BlkRef", "BlkSig", "BlkSlot"):
            start: int = record["offset"]
            if start < 4 or start > len(data):
                return None
            else:
                size: int = struct.unpack_from("<I", data, start - 4)[0]
                schema: Schema | None = schemas.get(record["class_id"], None)
            if schema is None:
                return None
            else:
                references: dict[str, str] | None = read_pfd_reference_tail(data, start, size, schema, known_ids)
            if references is None or any(int(reference) not in selected for reference in references.values()):
                return None
            else:
                pass
        else:
            pass
    return selected


def read_external_reference_table(data: bytes, start: int, schemas: dict[int, Schema]) -> dict[str, str] | None:
    """Read a validated PFD external-reference table after the object ID table.

    :param data: Decoded PFD payload.
    :param start: Offset of the object ID table's entry count.
    :param schemas: Embedded class schemas used to validate the following section.
    :return: External IDs and paths, or None if the table layout is invalid.
    """
    if start < 0 or start + 4 > len(data):
        return None
    else:
        count: int = struct.unpack_from("<I", data, start)[0]
        cursor: int = start + 4
    if count > (len(data) - cursor) // 12:
        return None
    else:
        pass
    # The first table assigns a source identifier to each exported object.
    for index in range(count):
        if cursor + 12 > len(data):
            return None
        else:
            object_id: int
            length: int
            object_id, length = struct.unpack_from("<QI", data, cursor)
            cursor += 12
        if not object_id or length > len(data) - cursor:
            return None
        else:
            cursor += length
    if cursor + 8 > len(data):
        return None
    else:
        version: int
        external_count: int
        version, external_count = struct.unpack_from("<II", data, cursor)
        cursor += 8
    if version != 0 or external_count > (len(data) - cursor) // 12:
        return None
    else:
        references: dict[str, str] = dict()
    # Empty paths still distinguish known external IDs from unlisted IDs.
    for index in range(external_count):
        if cursor + 12 > len(data):
            return None
        else:
            object_id, length = struct.unpack_from("<QI", data, cursor)
            cursor += 12
        if not object_id or length > len(data) - cursor or str(object_id) in references:
            return None
        else:
            references[str(object_id)] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    # The next section begins with the embedded class count and first class name.
    if cursor + 8 > len(data):
        return None
    else:
        class_count: int
        class_name_length: int
        class_count, class_name_length = struct.unpack_from("<II", data, cursor)
        cursor += 8
    if (not class_count or class_name_length > len(data) - cursor or class_name_length > 128
            or not any(data[cursor:cursor + class_name_length] == schema.name.encode("ascii")
                       for schema in schemas.values())):
        return None
    else:
        return references


def find_external_references(data: bytes, objects: list[dict[str, Any]],
                             schemas: dict[int, Schema]) -> dict[str, str] | None:
    """Locate the PFD reference table after the last extracted object record.

    :param data: Decoded PFD payload.
    :param objects: Extracted objects and source offsets.
    :param schemas: Embedded class schemas.
    :return: External IDs and paths, or None when the trailer is unsupported.
    """
    if not objects:
        return None
    else:
        object_ids: set[int] = {record["id"] for record in objects}
        last_end: int = max(record["offset"] + struct.unpack_from("<I", data, record["offset"] - 4)[0]
                            for record in objects)
    # Trailer padding varies by PFD version; verify candidate tables fully.
    for position in range(last_end, min(last_end + 4096, len(data) - 15)):
        count: int = struct.unpack_from("<I", data, position)[0]
        if len(objects) <= count <= 2 * len(objects) + 10000:
            first_id: int
            first_length: int
            first_id, first_length = struct.unpack_from("<QI", data, position + 4)
            if first_id in object_ids and 0 < first_length <= 128:
                references: dict[str, str] | None = read_external_reference_table(data, position, schemas)
                if references is not None:
                    return references
                else:
                    pass
            else:
                pass
        else:
            pass
    return None


def read_dsl_tail(data: bytes, start: int, size: int, schema: Schema,
                  params_count: int, object_ids: set[int]) -> dict[str, Any] | None:
    """Decode a verified DSL instance layout after its parameter vector.

    :param data: Decoded PFD payload.
    :param start: Beginning of the object record.
    :param size: Number of bytes in the object record.
    :param schema: Embedded PowerFactory class schema.
    :param params_count: Number of already-validated double parameters.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the complete layout cannot be verified.
    """
    # Reject invalid caller bounds before interpreting variable-length fields.
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start or params_count < 0:
        return None
    else:
        pass
    # Different PowerFactory versions can use different field sequences.
    variable_fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                       ("desc", 302), ("signal", 302), ("parnam", 302),
                                       ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                       ("typ_id", 400), ("pelm", 401)]
    modern_expected: list[tuple[str, int]] = [("params", 300), ("matrix", 301), ("matrix2", 301),
                                              ("desc", 302), ("parnam", 302), ("signal", 306),
                                              ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                              ("typ_id", 400), ("pelm", 401)]
    actual: list[tuple[str, int]] = [(field.name, field.kind) for field in variable_fields[:len(expected)]]
    if actual != expected and actual != modern_expected:
        return None
    else:
        cursor: int = start + variable_fields[0].offset + 4 + 8 * params_count
    end: int = start + size
    fields: dict[str, Any] = dict()

    # Matrix dimensions and all values must fit before the next field.
    for name in ("matrix", "matrix2"):
        if cursor + 8 > end:
            return None
        else:
            rows: int
            columns: int
            rows, columns = struct.unpack_from("<II", data, cursor)
            cursor += 8
        count: int = rows * columns
        if rows > size or columns > size or count > (end - cursor) // 8:
            return None
        else:
            values: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
            cursor += count * 8
        if all(math.isfinite(value) for value in values):
            fields[f"{name}:SIZEROW"] = rows
            fields[f"{name}:SIZECOL"] = columns
            for row in range(rows if columns else 0):
                for column in range(columns):
                    fields[f"{name}:{row}:{column}"] = values[row * columns + column]
        else:
            return None

    # Newer schemas encode signals as a vector of length-prefixed strings.
    texts: list[str] = list()
    text_count: int = 2 if actual == modern_expected else 3
    for index in range(text_count):
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            texts.append(decode_pfd_text(data[cursor:cursor + length]))
            cursor += length
    signals: list[str] = list()
    if actual == modern_expected:
        fields["parameterNames"] = texts[1]
        if cursor + 4 > end:
            return None
        else:
            signal_count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if signal_count > (end - cursor) // 4:
            return None
        else:
            pass
        for index in range(signal_count):
            if cursor + 4 > end:
                return None
            else:
                length = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                signals.append(decode_pfd_text(data[cursor:cursor + length]))
                cursor += length
    else:
        fields["parameterNames"] = texts[2]
        signals = texts[1].split("\n")
    fields["signal:SIZEROW"] = len(signals)
    for index, signal in enumerate(signals):
        fields[f"signal:{index}"] = signal

    # The empty blob is followed by a serialized root-object identifier.
    if cursor + 24 > end or data[cursor:cursor + 4] != b"\x00" * 4:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        cursor += 12
    type_id: int = struct.unpack_from("<Q", data, cursor)[0]
    cursor += 8
    ref_count: int = struct.unpack_from("<I", data, cursor)[0]
    cursor += 4
    if ref_count > (end - cursor) // 8 or cursor + ref_count * 8 != end:
        return None
    else:
        references: tuple[int, ...] = struct.unpack_from(f"<{ref_count}Q", data, cursor)
    if ((root_id == 0 or root_id in object_ids)
            and (type_id == 0 or type_id in object_ids)
            and all(value == 0 or value in object_ids for value in references)):
        if type_id:
            fields["typ_id"] = str(type_id)
        else:
            pass
        fields["pelm:SIZEROW"] = ref_count
        for index, value in enumerate(references):
            fields[f"pelm:{index}"] = str(value) if value else ""
        return fields
    else:
        return None


def read_protection_data(data: bytes, start: int, size: int, schema: Schema,
                         object_ids: set[int]) -> dict[str, Any] | None:
    """Decode verified protection vectors, references or a logic matrix.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source object record.
    :param size: Number of bytes in that record.
    :param schema: Embedded schema for the source class.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None if the complete layout is not validated.
    """
    # Reject invalid caller bounds before interpreting variable-length fields.
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        pass
    # Check the full variable-field sequence before reading shifted offsets.
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    sequence: list[tuple[str, int]] = [(field.name, field.kind) for field in fields]
    if schema.name == "RelLslogic":
        expected: list[tuple[str, int]] = [("shed", 300), ("Tbreak", 300), ("iout", 300),
                                          ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                          ("typ_id", 400), ("pLoad", 401), ("charact", 500)]
    elif schema.name == "RelLogic":
        expected = [("iout", 300), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("typ_id", 400), ("pSwitch", 401), ("charact", 500)]
    elif schema.name == "TypLogic":
        expected = [("imat", 301), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("charact", 500)]
    else:
        return None
    if sequence != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
    end: int = start + size
    values_by_name: dict[str, Any] = dict()

    # The load-shedding settings are count-prefixed arrays of doubles.
    if schema.name in ("RelLslogic", "RelLogic"):
        vector_names: tuple[str, ...] = ("shed", "Tbreak", "iout") if schema.name == "RelLslogic" else ("iout",)
        for name in vector_names:
            if cursor + 4 > end:
                return None
            else:
                count: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 8:
                return None
            else:
                vector: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
                cursor += count * 8
            if all(math.isfinite(value) for value in vector):
                values_by_name[f"{name}:SIZEROW"] = count
                for index, value in enumerate(vector):
                    values_by_name[f"{name}:{index}"] = value
            else:
                return None
    else:
        if cursor + 8 > end:
            return None
        else:
            rows: int
            columns: int
            rows, columns = struct.unpack_from("<II", data, cursor)
            cursor += 8
        count = rows * columns
        if rows > size or columns > size or count > (end - cursor) // 8:
            return None
        else:
            matrix: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
            cursor += count * 8
        if all(math.isfinite(value) for value in matrix):
            values_by_name["imat:SIZEROW"] = rows
            values_by_name["imat:SIZECOL"] = columns
            for row in range(rows if columns else 0):
                for column in range(columns):
                    values_by_name[f"imat:{row}:{column}"] = matrix[row * columns + column]
        else:
            return None

    # An empty extension blob and a root ID precede the remaining references.
    if cursor + 12 > end or data[cursor:cursor + 4] != b"\x00" * 4:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        cursor += 12
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        pass
    if schema.name in ("RelLslogic", "RelLogic"):
        if cursor + 12 > end:
            return None
        else:
            type_id: int = struct.unpack_from("<Q", data, cursor)[0]
            count = struct.unpack_from("<I", data, cursor + 8)[0]
            cursor += 12
        if count > (end - cursor) // 8 or cursor + count * 8 != end:
            return None
        else:
            references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
        if ((type_id == 0 or type_id in object_ids)
                and all(value == 0 or value in object_ids for value in references)):
            if type_id:
                values_by_name["typ_id"] = str(type_id)
            else:
                pass
            reference_name: str = "pLoad" if schema.name == "RelLslogic" else "pSwitch"
            values_by_name[f"{reference_name}:SIZEROW"] = count
            for index, value in enumerate(references):
                values_by_name[f"{reference_name}:{index}"] = str(value) if value else ""
        else:
            return None
    elif cursor != end:
        return None
    else:
        pass
    return values_by_name


def read_visual_text_format(data: bytes, start: int, size: int, schema: Schema,
                            object_ids: set[int]) -> int | None:
    """Read the diagram text format ID without inventing an external target.

    :param data: Decoded PFD payload.
    :param start: Beginning of the object record.
    :param size: Number of bytes in that record.
    :param schema: Embedded diagram-text schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Raw format ID, zero for no reference, or None for an unsupported layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("root_id", 400), ("fold_id", 400),
                                       ("format", 400), ("charact", 500)]
    if ([(field.name, field.kind) for field in fields] != expected
            or not fields or fields[0].offset + 16 != size):
        return None
    else:
        root_id: int
        format_id: int
        root_id, format_id = struct.unpack_from("<QQ", data, start + fields[0].offset)
    if root_id == 0 or root_id in object_ids:
        return format_id
    else:
        return None


def read_monitor_data(data: bytes, start: int, size: int, schema: Schema,
                      object_ids: set[int]) -> dict[str, Any] | None:
    """Read a monitor's variable names and object references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source object record.
    :param size: Number of bytes in that record.
    :param schema: Embedded monitor schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the record layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("vars", 306), ("root_id", 400), ("fold_id", 400),
                                       ("obj_id", 400), ("setFilt", 400), ("charact", 500)]
    if [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
    end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        count: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if count > (end - cursor) // 4:
        return None
    else:
        result: dict[str, Any] = dict()
    result["vars:SIZEROW"] = count
    for index in range(count):
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[f"vars:{index}"] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length

    # The root, monitored object and filter follow the string vector.
    if cursor + 24 != end:
        return None
    else:
        root_id: int
        target_id: int
        filter_id: int
        root_id, target_id, filter_id = struct.unpack_from("<QQQ", data, cursor)
    if root_id == 0 or root_id in object_ids:
        if target_id:
            result["obj_id"] = str(target_id)
        else:
            pass
        if filter_id:
            result["setFilt"] = str(filter_id)
        else:
            pass
        return result
    else:
        return None


def read_title_settings(data: bytes, start: int, size: int, schema: Schema,
                        object_ids: set[int]) -> dict[str, str] | None:
    """Decode title bitmap text and image path after validating the object tail.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded title settings schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Text fields, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("tit_bmp", 302), ("FileName", 307), ("dataExtBlob", 303),
                                      ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor < start or cursor > end:
        return None
    else:
        pass
        result: dict[str, str] = dict()
    for field in fields[:2]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 12 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        return result


def validate_empty_extension(data: bytes, start: int, size: int, schema: Schema, object_ids: set[int]) -> bool:
    """Validate an empty extension and root identifier in a fixed-tail object.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded object schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Whether the complete tail has the verified layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return False
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "SetFormat":
        expected: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                          ("charact", 500)]
    elif schema.name == "PltAxis":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500),
                    ("Internals", 500)]
    else:
        return False
    if ([(field.name, field.kind) for field in fields] != expected
            or fields[0].offset < 0 or fields[0].offset + 12 != size):
        return False
    else:
        cursor: int = start + fields[0].offset
    if data[cursor:cursor + 4] != bytes(4):
        return False
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    return root_id == 0 or root_id in object_ids


def read_symbol_data(data: bytes, start: int, size: int, schema: Schema,
                     object_ids: set[int]) -> dict[str, Any] | None:
    """Read fixed connection coordinates, drawing text and image paths.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Size of the source record.
    :param schema: Embedded symbol schema.
    :param object_ids: Known local and external source IDs.
    :return: Named symbol data, or None for an unsupported layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start or schema.name != "IntSym":
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    path_names: tuple[str, ...] = ("sFileName", "sFileName90", "sFileName180", "sFileName270",
                                    "sFileClos", "sFileClos90", "sFileClos180", "sFileClos270")
    expected: list[tuple[str, int]] = [("sGeos", 302)]
    expected.extend((name, 307) for name in path_names)
    expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                     ("charact", 500), ("Internals", 500)))
    if not fields or [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        result: dict[str, Any] = dict()
    # Coordinate arrays precede the variable drawing text and contain 15 floats each.
    for name in ("rX", "rY"):
        coordinate: Field | None = next((field for field in schema.fields if field.name == name and field.kind == 202), None)
        if (coordinate is None or coordinate.width != 15 or coordinate.offset < 0
                or coordinate.offset + 60 > fields[0].offset or coordinate.offset + 60 > size):
            return None
        else:
            values: tuple[float, ...] = struct.unpack_from("<15f", data, start + coordinate.offset)
        if not all(math.isfinite(value) for value in values):
            return None
        else:
            result[name] = list(values)
    cursor: int = start + fields[0].offset
    end: int = start + size
    for field in fields[:9]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 12 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        return result


def read_window_path(data: bytes, start: int, size: int, schema: Schema, object_ids: set[int]) -> str | None:
    """Read the window file path and validate the following root identifier.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded window schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Path text, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if ([(field.name, field.kind) for field in fields] !=
            [("f_name", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
            or fields[0].offset < 0):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        length: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if length > end - cursor or cursor + length + 12 != end:
        return None
    else:
        path: str = decode_pfd_text(data[cursor:cursor + length])
        cursor += length
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        return path


def read_level_visibility(data: bytes, start: int, size: int, schema: Schema,
                          object_ids: set[int]) -> dict[str, Any] | None:
    """Decode diagram visibility priority vectors and validate the remaining tail.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded visibility class schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS vector fields, or None when the record layout is unsupported.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("rPrioCols", 300), ("rPrioScals", 300), ("sBackFilNam", 307),
                                      ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                      ("charact", 500), ("Internals", 500)]
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields[:2]:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count
        for index in range(count):
            value: float = struct.unpack_from("<d", data, cursor)[0]
            cursor += 8
            if math.isfinite(value):
                result[f"{field.name}:{index}"] = value
            else:
                return None
    # File paths are length-prefixed strings; the extension blob must be empty.
    if cursor + 4 > end:
        return None
    else:
        length: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if length > end - cursor or cursor + length + 12 != end:
        return None
    else:
        result["sBackFilNam"] = decode_pfd_text(data[cursor:cursor + length])
        cursor += length
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        return result


def read_dip_logic(data: bytes, start: int, size: int, schema: Schema,
                   object_ids: set[int]) -> dict[str, Any] | None:
    """Decode DIP logic strings, output settings and object references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded logic class schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "RelLogdip":
        expected: list[tuple[str, int]] = [("iout", 300), ("sTripsig", 302), ("sLogic", 302),
                                          ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                          ("typ_id", 400), ("pSwitch", 401), ("charact", 500)]
    elif schema.name == "TypLogdip":
        expected = [("sInput", 302), ("sOutput", 302), ("sOutTrip", 302), ("sDefLogic", 302),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("prefblock1", 400),
                    ("prefblock2", 400), ("charact", 500)]
    else:
        return None
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    if schema.name == "RelLogdip":
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result["iout:SIZEROW"] = count
        for index in range(count):
            value: float = struct.unpack_from("<d", data, cursor)[0]
            cursor += 8
            if math.isfinite(value):
                result[f"iout:{index}"] = value
            else:
                return None
        text_fields: list[Field] = fields[1:3]
    else:
        text_fields = fields[:4]
    for field in text_fields:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 12 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        cursor += 12
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        references: list[Field] = [field for field in fields if field.kind == 400
                                   and field.name not in ("root_id", "fold_id")]
    for field in references:
        if cursor + 8 > end:
            return None
        else:
            reference: int = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
        if reference:
            result[field.name] = str(reference)
        else:
            pass
    if schema.name == "RelLogdip":
        if cursor + 4 > end:
            return None
        else:
            count = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result["pSwitch:SIZEROW"] = count
        for index in range(count):
            reference = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
            result[f"pSwitch:{index}"] = str(reference) if reference else ""
    else:
        pass
    if cursor != end:
        return None
    else:
        return result


def read_event_folder(data: bytes, start: int, size: int, schema: Schema, object_ids: set[int]) -> str | None:
    """Read an event-folder description after validating its serialized tail.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded event-folder schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Description text, or None when the layout is unsupported.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if ([(field.name, field.kind) for field in fields] !=
            [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
             ("charact", 500), ("contents", 500)] or fields[0].offset < 0):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        length: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if length > end - cursor or cursor + length + 12 != end:
        return None
    else:
        description: str = decode_pfd_text(data[cursor:cursor + length])
        cursor += length
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        return description


def read_electrical_matrix_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode capability, characteristic and cable-system arrays and references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: Named arrays and metadata, or None for an unsupported or malformed layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "IntMat":
        expected: list[tuple[str, int]] = [("M", 301), ("RowLabels", 302), ("ColLabels", 302),
                                           ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("charact", 500)]
    elif schema.name == "IntQlim":
        vectors: tuple[str, ...] = ("cap_P", "cap_Qmn", "cap_Qmx", "cap_Ppu", "cap_Qmnpu", "cap_Qmxpu",
                                    "volevel", "volevelpu", "psetpoin", "psetpoinpu")
        matrices: tuple[str, ...] = ("MatrixQmax", "MatQmaxpu", "MatrixQmin", "MatQminpu")
        expected = [(name, 300) for name in vectors]
        expected.extend((name, 301) for name in matrices)
        expected.extend((("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("charact", 500)))
    elif schema.name == "IntQpcurve":
        expected = [(name, 300) for name in ("P", "Q", "Ppu", "Qpu")]
        expected.extend((("desc", 302), ("cimRdfId", 302), ("dataExtBlob", 303),
                         ("root_id", 400), ("fold_id", 400), ("charact", 500)))
    elif schema.name == "IntThrating":
        expected = [(name, 300) for name in ("preload", "duration", "configTa", "configWind", "configSolar")]
        expected.extend((name, 301) for name in ("MyMatrix", "contRatMat"))
        expected.extend((name, 302) for name in ("desc", "typemetadata_version", "typemetadata_key",
                                                  "typemetadata_changeLog"))
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)))
    elif schema.name == "ElmCabsys":
        expected = [(name, 300) for name in ("dpolar", "pzs", "pys", "pa", "pTa", "polesZ_Re", "polesZ_Im",
                                               "resZ_Re", "resZ_Im", "polesY_Re", "polesY_Im", "resY_Re", "resY_Im",
                                               "polesA_Re", "polesA_Im", "resA_Re", "resA_Im", "delayIdx",
                                               "summandDelayIdx", "adcFR", "adc", "grpPoles", "dtmp")]
        expected.extend((name, 301) for name in ("tmat", "polesA", "zerosA", "Rsvec", "Lsvec"))
        expected.extend((("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("typ_id", 400), ("pRoute", 400), ("plines", 401), ("charact", 500)))
    elif schema.name == "TypCabsys":
        expected = [(name, 300) for name in ("nphas", "dInom", "systpCct", "red", "bond", "cPtX", "cPtY",
                                               "cFormat", "cPhsDist")]
        expected.extend((name, 301) for name in ("xy_c", "Polar_c"))
        expected.extend((("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("pcab_c", 401), ("charact", 500)))
    elif schema.name == "TypCab":
        expected = [("materialCond", 300), ("materialIns", 300), ("desc", 302), ("dataExtBlob", 303),
                    ("root_id", 400), ("fold_id", 400), ("FreqChar", 400), ("doc_id", 400), ("charact", 500)]
    elif schema.name == "TypCabmult":
        expected = [(name, 300) for name in ("materialCond", "materialCond_c", "materialIns", "materialIns_c")]
        expected.append(("Polar_c", 301))
        expected.extend((name, 302) for name in TypCabmult.text_names)
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("FreqChar", 400), ("doc_id", 400), ("charact", 500)))
    else:
        return None
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    # Matrices are row-major doubles; reject malformed dimensions before allocating.
    for field in fields:
        if field.kind in (300, 301):
            if cursor + (8 if field.kind == 301 else 4) > end:
                return None
            else:
                rows: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
                columns: int = 1
            if field.kind == 301:
                columns = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            else:
                pass
            count: int = rows * columns
            if rows > size or columns > size or count > (end - cursor) // 8:
                return None
            else:
                values: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
                cursor += count * 8
            if not all(math.isfinite(value) for value in values):
                return None
            elif field.kind == 300:
                result[field.name] = list(values)
            else:
                result[field.name] = [list(values[row * columns:(row + 1) * columns]) for row in range(rows)]
        elif field.kind == 302:
            if cursor + 4 > end:
                return None
            else:
                length: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                result[field.name] = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
        elif field.kind == 303:
            if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
                return None
            else:
                cursor += 4
        elif field.name == "root_id" and field.kind == 400:
            if cursor + 8 > end:
                return None
            else:
                root_id: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
                if root_id:
                    result["root_id"] = str(root_id)
                else:
                    pass
        elif ((schema.name == "ElmCabsys" and field.name in ("typ_id", "pRoute"))
              or (schema.name == "TypCabsys" and field.name == "doc_id")
              or (schema.name in ("TypCab", "TypCabmult") and field.name in ("FreqChar", "doc_id"))) and field.kind == 400:
            if cursor + 8 > end:
                return None
            else:
                reference: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
                if reference:
                    result[field.name] = str(reference)
                else:
                    pass
        elif ((schema.name == "ElmCabsys" and field.name == "plines")
              or (schema.name == "TypCabsys" and field.name == "pcab_c")) and field.kind == 401:
            if cursor + 4 > end:
                return None
            else:
                count = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 8:
                return None
            else:
                line_ids: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
                cursor += count * 8
                result[field.name] = [str(value) if value else None for value in line_ids]
        else:
            pass
    if cursor != end:
        return None
    else:
        return result


def read_typcabmult_fixed_arrays(data: bytes, start: int, size: int,
                                 schema: Schema) -> dict[str, list[float]] | None:
    """Read stored fixed-width multicore cable construction arrays.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Size of the source record.
    :param schema: Embedded multicore cable schema.
    :return: Named arrays, or None if a field is invalid.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start or schema.name != "TypCabmult":
        return None
    else:
        fields: dict[str, Field] = {field.name: field for field in schema.fields if field.kind == 202}
        result: dict[str, list[float]] = dict()
    three_layer_fields: set[str] = {"thIns", "rho", "my", "epsr", "tand", "rhoT", "rhoT_c", "Cf", "ralpha"}
    for name in TypCabmult.vector_names[:24]:
        field: Field | None = fields.get(name, None)
        expected_width: int = 3 if name in three_layer_fields else 2
        if field is None or field.width != expected_width or field.offset < 0 or field.offset + 4 * expected_width > size:
            return None
        else:
            values: tuple[float, ...] = struct.unpack_from(f"<{expected_width}f", data, start + field.offset)
        if not all(math.isfinite(value) for value in values):
            return None
        else:
            result[name] = list(values)
    return result


def read_typcab_fixed_arrays(data: bytes, start: int, size: int, schema: Schema) -> dict[str, list[float]] | None:
    """Read the fixed-width PFD cable construction arrays without deriving material properties.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Size of the source record.
    :param schema: Embedded cable-type schema.
    :return: Named arrays, or None if any field is invalid.
    """
    names: tuple[str, ...] = ("thIns", "rho", "my", "epsr", "tand", "rhoT", "Cf", "ralpha",
                               "rhoSc", "mySc", "epsrSc", "thSc")
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start or schema.name != "TypCab":
        return None
    else:
        fields: dict[str, Field] = {field.name: field for field in schema.fields if field.kind == 202}
        result: dict[str, list[float]] = dict()
    for name in names:
        field: Field | None = fields.get(name, None)
        expected_width: int = 2 if name in ("rhoSc", "mySc", "epsrSc", "thSc") else 3
        if field is None or field.width != expected_width or field.offset < 0 or field.offset + 4 * expected_width > size:
            return None
        else:
            values: tuple[float, ...] = struct.unpack_from(f"<{expected_width}f", data, start + field.offset)
        if not all(math.isfinite(value) for value in values):
            return None
        else:
            result[name] = list(values)
    return result


def read_electrical_type_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode characteristic metadata, secondary taps and electrical type references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None for an unsupported or malformed layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    names: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "desc")
    if schema.name == "ChaPol":
        expected: list[tuple[str, int]] = [(name, 302) for name in names]
        expected.extend((("root_id", 400), ("fold_id", 400), ("charact", 500)))
    elif schema.name == "TypBar":
        expected = [(name, 302) for name in names]
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("pStoch", 400), ("charact", 500)))
    elif schema.name == "TypVtsec":
        expected = [("sectaps", 300)]
        expected.extend((name, 302) for name in names)
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("charact", 500)))
    else:
        return None
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    if schema.name == "TypVtsec":
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            taps: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
            cursor += count * 8
        if not all(math.isfinite(tap) for tap in taps):
            return None
        else:
            result["sectaps:SIZEROW"] = count
            for index, tap in enumerate(taps):
                result[f"sectaps:{index}"] = tap
    else:
        pass
    for name in names:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            value: str = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
            lines: list[str] = value.split("\n") if value else list()
            result[f"{name}:SIZEROW"] = len(lines)
            for index, line in enumerate(lines):
                result[f"{name}:{index}"] = line
    if schema.name in ("TypBar", "TypVtsec"):
        if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
            return None
        else:
            cursor += 4
    else:
        pass
    references: tuple[str, ...] = ("root_id", "doc_id", "pStoch") if schema.name == "TypBar" else (
        ("root_id", "doc_id") if schema.name == "TypVtsec" else ("root_id",))
    if cursor + len(references) * 8 != end:
        return None
    else:
        for name in references:
            reference: int = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
            if reference:
                result[name] = str(reference)
            else:
                pass
    return result


def read_subset_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode subset references and preserve their source-encoded values.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: Subset data, or None for an unsupported or malformed layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("desc", 302), ("paraminfo", 302), ("dataExtBlob", 303),
                                       ("root_id", 400), ("fold_id", 400), ("pGrid", 400), ("pOpd", 402),
                                       ("charact", 500)]
    if (schema.name != "IntSubset" or not fields or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields] != expected):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for name in ("desc", "paraminfo"):
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 32 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int
        grid_id: int
        root_id, grid_id = struct.unpack_from("<QQ", data, cursor + 4)
        marker: int
        value_type: int
        label_length: int
        marker, value_type, label_length = struct.unpack_from("<iII", data, cursor + 20)
        cursor += 32
    if marker != -1 or value_type != 100 or label_length > end - cursor:
        return None
    else:
        result["pOpd_label"] = decode_pfd_text(data[cursor:cursor + label_length])
        cursor += label_length
    if cursor + 4 > end:
        return None
    else:
        count: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if count > (end - cursor) // 12:
        return None
    else:
        references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
        cursor += count * 8
        values: list[bytes] = list()
    for index in range(count):
        if cursor + 4 > end:
            return None
        else:
            length = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            values.append(data[cursor:cursor + length])
            cursor += length
    # A separate count-prefixed reference list follows for every stored row.
    links: list[list[str | None]] = list()
    for index in range(count):
        if cursor + 4 > end:
            return None
        else:
            link_count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if link_count > (end - cursor) // 8:
            return None
        else:
            row_links: tuple[int, ...] = struct.unpack_from(f"<{link_count}Q", data, cursor)
            cursor += link_count * 8
            links.append([str(link) if link else None for link in row_links])
    if cursor != end:
        return None
    else:
        pass
    result["pOpd"] = [str(reference) if reference else None for reference in references]
    result["pOpd_values"] = values
    result["pOpd_links"] = links
    if root_id:
        result["root_id"] = str(root_id)
    else:
        pass
    if grid_id:
        result["pGrid"] = str(grid_id)
    else:
        pass
    return result


def read_arrangement_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode a running arrangement's substation and switch states.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values and switch states, or None for an unsupported layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                       ("fold_id", 400), ("pSubstat", 400), ("pOpd", 402), ("charact", 500)]
    if (schema.name != "IntRunarrange" or not fields or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields] != expected):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        length: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if length > end - cursor:
        return None
    else:
        description: str = decode_pfd_text(data[cursor:cursor + length])
        cursor += length
        lines: list[str] = description.split("\n") if description else list()
        result: dict[str, Any] = {"desc:SIZEROW": len(lines)}
        for index, line in enumerate(lines):
            result[f"desc:{index}"] = line
    if cursor + 32 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int
        substation_id: int
        root_id, substation_id = struct.unpack_from("<QQ", data, cursor + 4)
        marker: int
        value_type: int
        label_length: int
        marker, value_type, label_length = struct.unpack_from("<iII", data, cursor + 20)
        cursor += 32
    if marker != -1 or value_type != 100 or label_length > end - cursor:
        return None
    else:
        label: str = decode_pfd_text(data[cursor:cursor + label_length])
        cursor += label_length
    if label != "ElmCoup;on_off,i\nStaSwitch;on_off,i" or cursor + 4 > end:
        return None
    else:
        count: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if count > (end - cursor) // 16:
        return None
    else:
        references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
        cursor += count * 8
        states: list[int] = list()
    for index in range(count):
        if cursor + 10 > end or data[cursor:cursor + 6] != b"\x06\x00\x00\x00\x00\x00":
            return None
        else:
            states.append(struct.unpack_from("<i", data, cursor + 6)[0])
            cursor += 10
    if cursor + count * 4 != end or data[cursor:end] != bytes(count * 4):
        return None
    else:
        result["pOpd:SIZEROW"] = count
        result["pOpd_on_off"] = states
        result["pOpd_label"] = label
        for index, reference in enumerate(references):
            result[f"pOpd:{index}"] = str(reference) if reference else ""
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        if substation_id:
            result["pSubstat"] = str(substation_id)
        else:
            pass
    return result


def read_plot_presentation(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode a plot presentation object's title and source reference.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None for an unsupported or malformed layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "PltTitle":
        expected: list[tuple[str, int]] = [("titleString", 302), ("dataExtBlob", 303), ("root_id", 400),
                                           ("fold_id", 400), ("charact", 500), ("Internals", 500)]
    elif schema.name in ("PltLegend", "PltLinebarplot"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("Internals", 500)]
    else:
        return None
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    if schema.name == "PltTitle":
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            value: str = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
            lines: list[str] = value.split("\n") if value else list()
            result["titleString:SIZEROW"] = len(lines)
            for index, line in enumerate(lines):
                result[f"titleString:{index}"] = line
    else:
        pass
    if cursor + 12 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
    return result


def read_plot_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode plot curves, text, position and object references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None for an unsupported or malformed layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "VisPlot":
        numeric: tuple[str, ...] = ("Color", "Style", "Width", "Height", "Brush", "dIsNom", "dValNom", "cIdx")
        text_names: tuple[str, ...] = ("Variable", "Objectx", "Variablex", "userdesc", "descx", "fullLimits")
        scalar_refs: tuple[str, ...] = ("typ_id", "pObjx", "vPath", "commonResults")
        vector_refs: tuple[str, ...] = ("ResFile", "funObj", "Elements", "pObjs")
        text_arrays: tuple[str, ...] = tuple()
        final_field: str = "Utils"
    elif schema.name == "VisXyplot":
        numeric = ("x_min", "x_max", "y_min", "y_max", "vColor", "vStyle", "vWidth", "cIdx", "x_off", "y_off",
                   "dIsNom", "dValNom", "dIsNomX", "dValNomX")
        text_names = ("unit", "xVar", "yVar", "userdy", "userdx")
        scalar_refs = ("typ_id", "p_Scale")
        vector_refs = ("pxObj", "pyObj", "ResFile")
        text_arrays = tuple()
        final_field = "Utils"
    elif schema.name == "PltDataseries":
        numeric = ("curveTableVisible", "curveTableNormalise", "curveTableNormValue", "curveTableAxisIndexY",
                   "curveTableNormaliseX", "curveTableNormValueX", "curveTableAxisIndexX", "curveTableColor",
                   "curveTableLineStyle", "curveTableLineWidth", "curveTableSampleMarker", "curveTableShape",
                   "curveTableFillStyle")
        text_names = ("harmonicStandard", "harmonicLimits")
        text_arrays = ("curveVariableStore", "curveAngleStore", "curveVariableStoreX", "curveTableLabel")
        scalar_refs = ("userSelectedResultFile", "discreteBarAxisPath", "colourPalette")
        vector_refs = ("curveTableResultFile", "curveTableElement", "curveFunctionStore", "curveTableElementX",
                       "discreteBarAxisElements")
        final_field = "Internals"
    else:
        return None
    expected: list[tuple[str, int]] = [(name, 300) for name in numeric]
    expected.extend((name, 302) for name in text_names)
    expected.extend((name, 306) for name in text_arrays)
    if schema.name == "PltDataseries":
        expected.append(("dataExtBlob", 303))
    else:
        pass
    expected.extend((("root_id", 400), ("fold_id", 400)))
    expected.extend((name, 400) for name in scalar_refs)
    expected.extend((name, 401) for name in vector_refs)
    expected.extend((("charact", 500), (final_field, 500)))
    position: Field | None = next((field for field in schema.fields if field.name == "Position" and field.kind == 202), None)
    if (not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] != expected
            or (schema.name != "PltDataseries" and (position is None or position.width != 4 or position.offset < 0
                                                    or position.offset + 16 > size))):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        if position is not None and schema.name != "PltDataseries":
            coordinates: tuple[float, ...] = struct.unpack_from("<4f", data, start + position.offset)
        else:
            coordinates = tuple()
    if not all(math.isfinite(value) for value in coordinates):
        return None
    else:
        result: dict[str, Any] = dict()
        for index, value in enumerate(coordinates):
            result[f"Position:{index}"] = value
    # Each numeric array is a count followed by double-precision values.
    for name in numeric:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            values: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
            cursor += count * 8
        if not all(math.isfinite(value) for value in values):
            return None
        else:
            result[f"{name}:SIZEROW"] = count
            for index, value in enumerate(values):
                result[f"{name}:{index}"] = value
    for name in text_names:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            text_value: str = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
            lines: list[str] = text_value.split("\n") if text_value else list()
            result[f"{name}:SIZEROW"] = len(lines)
            for index, line in enumerate(lines):
                result[f"{name}:{index}"] = line
    for name in text_arrays:
        if cursor + 4 > end:
            return None
        else:
            count = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 4:
            return None
        else:
            result[f"{name}:SIZEROW"] = count
        for index in range(count):
            if cursor + 4 > end:
                return None
            else:
                length = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                result[f"{name}:{index}"] = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
    if schema.name == "PltDataseries":
        if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
            return None
        else:
            cursor += 4
    else:
        pass
    for name in ("root_id",) + scalar_refs:
        if cursor + 8 > end:
            return None
        else:
            reference: int = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
            if reference:
                result[name] = str(reference)
            else:
                pass
    for name in vector_refs:
        if cursor + 4 > end:
            return None
        else:
            count = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
            cursor += count * 8
            result[f"{name}:SIZEROW"] = count
            for index, reference in enumerate(references):
                result[f"{name}:{index}"] = str(reference) if reference else ""
    if cursor != end:
        return None
    else:
        return result


def read_result_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Read result metadata and sparse reference collections from a PFD record.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values and collection labels, or None for an unsupported layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("desc", 302), ("cases", 302), ("header", 302), ("f_name", 307),
                                       ("f_pcl", 307), ("dataExtBlob", 303), ("root_id", 400),
                                       ("fold_id", 400), ("pResElm", 400), ("pResElm2", 400),
                                       ("dbOdbcSettings", 400), ("pXObjs", 401), ("pObjs", 401),
                                       ("pObjects", 402), ("pXObjects", 402), ("charact", 500),
                                       ("contents", 500)]
    if (schema.name != "ElmRes" or not fields or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields] != expected):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for name in ("desc", "cases", "header", "f_name", "f_pcl"):
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            value: str = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
        if name in ("desc", "cases", "header"):
            lines: list[str] = value.split("\n") if value else list()
            result[f"{name}:SIZEROW"] = len(lines)
            for index, line in enumerate(lines):
                result[f"{name}:{index}"] = line
        else:
            result[name] = value
    if cursor + 36 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        refs: tuple[int, ...] = struct.unpack_from("<QQQQ", data, cursor + 4)
        cursor += 36
        for name, reference in zip(("root_id", "pResElm", "pResElm2", "dbOdbcSettings"), refs):
            if reference:
                result[name] = str(reference)
            else:
                pass
    for name in ("pXObjs", "pObjs", "pObjects", "pXObjects"):
        if name in ("pObjects", "pXObjects"):
            if cursor + 12 > end:
                return None
            else:
                marker: int
                value_type: int
                label_length: int
                marker, value_type, label_length = struct.unpack_from("<iII", data, cursor)
                cursor += 12
            if marker != -1 or value_type != 100 or label_length > end - cursor:
                return None
            else:
                result[f"{name}_label"] = decode_pfd_text(data[cursor:cursor + label_length])
                cursor += label_length
        else:
            pass
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        width: int = 16 if name in ("pObjects", "pXObjects") else 8
        if count > (end - cursor) // width:
            return None
        else:
            references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
            cursor += count * 8
            if width == 16 and data[cursor:cursor + count * 8] != bytes(count * 8):
                return None
            else:
                cursor += count * (width - 8)
                result[f"{name}:SIZEROW"] = count
                for index, reference in enumerate(references):
                    result[f"{name}:{index}"] = str(reference) if reference else ""
    if cursor != end:
        return None
    else:
        return result


def read_outage_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode an outage's state and ordered object reference vectors.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None if the complete layout is invalid.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    names: tuple[str, ...] = ("Elms", "Nodes", "Couplers", "CouplersClose", "Faults", "pSWSC")
    expected: list[tuple[str, int]] = [("IntState", 300), ("dataExtBlob", 303), ("root_id", 400),
                                       ("fold_id", 400), ("pCase", 400)]
    expected.extend((name, 401) for name in names)
    expected.extend((("charact", 500), ("contents", 500)))
    if (schema.name != "ComOutage" or not fields or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields] != expected):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        count: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if count > (end - cursor) // 8:
        return None
    else:
        state: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
        cursor += count * 8
    if not all(math.isfinite(value) for value in state):
        return None
    else:
        result: dict[str, Any] = {"IntState:SIZEROW": count}
        for index, value in enumerate(state):
            result[f"IntState:{index}"] = value
    if cursor + 20 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int
        case_id: int
        root_id, case_id = struct.unpack_from("<QQ", data, cursor + 4)
        cursor += 20
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        if case_id:
            result["pCase"] = str(case_id)
        else:
            pass
    for name in names:
        if cursor + 4 > end:
            return None
        else:
            count = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
            cursor += count * 8
            result[f"{name}:SIZEROW"] = count
            for index, reference in enumerate(references):
                result[f"{name}:{index}"] = str(reference) if reference else ""
    if cursor != end:
        return None
    else:
        return result


def read_recloser_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode a recloser logic matrix, block names and object references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None if the complete layout is invalid.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "RelRecl":
        matrix_name: str = "ilogic"
        reference_name: str = "typ_id"
        expected: list[tuple[str, int]] = [("ilogic", 301), ("dataExtBlob", 303), ("root_id", 400),
                                           ("fold_id", 400), ("typ_id", 400), ("charact", 500)]
    elif schema.name == "TypRecl":
        matrix_name = "ilogicpos"
        reference_name = "prefblock"
        expected = [("ilogicpos", 301), ("blockid", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("prefblock", 400), ("charact", 500)]
    else:
        return None
    if not fields or [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 8 > end:
        return None
    else:
        rows: int
        columns: int
        rows, columns = struct.unpack_from("<II", data, cursor)
        cursor += 8
        count: int = rows * columns
    if rows > size or columns > size or count > (end - cursor) // 8:
        return None
    else:
        matrix: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
        cursor += count * 8
    if not all(math.isfinite(value) for value in matrix):
        return None
    else:
        result: dict[str, Any] = {f"{matrix_name}:SIZEROW": rows, f"{matrix_name}:SIZECOL": columns}
        for row in range(rows if columns else 0):
            for column in range(columns):
                result[f"{matrix_name}:{row}:{column}"] = matrix[row * columns + column]
    if schema.name == "TypRecl":
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            block_text: str = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
            lines: list[str] = block_text.split("\n") if block_text else list()
            result["blockid:SIZEROW"] = len(lines)
            for index, line in enumerate(lines):
                result[f"blockid:{index}"] = line
    else:
        pass
    # Keep references even when their targets are outside the exported project.
    if cursor + 20 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int
        reference: int
        root_id, reference = struct.unpack_from("<QQ", data, cursor + 4)
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        if reference:
            result[reference_name] = str(reference)
        else:
            pass
    return result


def read_selection_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Read selection references and filter expressions from verified layouts.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values, or None if the full layout cannot be decoded.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "SetSelect":
        expected: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                           ("charact", 500), ("contents", 500)]
    elif schema.name == "IntMonsel":
        expected = [("root_id", 400), ("fold_id", 400), ("mon_ptrs", 401),
                    ("charact", 500), ("contents", 500)]
    elif schema.name == "SetFilt":
        expected = [("objset", 302), ("expr", 302), ("sInFold", 302), ("ptrName", 302),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pstart", 400),
                    ("pGraphic", 400), ("cmpObj", 400), ("charact", 500), ("contents", 500)]
    else:
        return None
    if not fields or [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    if schema.name == "SetFilt":
        for name in ("objset", "expr", "sInFold", "ptrName"):
            if cursor + 4 > end:
                return None
            else:
                length: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                value: str = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
                lines: list[str] = value.split("\n") if value else list()
                result[f"{name}:SIZEROW"] = len(lines)
                for index, line in enumerate(lines):
                    result[f"{name}:{index}"] = line
    else:
        pass
    # The extension's contents are not decoded, so only accept an empty blob.
    if schema.name in ("SetFilt", "SetSelect"):
        if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
            return None
        else:
            cursor += 4
    else:
        pass
    if cursor + 8 > end:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
    if schema.name == "IntMonsel":
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8 or cursor + 8 * count != end:
            return None
        else:
            references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
            result["mon_ptrs:SIZEROW"] = count
            for index, reference in enumerate(references):
                result[f"mon_ptrs:{index}"] = str(reference) if reference else ""
    elif schema.name == "SetFilt":
        if cursor + 24 != end:
            return None
        else:
            refs: tuple[int, ...] = struct.unpack_from("<QQQ", data, cursor)
            for name, reference in zip(("pstart", "pGraphic", "cmpObj"), refs):
                if reference:
                    result[name] = str(reference)
                else:
                    pass
    elif cursor != end:
        return None
    else:
        pass
    return result


def read_source_root(data: bytes, start: int, size: int, schema: Schema) -> int | None:
    """Read a source-object reference from a validated fixed-reference layout.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded class schema.
    :return: Source-object ID, zero for no source, or None for an unknown layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if not fields:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if fields[0].name == "dataExtBlob" and fields[0].kind == 303 and cursor + 4 <= end:
        blob_size: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4 + blob_size
        fields = fields[1:]
    else:
        pass
    if (len(fields) < 2 or [(field.name, field.kind) for field in fields[:2]]
            != [("root_id", 400), ("fold_id", 400)] or cursor < start or cursor + 8 > end):
        return None
    else:
        references: list[Field] = [field for field in fields[2:] if field.kind == 400]
        remaining: list[Field] = [field for field in fields[2:] if field.kind != 400]
    if (fields[2:] != references + remaining or any(field.kind != 500 for field in remaining)
            or cursor + 8 * (1 + len(references)) != end):
        return None
    else:
        return struct.unpack_from("<Q", data, cursor)[0]


def read_project_folder(data: bytes, start: int, size: int, schema: Schema,
                        object_ids: set[int]) -> dict[str, str] | None:
    """Decode a project folder description and source root.

    :param data: Decoded PFD payload.
    :param start: Beginning of the record.
    :param size: Record size in bytes.
    :param schema: Embedded project folder schema.
    :param object_ids: Valid source object identifiers.
    :return: Folder fields, or None when the layout is unsupported.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                                      ("fold_id", 400), ("charact", 500), ("contents", 500)]
    if (start < 0 or size < 0 or start > len(data) or size > len(data) - start
            or [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 4 > end:
        return None
    else:
        length: int = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if length > end - cursor or cursor + length + 12 != end:
        return None
    else:
        description: str = decode_pfd_text(data[cursor:cursor + length])
        cursor += length
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        result: dict[str, str] = {"desc": description}
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        return result


def read_fixed_references(data: bytes, start: int, size: int, schema: Schema,
                          object_ids: set[int]) -> dict[str, str] | None:
    """Decode the root and ordered scalar references in a fixed-reference record.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded class schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: Nonempty reference fields, or None when the layout is invalid.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if (len(fields) < 3 or (fields[0].name, fields[0].kind) != ("root_id", 400)
            or (fields[1].name, fields[1].kind) != ("fold_id", 400)):
        return None
    else:
        references: list[Field] = [field for field in fields[2:] if field.kind == 400]
        remaining: list[Field] = [field for field in fields[2:] if field.kind != 400]
    if (fields[0].offset < 0 or any(field.kind != 500 for field in remaining)
            or fields[2:] != references + remaining
            or fields[0].offset + 8 * (1 + len(references)) != size):
        return None
    else:
        cursor: int = start + fields[0].offset
        root_id: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        result: dict[str, str] = dict()
    for field in references:
        reference: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
        if reference:
            result[field.name] = str(reference)
        else:
            pass
    return result


def read_relay_type(data: bytes, start: int, size: int, schema: Schema,
                    object_ids: set[int]) -> dict[str, Any] | None:
    """Decode relay type metadata and its ordered block/type references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded relay type schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [
        ("typemetadata_version", 302), ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
        ("sCopyright", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
        ("typ_id", 400), ("doc_id", 400), ("pblk", 401), ("ptyp", 401), ("charact", 500), ("contents", 500),
    ]
    if [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields[:5]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 28 > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int
        type_id: int
        document_id: int
        root_id, type_id, document_id = struct.unpack_from("<QQQ", data, cursor + 4)
        cursor += 28
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        if type_id:
            result["typ_id"] = str(type_id)
        else:
            pass
        if document_id:
            result["doc_id"] = str(document_id)
        else:
            pass
    for field in fields[10:12]:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count
        for index in range(count):
            reference: int = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
            result[f"{field.name}:{index}"] = str(reference) if reference else ""
    if cursor != end:
        return None
    else:
        return result


def read_scheme_data(data: bytes, start: int, size: int, schema: Schema) -> dict[str, str] | None:
    """Decode scheme text, root object and optional documentation reference.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded scheme, stage or deletion schema.
    :return: Text and reference fields, or None when the layout is unsupported.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "IntSdel":
        expected: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                          ("charact", 500)]
        text_count: int = 0
        reference_count: int = 0
    elif schema.name == "IntScheme":
        expected = [("desc", 302), ("sRepres", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("charact", 500), ("contents", 500)]
        text_count = 2
        reference_count = 0
    elif schema.name == "IntSstage":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("doc_id", 400), ("charact", 500), ("contents", 500)]
        text_count = 1
        reference_count = 1
    else:
        return None
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, str] = dict()
    for field in fields[:text_count]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 12 + reference_count * 8 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        cursor += 12
    if root_id:
        result["root_id"] = str(root_id)
    else:
        pass
    if reference_count:
        document_id: int = struct.unpack_from("<Q", data, cursor)[0]
        if document_id:
            result["doc_id"] = str(document_id)
        else:
            pass
    else:
        pass
    return result


def read_pfd_reference_tail(data: bytes, start: int, size: int, schema: Schema,
                            known_ids: set[int]) -> dict[str, str] | None:
    """Read scalar references from a validated PFD reference tail.

    :param data: Decoded PFD payload.
    :param start: Beginning of the record.
    :param size: Record size in bytes.
    :param schema: Embedded class schema.
    :param known_ids: Valid local and external object IDs.
    :return: Nonempty scalar references, or None when the layout is invalid.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        references: list[Field] = [field for field in schema.fields
                                   if field.kind == 400 and field.name not in ("root_id", "fold_id")]
        optional_count: int = sum(field.kind == 401 for field in schema.fields)
        optional_start: int = start + size - 12 * optional_count
        reference_start: int = optional_start - 8 * len(references)
        first_variable: int = next((field.offset for field in schema.fields if field.kind >= 300), size)
    if (not references or first_variable < 0 or optional_start < start or reference_start < start + first_variable
            or data[optional_start:start + size] != (b"\x01\x00\x00\x00" + bytes(8)) * optional_count):
        return None
    else:
        values: tuple[int, ...] = struct.unpack_from(f"<{len(references)}Q", data, reference_start)
    if not all(value == 0 or value in known_ids for value in values):
        return None
    else:
        return {field.name: str(value) for field, value in zip(references, values) if value}


def read_generator_references(data: bytes, start: int, size: int, schema: Schema) -> dict[str, str] | None:
    """Read generator and photovoltaic scalar references after variable fields.

    :param data: Decoded PFD payload.
    :param start: Beginning of the record.
    :param size: Record size in bytes.
    :param schema: Embedded generator schema.
    :return: Scalar references, or None if the layout is invalid.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name not in ("ElmSym", "ElmGenstat", "ElmPvsys") or not fields or start < 0 or size < 0 or start + size > len(data):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, str] = dict()
    for field in fields:
        if field.kind in (300, 302, 303, 401):
            if cursor < start or cursor + 4 > end:
                return None
            else:
                count: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
                width: int = 8 if field.kind in (300, 401) else 1
            if count > (end - cursor) // width:
                return None
            else:
                cursor += count * width
        elif field.kind == 400:
            if field.name == "fold_id":
                pass
            elif cursor + 8 <= end:
                value: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
                if value and field.name != "root_id":
                    result[field.name] = str(value)
                else:
                    pass
            else:
                return None
        elif field.kind == 500:
            pass
        else:
            return None
    if cursor == end:
        return result
    else:
        return None


def read_python_command(data: bytes, start: int, size: int, schema: Schema) -> tuple[dict[str, Any], bytes] | None:
    """Decode a Python command's source, interface, path and references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in the record.
    :param schema: Embedded class schema.
    :return: DGS values and the extension blob, or None for an invalid layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    text_names: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                   "xScript", "xDesc", "xNotes")
    array_names: tuple[str, ...] = ("IntType", "IntName", "IntExpr", "IntUnit", "IntDesc", "obj_name", "obj_desc",
                                    "IntResType", "IntResName", "IntResExpr", "IntResUnit", "IntResDesc")
    expected: list[tuple[str, int]] = [(name, 302) for name in text_names]
    expected.extend((name, 306) for name in array_names)
    expected.extend((("filePath", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                     ("script_id", 400), ("obj_id", 401), ("charact", 500), ("contents", 500)))
    if schema.name != "ComPython" or not fields or fields[0].offset < 0 or [(f.name, f.kind) for f in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for name in text_names:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    for name in array_names:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 4:
            return None
        else:
            result[f"{name}:SIZEROW"] = count
        for index in range(count):
            if cursor + 4 > end:
                return None
            else:
                length = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                result[f"{name}:{index}"] = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
    for name in ("filePath", "dataExtBlob"):
        if cursor + 4 > end:
            return None
        else:
            length = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        elif name == "filePath":
            result[name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
        else:
            blob: bytes = data[cursor:cursor + length]
            cursor += length
    if cursor + 20 > end:
        return None
    else:
        root_id: int
        script_id: int
        root_id, script_id, count = struct.unpack_from("<QQI", data, cursor)
        cursor += 20
    if count > (end - cursor) // 8 or cursor + count * 8 != end:
        return None
    else:
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        if script_id:
            result["script_id"] = str(script_id)
        else:
            pass
        references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
        result["obj_id:SIZEROW"] = count
        for index, reference in enumerate(references):
            result[f"obj_id:{index}"] = str(reference) if reference else ""
    return result, blob


def read_dpl(data: bytes, start: int, size: int, schema: Schema,
             object_ids: set[int]) -> tuple[dict[str, Any], tuple[bytes, bytes, bytes]] | None:
    """Decode DPL script text, parameter arrays, opaque blobs and references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded DPL command schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields and three opaque blobs, or None for an invalid layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    text_names: tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                   "xDesc", "xScript", "xNotes")
    array_names: tuple[str, ...] = ("obj_name", "obj_desc", "IntType", "IntName", "IntExpr", "IntUnit",
                                    "IntDesc", "IntResType", "IntResName", "IntResExpr", "IntResDynModPar",
                                    "IntResUnit", "IntResDesc")
    if (schema.name != "ComDpl" or len(fields) != 30 or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields[:6]] != [(name, 302) for name in text_names]
            or [(field.name, field.kind) for field in fields[6:19]] != [(name, 306) for name in array_names]
            or [(field.name, field.kind) for field in fields[19:22]] !=
            [("encScript", 303), ("encScriptExt", 303), ("dataExtBlob", 303)]
            or [(field.name, field.kind) for field in fields[22:]] !=
            [("root_id", 400), ("fold_id", 400), ("script_id", 400), ("sel_id", 400), ("obj", 400),
             ("obj_id", 401), ("charact", 500), ("contents", 500)]):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields[:6]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    for field in fields[6:19]:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 4:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count
        for index in range(count):
            if cursor + 4 > end:
                return None
            else:
                length = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                result[f"{field.name}:{index}"] = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
    blobs: list[bytes] = list()
    for field in fields[19:22]:
        if cursor + 4 > end:
            return None
        else:
            length = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            blobs.append(data[cursor:cursor + length])
            cursor += length
    if cursor + 32 > end:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        pass
    for field in fields[24:27]:
        reference: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
        if reference:
            result[field.name] = str(reference)
        else:
            pass
    if cursor + 4 > end:
        return None
    else:
        count = struct.unpack_from("<I", data, cursor)[0]
        cursor += 4
    if count > (end - cursor) // 8 or cursor + count * 8 != end:
        return None
    else:
        result["obj_id:SIZEROW"] = count
    for index in range(count):
        reference = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
        result[f"obj_id:{index}"] = str(reference) if reference else ""
    return result, (blobs[0], blobs[1], blobs[2])


def read_format_selection(data: bytes, start: int, size: int, schema: Schema,
                          object_ids: set[int]) -> dict[str, Any] | None:
    """Decode result-format selection text and ordered form references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded format-selection schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the complete layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    text_names: tuple[str, ...] = ("otar_bas_s", "otar_ldf_s", "otar_ldf_r", "otar_shc_s", "otar_shc_r",
                                   "otar_pro_s", "otar_pro_r", "otar_hrm_s", "otar_hrm_r", "otar_rms_s",
                                   "otar_rms_r", "otar_emt_r", "otar_opf_s", "otar_opf_r", "otar_shcf_s",
                                   "otar_shcf_r", "otar_rel_s", "otar_sans_s", "otar_sans_r", "otar_s613_s")
    reference_names: tuple[str, ...] = ("form_bas_s", "form_ldf_s", "form_ldf_r", "form_shc_s", "form_shc_r",
                                        "form_pro_s", "form_pro_r", "form_hrm_s", "form_hrm_r", "form_rms_s",
                                        "form_rms_r", "form_emt_r", "form_opf_s", "form_opf_r", "form_shcf_s",
                                        "form_shcf_r", "all_forms", "brc_forms", "nod_forms", "form_this",
                                        "form_rel_s", "form_sans_s", "form_sans_r", "form_s613_s")
    if (schema.name != "IntFormsel" or len(fields) != 48 or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields[:20]] != [(name, 302) for name in text_names]
            or [(field.name, field.kind) for field in fields[20:22]] != [("root_id", 400), ("fold_id", 400)]
            or [(field.name, field.kind) for field in fields[22:46]] != [(name, 401) for name in reference_names]
            or [(field.name, field.kind) for field in fields[46:]] != [("charact", 500), ("contents", 500)]):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields[:20]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 8 > end:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor)[0]
        cursor += 8
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        pass
    for field in fields[22:46]:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count
        for index in range(count):
            reference: int = struct.unpack_from("<Q", data, cursor)[0]
            cursor += 8
            result[f"{field.name}:{index}"] = str(reference) if reference else ""
    if cursor != end:
        return None
    else:
        return result


def read_discrete_scale(data: bytes, start: int, size: int, schema: Schema,
                        object_ids: set[int]) -> dict[str, str] | None:
    """Decode discrete scale cases and description text.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded discrete-scale schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS string fields, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("cases", 302), ("desc", 302), ("dataExtBlob", 303),
                                      ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, str] = dict()
    for field in fields[:2]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if cursor + 12 != end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    if root_id and root_id not in object_ids:
        return None
    else:
        return result


def read_characteristic_matrix(data: bytes, start: int, size: int, schema: Schema,
                               object_ids: set[int]) -> dict[str, Any] | None:
    """Decode a characteristic matrix, associated text and scale references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded characteristic schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None when the layout cannot be validated.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "TypChatoc":
        expected: list[tuple[str, int]] = [
            ("vmat", 301), ("typemetadata_version", 302), ("typemetadata_key", 302),
            ("typemetadata_changeLog", 302), ("expr", 302), ("dataExtBlob", 303),
            ("root_id", 400), ("fold_id", 400), ("charact", 500),
        ]
    elif schema.name == "ChaMat":
        expected = [("matrix", 301), ("typemetadata_version", 302), ("typemetadata_key", 302),
                    ("typemetadata_changeLog", 302), ("desc", 302), ("root_id", 400), ("fold_id", 400),
                    ("scalecol", 400), ("scalerow", 400), ("charact", 500)]
    else:
        return None
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
    if cursor + 8 > end:
        return None
    else:
        rows: int
        columns: int
        rows, columns = struct.unpack_from("<II", data, cursor)
        cursor += 8
    count: int = rows * columns
    if rows > size or columns > size or count > (end - cursor) // 8:
        return None
    else:
        matrix_name: str = fields[0].name
        result: dict[str, Any] = {f"{matrix_name}:SIZEROW": rows, f"{matrix_name}:SIZECOL": columns}
    for row in range(rows if columns else 0):
        for column in range(columns):
            value: float = struct.unpack_from("<d", data, cursor)[0]
            cursor += 8
            if math.isfinite(value):
                result[f"{matrix_name}:{row}:{column}"] = value
            else:
                return None
    for field in fields[1:5]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor:
            return None
        else:
            result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            cursor += length
    if schema.name == "TypChatoc":
        if cursor + 12 != end or data[cursor:cursor + 4] != bytes(4):
            return None
        else:
            root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
    else:
        if cursor + 24 != end:
            return None
        else:
            column_scale: int
            row_scale: int
            root_id, column_scale, row_scale = struct.unpack_from("<QQQ", data, cursor)
            if column_scale:
                result["scalecol"] = str(column_scale)
            else:
                pass
            if row_scale:
                result["scalerow"] = str(row_scale)
            else:
                pass
    if root_id and root_id not in object_ids:
        return None
    else:
        return result


def read_graphic_layer(data: bytes, start: int, size: int, schema: Schema,
                       object_ids: set[int]) -> dict[str, Any] | None:
    """Decode a diagram layer's vectors, text and references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded layer schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS fields, or None for an unsupported or invalid layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [
        ("loadGenPrioColsR", 300), ("loadGenPrioScalsR", 300), ("multiMapLayerConfStr", 302),
        ("annotationElementsStr", 302), ("localMapCatalogFile", 307), ("backgroundImageFile", 307),
        ("sObjs", 303), ("root_id", 400), ("fold_id", 400), ("filterPtr", 400),
        ("mapProviderUrl", 400), ("pIntGrfnet", 400), ("charact", 500), ("contents", 500),
    ]
    if [(field.name, field.kind) for field in fields] != expected:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    # Numeric vectors are stored as a count followed by IEEE double values.
    for field in fields[:2]:
        if cursor + 4 > end:
            return None
        else:
            count: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if count > (end - cursor) // 8:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count
        for index in range(count):
            value: float = struct.unpack_from("<d", data, cursor)[0]
            cursor += 8
            if math.isfinite(value):
                result[f"{field.name}:{index}"] = value
            else:
                return None
    # Strings and paths are length-prefixed; the object blob must be empty.
    for field in fields[2:7]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if length > end - cursor or (field.kind == 303 and length != 0):
            return None
        else:
            if field.kind in (302, 307):
                result[field.name] = decode_pfd_text(data[cursor:cursor + length])
            else:
                pass
            cursor += length
    if cursor + 32 != end:
        return None
    else:
        root_id: int
        filter_id: int
        map_id: int
        network_id: int
        root_id, filter_id, map_id, network_id = struct.unpack_from("<QQQQ", data, cursor)
    if root_id != 0 and root_id not in object_ids:
        return None
    else:
        for field, reference in zip(fields[9:12], (filter_id, map_id, network_id)):
            if reference:
                result[field.name] = str(reference)
            else:
                pass
    return result


def read_relay_references(data: bytes, start: int, size: int, schema: Schema,
                          object_ids: set[int]) -> dict[str, Any] | None:
    """Decode relay type and characteristic references from a PFD record.

    :param data: Decoded PFD payload.
    :param start: Beginning of the source record.
    :param size: Number of bytes in that record.
    :param schema: Embedded relay class schema.
    :param object_ids: Identifiers of extracted source objects.
    :return: DGS reference fields, or None when the record layout is unsupported.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name in ("RelIoc", "RelMeasure", "RelTimer", "RelDismho", "RelDispoly", "RelFdetect",
                       "RelDir", "RelDisdir", "RelZpol", "RelCtadapt", "RelDisbl", "RelDisloadenc",
                       "RelBiasidiff", "RelFdetsie", "ElmSamp", "ElmClock", "RelDispspoly", "RelFdetabb", "RelSeldir"):
        expected: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                          ("typ_id", 400), ("charact", 500)]
    elif schema.name in ("RelToc", "RelChar"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("typ_id", 400),
                    ("pcharac", 400), ("charact", 500)]
    elif schema.name in ("TypIoc", "TypBiasidiff"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("pIref", 400), ("ptref", 400), ("charact", 500)]
    elif schema.name == "TypToc":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pIref", 400),
                    ("pcharac", 401), ("prcharac", 401), ("charact", 500)]
    elif schema.name == "TypChar":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pref", 400),
                    ("pcharac", 401), ("prcharac", 401), ("charact", 500)]
    elif schema.name in ("TypMeasure", "TypTimer", "TypFdetect", "TypDir", "TypDisdir", "TypZpol", "TypDisbl",
                         "TypFdetsie", "SetVilytaxis", "SetVilytplot", "SetVilytvalue",
                         "TypDispspoly", "TypFdetabb", "TypSeldir"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name in ("TypDismho", "TypDispoly", "TypCtadapt", "TypDisloadenc"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("prefblock", 400), ("charact", 500)]
    else:
        return None
    if [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
    end: int = start + size
    # An empty extension blob and root identifier precede references.
    if cursor + 12 > end or data[cursor:cursor + 4] != b"\x00" * 4:
        return None
    else:
        root_id: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        cursor += 12
    if (root_id != 0 and root_id not in object_ids
            and schema.name not in ("RelBiasidiff", "TypBiasidiff", "RelFdetsie", "TypFdetsie", "ElmSamp", "ElmClock",
                                    "SetVilytaxis", "SetVilytplot", "SetVilytvalue", "RelDispspoly", "TypDispspoly",
                                    "RelFdetabb", "TypFdetabb", "RelSeldir", "TypSeldir")):
        return None
    else:
        result: dict[str, Any] = dict()
        if root_id and schema.name in ("RelBiasidiff", "TypBiasidiff", "RelFdetsie", "TypFdetsie", "ElmSamp", "ElmClock",
                                       "SetVilytaxis", "SetVilytplot", "SetVilytvalue", "RelDispspoly", "TypDispspoly",
                                       "RelFdetabb", "TypFdetabb", "RelSeldir", "TypSeldir"):
            result["root_id"] = str(root_id)
        else:
            pass

    # Scalar references and count-prefixed reference vectors follow in schema order.
    for field in fields[3:-1]:
        if field.kind == 400:
            if cursor + 8 > end:
                return None
            else:
                reference: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
            if reference:
                result[field.name] = str(reference)
            else:
                pass
        elif field.kind == 401:
            if cursor + 4 > end:
                return None
            else:
                count: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 8:
                return None
            else:
                references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
                cursor += count * 8
            result[f"{field.name}:SIZEROW"] = count
            for index, reference in enumerate(references):
                result[f"{field.name}:{index}"] = str(reference) if reference else ""
        else:
            return None
    if cursor == end:
        return result
    else:
        return None


def pfd_to_dgs_circuit(source: str | Path, library_source: str | Path | None = None) -> DgsCircuit:
    """Extract the supported PFD objects into a DGS circuit.

    Scalar fields, parent IDs and verified equipment references are extracted.
    Other variable-length fields and reference layouts are not yet decoded.

    :param source: Path to an encrypted PowerFactory PFD file.
    :param library_source: Optional PowerFactory library PFD for verified external definitions.
    :return: Partially populated DGS circuit, with a warning in its logger.
    """
    # Validate the envelope and payload before interpreting any records.
    data: bytes = decode_pfd(Path(source))
    if len(data) < 4 or struct.unpack_from("<I", data)[0] != 0xf47b0003:
        raise ValueError("Unsupported decoded PFD signature")
    else:
        schemas: dict[int, Schema] = read_schemas(data)
    if not schemas:
        raise ValueError("No supported embedded class schemas found")
    else:
        objects: list[dict[str, Any]] = read_objects(data, schemas)
    if not objects:
        raise ValueError("No supported object records found")
    else:
        circuit: DgsCircuit = pfd_objects_to_dgs_circuit(data, schemas, objects, None)
    if library_source is not None:
        resolve_pfd_library(circuit, {record["id"] for record in objects}, Path(library_source))
    else:
        pass
    return circuit


def pfd_objects_to_dgs_circuit(data: bytes, schemas: dict[int, Schema], objects: list[dict[str, Any]],
                               selected_ids: set[int] | None) -> DgsCircuit:
    """Convert all or selected records while validating references against the full source.

    :param data: Decoded PFD payload.
    :param schemas: Embedded class schemas.
    :param objects: All extracted source records.
    :param selected_ids: Optional IDs to convert; None converts all records.
    :return: Circuit containing the selected source objects.
    """
    circuit: DgsCircuit = DgsCircuit()
    if selected_ids is None:
        records_to_convert: list[dict[str, Any]] = objects
    else:
        records_to_convert = [record for record in objects if record["id"] in selected_ids]

    # These reference tails have been checked against native DGS exports.
    # shortcut: other reference layouts need validation against native exports.
    reference_classes: set[str] = {"StaCubic", "ElmLne", "ElmLod", "ElmTr2", "ElmSym", "ElmPvsys", "ElmTerm", "ElmSubstat", "ElmShnt", "IntGrf", "BlkSig",
                                   "BlkRef", "RelFrq", "RelUlim", "RelFmeas", "ElmGndswt"}
    source_root_classes: set[str] = {"RelFrq", "RelFmeas", "RelUlim", "BlkSig", "SetVitxt", "SetGrfpage",
                                     "StaPqmea", "StaVmea", "StaImea"}
    object_ids: set[int] = {record["id"] for record in objects}
    external_references: dict[str, str] | None = find_external_references(data, objects, schemas)
    if external_references is not None:
        circuit.pfd_external_references = external_references
        known_reference_ids: set[int] = object_ids.union(int(reference) for reference in external_references)
        if external_references:
            circuit.logger.add_warning("PFD external reference paths are retained in memory but not written to DGS",
                                       value=len(external_references))
        else:
            pass
    else:
        circuit.logger.add_warning("PFD external reference table could not be validated")
        known_reference_ids = object_ids
    block_displays: dict[str, str] = {str(record["id"]):
                                      record["attributes"].get("disName", "") or record["attributes"]["loc_name"]
                                      for record in objects if record["class_name"] == "BlkDef"}
    unsupported: Counter[str] = Counter()
    shunts_without_connection: int = 0
    text_format_external: int = 0
    text_format_invalid: int = 0
    monitor_invalid: int = 0
    monitor_external_refs: int = 0
    page_invalid: int = 0
    page_external_refs: int = 0
    layer_invalid: int = 0
    visibility_invalid: int = 0
    window_invalid: int = 0
    drawing_format_invalid: int = 0
    plot_axis_invalid: int = 0
    title_settings_invalid: int = 0
    graphic_title_invalid: int = 0
    graphic_title_external_refs: int = 0
    graphic_button_invalid: int = 0
    graphic_button_external_refs: int = 0
    project_folder_invalid: int = 0
    cable_system_invalid: int = 0
    cable_type_invalid: int = 0
    physical_cable_invalid: int = 0
    physical_cable_unresolved: int = 0
    multicore_cable_invalid: int = 0
    symbol_invalid: int = 0
    layer_external_refs: int = 0
    characteristic_invalid: int = 0
    characteristic_external_refs: int = 0
    discrete_scale_invalid: int = 0
    form_selection_invalid: int = 0
    form_selection_external_refs: int = 0
    dpl_invalid: int = 0
    dpl_opaque: int = 0
    dpl_external_refs: int = 0
    python_invalid: int = 0
    python_opaque: int = 0
    python_external_refs: int = 0
    scheme_invalid: int = 0
    scheme_external_refs: int = 0
    relay_type_invalid: int = 0
    relay_type_external_refs: int = 0
    event_invalid: int = 0
    event_folder_invalid: int = 0
    event_external_refs: int = 0
    dip_invalid: int = 0
    dip_external_refs: int = 0
    relay_reference_invalid: int = 0
    relay_reference_external_refs: int = 0
    source_root_invalid: int = 0
    source_root_external: int = 0
    selection_invalid: int = 0
    selection_external: int = 0
    recloser_invalid: int = 0
    recloser_external: int = 0
    outage_invalid: int = 0
    outage_external: int = 0
    result_invalid: int = 0
    result_external: int = 0
    result_labelled: int = 0
    plot_invalid: int = 0
    plot_external: int = 0
    arrangement_invalid: int = 0
    arrangement_external: int = 0
    arrangement_states: int = 0
    electrical_type_invalid: int = 0
    electrical_type_external: int = 0
    electrical_matrix_invalid: int = 0
    electrical_matrix_external: int = 0
    subset_invalid: int = 0
    subset_external: int = 0
    subset_opaque: int = 0
    dsl_external_refs: int = 0
    photovoltaic_source_retained: int = 0
    terminal_voltage_unavailable: int = 0
    equipment_external_refs: Counter[str] = Counter()
    # Use the DGS parser's own field conversion and class-specific handling.
    for record in records_to_convert:
        class_name: str = record["class_name"]
        if class_name in ("ElmPhi__pll", "ElmPhi__Pll"):
            class_name = "ElmPhi"
        else:
            pass
        element_class: type[DGSElement] | None = circuit.ELEMENT_CLASS_BY_KIND.get(class_name, None)
        event_kind: DgsEventKind | None = get_dgs_event_kind(class_name)
        if event_kind is not None:
            event_start: int = record["offset"]
            event_size: int = struct.unpack_from("<I", data, event_start - 4)[0]
            event_schema: Schema = schemas[record["class_id"]]
            event_references: dict[str, str] | None = read_fixed_references(
                data, event_start, event_size, event_schema, object_ids)
            event_values: dict[str, str] = {"ID": str(record["id"]),
                                            "fold_id": str(record["parent_id"]) if record["parent_id"] else ""}
            event_types: dict[str, str] = {"ID": "a:40", "fold_id": "p"}
            for field in event_schema.fields:
                event_value: Any = record["attributes"].get(field.name, None)
                if event_value is not None:
                    event_values[field.name] = str(event_value)
                    if field.kind == 200:
                        event_types[field.name] = f"a:{field.width}"
                    elif field.kind in (101, 104):
                        event_types[field.name] = "i"
                    elif field.kind in (102, 103):
                        event_types[field.name] = "r"
                    else:
                        pass
                else:
                    pass
            if event_references is not None:
                event_values.update(event_references)
                for reference_name, reference in event_references.items():
                    event_types[reference_name] = "p"
                    if int(reference) not in object_ids:
                        event_external_refs += 1
                    else:
                        pass
            else:
                event_invalid += 1
            circuit.events.append(DgsEventDeclaration(event_kind, event_values, field_types=event_types))
        elif element_class is not None:
            attributes: dict[str, Any] = record["attributes"].copy()
            attributes["ID"] = str(record["id"])
            attributes["fold_id"] = str(record["parent_id"]) if record["parent_id"] else ""
            dpl_blobs: tuple[bytes, bytes, bytes] | None = None
            dpl_raw: bytes | None = None
            python_blob: bytes | None = None
            python_raw: bytes | None = None
            button_raw: bytes | None = None
            clock_raw: bytes | None = None
            cable_raw: bytes | None = None
            symbol_raw: bytes | None = None
            if class_name == "IntSym":
                symbol_start: int = record["offset"]
                symbol_size: int = struct.unpack_from("<I", data, symbol_start - 4)[0]
                symbol_raw = data[symbol_start:symbol_start + symbol_size]
                symbol_fields: dict[str, Any] | None = read_symbol_data(
                    data, symbol_start, symbol_size, schemas[record["class_id"]], known_reference_ids)
                if symbol_fields is not None:
                    for name in ("rX", "rY"):
                        coordinates: list[float] = symbol_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(coordinates)
                        for index, value in enumerate(coordinates):
                            attributes[f"{name}:{index}"] = value
                    for name, value in symbol_fields.items():
                        if name not in ("rX", "rY"):
                            attributes[name] = value
                        else:
                            pass
                else:
                    symbol_invalid += 1
            else:
                pass
            physical_cable_fields: dict[str, Any] | None = None
            physical_cable_arrays: dict[str, list[float]] | None = None
            if class_name == "TypCabmult":
                multicore_start: int = record["offset"]
                multicore_size: int = struct.unpack_from("<I", data, multicore_start - 4)[0]
                cable_raw = data[multicore_start:multicore_start + multicore_size]
                multicore_schema: Schema = schemas[record["class_id"]]
                multicore_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, multicore_start, multicore_size, multicore_schema)
                multicore_arrays: dict[str, list[float]] | None = read_typcabmult_fixed_arrays(
                    data, multicore_start, multicore_size, multicore_schema)
                if multicore_fields is not None and multicore_arrays is not None:
                    for name in TypCabmult.vector_names:
                        if name in multicore_arrays:
                            multicore_vector: list[float] = multicore_arrays[name]
                        else:
                            multicore_vector = multicore_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(multicore_vector)
                        for index, value in enumerate(multicore_vector):
                            attributes[f"{name}:{index}"] = value
                    multicore_matrix: list[list[float]] = multicore_fields["Polar_c"]
                    attributes["Polar_c:SIZEROW"] = len(multicore_matrix)
                    attributes["Polar_c:SIZECOL"] = max((len(row) for row in multicore_matrix), default=0)
                    for row_index, row in enumerate(multicore_matrix):
                        for column_index, value in enumerate(row):
                            attributes[f"Polar_c:{row_index}:{column_index}"] = value
                    for name in TypCabmult.text_names:
                        attributes[name] = multicore_fields[name]
                    for name in ("root_id", "FreqChar", "doc_id"):
                        multicore_reference: Any = multicore_fields.get(name, None)
                        if multicore_reference is not None:
                            attributes[name] = multicore_reference
                        else:
                            pass
                else:
                    multicore_cable_invalid += 1
            else:
                pass
            if class_name == "TypCab":
                physical_cable_start: int = record["offset"]
                physical_cable_size: int = struct.unpack_from("<I", data, physical_cable_start - 4)[0]
                cable_raw = data[physical_cable_start:physical_cable_start + physical_cable_size]
                physical_cable_schema: Schema = schemas[record["class_id"]]
                physical_cable_fields = read_electrical_matrix_data(
                    data, physical_cable_start, physical_cable_size, physical_cable_schema)
                physical_cable_arrays = read_typcab_fixed_arrays(
                    data, physical_cable_start, physical_cable_size, physical_cable_schema)
                # These DGS fields are material-dependent calculations, not the stored PFD arrays.
                for name in ("rpha", "diaCab", "crho:0", "crho:1", "crho:2", "cepsr:0", "cepsr:1",
                             "cepsr:2", "ctand:0", "ctand:1", "ctand:2"):
                    attributes[name] = ""
                physical_cable_unresolved += 1
                if physical_cable_fields is not None and physical_cable_arrays is not None:
                    for name in ("thIns", "Cf", "my"):
                        attributes[f"{name}:SIZEROW"] = len(physical_cable_arrays[name])
                        for index, value in enumerate(physical_cable_arrays[name]):
                            attributes[f"{name}:{index}"] = value
                    for name in ("materialCond", "materialIns"):
                        physical_material: list[float] = physical_cable_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(physical_material)
                        for index, value in enumerate(physical_material):
                            attributes[f"{name}:{index}"] = value
                    core_materials: list[float] = physical_cable_fields["materialCond"]
                    core_filling: list[float] = physical_cable_arrays["Cf"]
                    if physical_cable_fields.get("FreqChar", None) is None:
                        core_properties: tuple[float, float] | None = pfd_cable_core_properties(
                            core_materials[0] if core_materials else None,
                            attributes.get("typCon", None), attributes.get("iopt_treated", None),
                            attributes.get("cndRhoUsr", None), attributes.get("diaCon", None),
                            attributes.get("diaTube", None), core_filling[0] if core_filling else None)
                    else:
                        core_properties = None
                    if core_properties is not None:
                        attributes["crho:SIZEROW"] = 1
                        attributes["crho:0"] = core_properties[0]
                        attributes["rpha"] = core_properties[1]
                    else:
                        pass
                    if physical_cable_fields.get("FreqChar", None) is None:
                        sheath_resistivity: float | None = pfd_cable_sheath_resistivity(
                            core_materials[1] if len(core_materials) > 1 else None,
                            physical_cable_arrays["rho"][1], attributes.get("typCon", None),
                            attributes.get("iopt_treated", None), attributes.get("cndRhoUsr", None))
                    else:
                        sheath_resistivity = None
                    if sheath_resistivity is not None:
                        attributes["crho:SIZEROW"] = 2
                        attributes["crho:1"] = sheath_resistivity
                    else:
                        pass
                    outer_diameter: float | None = pfd_cable_outer_diameter(attributes, physical_cable_arrays["thIns"])
                    if outer_diameter is not None:
                        attributes["diaCab"] = outer_diameter
                    else:
                        pass
                    for name in ("root_id", "FreqChar", "doc_id"):
                        physical_reference: Any = physical_cable_fields.get(name, None)
                        if physical_reference is not None:
                            attributes[name] = physical_reference
                        else:
                            pass
                else:
                    physical_cable_invalid += 1
            else:
                pass
            if class_name in ("ElmCabsys", "TypCabsys"):
                cable_start: int = record["offset"]
                cable_size: int = struct.unpack_from("<I", data, cable_start - 4)[0]
                cable_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, cable_start, cable_size, schemas[record["class_id"]])
                if cable_fields is None:
                    cable_raw = data[cable_start:cable_start + cable_size]
                    if class_name == "ElmCabsys":
                        cable_system_invalid += 1
                    else:
                        cable_type_invalid += 1
                else:
                    if class_name == "ElmCabsys":
                        cable_vector_names: tuple[str, ...] = ElmCabsys.vector_names
                        cable_matrix_names: tuple[str, ...] = ElmCabsys.matrix_names
                        cable_reference_name: str = "plines"
                    else:
                        cable_vector_names = TypCabsys.vector_names
                        cable_matrix_names = TypCabsys.matrix_names
                        cable_reference_name = "pcab_c"
                    for name in cable_vector_names:
                        cable_vector: list[float] = cable_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(cable_vector)
                        for index, value in enumerate(cable_vector):
                            attributes[f"{name}:{index}"] = value
                    for name in cable_matrix_names:
                        cable_matrix: list[list[float]] = cable_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(cable_matrix)
                        attributes[f"{name}:SIZECOL"] = max((len(row) for row in cable_matrix), default=0)
                        for row_index, row in enumerate(cable_matrix):
                            for column_index, value in enumerate(row):
                                attributes[f"{name}:{row_index}:{column_index}"] = value
                    cable_lines: list[str | None] = cable_fields[cable_reference_name]
                    attributes[f"{cable_reference_name}:SIZEROW"] = len(cable_lines)
                    for index, line_id in enumerate(cable_lines):
                        attributes[f"{cable_reference_name}:{index}"] = line_id if line_id is not None else ""
                    for name in ("root_id", "typ_id", "pRoute", "doc_id", "desc"):
                        cable_value: Any = cable_fields.get(name, None)
                        if cable_value is not None:
                            attributes[name] = cable_value
                        else:
                            pass
            else:
                pass
            project_folder_raw: bytes | None = None
            if class_name == "IntPrjfolder":
                project_folder_start: int = record["offset"]
                project_folder_size: int = struct.unpack_from("<I", data, project_folder_start - 4)[0]
                project_folder_fields: dict[str, str] | None = read_project_folder(
                    data, project_folder_start, project_folder_size, schemas[record["class_id"]], known_reference_ids)
                if project_folder_fields is not None:
                    attributes.update(project_folder_fields)
                else:
                    project_folder_raw = data[project_folder_start:project_folder_start + project_folder_size]
                    project_folder_invalid += 1
            else:
                pass
            electrical_matrix_fields: dict[str, Any] | None = None
            subset_fields: dict[str, Any] | None = None
            if class_name == "IntSubset":
                subset_start: int = record["offset"]
                subset_size: int = struct.unpack_from("<I", data, subset_start - 4)[0]
                subset_fields = read_subset_data(data, subset_start, subset_size, schemas[record["class_id"]])
                if subset_fields is None:
                    subset_invalid += 1
                else:
                    for subset_name in ("desc", "paraminfo", "root_id", "pGrid"):
                        subset_value: Any = subset_fields.get(subset_name, None)
                        if subset_value is not None:
                            attributes[subset_name] = subset_value
                        else:
                            pass
                    subset_opaque += len(subset_fields["pOpd_values"])
                    for subset_reference in subset_fields["pOpd"]:
                        if subset_reference is not None and int(subset_reference) not in object_ids:
                            subset_external += 1
                        else:
                            pass
                    for subset_row in subset_fields["pOpd_links"]:
                        for subset_reference in subset_row:
                            if subset_reference is not None and int(subset_reference) not in object_ids:
                                subset_external += 1
                            else:
                                pass
                    for subset_name in ("root_id", "pGrid"):
                        subset_value = subset_fields.get(subset_name, None)
                        if isinstance(subset_value, str) and int(subset_value) not in object_ids:
                            subset_external += 1
                        else:
                            pass
            else:
                pass
            if class_name in ("IntMat", "IntQlim", "IntQpcurve", "IntThrating"):
                electrical_matrix_start: int = record["offset"]
                electrical_matrix_size: int = struct.unpack_from("<I", data, electrical_matrix_start - 4)[0]
                electrical_matrix_fields = read_electrical_matrix_data(
                    data, electrical_matrix_start, electrical_matrix_size, schemas[record["class_id"]])
                if electrical_matrix_fields is None:
                    electrical_matrix_invalid += 1
                else:
                    electrical_matrix_root: Any = electrical_matrix_fields.get("root_id", None)
                    if isinstance(electrical_matrix_root, str) and int(electrical_matrix_root) not in object_ids:
                        electrical_matrix_external += 1
                    else:
                        pass
            else:
                pass
            if class_name in ("IntSdel", "IntScheme", "IntSstage"):
                scheme_start: int = record["offset"]
                scheme_size: int = struct.unpack_from("<I", data, scheme_start - 4)[0]
                scheme_fields: dict[str, str] | None = read_scheme_data(
                    data, scheme_start, scheme_size, schemas[record["class_id"]])
                if scheme_fields is not None:
                    attributes.update(scheme_fields)
                    for scheme_name in ("root_id", "doc_id"):
                        scheme_ref: str | None = scheme_fields.get(scheme_name, None)
                        if scheme_ref is not None and int(scheme_ref) not in object_ids:
                            scheme_external_refs += 1
                        else:
                            pass
                else:
                    scheme_invalid += 1
            else:
                pass
            if class_name == "ComPython":
                python_start: int = record["offset"]
                python_size: int = struct.unpack_from("<I", data, python_start - 4)[0]
                python_data: tuple[dict[str, Any], bytes] | None = read_python_command(
                    data, python_start, python_size, schemas[record["class_id"]])
                if python_data is None:
                    python_invalid += 1
                    python_raw = data[python_start:python_start + python_size]
                else:
                    python_fields: dict[str, Any]
                    python_fields, python_blob = python_data
                    attributes.update(python_fields)
                    if python_blob:
                        python_opaque += 1
                    else:
                        pass
                    for python_name, python_value in python_fields.items():
                        if ((python_name in ("root_id", "script_id") or python_name.startswith("obj_id:"))
                                and not python_name.endswith(":SIZEROW") and isinstance(python_value, str)
                                and python_value and int(python_value) not in object_ids):
                            python_external_refs += 1
                        else:
                            pass
            else:
                pass
            if class_name == "ComDpl":
                dpl_start: int = record["offset"]
                dpl_size: int = struct.unpack_from("<I", data, dpl_start - 4)[0]
                dpl_data: tuple[dict[str, Any], tuple[bytes, bytes, bytes]] | None = read_dpl(
                    data, dpl_start, dpl_size, schemas[record["class_id"]], object_ids)
                if dpl_data is not None:
                    dpl_fields: dict[str, Any]
                    dpl_fields, dpl_blobs = dpl_data
                    attributes.update(dpl_fields)
                    if any(dpl_blobs):
                        dpl_opaque += 1
                    else:
                        pass
                    for dpl_name, dpl_value in dpl_fields.items():
                        if dpl_name in ("script_id", "sel_id", "obj") or dpl_name.startswith("obj_id:"):
                            if isinstance(dpl_value, str) and dpl_value and int(dpl_value) not in object_ids:
                                dpl_external_refs += 1
                            else:
                                pass
                        else:
                            pass
                else:
                    dpl_invalid += 1
                    dpl_raw = data[dpl_start:dpl_start + dpl_size]
            else:
                pass
            if class_name == "IntEvt":
                folder_start: int = record["offset"]
                folder_size: int = struct.unpack_from("<I", data, folder_start - 4)[0]
                folder_desc: str | None = read_event_folder(
                    data, folder_start, folder_size, schemas[record["class_id"]], object_ids)
                if folder_desc is not None:
                    attributes["desc"] = folder_desc
                else:
                    event_folder_invalid += 1
            else:
                pass
            if class_name in ("RelIoc", "RelToc", "TypIoc", "TypToc", "RelMeasure", "TypMeasure",
                              "RelTimer", "TypTimer", "RelDismho", "RelDispoly", "RelFdetect",
                              "TypDismho", "TypDispoly", "TypFdetect", "RelDir", "RelDisdir", "RelZpol",
                              "TypDir", "TypDisdir", "TypZpol", "RelChar", "RelCtadapt", "RelDisbl",
                              "RelDisloadenc", "TypChar", "TypCtadapt", "TypDisbl", "TypDisloadenc",
                              "RelBiasidiff", "TypBiasidiff", "RelFdetsie", "TypFdetsie", "ElmSamp",
                              "SetVilytaxis", "SetVilytplot", "SetVilytvalue", "RelDispspoly", "TypDispspoly",
                              "RelFdetabb", "TypFdetabb", "RelSeldir", "TypSeldir", "ElmClock"):
                relay_reference_start: int = record["offset"]
                relay_reference_size: int = struct.unpack_from("<I", data, relay_reference_start - 4)[0]
                relay_reference_fields: dict[str, Any] | None = read_relay_references(
                    data, relay_reference_start, relay_reference_size, schemas[record["class_id"]], object_ids)
                if relay_reference_fields is not None:
                    attributes.update(relay_reference_fields)
                    for relay_reference_value in relay_reference_fields.values():
                        if isinstance(relay_reference_value, str) and relay_reference_value and int(relay_reference_value) not in object_ids:
                            relay_reference_external_refs += 1
                        else:
                            pass
                else:
                    relay_reference_invalid += 1
                    if class_name == "ElmClock":
                        clock_raw = data[relay_reference_start:relay_reference_start + relay_reference_size]
                    else:
                        pass
            else:
                pass
            if class_name in ("RelLogdip", "TypLogdip"):
                dip_start: int = record["offset"]
                dip_size: int = struct.unpack_from("<I", data, dip_start - 4)[0]
                dip_fields: dict[str, Any] | None = read_dip_logic(
                    data, dip_start, dip_size, schemas[record["class_id"]], object_ids)
                if dip_fields is not None:
                    attributes.update(dip_fields)
                    for dip_name, dip_value in dip_fields.items():
                        if dip_name in ("typ_id", "prefblock1", "prefblock2") or dip_name.startswith("pSwitch:"):
                            if isinstance(dip_value, str) and dip_value and int(dip_value) not in object_ids:
                                dip_external_refs += 1
                            else:
                                pass
                        else:
                            pass
                else:
                    dip_invalid += 1
            else:
                pass
            if class_name == "TypRelay":
                relay_type_start: int = record["offset"]
                relay_type_size: int = struct.unpack_from("<I", data, relay_type_start - 4)[0]
                relay_type_fields: dict[str, Any] | None = read_relay_type(
                    data, relay_type_start, relay_type_size, schemas[record["class_id"]], object_ids)
                if relay_type_fields is not None:
                    attributes.update(relay_type_fields)
                    for field_name, field_value in relay_type_fields.items():
                        if (field_name in ("typ_id", "doc_id") or field_name.startswith(("pblk:", "ptyp:"))):
                            if isinstance(field_value, str) and field_value and int(field_value) not in object_ids:
                                relay_type_external_refs += 1
                            else:
                                pass
                        else:
                            pass
                else:
                    relay_type_invalid += 1
            else:
                pass
            if class_name == "IntFormsel":
                selection_start: int = record["offset"]
                selection_size: int = struct.unpack_from("<I", data, selection_start - 4)[0]
                selection_fields: dict[str, Any] | None = read_format_selection(
                    data, selection_start, selection_size, schemas[record["class_id"]], object_ids)
                if selection_fields is not None:
                    attributes.update(selection_fields)
                    for selection_name, selection_value in selection_fields.items():
                        if (":" in selection_name and isinstance(selection_value, str)
                                and selection_value and int(selection_value) not in object_ids):
                            form_selection_external_refs += 1
                        else:
                            pass
                else:
                    form_selection_invalid += 1
            else:
                pass
            if class_name == "TriDisc":
                scale_start: int = record["offset"]
                scale_size: int = struct.unpack_from("<I", data, scale_start - 4)[0]
                scale_fields: dict[str, str] | None = read_discrete_scale(
                    data, scale_start, scale_size, schemas[record["class_id"]], object_ids)
                if scale_fields is not None:
                    attributes.update(scale_fields)
                else:
                    discrete_scale_invalid += 1
            else:
                pass
            if class_name in ("TypChatoc", "ChaMat"):
                characteristic_start: int = record["offset"]
                characteristic_size: int = struct.unpack_from("<I", data, characteristic_start - 4)[0]
                characteristic_fields: dict[str, Any] | None = read_characteristic_matrix(
                    data, characteristic_start, characteristic_size, schemas[record["class_id"]], object_ids)
                if characteristic_fields is not None:
                    attributes.update(characteristic_fields)
                    for scale_name in ("scalecol", "scalerow"):
                        scale_id: Any = characteristic_fields.get(scale_name, None)
                        if isinstance(scale_id, str) and scale_id and int(scale_id) not in object_ids:
                            characteristic_external_refs += 1
                        else:
                            pass
                else:
                    characteristic_invalid += 1
            else:
                pass
            if class_name == "VisButton":
                button_start: int = record["offset"]
                button_size: int = struct.unpack_from("<I", data, button_start - 4)[0]
                button_schema: Schema = schemas[record["class_id"]]
                button_position: Field | None = next((field for field in button_schema.fields
                                                       if field.name == "Position" and field.kind == 202), None)
                button_refs: dict[str, str] | None = read_fixed_references(
                    data, button_start, button_size, button_schema, object_ids)
                button_fields: list[tuple[str, int]] = [(field.name, field.kind) for field in button_schema.fields
                                                        if field.kind >= 300]
                if (button_position is not None and button_position.width == 4 and button_position.offset >= 0
                        and button_position.offset + 16 <= button_size and button_refs is not None
                        and button_fields == [("root_id", 400), ("fold_id", 400), ("pObj", 400), ("pCmd", 400),
                                              ("charact", 500), ("Utils", 500)]):
                    button_values: tuple[float, ...] = struct.unpack_from("<4f", data, button_start + button_position.offset)
                    if all(math.isfinite(value) for value in button_values):
                        for index, value in enumerate(button_values):
                            attributes[f"Position:{index}"] = value
                        attributes.update(button_refs)
                        graphic_button_external_refs += sum(int(value) not in object_ids for value in button_refs.values())
                    else:
                        button_raw = data[button_start:button_start + button_size]
                        graphic_button_invalid += 1
                else:
                    button_raw = data[button_start:button_start + button_size]
                    graphic_button_invalid += 1
            else:
                pass
            if class_name == "VisTitle":
                title_start: int = record["offset"]
                title_size: int = struct.unpack_from("<I", data, title_start - 4)[0]
                title_schema: Schema = schemas[record["class_id"]]
                position_field: Field | None = next((field for field in title_schema.fields
                                                      if field.name == "Position" and field.kind == 202), None)
                title_refs: dict[str, str] | None = read_fixed_references(
                    data, title_start, title_size, title_schema, object_ids)
                title_fields: list[tuple[str, int]] = [(field.name, field.kind) for field in title_schema.fields
                                                        if field.kind >= 300]
                if (position_field is not None and position_field.width == 4 and position_field.offset >= 0
                        and position_field.offset + 16 <= title_size and title_refs is not None
                        and title_fields == [("root_id", 400), ("fold_id", 400), ("SetTit", 400),
                                             ("charact", 500), ("Utils", 500)]):
                    position_values: tuple[float, ...] = struct.unpack_from("<4f", data, title_start + position_field.offset)
                    if all(math.isfinite(value) for value in position_values):
                        for index, value in enumerate(position_values):
                            attributes[f"Position:{index}"] = value
                        attributes.update(title_refs)
                        title_id: str | None = title_refs.get("SetTit", None)
                        if title_id is not None and int(title_id) not in object_ids:
                            graphic_title_external_refs += 1
                        else:
                            pass
                    else:
                        graphic_title_invalid += 1
                else:
                    graphic_title_invalid += 1
            else:
                pass
            if class_name == "SetTitm":
                title_settings_start: int = record["offset"]
                title_settings_size: int = struct.unpack_from("<I", data, title_settings_start - 4)[0]
                title_settings_fields: dict[str, str] | None = read_title_settings(
                    data, title_settings_start, title_settings_size, schemas[record["class_id"]], object_ids)
                if title_settings_fields is not None:
                    attributes.update(title_settings_fields)
                else:
                    title_settings_invalid += 1
            else:
                pass
            if class_name == "PltAxis":
                axis_start: int = record["offset"]
                axis_size: int = struct.unpack_from("<I", data, axis_start - 4)[0]
                if not validate_empty_extension(data, axis_start, axis_size, schemas[record["class_id"]], object_ids):
                    plot_axis_invalid += 1
                else:
                    pass
            else:
                pass
            if class_name == "SetFormat":
                drawing_start: int = record["offset"]
                drawing_size: int = struct.unpack_from("<I", data, drawing_start - 4)[0]
                if not validate_empty_extension(data, drawing_start, drawing_size, schemas[record["class_id"]], object_ids):
                    drawing_format_invalid += 1
                else:
                    pass
            else:
                pass
            if class_name == "IntWdt":
                window_start: int = record["offset"]
                window_size: int = struct.unpack_from("<I", data, window_start - 4)[0]
                window_path: str | None = read_window_path(
                    data, window_start, window_size, schemas[record["class_id"]], object_ids)
                if window_path is not None:
                    attributes["f_name"] = window_path
                else:
                    window_invalid += 1
            else:
                pass
            if class_name == "SetLevelvis":
                visibility_start: int = record["offset"]
                visibility_size: int = struct.unpack_from("<I", data, visibility_start - 4)[0]
                visibility_fields: dict[str, Any] | None = read_level_visibility(
                    data, visibility_start, visibility_size, schemas[record["class_id"]], object_ids)
                if visibility_fields is not None:
                    attributes.update(visibility_fields)
                else:
                    visibility_invalid += 1
            else:
                pass
            if class_name == "IntGrflayer":
                layer_start: int = record["offset"]
                layer_size: int = struct.unpack_from("<I", data, layer_start - 4)[0]
                layer_fields: dict[str, Any] | None = read_graphic_layer(
                    data, layer_start, layer_size, schemas[record["class_id"]], object_ids)
                if layer_fields is not None:
                    attributes.update(layer_fields)
                    for name in ("filterPtr", "mapProviderUrl", "pIntGrfnet"):
                        layer_ref: Any = layer_fields.get(name, None)
                        if isinstance(layer_ref, str) and int(layer_ref) not in object_ids:
                            layer_external_refs += 1
                        else:
                            pass
                else:
                    layer_invalid += 1
            else:
                pass
            if class_name == "SetGrfpage":
                page_start: int = record["offset"]
                page_size: int = struct.unpack_from("<I", data, page_start - 4)[0]
                page_schema: Schema = schemas[record["class_id"]]
                page_fields: list[Field] = [field for field in page_schema.fields if field.kind >= 300]
                if ([(field.name, field.kind) for field in page_fields]
                        == [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pDrwFrm", 400),
                            ("charact", 500), ("contents", 500)]
                        and page_fields[0].offset + 20 == page_size
                        and data[page_start + page_fields[0].offset:page_start + page_fields[0].offset + 4] == bytes(4)):
                    page_root: int
                    page_frame: int
                    page_root, page_frame = struct.unpack_from("<QQ", data, page_start + page_fields[0].offset + 4)
                    if page_root == 0 or page_root in object_ids:
                        if page_frame:
                            attributes["pDrwFrm"] = str(page_frame)
                            if page_frame not in object_ids:
                                page_external_refs += 1
                            else:
                                pass
                        else:
                            pass
                    else:
                        page_invalid += 1
                else:
                    page_invalid += 1
            else:
                pass
            if class_name == "IntMon":
                monitor_start: int = record["offset"]
                monitor_size: int = struct.unpack_from("<I", data, monitor_start - 4)[0]
                monitor_fields: dict[str, Any] | None = read_monitor_data(
                    data, monitor_start, monitor_size, schemas[record["class_id"]], object_ids)
                if monitor_fields is not None:
                    attributes.update(monitor_fields)
                    for reference_name in ("obj_id", "setFilt"):
                        monitor_ref: Any = monitor_fields.get(reference_name, None)
                        if isinstance(monitor_ref, str) and int(monitor_ref) not in object_ids:
                            monitor_external_refs += 1
                        else:
                            pass
                else:
                    monitor_invalid += 1
            else:
                pass
            if class_name == "SetVitxt":
                text_start: int = record["offset"]
                text_size: int = struct.unpack_from("<I", data, text_start - 4)[0]
                format_id: int | None = read_visual_text_format(
                    data, text_start, text_size, schemas[record["class_id"]], object_ids)
                if format_id is None:
                    text_format_invalid += 1
                elif format_id:
                    attributes["format"] = str(format_id)
                    if format_id not in object_ids:
                        text_format_external += 1
                    else:
                        pass
                else:
                    pass
            else:
                pass
            if class_name == "ElmTerm" and "unknom" not in attributes:
                source_system: int | None = attributes.get("systype", None)
                source_phases: int | None = attributes.get("nphase", None)
                source_voltage: float | None = attributes.get("uknom", None)
                ground_voltage: float | None = pfd_line_to_ground_voltage(source_system, source_phases, source_voltage)
                if ground_voltage is None:
                    attributes["unknom"] = ""
                    terminal_voltage_unavailable += 1
                else:
                    attributes["unknom"] = ground_voltage
            else:
                pass
            if class_name == "ElmShnt" and "ctech" not in attributes:
                source_shunt_system: int | None = attributes.get("systp", None)
                source_shunt_phases: int | None = attributes.get("nshph", None)
                source_winding: str | None = attributes.get("capsa", None)
                shunt_connection: PfdShuntConnection | None = pfd_shunt_connection(
                    source_shunt_system, source_shunt_phases, source_winding)
                source_ignd: int | None = attributes.get("ignd", None)
                source_internal_ground: int | None = attributes.get("iintgnd", None)
                shunt_neutral: PfdShuntNeutral | None = pfd_shunt_neutral(source_ignd, source_internal_ground)
                if (shunt_connection is None or
                        (shunt_connection == PfdShuntConnection.ThreePhaseNeutralStar and shunt_neutral is None)):
                    attributes["ctech"] = ""
                    shunts_without_connection += 1
                else:
                    attributes["ctech"] = int(shunt_connection)
                    if shunt_connection == PfdShuntConnection.ThreePhaseNeutralStar and shunt_neutral is not None:
                        attributes["cgnd"] = int(shunt_neutral)
                    else:
                        pass
            else:
                pass
            if class_name in ("RelLslogic", "RelLogic", "TypLogic"):
                protection_start: int = record["offset"]
                protection_size: int = struct.unpack_from("<I", data, protection_start - 4)[0]
                protection_fields: dict[str, Any] | None = read_protection_data(
                    data, protection_start, protection_size, schemas[record["class_id"]], object_ids)
                if protection_fields is not None:
                    attributes.update(protection_fields)
                else:
                    circuit.logger.add_warning("PFD protection settings or references could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name == "ElmDsl":
                # The first variable field is a count followed by double parameters.
                dsl_schema: Schema = schemas[record["class_id"]]
                first_dsl_variable: Field | None = next((field for field in dsl_schema.fields
                                                          if field.kind >= 300), None)
                dsl_start: int = record["offset"]
                dsl_size: int = struct.unpack_from("<I", data, dsl_start - 4)[0]
                if (first_dsl_variable is not None and first_dsl_variable.name == "params"
                        and first_dsl_variable.kind == 300 and first_dsl_variable.offset + 4 <= dsl_size):
                    params_start: int = dsl_start + first_dsl_variable.offset
                    params_count: int = struct.unpack_from("<I", data, params_start)[0]
                    if first_dsl_variable.offset + 4 + 8 * params_count <= dsl_size:
                        params: tuple[float, ...] = struct.unpack_from(f"<{params_count}d", data, params_start + 4)
                        if all(math.isfinite(value) for value in params):
                            attributes["params:SIZEROW"] = params_count
                            for index, value in enumerate(params):
                                attributes[f"params:{index}"] = value
                            dsl_tail: dict[str, Any] | None = read_dsl_tail(
                                data, dsl_start, dsl_size, dsl_schema, params_count, known_reference_ids)
                            if dsl_tail is not None:
                                attributes.update(dsl_tail)
                                for dsl_name, dsl_reference in dsl_tail.items():
                                    if ((dsl_name == "typ_id" or dsl_name.startswith("pelm:") and dsl_name != "pelm:SIZEROW")
                                            and isinstance(dsl_reference, str) and dsl_reference
                                            and int(dsl_reference) not in object_ids):
                                        dsl_external_refs += 1
                                    else:
                                        pass
                            else:
                                circuit.logger.add_warning("PFD DSL variable fields or references could not be validated", device=attributes["loc_name"])
                        else:
                            circuit.logger.add_warning("PFD DSL parameters contain non-finite values", device=attributes["loc_name"])
                    else:
                        circuit.logger.add_warning("PFD DSL parameter vector is truncated", device=attributes["loc_name"])
                else:
                    circuit.logger.add_warning("PFD DSL parameter layout is unsupported", device=attributes["loc_name"])
            else:
                pass
            if class_name == "BlkDef":
                # DGS represents the stored multiline equation text as rows.
                equations: Any = attributes.get("sAddEquat", None)
                if isinstance(equations, str):
                    equation_lines: list[str] = equations.split("\n")
                    attributes["sAddEquat:SIZEROW"] = len(equation_lines)
                    for index, equation in enumerate(equation_lines):
                        attributes[f"sAddEquat:{index}"] = equation
                    del attributes["sAddEquat"]
                else:
                    pass
            else:
                pass
            if class_name == "IntGrfcon":
                # Connector points are a row-major matrix of double x/y pairs.
                connector_schema: Schema = schemas[record["class_id"]]
                points_field: Field | None = next((field for field in connector_schema.fields
                                                    if field.name == "points" and field.kind == 301), None)
                connector_start: int = record["offset"]
                connector_size: int = struct.unpack_from("<I", data, connector_start - 4)[0]
                x_field: Field | None = next((field for field in connector_schema.fields
                                               if field.name == "rX" and field.kind == 202), None)
                y_field: Field | None = next((field for field in connector_schema.fields
                                               if field.name == "rY" and field.kind == 202), None)
                if points_field is not None and points_field.offset + 8 <= connector_size:
                    points_start: int = connector_start + points_field.offset
                    rows: int
                    columns: int
                    rows, columns = struct.unpack_from("<II", data, points_start)
                    matrix_end: int = points_field.offset + 8 + rows * columns * 8
                    if (columns == 2 or (rows == 0 and columns == 0)) and matrix_end <= connector_size:
                        point_values: tuple[float, ...] = struct.unpack_from(f"<{rows * columns}d", data, points_start + 8)
                        if all(math.isfinite(value) for value in point_values):
                            attributes["points:SIZEROW"] = rows
                            attributes["points:SIZECOL"] = columns
                            for row_index in range(rows):
                                attributes[f"points:{row_index}:0"] = point_values[2 * row_index]
                                attributes[f"points:{row_index}:1"] = point_values[2 * row_index + 1]
                        else:
                            circuit.logger.add_warning("PFD connector has non-finite coordinates", device=attributes["loc_name"])
                    else:
                        circuit.logger.add_warning("PFD connector matrix layout could not be validated", device=attributes["loc_name"])
                elif (points_field is None and x_field is not None and y_field is not None
                      and x_field.width == y_field.width and x_field.width > 0
                      and x_field.offset + 4 * x_field.width <= connector_size
                      and y_field.offset + 4 * y_field.width <= connector_size):
                    # Older schemas store two fixed float arrays padded with -1.
                    x_values: tuple[float, ...] = struct.unpack_from(
                        f"<{x_field.width}f", data, connector_start + x_field.offset)
                    y_values: tuple[float, ...] = struct.unpack_from(
                        f"<{y_field.width}f", data, connector_start + y_field.offset)
                    point_count: int = next((index for index in range(x_field.width)
                                             if x_values[index] == -1.0 or y_values[index] == -1.0), x_field.width)
                    if (all(math.isfinite(value) for value in x_values[:point_count])
                            and all(math.isfinite(value) for value in y_values[:point_count])
                            and all(x_values[index] == -1.0 and y_values[index] == -1.0
                                    for index in range(point_count, x_field.width))):
                        attributes["rX:SIZEROW"] = point_count
                        attributes["rY:SIZEROW"] = point_count
                        for index in range(point_count):
                            attributes[f"rX:{index}"] = x_values[index]
                            attributes[f"rY:{index}"] = y_values[index]
                    else:
                        circuit.logger.add_warning("PFD connector array padding could not be validated", device=attributes["loc_name"])
                else:
                    circuit.logger.add_warning("PFD connector matrix is missing or truncated", device=attributes["loc_name"])
            else:
                pass
            if record["class_name"] in ("ElmSym", "ElmGenstat", "ElmPvsys"):
                generator_start: int = record["offset"]
                generator_size: int = struct.unpack_from("<I", data, generator_start - 4)[0]
                generator_references: dict[str, str] | None = read_generator_references(
                    data, generator_start, generator_size, schemas[record["class_id"]])
                if generator_references is not None and all(int(value) in known_reference_ids for value in generator_references.values()):
                    attributes.update(generator_references)
                    equipment_external_refs[record["class_name"]] += sum(
                        int(value) not in object_ids for value in generator_references.values())
                else:
                    circuit.logger.add_warning("PFD reference layout could not be validated", device=attributes["loc_name"], device_class=record["class_name"])
            elif record["class_name"] in reference_classes:
                schema: Schema = schemas[record["class_id"]]
                start: int = record["offset"]
                size: int = struct.unpack_from("<I", data, start - 4)[0]
                reference_values: dict[str, str] | None = read_pfd_reference_tail(data, start, size, schema, known_reference_ids)
                if reference_values is not None:
                    attributes.update(reference_values)
                    equipment_external_refs[record["class_name"]] += sum(
                        int(value) not in object_ids for value in reference_values.values())
                else:
                    circuit.logger.add_warning("PFD reference layout could not be validated", device=attributes["loc_name"], device_class=record["class_name"])
            else:
                pass
            if class_name == "BlkRef":
                # PowerFactory exports the referenced definition's display name.
                block_type: str | None = attributes.get("typ_id", None)
                if block_type is not None:
                    display: str | None = block_displays.get(block_type, None)
                    if display is not None:
                        attributes["cdisName"] = display
                    else:
                        pass
                else:
                    pass
            else:
                pass
            if class_name in ("ChaPol", "TypVtsec", "TypBar"):
                electrical_type_start: int = record["offset"]
                electrical_type_size: int = struct.unpack_from("<I", data, electrical_type_start - 4)[0]
                electrical_type_fields: dict[str, Any] | None = read_electrical_type_data(
                    data, electrical_type_start, electrical_type_size, schemas[record["class_id"]])
                if electrical_type_fields is None:
                    electrical_type_invalid += 1
                else:
                    attributes.update(electrical_type_fields)
                    for electrical_reference in ("root_id", "doc_id", "pStoch"):
                        electrical_value: Any = electrical_type_fields.get(electrical_reference, None)
                        if isinstance(electrical_value, str) and electrical_value and int(electrical_value) not in object_ids:
                            electrical_type_external += 1
                        else:
                            pass
            else:
                pass
            if class_name == "IntRunarrange":
                arrangement_start: int = record["offset"]
                arrangement_size: int = struct.unpack_from("<I", data, arrangement_start - 4)[0]
                arrangement_fields: dict[str, Any] | None = read_arrangement_data(
                    data, arrangement_start, arrangement_size, schemas[record["class_id"]])
                if arrangement_fields is None:
                    arrangement_invalid += 1
                else:
                    attributes.update(arrangement_fields)
                    arrangement_states += len(arrangement_fields["pOpd_on_off"])
                    for arrangement_name, arrangement_value in arrangement_fields.items():
                        if ((arrangement_name in ("root_id", "pSubstat") or arrangement_name.startswith("pOpd:"))
                                and not arrangement_name.endswith(":SIZEROW") and isinstance(arrangement_value, str)
                                and arrangement_value and int(arrangement_value) not in object_ids):
                            arrangement_external += 1
                        else:
                            pass
            else:
                pass
            if class_name in ("PltTitle", "PltLegend", "PltLinebarplot"):
                presentation_start: int = record["offset"]
                presentation_size: int = struct.unpack_from("<I", data, presentation_start - 4)[0]
                presentation_fields: dict[str, Any] | None = read_plot_presentation(
                    data, presentation_start, presentation_size, schemas[record["class_id"]])
                if presentation_fields is None:
                    plot_invalid += 1
                else:
                    attributes.update(presentation_fields)
                    presentation_root: Any = presentation_fields.get("root_id", None)
                    if isinstance(presentation_root, str) and int(presentation_root) not in object_ids:
                        plot_external += 1
                    else:
                        pass
            else:
                pass
            if class_name in ("VisPlot", "VisXyplot", "PltDataseries"):
                plot_start: int = record["offset"]
                plot_size: int = struct.unpack_from("<I", data, plot_start - 4)[0]
                plot_schema: Schema = schemas[record["class_id"]]
                plot_fields: dict[str, Any] | None = read_plot_data(data, plot_start, plot_size, plot_schema)
                if plot_fields is None:
                    plot_invalid += 1
                else:
                    attributes.update(plot_fields)
                    plot_reference_names: set[str] = {field.name for field in plot_schema.fields
                                                       if field.kind in (400, 401) and field.name != "fold_id"}
                    for plot_name, plot_value in plot_fields.items():
                        if (plot_name.split(":", 1)[0] in plot_reference_names and not plot_name.endswith(":SIZEROW")
                                and isinstance(plot_value, str) and plot_value and int(plot_value) not in object_ids):
                            plot_external += 1
                        else:
                            pass
            else:
                pass
            if class_name == "ElmRes":
                result_start: int = record["offset"]
                result_size: int = struct.unpack_from("<I", data, result_start - 4)[0]
                result_fields: dict[str, Any] | None = read_result_data(
                    data, result_start, result_size, schemas[record["class_id"]])
                if result_fields is None:
                    result_invalid += 1
                else:
                    attributes.update(result_fields)
                    if result_fields["pObjects_label"] or result_fields["pXObjects_label"]:
                        result_labelled += 1
                    else:
                        pass
                    for result_name, result_value in result_fields.items():
                        if ((result_name in ("root_id", "pResElm", "pResElm2", "dbOdbcSettings")
                             or result_name.startswith(("pXObjs:", "pObjs:", "pObjects:", "pXObjects:"))
                             and not result_name.endswith(":SIZEROW")) and isinstance(result_value, str)
                                and result_value and int(result_value) not in object_ids):
                            result_external += 1
                        else:
                            pass
            else:
                pass
            if class_name == "ComOutage":
                outage_start: int = record["offset"]
                outage_size: int = struct.unpack_from("<I", data, outage_start - 4)[0]
                outage_fields: dict[str, Any] | None = read_outage_data(
                    data, outage_start, outage_size, schemas[record["class_id"]])
                if outage_fields is None:
                    outage_invalid += 1
                else:
                    attributes.update(outage_fields)
                    for outage_name, outage_value in outage_fields.items():
                        if (outage_name != "IntState:SIZEROW" and not outage_name.startswith("IntState:")
                                and not outage_name.endswith(":SIZEROW") and isinstance(outage_value, str)
                                and outage_value and int(outage_value) not in object_ids):
                            outage_external += 1
                        else:
                            pass
            else:
                pass
            if class_name in ("RelRecl", "TypRecl"):
                recloser_start: int = record["offset"]
                recloser_size: int = struct.unpack_from("<I", data, recloser_start - 4)[0]
                recloser_fields: dict[str, Any] | None = read_recloser_data(
                    data, recloser_start, recloser_size, schemas[record["class_id"]])
                if recloser_fields is None:
                    recloser_invalid += 1
                else:
                    attributes.update(recloser_fields)
                    for recloser_name in ("root_id", "typ_id", "prefblock"):
                        recloser_ref: Any = recloser_fields.get(recloser_name, None)
                        if isinstance(recloser_ref, str) and recloser_ref and int(recloser_ref) not in object_ids:
                            recloser_external += 1
                        else:
                            pass
            else:
                pass
            if class_name in ("SetSelect", "IntMonsel", "SetFilt"):
                selection_start: int = record["offset"]
                selection_size: int = struct.unpack_from("<I", data, selection_start - 4)[0]
                selection_fields: dict[str, Any] | None = read_selection_data(
                    data, selection_start, selection_size, schemas[record["class_id"]])
                if selection_fields is None:
                    selection_invalid += 1
                else:
                    attributes.update(selection_fields)
                    for selection_name, selection_value in selection_fields.items():
                        if ((selection_name in ("root_id", "pstart", "pGraphic", "cmpObj")
                             or selection_name.startswith("mon_ptrs:") and selection_name != "mon_ptrs:SIZEROW")
                                and isinstance(selection_value, str) and selection_value
                                and int(selection_value) not in object_ids):
                            selection_external += 1
                        else:
                            pass
            else:
                pass
            if class_name in source_root_classes:
                root_start: int = record["offset"]
                root_size: int = struct.unpack_from("<I", data, root_start - 4)[0]
                source_root: int | None = read_source_root(data, root_start, root_size, schemas[record["class_id"]])
                if source_root is None:
                    source_root_invalid += 1
                elif source_root:
                    attributes["root_id"] = str(source_root)
                    if source_root not in object_ids:
                        source_root_external += 1
                    else:
                        pass
                else:
                    pass
            else:
                pass
            header: dict[str, int] = dict()
            values: list[str] = list()
            for name, value in attributes.items():
                header[name] = len(values)
                values.append(str(value))
            row: io.StringIO = io.StringIO(newline="")
            csv.writer(row, delimiter=";", lineterminator="\n").writerow(values)
            element: DGSElement = element_class.parse_line(row.getvalue(), header)
            if element is not None:
                if isinstance(element, (IntMat, IntQlim, IntQpcurve)) and electrical_matrix_fields is None:
                    raw_matrix_start: int = record["offset"]
                    raw_matrix_size: int = struct.unpack_from("<I", data, raw_matrix_start - 4)[0]
                    element.raw_pfd_payload = data[raw_matrix_start:raw_matrix_start + raw_matrix_size]
                else:
                    pass
                if isinstance(element, IntSym):
                    element.raw_pfd_payload = symbol_raw
                elif isinstance(element, TypCabmult):
                    element.raw_pfd_payload = cable_raw
                elif isinstance(element, TypCab):
                    element.raw_pfd_payload = cable_raw
                    element.pfd_source_attributes = record["attributes"].copy()
                    if physical_cable_fields is not None and physical_cable_arrays is not None:
                        element.pfd_rho = physical_cable_arrays["rho"]
                        element.pfd_epsr = physical_cable_arrays["epsr"]
                        element.pfd_tand = physical_cable_arrays["tand"]
                        element.pfd_rhoT = physical_cable_arrays["rhoT"]
                        element.pfd_ralpha = physical_cable_arrays["ralpha"]
                        element.pfd_rhoSc = physical_cable_arrays["rhoSc"]
                        element.pfd_mySc = physical_cable_arrays["mySc"]
                        element.pfd_epsrSc = physical_cable_arrays["epsrSc"]
                        element.pfd_thSc = physical_cable_arrays["thSc"]
                        element.pfd_desc = physical_cable_fields["desc"]
                    else:
                        pass
                elif isinstance(element, (ElmCabsys, TypCabsys)):
                    element.raw_pfd_payload = cable_raw
                elif isinstance(element, ElmClock):
                    element.raw_pfd_payload = clock_raw
                elif isinstance(element, IntPrjfolder):
                    element.raw_pfd_payload = project_folder_raw
                elif isinstance(element, VisButton):
                    element.raw_pfd_payload = button_raw
                elif isinstance(element, ComDpl):
                    if dpl_blobs is not None:
                        element.encScript, element.encScriptExt, element.dataExtBlob = dpl_blobs
                    else:
                        element.raw_pfd_payload = dpl_raw
                elif isinstance(element, ComPython):
                    if python_blob is not None:
                        element.dataExtBlob = python_blob
                    else:
                        element.raw_pfd_payload = python_raw
                elif isinstance(element, ElmPvsys):
                    photovoltaic_start: int = record["offset"]
                    photovoltaic_size: int = struct.unpack_from("<I", data, photovoltaic_start - 4)[0]
                    element.raw_pfd_payload = data[photovoltaic_start:photovoltaic_start + photovoltaic_size]
                    element.pfd_source_attributes = attributes.copy()
                    photovoltaic_source_retained += 1
                elif isinstance(element, ElmRes):
                    element.pObjects_label = attributes.get("pObjects_label", "")
                    element.pXObjects_label = attributes.get("pXObjects_label", "")
                elif isinstance(element, IntRunarrange):
                    element.pOpd_on_off = attributes.get("pOpd_on_off", list())
                    element.pOpd_label = attributes.get("pOpd_label", "")
                elif isinstance(element, IntSubset) and subset_fields is not None:
                    element.pOpd = subset_fields["pOpd"]
                    element.pOpd_label = subset_fields["pOpd_label"]
                    element.pOpd_values = subset_fields["pOpd_values"]
                    element.pOpd_links = subset_fields["pOpd_links"]
                elif isinstance(element, IntQpcurve) and electrical_matrix_fields is not None:
                    element.P = electrical_matrix_fields["P"]
                    element.Q = electrical_matrix_fields["Q"]
                    element.Ppu = electrical_matrix_fields["Ppu"]
                    element.Qpu = electrical_matrix_fields["Qpu"]
                    element.pfd_desc = electrical_matrix_fields["desc"]
                    element.cimRdfId = electrical_matrix_fields["cimRdfId"]
                    element.pfd_root_id = electrical_matrix_fields.get("root_id", None)
                elif isinstance(element, IntMat) and electrical_matrix_fields is not None:
                    element.matrix = electrical_matrix_fields["M"]
                    element.pfd_row_labels = electrical_matrix_fields["RowLabels"]
                    element.pfd_column_labels = electrical_matrix_fields["ColLabels"]
                    element.pfd_root_id = electrical_matrix_fields.get("root_id", None)
                elif isinstance(element, IntThrating):
                    if electrical_matrix_fields is None:
                        rating_start: int = record["offset"]
                        rating_size: int = struct.unpack_from("<I", data, rating_start - 4)[0]
                        element.raw_pfd_payload = data[rating_start:rating_start + rating_size]
                    else:
                        element.preload = electrical_matrix_fields["preload"]
                        element.duration = electrical_matrix_fields["duration"]
                        element.configTa = electrical_matrix_fields["configTa"]
                        element.configWind = electrical_matrix_fields["configWind"]
                        element.configSolar = electrical_matrix_fields["configSolar"]
                        element.MyMatrix = electrical_matrix_fields["MyMatrix"]
                        element.contRatMat = electrical_matrix_fields["contRatMat"]
                        element.pfd_desc = electrical_matrix_fields["desc"]
                        element.typemetadata_version = electrical_matrix_fields["typemetadata_version"]
                        element.typemetadata_key = electrical_matrix_fields["typemetadata_key"]
                        element.typemetadata_changeLog = electrical_matrix_fields["typemetadata_changeLog"]
                        element.pfd_root_id = electrical_matrix_fields.get("root_id", None)
                elif isinstance(element, IntQlim) and electrical_matrix_fields is not None:
                    element.cap_P = electrical_matrix_fields["cap_P"]
                    element.cap_Qmn = electrical_matrix_fields["cap_Qmn"]
                    element.cap_Qmx = electrical_matrix_fields["cap_Qmx"]
                    element.cap_Ppu = electrical_matrix_fields["cap_Ppu"]
                    element.cap_Qmnpu = electrical_matrix_fields["cap_Qmnpu"]
                    element.cap_Qmxpu = electrical_matrix_fields["cap_Qmxpu"]
                    element.volevel = electrical_matrix_fields["volevel"]
                    element.volevelpu = electrical_matrix_fields["volevelpu"]
                    element.psetpoin = electrical_matrix_fields["psetpoin"]
                    element.psetpoinpu = electrical_matrix_fields["psetpoinpu"]
                    element.MatrixQmax = electrical_matrix_fields["MatrixQmax"]
                    element.MatQmaxpu = electrical_matrix_fields["MatQmaxpu"]
                    element.MatrixQmin = electrical_matrix_fields["MatrixQmin"]
                    element.MatQminpu = electrical_matrix_fields["MatQminpu"]
                    element.pfd_desc = electrical_matrix_fields["desc"]
                    element.pfd_root_id = electrical_matrix_fields.get("root_id", None)
                    if element.inputmod == 1:
                        selected_p: list[float] = element.cap_Ppu
                        selected_qmin: list[float] = element.cap_Qmnpu
                        selected_qmax: list[float] = element.cap_Qmxpu
                    else:
                        selected_p = element.cap_P
                        selected_qmin = element.cap_Qmn
                        selected_qmax = element.cap_Qmx
                    if len(selected_p) == len(selected_qmin) == len(selected_qmax):
                        element.active_power = selected_p
                        element.reactive_power_min = selected_qmin
                        element.reactive_power_max = selected_qmax
                    else:
                        pass
                else:
                    pass
                circuit._CLASS_TO_LIST[element_class].append(element)
                if class_name == "IntEvt":
                    circuit.simulation_event_folders.add(attributes["ID"])
                    circuit.event_folder_parents[attributes["ID"]] = attributes["fold_id"] or None
                else:
                    pass
            else:
                pass
        else:
            unsupported[record["class_name"]] += 1
            circuit.unmapped_objects.append(DgsUnmappedObject(
                object_id=str(record["id"]),
                parent_id=str(record["parent_id"]) if record["parent_id"] else "",
                class_name=record["class_name"],
                attributes=record["attributes"],
                source_offset=record["offset"],
            ))

    # Put grids containing terminals ahead of study-case summary grids: the
    # downstream DGS importer uses the first grid for system frequency.
    net_ids: set[int] = {int(net.ID) for net in circuit.elmnets}
    substation_by_id: dict[int, ElmSubstat] = {int(substation.ID): substation for substation in circuit.elmsubstats}
    site_ids: set[int] = {int(site.ID) for site in circuit.elmsites}
    terminal_by_id: dict[int, ElmTerm] = {int(terminal.ID): terminal for terminal in circuit.elmterms}
    parent_by_id: dict[int, int] = {record["id"]: record["parent_id"] for record in objects}
    populated_net_ids: set[int] = set()
    terminals_without_grid: int = 0
    for substation in circuit.elmsubstats:
        if substation.pZone and not substation.cpZone:
            substation.cpZone = substation.pZone
        else:
            pass
        if substation.pArea and not substation.cpArea:
            substation.cpArea = substation.pArea
        else:
            pass
    for record in records_to_convert:
        if record["class_name"] == "ElmTerm":
            parent_id: int = record["parent_id"]
            terminal: ElmTerm = terminal_by_id[record["id"]]
            if terminal.pZone and not terminal.cpZone:
                terminal.cpZone = terminal.pZone
            else:
                pass
            if terminal.pArea and not terminal.cpArea:
                terminal.cpArea = terminal.pArea
            else:
                pass
            visited: set[int] = set()
            found_grid: bool = False
            while parent_id and parent_id not in visited:
                if parent_id in net_ids and not found_grid:
                    populated_net_ids.add(parent_id)
                    found_grid = True
                    if not terminal.cpGrid:
                        terminal.cpGrid = str(parent_id)
                    else:
                        pass
                else:
                    pass
                if parent_id in substation_by_id and (not terminal.cpSubstat or terminal.cpSubstat == str(parent_id)):
                    if not terminal.cpSubstat:
                        terminal.cpSubstat = str(parent_id)
                    else:
                        pass
                    parent_substation: ElmSubstat = substation_by_id[parent_id]
                    if not terminal.cpZone and parent_substation.cpZone:
                        terminal.cpZone = parent_substation.cpZone
                    else:
                        pass
                    if not terminal.cpArea and parent_substation.cpArea:
                        terminal.cpArea = parent_substation.cpArea
                    else:
                        pass
                else:
                    pass
                if parent_id in site_ids and not terminal.cpSite:
                    terminal.cpSite = str(parent_id)
                else:
                    pass
                visited.add(parent_id)
                parent_id = parent_by_id.get(parent_id, 0)
            if not found_grid:
                terminals_without_grid += 1
            else:
                pass
        else:
            pass
    ordered_nets: list[ElmNet] = list()
    for net in circuit.elmnets:
        if int(net.ID) in populated_net_ids:
            ordered_nets.append(net)
        else:
            pass
    for net in circuit.elmnets:
        if int(net.ID) not in populated_net_ids:
            ordered_nets.append(net)
        else:
            pass
    circuit.elmnets[:] = ordered_nets
    if len(populated_net_ids) > 1:
        circuit.logger.add_warning("Multiple populated PFD grids found; active study-case selection is not decoded",
                                   value=len(populated_net_ids), device_class="ElmNet")
    else:
        pass
    if terminals_without_grid:
        circuit.logger.add_warning("PFD terminals could not be assigned to a source grid",
                                   value=terminals_without_grid, device_class="ElmTerm")
    else:
        pass
    if terminal_voltage_unavailable:
        circuit.logger.add_warning("PFD terminal line-to-ground nominal voltage could not be derived",
                                   value=terminal_voltage_unavailable, device_class="ElmTerm")
    else:
        pass
    populated_frequencies: set[float] = {net.frnom for net in circuit.elmnets
                                         if int(net.ID) in populated_net_ids and net.frnom is not None}
    if len(populated_frequencies) > 1:
        circuit.logger.add_warning("Multiple populated PFD grids have different frequencies; active study-case selection is not decoded")
    else:
        pass

    # New IDs must not collide with source IDs when the circuit is extended.
    circuit._id_counter = max(record["id"] for record in objects)
    if shunts_without_connection:
        circuit.logger.add_warning("PFD shunt connection types are unavailable", value=shunts_without_connection,
                                   device_class="ElmShnt")
    else:
        pass
    if dip_invalid:
        circuit.logger.add_warning("PFD DIP logic layouts could not be validated",
                                   value=dip_invalid, device_class="Logic")
    else:
        pass
    if dip_external_refs:
        circuit.logger.add_warning("PFD DIP logic references are outside the extracted objects",
                                   value=dip_external_refs, device_class="Logic")
    else:
        pass
    if event_folder_invalid:
        circuit.logger.add_warning("PFD event folder layouts could not be validated",
                                   value=event_folder_invalid, device_class="IntEvt")
    else:
        pass
    if event_invalid:
        circuit.logger.add_warning("PFD event reference layouts could not be validated",
                                   value=event_invalid, device_class="Event")
    else:
        pass
    if event_external_refs:
        circuit.logger.add_warning("PFD event references are outside the extracted objects",
                                   value=event_external_refs, device_class="Event")
    else:
        pass
    if relay_type_invalid:
        circuit.logger.add_warning("PFD relay type layouts could not be validated",
                                   value=relay_type_invalid, device_class="TypRelay")
    else:
        pass
    if relay_type_external_refs:
        circuit.logger.add_warning("PFD relay type references are outside the extracted objects",
                                   value=relay_type_external_refs, device_class="TypRelay")
    else:
        pass
    if scheme_invalid:
        circuit.logger.add_warning("PFD scheme layouts could not be validated",
                                   value=scheme_invalid, device_class="Scheme")
    else:
        pass
    if scheme_external_refs:
        circuit.logger.add_warning("PFD scheme references are outside the extracted objects",
                                   value=scheme_external_refs, device_class="Scheme")
    else:
        pass
    if python_invalid:
        circuit.logger.add_warning("PFD Python command layouts could not be validated; raw payload retained",
                                   value=python_invalid, device_class="ComPython")
    else:
        pass
    if python_opaque:
        circuit.logger.add_warning("Opaque PFD Python command data retained but not serialized to DGS",
                                   value=python_opaque, device_class="ComPython")
    else:
        pass
    if python_external_refs:
        circuit.logger.add_warning("PFD Python command references are outside the extracted objects",
                                   value=python_external_refs, device_class="ComPython")
    else:
        pass
    if dpl_invalid:
        circuit.logger.add_warning("PFD DPL layouts could not be validated; raw payload retained",
                                   value=dpl_invalid, device_class="ComDpl")
    else:
        pass
    if dpl_opaque:
        circuit.logger.add_warning("Opaque PFD script data retained but not serialized to DGS",
                                   value=dpl_opaque, device_class="ComDpl")
    else:
        pass
    if dpl_external_refs:
        circuit.logger.add_warning("PFD DPL references are outside the extracted objects",
                                   value=dpl_external_refs, device_class="ComDpl")
    else:
        pass
    if form_selection_invalid:
        circuit.logger.add_warning("PFD format selection layouts could not be validated",
                                   value=form_selection_invalid, device_class="IntFormsel")
    else:
        pass
    if form_selection_external_refs:
        circuit.logger.add_warning("PFD selected format references are outside the extracted objects",
                                   value=form_selection_external_refs, device_class="IntFormsel")
    else:
        pass
    if discrete_scale_invalid:
        circuit.logger.add_warning("PFD discrete scale layouts could not be validated",
                                   value=discrete_scale_invalid, device_class="TriDisc")
    else:
        pass
    if characteristic_invalid:
        circuit.logger.add_warning("PFD characteristic matrix layouts could not be validated",
                                   value=characteristic_invalid, device_class="Characteristic")
    else:
        pass
    if characteristic_external_refs:
        circuit.logger.add_warning("PFD characteristic scale references are outside the extracted objects",
                                   value=characteristic_external_refs, device_class="ChaMat")
    else:
        pass
    if cable_system_invalid:
        circuit.logger.add_warning("PFD cable system layouts could not be validated",
                                   value=cable_system_invalid, device_class="ElmCabsys")
    else:
        pass
    if cable_type_invalid:
        circuit.logger.add_warning("PFD cable-system type layouts could not be validated; source payload retained",
                                   value=cable_type_invalid, device_class="TypCabsys")
    else:
        pass
    if symbol_invalid:
        circuit.logger.add_warning("PFD symbol layouts could not be validated; source payload retained",
                                   value=symbol_invalid, device_class="IntSym")
    else:
        pass
    if multicore_cable_invalid:
        circuit.logger.add_warning("PFD multicore cable layouts could not be validated; source payload retained",
                                   value=multicore_cable_invalid, device_class="TypCabmult")
    else:
        pass
    if physical_cable_invalid:
        circuit.logger.add_warning("PFD physical cable layouts could not be validated; source payload retained",
                                   value=physical_cable_invalid, device_class="TypCab")
    else:
        pass
    if physical_cable_unresolved:
        circuit.logger.add_warning("PFD cable material-dependent DGS values are unavailable",
                                   value=physical_cable_unresolved, device_class="TypCab")
    else:
        pass
    if project_folder_invalid:
        circuit.logger.add_warning("PFD project folder layouts could not be validated; source payload retained",
                                   value=project_folder_invalid, device_class="IntPrjfolder")
    else:
        pass
    if graphic_button_invalid:
        circuit.logger.add_warning("PFD button layouts could not be validated; source payload retained",
                                   value=graphic_button_invalid, device_class="VisButton")
    else:
        pass
    if graphic_button_external_refs:
        circuit.logger.add_warning("PFD button references are outside the extracted objects",
                                   value=graphic_button_external_refs, device_class="VisButton")
    else:
        pass
    if graphic_title_invalid:
        circuit.logger.add_warning("PFD graphic title layouts could not be validated",
                                   value=graphic_title_invalid, device_class="VisTitle")
    else:
        pass
    if graphic_title_external_refs:
        circuit.logger.add_warning("PFD title settings references are outside the extracted objects",
                                   value=graphic_title_external_refs, device_class="VisTitle")
    else:
        pass
    if title_settings_invalid:
        circuit.logger.add_warning("PFD title settings layouts could not be validated",
                                   value=title_settings_invalid, device_class="SetTitm")
    else:
        pass
    if plot_axis_invalid:
        circuit.logger.add_warning("PFD plot axis layouts could not be validated",
                                   value=plot_axis_invalid, device_class="PltAxis")
    else:
        pass
    if drawing_format_invalid:
        circuit.logger.add_warning("PFD drawing format layouts could not be validated",
                                   value=drawing_format_invalid, device_class="SetFormat")
    else:
        pass
    if window_invalid:
        circuit.logger.add_warning("PFD window layouts could not be validated", value=window_invalid, device_class="IntWdt")
    else:
        pass
    if visibility_invalid:
        circuit.logger.add_warning("PFD diagram visibility layouts could not be validated",
                                   value=visibility_invalid, device_class="SetLevelvis")
    else:
        pass
    if layer_invalid:
        circuit.logger.add_warning("PFD diagram layer layouts could not be validated",
                                   value=layer_invalid, device_class="IntGrflayer")
    else:
        pass
    if layer_external_refs:
        circuit.logger.add_warning("PFD diagram layer references are outside the extracted objects",
                                   value=layer_external_refs, device_class="IntGrflayer")
    else:
        pass
    if page_invalid:
        circuit.logger.add_warning("PFD diagram page reference layout could not be validated",
                                   value=page_invalid, device_class="SetGrfpage")
    else:
        pass
    if page_external_refs:
        circuit.logger.add_warning("PFD drawing frame references are outside the extracted objects",
                                   value=page_external_refs, device_class="SetGrfpage")
    else:
        pass
    if text_format_external:
        circuit.logger.add_warning("PFD diagram text format references are outside the extracted objects",
                                   value=text_format_external, device_class="SetVitxt")
    else:
        pass
    if text_format_invalid:
        circuit.logger.add_warning("PFD diagram text format layout could not be validated",
                                   value=text_format_invalid, device_class="SetVitxt")
    else:
        pass
    if monitor_invalid:
        circuit.logger.add_warning("PFD monitor variables or references could not be validated",
                                   value=monitor_invalid, device_class="IntMon")
    else:
        pass
    if monitor_external_refs:
        circuit.logger.add_warning("PFD monitor references are outside the extracted objects",
                                   value=monitor_external_refs, device_class="IntMon")
    else:
        pass
    if subset_invalid:
        circuit.logger.add_warning("PFD subset layouts could not be validated", value=subset_invalid)
    else:
        pass
    if dsl_external_refs:
        circuit.logger.add_warning("PFD DSL references point to external library objects",
                                   value=dsl_external_refs, device_class="ElmDsl")
    else:
        pass
    if photovoltaic_source_retained:
        circuit.logger.add_warning("Some photovoltaic source fields are retained as raw PFD data",
                                   value=photovoltaic_source_retained, device_class="ElmPvsys")
    else:
        pass
    for equipment_class, external_count in equipment_external_refs.items():
        if external_count:
            circuit.logger.add_warning("PFD object references point to external library objects",
                                       value=external_count, device_class=equipment_class)
        else:
            pass
    if subset_external:
        circuit.logger.add_warning("PFD subset references point outside the extracted file", value=subset_external)
    else:
        pass
    if subset_opaque:
        circuit.logger.add_warning("PFD subset values and nested references are retained in memory but not written to DGS",
                                   value=subset_opaque)
    else:
        pass
    if electrical_matrix_invalid:
        circuit.logger.add_warning("PFD capability or matrix layouts could not be validated", value=electrical_matrix_invalid)
    else:
        pass
    if electrical_matrix_external:
        circuit.logger.add_warning("PFD capability or matrix references point outside the extracted file",
                                   value=electrical_matrix_external)
    else:
        pass
    if electrical_type_invalid:
        circuit.logger.add_warning("PFD electrical type layouts could not be validated", value=electrical_type_invalid)
    else:
        pass
    if electrical_type_external:
        circuit.logger.add_warning("PFD electrical type references point outside the extracted file",
                                   value=electrical_type_external)
    else:
        pass
    if arrangement_invalid:
        circuit.logger.add_warning("PFD running arrangement layouts could not be validated", value=arrangement_invalid)
    else:
        pass
    if arrangement_external:
        circuit.logger.add_warning("PFD running arrangement references point outside the extracted file",
                                   value=arrangement_external)
    else:
        pass
    if arrangement_states:
        circuit.logger.add_warning("PFD running arrangement switch states are retained in memory but not written to DGS",
                                   value=arrangement_states)
    else:
        pass
    if plot_invalid:
        circuit.logger.add_warning("PFD plot layouts could not be validated", value=plot_invalid)
    else:
        pass
    if plot_external:
        circuit.logger.add_warning("PFD plot references point outside the extracted file", value=plot_external)
    else:
        pass
    if result_invalid:
        circuit.logger.add_warning("PFD result layouts could not be validated", value=result_invalid)
    else:
        pass
    if result_external:
        circuit.logger.add_warning("PFD result references point outside the extracted file", value=result_external)
    else:
        pass
    if result_labelled:
        circuit.logger.add_warning("PFD result collection labels are retained in memory but not written to DGS",
                                   value=result_labelled)
    else:
        pass
    if outage_invalid:
        circuit.logger.add_warning("PFD outage layouts could not be validated", value=outage_invalid)
    else:
        pass
    if outage_external:
        circuit.logger.add_warning("PFD outage references point outside the extracted file", value=outage_external)
    else:
        pass
    if recloser_invalid:
        circuit.logger.add_warning("PFD recloser layouts could not be validated", value=recloser_invalid)
    else:
        pass
    if recloser_external:
        circuit.logger.add_warning("PFD recloser references point outside the extracted file", value=recloser_external)
    else:
        pass
    if selection_invalid:
        circuit.logger.add_warning("PFD selection or filter layouts could not be validated", value=selection_invalid)
    else:
        pass
    if selection_external:
        circuit.logger.add_warning("PFD selection or filter references point outside the extracted file", value=selection_external)
    else:
        pass
    if source_root_invalid:
        circuit.logger.add_warning("PFD source-object reference layouts could not be validated", value=source_root_invalid)
    else:
        pass
    if source_root_external:
        circuit.logger.add_warning("PFD source-object references point outside the extracted file", value=source_root_external)
    else:
        pass
    if relay_reference_invalid:
        circuit.logger.add_warning("PFD object reference layouts could not be validated", value=relay_reference_invalid)
    else:
        pass
    if relay_reference_external_refs:
        circuit.logger.add_warning("PFD object references are outside the extracted objects", value=relay_reference_external_refs)
    else:
        pass
    if unsupported:
        circuit.logger.add_warning("PFD classes retained as unmapped objects, not serialized to DGS: " + ", ".join(f"{name}: {count}" for name, count in unsupported.most_common()))
    else:
        pass
    circuit.logger.add_warning("Experimental PFD import is incomplete: some references and variable-length fields are not decoded")
    return circuit


def resolve_pfd_library(circuit: DgsCircuit, project_ids: set[int], library_source: Path) -> None:
    """Attach identity-verified, collision-free external block definitions.

    Core block references must remain inside each imported definition. Other
    external classes and unresolved auxiliary references are reported.

    :param circuit: Project circuit with its external-reference table.
    :param project_ids: Object IDs already owned by the project.
    :param library_source: Encrypted PowerFactory library PFD.
    :return: None.
    """
    if not circuit.pfd_external_references:
        return
    else:
        data: bytes = decode_pfd(library_source)
    if len(data) < 4 or struct.unpack_from("<I", data)[0] != 0xf47b0003:
        raise ValueError("Unsupported decoded PFD library signature")
    else:
        schemas: dict[int, Schema] = read_schemas(data)
        objects: list[dict[str, Any]] = read_objects(data, schemas)
    if not schemas or not objects:
        circuit.logger.add_warning("PFD library contains no supported object records")
        return
    else:
        resolve_pfd_library_objects(circuit, project_ids, data, schemas, objects)


def resolve_pfd_library_objects(circuit: DgsCircuit, project_ids: set[int], data: bytes,
                                schemas: dict[int, Schema], objects: list[dict[str, Any]]) -> None:
    """Attach verified library records from a decoded PFD payload.

    :param circuit: Project circuit with its external-reference table.
    :param project_ids: Object IDs already owned by the project.
    :param data: Decoded library payload.
    :param schemas: Embedded library schemas.
    :param objects: All extracted library records.
    :return: None.
    """
    wanted_ids: set[int] = {int(reference) for reference in circuit.pfd_external_references if reference.isdecimal()}
    identities: dict[int, str] | None = find_pfd_identity_table(data, objects, wanted_ids)
    if identities is None:
        circuit.logger.add_warning("PFD library identity table could not be validated")
        return
    else:
        matched: set[int] = match_pfd_library_references(circuit.pfd_external_references, objects, identities)
        records_by_id: dict[int, dict[str, Any]] = {record["id"]: record for record in objects}
        known_ids: set[int] = set(records_by_id)
        prohibited_ids: set[int] = project_ids.union(wanted_ids.difference(matched))
        children_by_id: dict[int, list[int]] = dict()
    for record in objects:
        parent_id: int = record["parent_id"]
        children: list[int] | None = children_by_id.get(parent_id, None)
        if children is None:
            children_by_id[parent_id] = [record["id"]]
        else:
            children.append(record["id"])
    selected: set[int] = set()
    rejected_roots: int = 0
    for root_id in sorted(matched):
        root: dict[str, Any] = records_by_id[root_id]
        if root["class_name"] == "BlkDef":
            subtree: set[int] | None = collect_pfd_library_subtree(
                data, schemas, records_by_id, children_by_id, root_id, prohibited_ids, known_ids)
            ancestors: set[int] = set()
            parent_id = root["parent_id"]
            valid_ancestors: bool = True
            while parent_id and parent_id not in ancestors and valid_ancestors:
                parent: dict[str, Any] | None = records_by_id.get(parent_id, None)
                if parent is None:
                    break
                elif parent_id in prohibited_ids:
                    valid_ancestors = False
                else:
                    ancestors.add(parent_id)
                    parent_id = parent["parent_id"]
            if parent_id in ancestors:
                valid_ancestors = False
            else:
                pass
            if subtree is None or not valid_ancestors:
                rejected_roots += 1
            else:
                selected.update(subtree)
                selected.update(ancestors)
        else:
            pass
    if rejected_roots:
        circuit.logger.add_warning("PFD library definitions rejected due to collisions or unresolved core references",
                                   value=rejected_roots)
    else:
        pass
    if not selected:
        circuit.logger.add_warning("No identity-verified PFD library definitions could be attached")
        return
    else:
        auxiliary_unvalidated: int = 0
        auxiliary_outside: int = 0
    for object_id in selected:
        record = records_by_id[object_id]
        if record["class_name"] not in ("BlkDef", "BlkRef", "BlkSig", "BlkSlot"):
            schema: Schema = schemas[record["class_id"]]
            if any(field.kind == 400 and field.name not in ("root_id", "fold_id") for field in schema.fields):
                start: int = record["offset"]
                size: int = struct.unpack_from("<I", data, start - 4)[0]
                references: dict[str, str] | None = read_pfd_reference_tail(data, start, size, schema, known_ids)
                if references is None:
                    auxiliary_unvalidated += 1
                else:
                    auxiliary_outside += sum(int(reference) not in selected for reference in references.values())
            else:
                pass
        else:
            pass
    library_circuit: DgsCircuit = pfd_objects_to_dgs_circuit(data, schemas, objects, selected)
    for element_class, library_elements in library_circuit._CLASS_TO_LIST.items():
        circuit._CLASS_TO_LIST[element_class].extend(library_elements)
    circuit.events.extend(library_circuit.events)
    circuit.unmapped_objects.extend(library_circuit.unmapped_objects)
    circuit.simulation_event_folders.update(library_circuit.simulation_event_folders)
    circuit.event_folder_parents.update(library_circuit.event_folder_parents)
    circuit._id_counter = max(circuit._id_counter, max(selected))
    resolved: set[str] = {str(object_id) for object_id in matched if object_id in selected}
    circuit.pfd_resolved_external_references.update(resolved)
    circuit.logger.add_info("Identity-verified PFD external library objects attached", value=len(resolved))
    for entry in library_circuit.logger.entries:
        if entry.msg in ("PFD external reference table could not be validated",
                         "Experimental PFD import is incomplete: some references and variable-length fields are not decoded"):
            pass
        else:
            circuit.logger.entries.append(entry)
    if auxiliary_unvalidated or auxiliary_outside:
        circuit.logger.add_warning("PFD library auxiliary references are incomplete or unvalidated",
                                   value=auxiliary_unvalidated + auxiliary_outside)
    else:
        pass
    unresolved: int = len(circuit.pfd_external_references) - len(circuit.pfd_resolved_external_references)
    if unresolved:
        circuit.logger.add_warning("PFD external references remain unresolved", value=unresolved)
    else:
        pass


def main() -> None:
    """Extract objects from an encrypted PFD or an already decoded payload.

    :return: None.
    """
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="PFD file or decoded binary payload")
    parser.add_argument("destination", type=Path, help="new output file (JSON, or binary with --decode)")
    parser.add_argument("--decode", action="store_true", help="write the decoded binary instead of extracting objects")
    args: argparse.Namespace = parser.parse_args()
    # Authenticate PFD input before reading its embedded object records.
    if args.source.suffix.lower() == ".pfd":
        data: bytes = decode_pfd(args.source)
    else:
        data = args.source.read_bytes()
    if args.decode:
        with args.destination.open("xb") as output:
            output.write(data)
        print(f"Wrote {len(data)} decoded bytes to {args.destination}")
        return
    else:
        pass
    if len(data) < 4 or struct.unpack_from("<I", data)[0] != 0xf47b0003:
        raise ValueError("Unsupported decoded PFD signature")
    else:
        schemas: dict[int, Schema] = read_schemas(data)
    if not schemas:
        raise ValueError("No supported embedded class schemas found")
    else:
        objects: list[dict[str, Any]] = read_objects(data, schemas)
    if not objects:
        raise ValueError("No supported object records found")
    else:
        with args.destination.open("x", encoding="utf-8") as output:
            json.dump(dict(format="experimental-pfd-objects", schema_count=len(schemas),
                           object_count=len(objects), objects=objects), output, indent=2, ensure_ascii=False,
                      allow_nan=False)
            output.write("\n")
    print(f"Extracted {len(objects)} objects from {len(schemas)} class schemas to {args.destination}")


if __name__ == "__main__":
    main()
else:
    pass

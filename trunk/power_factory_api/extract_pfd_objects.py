"""Extract experimentally identified objects and scalar attributes from PFD files."""

import argparse
from collections import Counter
import csv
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
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.dgs_events import DgsEventDeclaration, DgsEventKind, get_dgs_event_kind
from VeraGridEngine.IO.dgs.dgs_objects import SetDataext, ComRel3, TriTime, VisBitmap, VisDefcrv, TypLodwecc, TriCont, ComBoundary, EvtTap, VisBdia, VisDraw, VisDrawpq, VisEigen, VisFft, VisGrfnet, VisHrm, VisMagndiffplt, VisModbar, VisModphasor, VisOcplot, VisPath, VisPcompdiffplt, VisPdc, VisPlottz, VisSweepplot, VisSwitch, VisText, VisVec, VisVsag, IntSwitching, VisCursor, ComArcreport, ComStatsim, ComRndest, ComSto, ComAuditreport, SetFeedertools, SetScenariosel, ComNntrain, IntDislm, SetChavec, SetVariable, IntSsfolder, ComAddlabel, ComAddon, ComCntreport, ComDiffoutage, ComSeteval, ComShctrace, ComVsag, SetTransf, TypFrl, TypFlicker, ComCk, ComCoordreport, ComFeedertool, ComFreqresp, ComProtreport, ComShcsweep
from VeraGridEngine.IO.dgs.dgs_objects import ComDpl, ComPython, PltVectorplot, PltEigenmode, PltComplexdata, PltEigenvalues, IntVersion, ComGrp, ComHeatmap, ComInterfconf, ComLoadsnapshot, ComModres, ComSgllayout, ComCosim, ComCosimsetup, SetColours, SetColscheme, ComIdent, FunDistest, IntTrigger, VisMeas, VisValue, VisXvalue, VisPlot2, ComPfdexport, ComExppsse, DgsOption, SetVilytpage, IntFont, IntColpalette, ElmCompare, IntDvar, ElmFrl, ElmFile, ComPrjdiff, ComDsl2mod, SetPrj, IntNetworkFolder, TypAsm, ElmShntctrl, ComSh, SetTabgroup, SetDesktop, ComDocu, ComDiff, ComStepres, ComNew, ComReset, ComEd, SetTime, ComPfdimport, ComWr, ComHldf, ComMod, IntVec, ComNmink, ComDbupd, ComHist, ComFsweep, ComVstab, ComOpf, ComSimoutage, ComImport, ComCheck, ComCheckctrl, ComSet, ComExport, ComReport, ComRes, GrpPage, IntDplmap, IntDplvec, IntPlot, SetDeskpage, ComInc, ComStep, ComEcho, ComShc, ComSim, DGSElement, ElmCabsys, ElmClock, ElmFolder, TypLodind, ChaScalar, IntFaultgrp, RelFdetalst, TypFdetalst, RelFdetaegalst, TypFdetaegalst, SetTrigger, ElmRec, TypRec, ElmDcu, ElmPco__2, ElmPmu__1, ElmPmu__17, ElmPco__4, ElmPco__17, ElmPmu__6, ElmVco__1, IntPrj, IntScenario, IntAcscheme, IntEvtshc, IntScn, IntCase, ElmSecctrl, ElmMut, ElmOperator, IntViewbookmark, SetAutofilter, ElmNet, ElmPvsys, ElmRes, ElmSubstat, ElmTerm, IntPrjfolder, IntRunarrange, IntSubset, IntMat, IntQlim, IntQpcurve, IntSym, IntThrating, TriFreq, TypCab, TypCabmult, TypCabsys, TypHmccur, VisLegend, VisButton
from VeraGridEngine.IO.dgs.dgs_objects import ComPsse, ComBalance
from VeraGridEngine.IO.dgs.dgs_objects import PfdShuntConnection, PfdShuntNeutral, PfdCableCoreMaterial, PfdCableSheathMaterial, PfdCableInputMode, PfdCableCoreShape
from VeraGridEngine.IO.dgs.dgs_objects import ElmTow, TypTow, TypTr2, TypTr3, TypSym, ElmSym, ElmAsm, ElmStactrl, ElmLne, ElmScap, ElmSind, ElmShnt, ElmTr2, ElmGenstat, BlkDef, ElmBoundary, ElmRelay, ElmComp, ElmMdl, TypMdl, ElmVac, ElmValve, ChaVec, ChaMat, TriDisc, TypChatoc, TypCt, TypVt, TypAsmo, TypSwitch, ComCimexp, ComFrequency, ComFmuexport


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
    fields["desc"] = texts[0]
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
        if root_id:
            fields["root_id"] = str(root_id)
        else:
            pass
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
        if root_id:
            values_by_name["root_id"] = str(root_id)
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


def read_elmfolder_data(data: bytes, start: int, size: int, schema: Schema,
                        known_ids: set[int]) -> dict[str, Any] | None:
    """Decode composite-folder connection settings and ordered references.

    :param data: Decoded PFD payload.
    :param start: Beginning of the record.
    :param size: Record size in bytes.
    :param schema: Embedded folder schema.
    :param known_ids: Known local and external object IDs.
    :return: Validated DGS fields, or None for an unsupported record.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                       ("typ_id", 400), ("p_conn1", 400), ("p_conn2", 400),
                                       ("p_conn3", 400), ("p_conn4", 400), ("charact", 500), ("contents", 500)]
    setting: Field | None = next((field for field in schema.fields if field.name == "iDatCon" and field.kind == 201), None)
    if (schema.name != "ElmFolder" or start < 0 or size < 0 or start > len(data) or size > len(data) - start
            or [(field.name, field.kind) for field in fields] != expected or fields[0].offset < 0
            or setting is None or setting.width != 4 or setting.offset < 0
            or setting.offset + 16 > fields[0].offset or fields[0].offset + 52 != size):
        return None
    else:
        cursor: int = start + fields[0].offset
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        references: tuple[int, ...] = struct.unpack_from("<5Q", data, cursor + 12)
        settings: tuple[int, ...] = struct.unpack_from("<4i", data, start + setting.offset)
    if (root and root not in known_ids) or any(value and value not in known_ids for value in references):
        return None
    else:
        result: dict[str, Any] = {f"iDatCon:{index}": value for index, value in enumerate(settings)}
        if root:
            result["root_id"] = str(root)
        else:
            pass
        for name, value in zip(("typ_id", "p_conn1", "p_conn2", "p_conn3", "p_conn4"), references):
            if value:
                result[name] = str(value)
            else:
                pass
        return result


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


def read_external_data_manager(data: bytes, start: int, size: int, schema: Schema) -> tuple[bytes, str | None] | None:
    """Retain a validated external-data manager blob and source root.

    :param data: Decoded PFD bytes.
    :param start: Beginning of the source record.
    :param size: Size of the source record.
    :param schema: Embedded class schema.
    :return: Manager bytes and root reference, or None on an invalid layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start or schema.name != "SetDataext":
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("currentClassManager", 303), ("dataExtBlob", 303), ("root_id", 400),
                                       ("fold_id", 400), ("charact", 500), ("contents", 500)]
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] != expected:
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
        manager: bytes = data[cursor:cursor + length]
        cursor += length
    if data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        root: int = struct.unpack_from("<Q", data, cursor + 4)[0]
        return manager, str(root) if root else None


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
    if schema.name == "ElmPvsys":
        expected: list[tuple[str, int]] = [(name, kind) for name, kind, width in ElmPvsys.pfd_field_layout if kind >= 300]
    elif schema.name == "IntMat":
        expected = [("M", 301), ("RowLabels", 302), ("ColLabels", 302),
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
    elif schema.name == "IntAcscheme":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("charact", 500), ("contents", 500)]
    elif schema.name in ("IntEvtshc", "IntScn"):
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("charact", 500), ("contents" if schema.name == "IntEvtshc" else "modules", 500)]
    elif schema.name in ("ComCheck", "ComCheckctrl"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "ComPsse":
        expected = [("rawname", 307), ("seqname", 307), ("dynname", 307), ("dataExtBlob", 303),
                    ("root_id", 400), ("fold_id", 400), ("targpath", 400), ("charact", 500)]
    elif schema.name == "ComBalance":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("startElm", 400), ("fixedElts", 400), ("charact", 500)]
    elif schema.name == "ComSet":
        expected = [("var", 302), ("val", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("charact", 500)]
    elif schema.name == "ComImport":
        expected = [("datapartLabels", 302), ("generalKey", 306), ("generalValue", 306), ("fFile", 307),
                    ("dbPasswordEnc", 303), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("targpath", 400), ("prjTemplate", 400), ("pAddPrj", 400), ("pDatabase", 400),
                    ("predeflib", 400), ("globTypeLib", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "ComDbupd":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('sel_user', 400), ('sel_filter', 400), ('charact', 500)]
    elif schema.name == "ComHist":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComNmink":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('sel_user', 400), ('sel_filter', 400), ('sel_folder', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComSh":
        expected = [('shw_elm', 302), ('shw_mod', 302), ('pSelSig', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('set', 400), ('pSelObj', 400), ('pSelVars', 400), ('p_resEig', 400), ('p_rescnt', 400), ('p_rescab', 400), ('p_resptdf', 400), ('p_resOpf', 400), ('p_resOpfNon', 400), ('p_resFlkr', 400), ('p_resOrcs', 400), ('pSelGen', 401), ('charact', 500)]
    elif schema.name in ('IntArea', 'IntBmu', 'IntBoundary', 'IntCircuit', 'IntFeeder', 'IntOperator', 'IntOwner', 'IntPath', 'IntRoute', 'IntZone'):
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name in ('IntCmpfold', 'IntFilt', 'IntVersionman', 'SetFold', 'SetFoldflex'):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "OptComshc":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmasm":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmconreq":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmgenstat":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmlnesec":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmlod":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmpvsys":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmscap":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmshnt":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmsind":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmstactrl":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmsvs":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmsym":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptElmxnet":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptIntform":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTypasmo":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTypcab":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTypcabmult":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTypcon":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyplne":
        expected = [('typemetadata_version', 302), ('typemetadata_key', 302), ('typemetadata_changeLog', 302), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyplod":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyplodind":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyprec":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTypsym":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyptow":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyptr2":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyptr3":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "OptTyptr4":
        expected = [('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "SetColours":
        expected = [('rLLVRanges', 300), ('rLLVCols', 300), ('rLLVRangesHc', 300), ('rLLVColsHc', 300), ('rHLVRanges', 300), ('rHLVCols', 300), ('rHLVRangesHc', 300), ('rHLVColsHc', 300), ('rVDropRanges', 300), ('rVDropCols', 300), ('rVRiseRanges', 300), ('rVRiseCols', 300), ('rLodRanges', 300), ('rLodCols', 300), ('rLodStRngs', 300), ('rLodStCols', 300), ('rVolUnblRngs', 300), ('rVolUnblCols', 300), ('rHostPowRngsLd', 300), ('rHostPowColsLd', 300), ('rHostPowRngsNd', 300), ('rHostPowColsNd', 300), ('rHostPowRngsMax', 300), ('rHostPowColsMax', 300), ('rHostPowRngsMin', 300), ('rHostPowColsMin', 300), ('rHostPowRngsAvg', 300), ('rHostPowColsAvg', 300), ('rHostLodRngs', 300), ('rHostLodCols', 300), ('rLodIpRgs', 300), ('rLodIpCols', 300), ('rLodItRgs', 300), ('rLodItCols', 300), ('rVLevs', 300), ('rVLevCols', 300), ('rVRgs', 300), ('rVRgsCols', 300), ('rAngDiff', 300), ('rAngDiffCol', 300), ('rVolAnglLow', 300), ('rVolAnglColLow', 300), ('rVolAnglLowAbs', 300), ('rVolAnglColLowAbs', 300), ('rVolAnglUp', 300), ('rVolAnglColUp', 300), ('rVolAnglUpAbs', 300), ('rVolAnglColUpAbs', 300), ('rYearRanges', 300), ('rYearCols', 300), ('rCSecRanges', 300), ('rCSecCols', 300), ('rFORRanges', 300), ('rFORCols', 300), ('rFODRanges', 300), ('rFODCols', 300), ('rLPIFRanges', 300), ('rLPIFCols', 300), ('rLPITRanges', 300), ('rLPITCols', 300), ('rAIDRanges', 300), ('rAIDCols', 300), ('rLPENSRanges', 300), ('rLPENSCols', 300), ('rC_SAIFIRanges', 300), ('rC_SAIFICols', 300), ('rCpSAIFIRanges', 300), ('rCpSAIFICols', 300), ('rC_SAIDIRanges', 300), ('rC_SAIDICols', 300), ('rCpSAIDIRanges', 300), ('rCpSAIDICols', 300), ('rC_ENSRanges', 300), ('rC_ENSCols', 300), ('rCpENSRanges', 300), ('rCpENSCols', 300), ('rC_EICRanges', 300), ('rC_EICCols', 300), ('rCpEICRanges', 300), ('rCpEICCols', 300), ('rEnergyRanges', 300), ('rEnergyColours', 300), ('rArcEnergyRanges', 300), ('rArcEnergyColours', 300), ('rCategoryColours', 300), ('rStoLLVavg', 300), ('rStoLLVavgC', 300), ('rStoHLVavg', 300), ('rStoHLVavgC', 300), ('rStoLodAvg', 300), ('rStoLodAvgC', 300), ('rStoLLVmax', 300), ('rStoLLVmaxC', 300), ('rStoHLVmax', 300), ('rStoHLVmaxC', 300), ('rStoLodMax', 300), ('rStoLodMaxC', 300), ('rStoHLVstd', 300), ('rStoHLVstdC', 300), ('rStoLodStd', 300), ('rStoLodStdC', 300), ('rStoVlProb', 300), ('rStoVlProbC', 300), ('rStoVhProb', 300), ('rStoVhProbC', 300), ('rStoLdProb', 300), ('rStoLdProbC', 300), ('rDispSgl', 300), ('rDispSglC', 300), ('rDispSta', 300), ('rDispStaC', 300), ('rSumDispSgl', 300), ('rSumDispSglC', 300), ('rSumDispSta', 300), ('rSumDispStaC', 300), ('rDispSglCost', 300), ('rDispSglCostC', 300), ('rDispStaCost', 300), ('rDispStaCostC', 300), ('rSDispSglCost', 300), ('rSDispSglCostC', 300), ('rSDispStaCost', 300), ('rSDispStaCostC', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('defCol', 400), ('diagramDefaultPalette', 400), ('pBoundary', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "SetColscheme":
        expected = [('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('udefColouring', 401), ('charact', 500)]
    elif schema.name == "ComPfdexport":
        expected = [('versionExport', 300), ('codepage', 302), ('g_file', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('g_objects', 401), ('versionVersion', 401), ('charact', 500)]
    elif schema.name == "ComExppsse":
        expected = [('frawFile', 307), ('fseqFile', 307), ('fdynFile', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComGrp":
        expected = [('sAttr', 302), ('size', 302), ('pos', 302), ('offset1_5', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComHeatmap":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComInterfconf":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComLoadsnapshot":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComModres":
        expected = [('selIndices', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pRes_user', 400), ('charact', 500)]
    elif schema.name == "ComSgllayout":
        expected = [('others', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('neighborStartElems', 400), ('interchangeStartNodes', 400), ('pGrids', 400), ('pShowCompElt', 400), ('pFeeders', 400), ('charact', 500)]
    elif schema.name == "ComCk":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComCoordreport":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_res', 400), ('p_pathCurr', 400), ('p_pathDist', 400), ('charact', 500)]
    elif schema.name == "ComFeedertool":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pStartElm', 400), ('pLinkingElms', 400), ('charact', 500)]
    elif schema.name == "ComFreqresp":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pcomp', 400), ('pdslin', 400), ('pelm', 400), ('pinc', 400), ('pResults', 400), ('charact', 500)]
    elif schema.name == "ComProtreport":
        expected = [('info_select', 302), ('oc_select', 302), ('volt_select', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_selection', 400), ('charact', 500)]
    elif schema.name == "ComShcsweep":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('path', 400), ('res', 400), ('rels', 400), ('charact', 500), ('cmds', 500)]
    elif schema.name == "ComAddlabel":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComAddon":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComCntreport":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('set', 400), ('p_rescnt', 400), ('charact', 500)]
    elif schema.name == "ComDiffoutage":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComSeteval":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComShctrace":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_shc', 400), ('p_event', 400), ('charact', 500)]
    elif schema.name == "ComVsag":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('sel_id', 400), ('p_resvar', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "SetTransf":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComNntrain":
        expected = [('newDataDir', 302), ('nnDir', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('contDataset', 400), ('contNeurNet', 400), ('trainedDataset', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "IntDislm":
        expected = [('xDesc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "SetChavec":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "SetVariable":
        expected = [('filtclass', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "IntSsfolder":
        expected = [('cimRdfId', 302), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComCosim":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('results', 400), ('slackLocation', 400), ('bdyExclusionUser', 400), ('tempSetting', 400), ('pBounds', 401), ('pComInc', 401), ('pBound1', 401), ('pBound2', 401), ('pCoup', 401), ('pTrSetting', 401), ('elmcosim', 401), ('cosimset', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComCosimsetup":
        expected = [('active', 300), ('boundSim', 300), ('runNetwork', 300), ('use_localip', 300), ('boundIp', 302), ('boundPort', 302), ('fmuDescription', 302), ('fmuLicense', 302), ('fmuLocation', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('slackLocation', 400), ('boundary', 400), ('variation', 400), ('pBounds', 401), ('pBound1', 401), ('pBound2', 401), ('pTrSetting', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComIdent":
        expected = [('tmpVals', 300), ('imode', 300), ('init', 300), ('imode_ldf', 300), ('init_ldf', 300), ('param', 302), ('param_ldf', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('comOptimised', 400), ('comOptimised2', 400), ('resIter', 400), ('ptarget', 400), ('pelm', 401), ('pelm_ldf', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "FunDistest":
        expected = [('tmpVals', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('data', 400), ('charact', 500)]
    elif schema.name in ('IntColouring', 'IntFltcases', 'IntFltgroups', 'IntOpt', 'IntScales', 'IntStyle', 'IntUnit', 'SetFoldform', 'SetFoldpage', 'SetSymbols'):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name in ("IntBbone", "IntCablay", "IntDependency", "IntEvtqds"):
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name in ("IntFiltset", "IntPlotstyles", "SetScenario"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name in ("IntRasfolder", "IntRasgroups", "SetViewbookmark"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "IntMeteostat":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "IntTrigger":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "PltVectorplot":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('Internals', 500)]
    elif schema.name == "PltEigenmode":
        expected = [('pSelectedVariables', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('resultFile', 400), ('linkedEigenvaluePlot', 400), ('colourPalette', 400), ('pSelectedGenerators', 401), ('charact', 500)]
    elif schema.name == "PltComplexdata":
        expected = [('dataTableVisible', 300), ('dataTableTrafoOperator', 300), ('dataTableColour', 300), ('dataTableLineStyle', 300), ('dataTableLineWidth', 300), ('unitScalingTableScale', 300), ('complexVariable', 302), ('transformationVariable', 302), ('dataTableLabel', 302), ('unitScalingTableUnit', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('commonResultFile', 400), ('timePointCursor', 400), ('colourPalette', 400), ('dataTableResultFile', 401), ('dataTableElement', 401), ('charact', 500)]
    elif schema.name == "PltEigenvalues":
        expected = [('dataTableVisible', 300), ('dataTableColourStable', 300), ('dataTableColourUnstable', 300), ('dataTableMarkerSize', 300), ('dataTableLabel', 302), ('filterSelectionIndices', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('colourPalette', 400), ('dataTableResultFile', 401), ('charact', 500)]
    elif schema.name == "IntVersion":
        expected = [('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComArcreport":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('resultFile', 400), ('reports', 401), ('charact', 500)]
    elif schema.name == "ComStatsim":
        expected = [('vecTimes', 300), ('vecTimesIgn', 300), ('caseNum', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('results', 400), ('addObjs2Transfer', 400), ('pEvents', 400), ('nnet', 400), ('charact', 500)]
    elif schema.name == "ComRndest":
        expected = [('tmpVals', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('inputGA', 400), ('inputRel', 400), ('inputCha', 400), ('pTimeRange', 400), ('pCorrelation', 400), ('charact', 500)]
    elif schema.name == "ComSto":
        expected = [('stopEstNiv', 300), ('stopEstThr', 300), ('stopStdThr', 300), ('tmpVals', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('comAnalysed', 400), ('comAnalysed2', 400), ('resStats', 400), ('resSamples', 400), ('folderSampleExeRes', 400), ('est', 401), ('estSp', 401), ('mon', 401), ('stopEstMon', 401), ('stopStdMon', 401), ('stopStdEst', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComAuditreport":
        expected = [('colours', 300), ('coordSev', 300), ('trip3ph', 300), ('trip2ph', 300), ('trip1ph', 300), ('trip3phSev', 300), ('trip2phSev', 300), ('trip1phSev', 300), ('clearingTime', 300), ('fctSev', 300), ('vecCritTime', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_res', 400), ('p_sel', 401), ('vecCritElm', 401), ('charact', 500)]
    elif schema.name == "SetFeedertools":
        expected = [('newvolt', 300), ('ph_tech', 300), ('status', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pTypOld', 401), ('pTypNew', 401), ('charact', 500)]
    elif schema.name == "SetScenariosel":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('selScenarios', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "IntSwitching":
        expected = [("MyMatrix", 301), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("Switches", 401), ("Faults", 401), ("charact", 500)]
    elif schema.name == "VisCursor":
        expected = [("root_id", 400), ("fold_id", 400), ("charact", 500), ("Utils", 500)]
    elif schema.name == "VisBdia":
        expected = [('Color', 300), ('Brush', 300), ('userdesc', 302), ('sObjs', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('ResFile', 401), ('pObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisDraw":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('curveTableSampleMarker', 300), ('vColor', 300), ('vStyle', 300), ('vWidth', 300), ('scale', 300), ('cIdx', 300), ('vVarX', 302), ('vVarY', 302), ('userdesc', 302), ('unit', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pPath', 400), ('gObjs', 401), ('ResFile', 401), ('vObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisDrawpq":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('gSplit', 300), ('scale', 300), ('cIdx', 300), ('unit', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('gObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisEigen":
        expected = [('sel_idx', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pRes_user', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisFft":
        expected = [('Color', 300), ('Style', 300), ('Width', 300), ('cIdx', 300), ('dIsNom', 300), ('dValNom', 300), ('Variable', 302), ('userdesc', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('ResFile', 401), ('pObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisGrfnet":
        expected = [('root_id', 400), ('fold_id', 400), ('sglGrf', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisHrm":
        expected = [('Color', 300), ('Style', 300), ('Width', 300), ('cIdx', 300), ('Mag', 302), ('Phi', 302), ('userdesc', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('ResFile', 401), ('pObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisMagndiffplt":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('gSplit', 300), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('gObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisModbar":
        expected = [('pSelSig', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pRes_user', 400), ('pSelGen', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisModphasor":
        expected = [('pSelSig', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pRes_user', 400), ('pSelGen', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisOcplot":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('gSplit', 300), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pPath', 400), ('gRes', 401), ('gObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisPath":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('Variable', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pSelect', 400), ('pStartNode', 400), ('feeder', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisPcompdiffplt":
        expected = [('gColor', 300), ('gStyle', 300), ('gWidth', 300), ('scale', 300), ('cIdx', 300), ('unit', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('gObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisPdc":
        expected = [('Color', 300), ('Style', 300), ('Width', 300), ('cIdx', 300), ('userdesc', 302), ('descx', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('ResFile', 401), ('pObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisPlottz":
        expected = [('fColor', 300), ('fStyle', 300), ('fWidth', 300), ('fCirc', 300), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pPath', 400), ('pRef', 400), ('pRefB', 400), ('p_res', 400), ('fObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisSweepplot":
        expected = [('Color', 300), ('Style', 300), ('Width', 300), ('selectedVars', 302), ('thresholdVars', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('path', 400), ('refDevice', 400), ('Objects', 401), ('thresholdElms', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisSwitch":
        expected = [('root_id', 400), ('fold_id', 400), ('pObj', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisText":
        expected = [('Text', 302), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisVec":
        expected = [('scale', 300), ('vColor', 300), ('vStyle', 300), ('vWidth', 300), ('polar', 300), ('unit', 302), ('xVar', 302), ('yVar', 302), ('userdesc', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pObj', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisVsag":
        expected = [('Color', 300), ('cIdx', 300), ('descx', 302), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('pResFile', 400), ('pObjs', 401), ('charact', 500), ('Utils', 500)]
    elif schema.name == "TypLodwecc":
        expected = [('motor3phA', 300), ('motor1phA', 300), ('motor3phB', 300), ('motor1phB', 300), ('motor3phC', 300), ('motor1phC', 300), ('motor3phD', 300), ('motor1phD', 300), ('TstallvecA', 300), ('VstallvecA', 300), ('TstallvecB', 300), ('VstallvecB', 300), ('TstallvecC', 300), ('VstallvecC', 300), ('TstallvecD', 300), ('VstallvecD', 300), ('typemetadata_version', 302), ('typemetadata_key', 302), ('typemetadata_changeLog', 302), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('doc_id', 400), ('charact', 500)]
    elif schema.name == "TriCont":
        expected = [('scale', 300), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('trival', 400), ('charact', 500)]
    elif schema.name == "ComBoundary":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pRegions', 400), ('pBranches', 400), ('pFiBorder', 400), ('bndfoldname', 400), ('charact', 500)]
    elif schema.name == "EvtTap":
        expected = [('root_id', 400), ('fold_id', 400), ('p_target', 400), ('p_from', 400), ('charact', 500)]
    elif schema.name == "ComRel3":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("p_event", 400),
                    ("sel_grid", 400), ("sel_user", 400), ("sel_backwRec", 400), ("addObjs2Transfer", 400),
                    ("p_resvar", 400), ("p_resenum", 400), ("totTariff", 400), ("loadTariff", 400),
                    ("charact", 500), ("contents", 500)]
    elif schema.name == "TriTime":
        expected = [("scale", 300), ("desc", 302), ("scaleUTC", 306), ("formatUTC", 307),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "VisBitmap":
        expected = [("FileName", 307), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("Utils", 500)]
    elif schema.name == "VisDefcrv":
        expected = [("FileName", 307), ("root_id", 400), ("fold_id", 400), ("typ_id", 400),
                    ("Curves", 401), ("charact", 500), ("Utils", 500)]
    elif schema.name == "VisMeas":
        expected = [('root_id', 400), ('fold_id', 400), ('pObj', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisValue":
        expected = [('top_txt', 302), ('bot_txt', 302), ('root_id', 400), ('fold_id', 400), ('refObj', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "VisXvalue":
        expected = [('lab_text', 302), ('root_id', 400), ('fold_id', 400), ('charact', 500), ('Utils', 500)]
    elif schema.name == "SetVilytpage":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "IntFont":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "IntColpalette":
        expected = [('colours', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ElmCompare":
        expected = [('tmpVals', 300), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "IntDvar":
        expected = [('strval', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('obj_id', 400), ('ptr_to', 400), ('charact', 500)]
    elif schema.name == "ElmFrl":
        expected = [('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('doc_id', 400), ('pOwner', 400), ('pOperator', 400), ('plocbr', 400), ('pload', 400), ('charact', 500)]
    elif schema.name == "ElmFile":
        expected = [('Variable', 302), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('results', 400), ('object', 401), ('charact', 500)]
    elif schema.name == "ComPrjdiff":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('baseprj_id', 400), ('diffprj_id', 400), ('charact', 500)]
    elif schema.name == "ComDsl2mod":
        expected = [('dllName', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('blkobj', 400), ('charact', 500)]
    elif schema.name == "SetPrj":
        expected = [('diagramSearchAttribs', 302), ('sSymbol', 302), ('sBordSym', 302), ('sDefSym', 302), ('overviewDetails', 302), ('drawingToolbarStateSchematic', 302), ('drawingToolbarStateGeographic', 302), ('drawingToolbarStateBlock', 302), ('drawingToolbarStatePlot', 302), ('drawingToolbarStateModelicaClocked', 302), ('drawingToolbarStateModelicaHybrid', 302), ('fontsStr', 302), ('sSubstTyp', 306), ('sSiteTypes', 306), ('extDataDir', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('odbcSettings', 400), ('defaultPlotColourPalette', 400), ('defaultPlotStyle', 400), ('charact', 500)]
    elif schema.name == "TypAsm":
        expected = [('typemetadata_version', 302), ('typemetadata_key', 302), ('typemetadata_changeLog', 302), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('fcharrstr', 400), ('fcharlss', 400), ('doc_id', 400), ('charact', 500)]
    elif schema.name == "ElmShntctrl":
        expected = [('sOpComment', 302), ('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('rembar', 400), ('p_cub', 400), ('doc_id', 400), ('pOwner', 400), ('pOperator', 400), ('pcap', 401), ('charact', 500)]
    elif schema.name == "SetTabgroup":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('tabSet', 401), ('charact', 500), ('contents', 500)]
    elif schema.name == "SetDesktop":
        expected = [('Objectx', 302), ('Variablex', 302), ('descx', 302), ('pfm_type', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('PlotTyp', 400), ('pObjx', 400), ('pRes', 400), ('charact', 500), ('Pages', 500)]
    elif schema.name == "ComDocu":
        expected = [('shw_elm', 302), ('shw_mod', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('set', 400), ('pSelObj', 400), ('charact', 500)]
    elif schema.name == "ComDiff":
        expected = [('deltaval', 300), ('deltacol', 300), ('sname', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComStepres":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('ptarget', 400), ('ptrgpath', 400), ('ptemplat', 400), ('charact', 500)]
    elif schema.name == "ComEd":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComNew":
        expected = [('sSymFile', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pTarget', 400), ('pTarPrj', 400), ('pTarSgl', 400), ('pTarBlk', 400), ('pTarVis', 400), ('pTarGrp', 400), ('charact', 500)]
    elif schema.name == "ComReset":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "SetTime":
        expected = [('desc', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComPfdimport":
        expected = [('cbFileImports', 300), ('g_contents', 302), ('g_path', 302), ('g_selectedFiles', 302), ('codepage', 302), ('g_refs', 302), ('g_licinfo', 302), ('fileNames', 306), ('g_file', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('g_target', 400), ('charact', 500)]
    elif schema.name == "ComWr":
        expected = [('f', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pExpObj', 400), ('charact', 500)]
    elif schema.name == "ComHldf":
        expected = [('hrm_userdef1', 300), ('alpha_userdef1', 300), ('hrm_userdef2', 300), ('alpha_userdef2', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_resvar', 400), ('pInputCont', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComMod":
        expected = [('dirMatl', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('ResultFile', 400), ('pInitCond', 400), ('resultsSimEigen', 400), ('charact', 500)]
    elif schema.name == "IntVec":
        expected = [('V', 300), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('charact', 500)]
    elif schema.name == "ComFsweep":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('p_resvar', 400), ('pInputCont', 400), ('charact', 500)]
    elif schema.name == "ComOpf":
        expected = [('solverParameterNames', 302), ('solverParameterValues', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('setSelLoss', 400), ('pCntcies', 400), ('pResNonOpt', 400), ('pResOpt', 400), ('pBound', 400), ('pTopElms', 400), ('charact', 500)]
    elif schema.name == "ComSimoutage":
        expected = [('studyTime', 300), ('bIgnoreTime', 300), ('timePhases', 300), ('caseNum', 302), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('setExclude', 400), ('addObjs2Transfer', 400), ('pRegion', 400), ('pFilter', 400), ('p_rescnt', 400), ('p_rescntDC', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComVstab":
        expected = [('filename', 307), ('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pComSimoutage', 400), ('p_bus', 400), ('p_tr', 400), ('p_hvdc', 400), ('setfilter', 400), ('pResult', 400), ('pFictitiousGrid', 400), ('charact', 500), ('contents', 500)]
    elif schema.name == "ComExport":
        expected = [("generalKey", 306), ("generalValue", 306), ("fFile", 307), ("dbPasswordEnc", 303),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pDatabase", 400),
                    ("pRes", 400), ("pWhitelist", 400), ("pBlacklist", 400), ("pPer", 400),
                    ("pOp", 400), ("pDpl", 400), ("globTypeLib", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "ComReport":
        expected = [("vecCategories", 302), ("paramsId", 302), ("paramsValue", 302), ("dependencyIds", 302),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("fmTemplate", 400),
                    ("hfTemplate", 400), ("selFltPtr", 400), ("styleGeneral", 400), ("styleToc", 400),
                    ("pgeFormat", 400), ("vecReports", 401), ("fltGroupings", 401), ("custFilters", 401),
                    ("paramsReport", 401), ("dependencyObj", 401), ("charact", 500), ("contents", 500)]
    elif schema.name == "ComRes":
        expected = [("tablename", 302), ("variable", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("pResult", 400), ("database", 400), ("timeSclObj", 400),
                    ("timeRefObj", 400), ("element", 401), ("resultobj", 401), ("charact", 500), ("filter", 500)]
    elif schema.name == "IntScenario":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("charact", 500), ("contents", 500)]
    elif schema.name == "IntPrj":
        expected = [("share_a", 300), ("desc", 302), ("archivingComments", 302), ("archivedBy", 302),
                    ("project_mapped", 306), ("fkey_prefix", 306), ("customPrjDir", 307), ("pfm_files", 307),
                    ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pCase", 400),
                    ("pfm_data_path", 400), ("pfm_plots_path", 400), ("pfm_func_path", 400),
                    ("pfm_online", 400), ("pfm_onlineDig", 400), ("pfm_auto_path", 400), ("pMigrPrj", 400),
                    ("share_g", 401), ("project_id", 401), ("version_id", 401), ("charact", 500), ("contents", 500)]
    elif schema.name in ("ElmPco__4", "ElmPco__17", "ElmPmu__6", "ElmVco__1", "ElmPco__2", "ElmPmu__1", "ElmPmu__17"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("typ_id", 400), ("charact", 500)]
    elif schema.name == "RelFdetalst":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('typ_id', 400), ('charact', 500)]
    elif schema.name == "TypFdetalst":
        expected = [('dataExtBlob', 303), ('root_id', 400), ('fold_id', 400), ('pz01refblock', 400), ('pz02refblock', 400), ('charact', 500)]
    elif schema.name == "RelFdetaegalst":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("typ_id", 400), ("charact", 500)]
    elif schema.name == "TypFdetaegalst":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "SetTrigger":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("ptrigger", 400), ("charact", 500)]
    elif schema.name == "TypLodind":
        expected = [("typemetadata_version", 302), ("typemetadata_key", 302), ("typemetadata_changeLog", 302),
                    ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("fcharrs", 400), ("fcharls", 400), ("fcharrd", 400), ("fcharld", 400),
                    ("doc_id", 400), ("charact", 500)]
    elif schema.name == "ChaScalar":
        expected = [("desc", 302), ("root_id", 400), ("fold_id", 400), ("scale", 400), ("charact", 500)]
    elif schema.name == "IntFaultgrp":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500), ("contents", 500)]
    elif schema.name == "ElmRec":
        expected = [("cimRdfId", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400)]
        expected.extend((name, 400) for name in ("typ_id", "busac", "busdp", "busdm", "doc_id", "pOwner", "pOperator",
                                                 "pctrl", "phvdclcc", "phmc", "p_exttransf", "p_b1phiu", "p_b2phiu", "p_pmeas"))
        expected.append(("charact", 500))
    elif schema.name == "ElmDcu":
        expected = [("cimRdfId", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("bus1", 400), ("doc_id", 400), ("pOwner", 400), ("pOperator", 400), ("charact", 500)]
    elif schema.name == "TypRec":
        expected = [("Im_iv", 300), ("Vm_iv", 300), ("typemetadata_version", 302), ("typemetadata_key", 302),
                    ("typemetadata_changeLog", 302), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("doc_id", 400), ("charact", 500)]
    elif schema.name == "IntCase":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("DPL_sel", 400), ("pRecSstage", 400), ("toolbars", 401), ("toolboxgroups", 401),
                    ("toolboxes", 401), ("charact", 500), ("contents", 500)]
    elif schema.name == "ElmSecctrl":
        expected = [("vpp", 300), ("cimRdfId", 302), ("desc", 302), ("dataExtBlob", 303),
                    ("root_id", 400), ("fold_id", 400), ("rembar", 400), ("pPmeas", 400),
                    ("doc_id", 400), ("pOwner", 400), ("pOperator", 400), ("psym", 401), ("charact", 500)]
    elif schema.name in ("IntDplmap", "IntDplvec"):
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "GrpPage":
        expected = [("backgroundImage", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("colourPalette", 400), ("resultFile", 400), ("plotStyle", 400), ("charact", 500),
                    ("pConts", 500)]
    elif schema.name == "IntPlot":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "SetDeskpage":
        expected = [("pageStateStr", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("pGrph", 400), ("charact", 500), ("pConts", 500)]
    elif schema.name == "ComInc":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("p_resvar", 400),
                    ("p_event", 400), ("p_simscn", 400), ("charact", 500)]
    elif schema.name == "ComStep":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("p_resvar", 400),
                    ("charact", 500)]
    elif schema.name == "ComEcho":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "ComSim":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("charact", 500)]
    elif schema.name == "ComShc":
        expected = [("caseNum", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400)]
        expected.extend((name, 400) for name in ("shcobj", "p_event", "p_vdeIecRes", "p_ansiRes", "p_fullRes",
                                                 "pInputCont", "addObjs2Transfer", "p_simres", "pDCRes", "p_simres_emt"))
        expected.extend((("charact", 500), ("contents", 500)))
    elif schema.name == "ElmOperator":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("charact", 500)]
    elif schema.name == "IntViewbookmark":
        expected = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("pDiagram", 400), ("charact", 500)]
    elif schema.name == "SetAutofilter":
        expected = [("sValue1", 302), ("columnVariable", 302), ("dataExtBlob", 303),
                    ("root_id", 400), ("fold_id", 400), ("colObject", 400), ("charact", 500)]
    elif schema.name == "ElmMut":
        expected = [("desc", 302), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                    ("bus1", 400), ("bus2", 400), ("doc_id", 400), ("pOwner", 400),
                    ("pOperator", 400), ("charact", 500)]
    elif schema.name == "TriFreq":
        expected = [("scale", 300), ("desc", 302), ("dataExtBlob", 303), ("root_id", 400),
                    ("fold_id", 400), ("charact", 500)]
    elif schema.name == "TypHmccur":
        expected = [(name, 300) for name in TypHmccur.vector_names]
        expected.append(("k012mat", 301))
        expected.extend((name, 302) for name in TypHmccur.text_names)
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("charact", 500)))
    else:
        return None
    actual_layout: list[tuple[str, int]] = [(field.name, field.kind) for field in fields]
    alternate_layout: list[tuple[str, int]] = list(expected)
    if schema.name in ("ComImport", "ComExport"):
        alternate_layout = [(name, 302 if name in ("generalKey", "generalValue") else kind) for name, kind in expected]
    elif schema.name == "ComShc":
        alternate_layout = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("shcobj", 400),
                            ("p_event", 400), ("p_simres", 400), ("pDCRes", 400), ("p_simres_emt", 400),
                            ("charact", 500), ("contents", 500)]
    elif schema.name == "SetPrj":
        alternate_layout = [("diagramSearchAttribs", 302), ("sSubstTyp", 302), ("sSymbol", 302), ("sBordSym", 302),
                            ("sDefSym", 302), ("sSiteTypes", 302), ("overviewDetails", 302),
                            ("drawingToolbarStateSchematic", 302), ("drawingToolbarStateGeographic", 302),
                            ("drawingToolbarStateBlock", 302), ("drawingToolbarStatePlot", 302),
                            ("drawingToolbarStateModelica", 302), ("fontsStr", 302), ("extDataDir", 307),
                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                            ("defaultPlotColourPalette", 400), ("defaultPlotStyle", 400), ("charact", 500)]
    elif schema.name == "ComPfdimport":
        alternate_layout = [("g_contents", 302), ("g_path", 302), ("g_refs", 302), ("codepage", 302),
                            ("g_licinfo", 302), ("g_file", 307), ("dataExtBlob", 303), ("root_id", 400),
                            ("fold_id", 400), ("g_target", 400), ("charact", 500)]
    elif schema.name == "ComPfdexport":
        alternate_layout = [("versionExport", 300), ("cbFileExports", 300), ("fileNames", 306),
                            ("g_file", 307), ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                            ("g_objects", 401), ("versionVersion", 401), ("charact", 500)]
    elif schema.name == "IntPrj":
        alternate_layout = [("share_a", 300), ("desc", 302), ("project_mapped", 302), ("fkey_prefix", 302),
                            ("archivingComments", 302), ("archivedBy", 302), ("pfm_files", 307),
                            ("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("pCase", 400),
                            ("pfm_data_path", 400), ("pfm_plots_path", 400), ("pfm_func_path", 400),
                            ("pfm_online", 400), ("pfm_onlineDig", 400), ("pfm_auto_path", 400), ("pMigrPrj", 400),
                            ("share_g", 401), ("project_id", 401), ("version_id", 401), ("charact", 500), ("contents", 500)]
    else:
        pass
    if not fields or fields[0].offset < 0 or actual_layout not in (expected, alternate_layout):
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
                if schema.name == "IntSwitching":
                    result["MyMatrix:SIZECOL"] = columns
                elif schema.name == "TypHmccur":
                    result["k012mat:SIZECOL"] = columns
                else:
                    pass
        elif field.kind == 302:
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
                if ((schema.name in ("ComImport", "ComExport") and field.name in ("generalKey", "generalValue"))
                        or (schema.name == "IntPrj" and field.name in ("project_mapped", "fkey_prefix"))
                        or (schema.name == "SetPrj" and field.name in ("sSubstTyp", "sSiteTypes"))):
                    result[field.name] = text_value.split("\n") if text_value else list()
                else:
                    result[field.name] = text_value
        elif field.kind == 306 and schema.name in ("IntPrj", "ComExport", "ComImport", "ComPfdimport", "ComPfdexport", "SetPrj", "TriTime"):
            if cursor + 4 > end:
                return None
            else:
                count = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 4:
                return None
            else:
                strings: list[str] = list()
            for index in range(count):
                if cursor + 4 > end:
                    return None
                else:
                    length = struct.unpack_from("<I", data, cursor)[0]
                    cursor += 4
                if length > end - cursor:
                    return None
                else:
                    strings.append(decode_pfd_text(data[cursor:cursor + length]))
                    cursor += length
            result[field.name] = strings
        elif field.kind == 307 and schema.name in ("IntPrj", "ComExport", "ComImport", "ComPsse", "ComVstab", "ComMod", "ComPfdimport", "ComWr", "ComNew", "SetPrj", "ComPfdexport", "ComExppsse", "ComCosimsetup", "VisBitmap", "VisDefcrv", "TriTime"):
            if cursor + 4 > end:
                return None
            else:
                length = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                result[field.name] = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
        elif field.kind == 307 and schema.name in ("ComShc", "GrpPage"):
            if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
                return None
            else:
                cursor += 4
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
        elif ((schema.name == "ElmPvsys" and field.kind == 400 and field.name not in ("root_id", "fold_id"))
              or (schema.name == "ComRel3" and field.name in ("p_event", "sel_grid", "sel_user", "sel_backwRec", "addObjs2Transfer", "p_resvar", "p_resenum", "totTariff", "loadTariff"))
              or (schema.name == "VisDefcrv" and field.name == "typ_id")
              or ((schema.name == "TypLodwecc" and field.name in ('doc_id',)))
              or ((schema.name == "TriCont" and field.name in ('trival',)))
              or ((schema.name == "ComBoundary" and field.name in ('pRegions', 'pBranches', 'pFiBorder', 'bndfoldname')))
              or ((schema.name == "EvtTap" and field.name in ('p_target', 'p_from')))
              or ((schema.name == "VisBdia" and field.name in ('typ_id',)))
              or ((schema.name == "VisDraw" and field.name in ('typ_id', 'pPath')))
              or ((schema.name == "VisDrawpq" and field.name in ('typ_id',)))
              or ((schema.name == "VisEigen" and field.name in ('typ_id', 'pRes_user')))
              or ((schema.name == "VisFft" and field.name in ('typ_id',)))
              or ((schema.name == "VisGrfnet" and field.name in ('sglGrf',)))
              or ((schema.name == "VisHrm" and field.name in ('typ_id',)))
              or ((schema.name == "VisMagndiffplt" and field.name in ('typ_id',)))
              or ((schema.name == "VisModbar" and field.name in ('typ_id', 'pRes_user')))
              or ((schema.name == "VisModphasor" and field.name in ('typ_id', 'pRes_user')))
              or ((schema.name == "VisOcplot" and field.name in ('typ_id', 'pPath')))
              or ((schema.name == "VisPath" and field.name in ('typ_id', 'pSelect', 'pStartNode')))
              or ((schema.name == "VisPcompdiffplt" and field.name in ('typ_id',)))
              or ((schema.name == "VisPdc" and field.name in ('typ_id',)))
              or ((schema.name == "VisPlottz" and field.name in ('typ_id', 'pPath', 'pRef', 'pRefB', 'p_res')))
              or ((schema.name == "VisSweepplot" and field.name in ('typ_id', 'path', 'refDevice')))
              or ((schema.name == "VisSwitch" and field.name in ('pObj',)))
              or ((schema.name == "VisVec" and field.name in ('typ_id',)))
              or ((schema.name == "VisVsag" and field.name in ('typ_id', 'pResFile')))
              or ((schema.name == "ComArcreport" and field.name in ('resultFile',)))
              or ((schema.name == "ComStatsim" and field.name in ('results', 'addObjs2Transfer', 'pEvents', 'nnet')))
              or ((schema.name == "ComRndest" and field.name in ('inputGA', 'inputRel', 'inputCha', 'pTimeRange', 'pCorrelation')))
              or ((schema.name == "ComSto" and field.name in ('comAnalysed', 'comAnalysed2', 'resStats', 'resSamples', 'folderSampleExeRes')))
              or ((schema.name == "ComAuditreport" and field.name in ('p_res',)))
              or ((schema.name == "ComNntrain" and field.name in ('contDataset', 'contNeurNet', 'trainedDataset')))
              or ((schema.name == "ComCntreport" and field.name in ('set', 'p_rescnt')))
              or ((schema.name == "ComShctrace" and field.name in ('p_shc', 'p_event')))
              or ((schema.name == "ComVsag" and field.name in ('sel_id', 'p_resvar')))
              or ((schema.name == "ComCoordreport" and field.name in ('p_res', 'p_pathCurr', 'p_pathDist')))
              or ((schema.name == "ComFeedertool" and field.name in ('pStartElm', 'pLinkingElms')))
              or ((schema.name == "ComFreqresp" and field.name in ('pcomp', 'pdslin', 'pelm', 'pinc', 'pResults')))
              or ((schema.name == "ComProtreport" and field.name in ('p_selection',)))
              or ((schema.name == "ComShcsweep" and field.name in ('path', 'res', 'rels')))
              or (schema.name == "PltEigenmode" and field.name in ('resultFile', 'linkedEigenvaluePlot', 'colourPalette'))
              or (schema.name == "PltComplexdata" and field.name in ('commonResultFile', 'timePointCursor', 'colourPalette'))
              or (schema.name == "PltEigenvalues" and field.name in ('colourPalette',))
              or (schema.name == "ComModres" and field.name == "pRes_user")
              or (schema.name == "ComSgllayout" and field.name in ("neighborStartElems", "interchangeStartNodes", "pGrids", "pShowCompElt", "pFeeders"))
              or (schema.name == "ComCosim" and field.name in ("results", "slackLocation", "bdyExclusionUser", "tempSetting"))
              or (schema.name == "ComCosimsetup" and field.name in ("slackLocation", "boundary", "variation"))
              or (schema.name == "SetColours" and field.name in ("defCol", "diagramDefaultPalette"))
              or (schema.name == "ComIdent" and field.name in ("comOptimised", "comOptimised2", "resIter", "ptarget"))
              or (schema.name == "FunDistest" and field.name == "data")
              or (schema.name == "VisMeas" and field.name == "pObj")
              or (schema.name == "VisValue" and field.name == "refObj")
              or (schema.name == "IntDvar" and field.name in ("obj_id", "ptr_to"))
              or (schema.name == "ElmFrl" and field.name in ("typ_id", "doc_id", "pOwner", "pOperator", "plocbr", "pload"))
              or (schema.name == "ElmFile" and field.name == "results")
              or (schema.name == "ComPrjdiff" and field.name in ("baseprj_id", "diffprj_id"))
              or (schema.name == "ComDsl2mod" and field.name == "blkobj")
              or (schema.name == "SetPrj" and field.name in ("odbcSettings", "defaultPlotColourPalette", "defaultPlotStyle"))
              or (schema.name == "TypAsm" and field.name in ("fcharrstr", "fcharlss", "doc_id"))
              or (schema.name == "ElmShntctrl" and field.name in ("rembar", "p_cub", "doc_id", "pOwner", "pOperator"))
              or (schema.name == "ComSh" and field.name in ("set", "pSelObj", "pSelVars", "p_resEig", "p_rescnt", "p_rescab", "p_resptdf", "p_resOpf", "p_resOpfNon", "p_resFlkr", "p_resOrcs"))
              or (schema.name == "SetDesktop" and field.name in ("PlotTyp", "pObjx", "pRes"))
              or (schema.name == "ComDocu" and field.name in ("set", "pSelObj"))
              or (schema.name == "ComStepres" and field.name in ("ptarget", "ptrgpath", "ptemplat"))
              or (schema.name == "ComNew" and field.name in ("pTarget", "pTarPrj", "pTarSgl", "pTarBlk", "pTarVis", "pTarGrp"))
              or (schema.name == "ComPfdimport" and field.name == "g_target")
              or (schema.name == "ComWr" and field.name == "pExpObj")
              or (schema.name == "ComDbupd" and field.name in ('sel_user', 'sel_filter'))
              or (schema.name == "ComHldf" and field.name in ('p_resvar', 'pInputCont'))
              or (schema.name == "ComMod" and field.name in ('ResultFile', 'pInitCond', 'resultsSimEigen'))
              or (schema.name == "ComNmink" and field.name in ('sel_user', 'sel_filter', 'sel_folder'))
              or (schema.name == "ComFsweep" and field.name in ('p_resvar', 'pInputCont'))
              or (schema.name == "ComOpf" and field.name in ('setSelLoss', 'pCntcies', 'pResNonOpt', 'pResOpt', 'pBound', 'pTopElms'))
              or (schema.name == "ComSimoutage" and field.name in ('setExclude', 'addObjs2Transfer', 'pRegion', 'pFilter', 'p_rescnt', 'p_rescntDC'))
              or (schema.name == "ComVstab" and field.name in ('pComSimoutage', 'p_bus', 'p_tr', 'p_hvdc', 'setfilter', 'pResult', 'pFictitiousGrid'))
              or (schema.name == "TypLodind" and field.name in ("fcharrs", "fcharls", "fcharrd", "fcharld", "doc_id"))
              or (schema.name == "ChaScalar" and field.name == "scale")
              or (schema.name == "RelFdetalst" and field.name == "typ_id")
              or (schema.name == "TypFdetalst" and field.name in ("pz01refblock", "pz02refblock"))
              or (schema.name == "RelFdetaegalst" and field.name == "typ_id")
              or (schema.name == "SetTrigger" and field.name == "ptrigger")
              or (schema.name == "ComImport" and field.name in ("targpath", "prjTemplate", "pAddPrj", "pDatabase",
                                                             "predeflib", "globTypeLib"))
              or (schema.name == "ComPsse" and field.name == "targpath")
              or (schema.name == "ComBalance" and field.name in ("startElm", "fixedElts"))
              or (schema.name == "ComExport" and field.name in ("pDatabase", "pRes", "pWhitelist", "pBlacklist",
                                                             "pPer", "pOp", "pDpl", "globTypeLib"))
              or (schema.name == "ElmRec" and field.name in ("typ_id", "busac", "busdp", "busdm", "doc_id", "pOwner",
                                                           "pOperator", "pctrl", "phvdclcc", "phmc", "p_exttransf",
                                                           "p_b1phiu", "p_b2phiu", "p_pmeas"))
              or (schema.name == "ElmDcu" and field.name in ("bus1", "doc_id", "pOwner", "pOperator"))
              or (schema.name == "TypRec" and field.name == "doc_id")
              or (schema.name in ("ElmPco__4", "ElmPco__17", "ElmPmu__6", "ElmVco__1", "ElmPco__2", "ElmPmu__1", "ElmPmu__17") and field.name == "typ_id")
              or (schema.name == "IntPrj" and field.name in ("pCase", "pfm_data_path", "pfm_plots_path", "pfm_func_path",
                                                           "pfm_online", "pfm_onlineDig", "pfm_auto_path", "pMigrPrj"))
              or (schema.name == "ComReport" and field.name in ("fmTemplate", "hfTemplate", "selFltPtr",
                                                             "styleGeneral", "styleToc", "pgeFormat"))
              or (schema.name == "ComRes" and field.name in ("pResult", "database", "timeSclObj", "timeRefObj"))
              or (schema.name == "IntCase" and field.name in ("DPL_sel", "pRecSstage"))
              or (schema.name == "ElmSecctrl" and field.name in ("rembar", "pPmeas", "doc_id", "pOwner", "pOperator"))
              or (schema.name == "GrpPage" and field.name in ("colourPalette", "resultFile", "plotStyle"))
              or (schema.name == "SetDeskpage" and field.name == "pGrph")
              or (schema.name == "ComInc" and field.name in ("p_resvar", "p_event", "p_simscn"))
              or (schema.name == "ComStep" and field.name == "p_resvar")
              or (schema.name == "ComShc" and field.name in ("shcobj", "p_event", "p_vdeIecRes", "p_ansiRes",
                                                           "p_fullRes", "pInputCont", "addObjs2Transfer", "p_simres",
                                                           "pDCRes", "p_simres_emt"))
              or (schema.name == "IntViewbookmark" and field.name == "pDiagram")
              or (schema.name == "SetAutofilter" and field.name == "colObject")
              or (schema.name == "ElmMut" and field.name in ("bus1", "bus2", "doc_id", "pOwner", "pOperator"))
              or (schema.name == "ElmCabsys" and field.name in ("typ_id", "pRoute"))
              or (schema.name == "TypCabsys" and field.name == "doc_id")
              or (schema.name == "TypHmccur" and field.name == "doc_id")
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
        elif ((schema.name == "VisDefcrv" and field.name == "Curves")
              or ((schema.name == "VisBdia" and field.name in ('ResFile', 'pObjs')))
              or ((schema.name == "VisDraw" and field.name in ('gObjs', 'ResFile', 'vObjs')))
              or ((schema.name == "VisDrawpq" and field.name in ('gObjs',)))
              or ((schema.name == "VisFft" and field.name in ('ResFile', 'pObjs')))
              or ((schema.name == "VisHrm" and field.name in ('ResFile', 'pObjs')))
              or ((schema.name == "VisMagndiffplt" and field.name in ('gObjs',)))
              or ((schema.name == "VisModbar" and field.name in ('pSelGen',)))
              or ((schema.name == "VisModphasor" and field.name in ('pSelGen',)))
              or ((schema.name == "VisOcplot" and field.name in ('gRes', 'gObjs')))
              or ((schema.name == "VisPath" and field.name in ('feeder',)))
              or ((schema.name == "VisPcompdiffplt" and field.name in ('gObjs',)))
              or ((schema.name == "VisPdc" and field.name in ('ResFile', 'pObjs')))
              or ((schema.name == "VisPlottz" and field.name in ('fObjs',)))
              or ((schema.name == "VisSweepplot" and field.name in ('Objects', 'thresholdElms')))
              or ((schema.name == "VisVec" and field.name in ('pObj',)))
              or ((schema.name == "VisVsag" and field.name in ('pObjs',)))
              or (schema.name == "IntSwitching" and field.name in ("Switches", "Faults"))
              or ((schema.name == "ComArcreport" and field.name in ('reports',)))
              or ((schema.name == "ComSto" and field.name in ('est', 'estSp', 'mon', 'stopEstMon', 'stopStdMon', 'stopStdEst')))
              or ((schema.name == "ComAuditreport" and field.name in ('p_sel', 'vecCritElm')))
              or ((schema.name == "SetFeedertools" and field.name in ('pTypOld', 'pTypNew')))
              or ((schema.name == "SetScenariosel" and field.name in ('selScenarios',)))
              or (schema.name == "PltEigenmode" and field.name in ('pSelectedGenerators',))
              or (schema.name == "PltComplexdata" and field.name in ('dataTableResultFile', 'dataTableElement'))
              or (schema.name == "PltEigenvalues" and field.name in ('dataTableResultFile',))
              or (schema.name == "ComCosim" and field.name in ('pBounds', 'pComInc', 'pBound1', 'pBound2', 'pCoup', 'pTrSetting', 'elmcosim', 'cosimset'))
              or (schema.name == "ComCosimsetup" and field.name in ('pBounds', 'pBound1', 'pBound2', 'pTrSetting'))
              or (schema.name == "SetColours" and field.name == "pBoundary")
              or (schema.name == "SetColscheme" and field.name == "udefColouring")
              or (schema.name == "ComIdent" and field.name in ("pelm", "pelm_ldf"))
              or (schema.name == "ComPfdexport" and field.name in ("g_objects", "versionVersion"))
              or (schema.name == "ElmFile" and field.name == "object")
              or (schema.name == "ElmShntctrl" and field.name == "pcap")
              or (schema.name == "ComSh" and field.name == "pSelGen")
              or (schema.name == "SetTabgroup" and field.name == "tabSet")
              or (schema.name == "IntPrj" and field.name in ("share_g", "project_id", "version_id"))
              or (schema.name == "ComReport" and field.name in ("vecReports", "fltGroupings", "custFilters",
                                                             "paramsReport", "dependencyObj"))
              or (schema.name == "ComRes" and field.name in ("element", "resultobj"))
              or (schema.name == "IntCase" and field.name in ("toolbars", "toolboxgroups", "toolboxes"))
              or (schema.name == "ElmSecctrl" and field.name == "psym")
              or (schema.name == "ElmCabsys" and field.name == "plines")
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


def read_load_shedding_type(data: bytes, start: int, size: int, schema: Schema) -> dict[str, Any] | None:
    """Decode fixed load-shedding curves and type metadata.

    :param data: Decoded PFD bytes.
    :param start: Beginning of the source record.
    :param size: Size of the source record.
    :param schema: Embedded class schema.
    :return: Decoded fields, or None when the layout or data is invalid.
    """
    fields: dict[str, Any] | None = read_electrical_type_data(data, start, size, schema)
    arrays: list[Field] = [field for field in schema.fields if field.kind == 202]
    fixed: set[str] = {prop.name for prop in TypFrl.properties_list}
    fixed.difference_update(("ID", "fold_id", "root_id", "doc_id"))
    actual: set[str] = {field.name for field in schema.fields if field.kind < 300 and field.kind != 202}
    if (schema.name != "TypFrl" or fields is None or fixed != actual
            or [(field.name, field.width) for field in arrays] != [(name, 5) for name in TypFrl.vector_names]
            or not all(field.offset >= 0 and field.offset + 20 <= size for field in arrays)):
        return None
    else:
        for field in arrays:
            values: tuple[float, ...] = struct.unpack_from("<5f", data, start + field.offset)
            if not all(math.isfinite(value) for value in values):
                return None
            else:
                fields[f"{field.name}:SIZEROW"] = 5
                for index, value in enumerate(values):
                    fields[f"{field.name}:{index}"] = value
        return fields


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
    elif schema.name == "TypFlicker":
        expected = [(name, 300) for name in TypFlicker.vector_names]
        expected.extend((name, 302) for name in names)
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("charact", 500)))
    elif schema.name == "TypFrl":
        expected = [(name, 302) for name in names]
        expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                         ("doc_id", 400), ("charact", 500)))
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
    if schema.name in ("TypVtsec", "TypFlicker"):
        vector_names: tuple[str, ...] = ("sectaps",) if schema.name == "TypVtsec" else TypFlicker.vector_names
        for vector_name in vector_names:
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
            if not all(math.isfinite(value) for value in vector):
                return None
            else:
                result[f"{vector_name}:SIZEROW"] = count
                for index, value in enumerate(vector):
                    result[f"{vector_name}:{index}"] = value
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
    if schema.name in ("TypBar", "TypVtsec", "TypFrl", "TypFlicker"):
        if cursor + 4 > end or data[cursor:cursor + 4] != bytes(4):
            return None
        else:
            cursor += 4
    else:
        pass
    references: tuple[str, ...] = ("root_id", "doc_id", "pStoch") if schema.name == "TypBar" else (
        ("root_id", "doc_id") if schema.name in ("TypVtsec", "TypFrl", "TypFlicker") else ("root_id",))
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
    elif schema.name == "VisPlot2":
        numeric = ("Color", "Style", "Width", "dIsNom", "dValNom", "cIdx", "iPlot")
        text_names = ("Variable", "Variablex", "userdesc", "descx")
        scalar_refs = ("typ_id", "pObjx")
        vector_refs = ("ResFile", "pObjs")
        text_arrays = tuple()
        final_field = "Utils"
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
    alternate: list[tuple[str, int]] = list(expected)
    if schema.name == "PltDataseries":
        alternate = [(name, 300) for name in numeric]
        alternate.extend((name, 302) for name in text_arrays)
        alternate.extend((name, 302) for name in text_names)
        alternate.append(("dataExtBlob", 303))
        alternate.extend((("root_id", 400), ("fold_id", 400)))
        alternate.extend((name, 400) for name in scalar_refs)
        alternate.extend((name, 401) for name in vector_refs)
        alternate.extend((("charact", 500), (final_field, 500)))
    else:
        pass
    if (not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] not in (expected, alternate)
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
    for field in (item for item in fields if item.kind in (302, 306)):
        if cursor + 4 > end:
            return None
        else:
            count_or_length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if field.kind == 302:
            if count_or_length > end - cursor:
                return None
            else:
                text_value: str = decode_pfd_text(data[cursor:cursor + count_or_length])
                cursor += count_or_length
                lines: list[str] = text_value.split("\n") if text_value else list()
                result[f"{field.name}:SIZEROW"] = len(lines)
                for index, line in enumerate(lines):
                    result[f"{field.name}:{index}"] = line
        elif count_or_length > (end - cursor) // 4:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = count_or_length
            for index in range(count_or_length):
                if cursor + 4 > end:
                    return None
                else:
                    length: int = struct.unpack_from("<I", data, cursor)[0]
                    cursor += 4
                if length > end - cursor:
                    return None
                else:
                    result[f"{field.name}:{index}"] = decode_pfd_text(data[cursor:cursor + length])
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
    expected_without_odbc: list[tuple[str, int]] = [item for item in expected if item[0] != "dbOdbcSettings"]
    if (schema.name != "ElmRes" or not fields or fields[0].offset < 0
            or [(field.name, field.kind) for field in fields] not in (expected, expected_without_odbc)):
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
    reference_names: tuple[str, ...] = tuple(field.name for field in fields if field.kind == 400 and field.name != "fold_id")
    if cursor + 4 + 8 * len(reference_names) > end or data[cursor:cursor + 4] != bytes(4):
        return None
    else:
        refs: tuple[int, ...] = struct.unpack_from(f"<{len(reference_names)}Q", data, cursor + 4)
        cursor += 4 + 8 * len(reference_names)
        for name, reference in zip(reference_names, refs):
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
    alternate: list[tuple[str, int]] = list(expected)
    if schema.name == "SetFilt":
        alternate = [item for item in expected if item[0] not in ("ptrName", "cmpObj")]
    else:
        pass
    if not fields or [(field.name, field.kind) for field in fields] not in (expected, alternate) or fields[0].offset < 0:
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    if schema.name == "SetFilt":
        for name in (field.name for field in fields if field.kind == 302):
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
        reference_names: tuple[str, ...] = tuple(field.name for field in fields if field.kind == 400 and field.name not in ("root_id", "fold_id"))
        if cursor + 8 * len(reference_names) != end:
            return None
        else:
            refs: tuple[int, ...] = struct.unpack_from(f"<{len(reference_names)}Q", data, cursor)
            for name, reference in zip(reference_names, refs):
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
    expected_without_copyright: list[tuple[str, int]] = [item for item in expected if item[0] != "sCopyright"]
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] not in (expected, expected_without_copyright):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in (item for item in fields if item.kind == 302):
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
    for field in (item for item in fields if item.kind == 401):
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


def read_model_type(data: bytes, start: int, size: int, schema: Schema,
                    known_ids: set[int]) -> dict[str, Any] | None:
    """Decode validated Modelica model-type arrays, text and references.

    :param data: Decoded PFD bytes.
    :param start: Source record offset.
    :param size: Source record size.
    :param schema: Embedded source schema.
    :param known_ids: Local and external object identifiers.
    :return: Decoded variable fields, or None when the layout is unsupported.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    fixed_arrays: list[Field] = [field for field in schema.fields if field.kind in (201, 202)]
    scalar_names: set[str] = {prop.name for prop in TypMdl.properties_list}
    expected: list[tuple[str, int]] = [(name, 300) for name in TypMdl.pfd_vector_names]
    expected.extend((name, 302) for name in TypMdl.pfd_scalar_text_names)
    expected.extend((name, 306) for name in TypMdl.pfd_text_vector_names)
    expected.extend((name, 307) for name in TypMdl.pfd_path_names)
    expected.extend((("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("configScript", 400),
                     ("blockTypeRef", 401), ("charact", 500), ("contents", 500)))
    if (start < 0 or size < 0 or start > len(data) or size > len(data) - start or not fields
            or fields[0].offset < 0 or fields[0].offset > size
            or [(field.name, field.kind) for field in fields] != expected
            or any(field.name not in scalar_names for field in fields if field.kind in (302, 307))
            or [(field.name, field.kind, field.width) for field in fixed_arrays] != [("applyLocalInit", 201, 1)]
            or fixed_arrays[0].offset < 0 or fixed_arrays[0].offset + 4 > fields[0].offset):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = {"applyLocalInit": [struct.unpack_from("<i", data, start + fixed_arrays[0].offset)[0]]}
    for field in fields:
        if field.kind in (300, 302, 303, 306, 307, 401):
            if cursor + 4 > end:
                return None
            else:
                count: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if field.kind in (300, 401):
                if count > (end - cursor) // 8:
                    return None
                else:
                    values: tuple[Any, ...] = struct.unpack_from(f"<{count}{'d' if field.kind == 300 else 'Q'}", data, cursor)
                    cursor += count * 8
                if field.kind == 300:
                    if not all(math.isfinite(value) for value in values):
                        return None
                    else:
                        result[field.name] = list(values)
                elif any(value and value not in known_ids for value in values):
                    return None
                else:
                    result[field.name] = [str(value) if value else None for value in values]
            elif field.kind == 306:
                if count > (end - cursor) // 4:
                    return None
                else:
                    strings: list[str] = list()
                for index in range(count):
                    if cursor + 4 > end:
                        return None
                    else:
                        length: int = struct.unpack_from("<I", data, cursor)[0]
                        cursor += 4
                    if length > end - cursor:
                        return None
                    else:
                        strings.append(decode_pfd_text(data[cursor:cursor + length]))
                        cursor += length
                result[field.name] = strings
            elif count > end - cursor:
                return None
            else:
                result[field.name] = (data[cursor:cursor + count] if field.kind == 303
                                      else decode_pfd_text(data[cursor:cursor + count]))
                cursor += count
        elif field.kind == 400 and field.name != "fold_id":
            if cursor + 8 > end:
                return None
            else:
                reference: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
            if reference and field.name != "root_id" and reference not in known_ids:
                return None
            elif reference:
                result[field.name] = str(reference)
            else:
                pass
        elif field.kind == 500 or field.kind == 400 and field.name == "fold_id":
            pass
        else:
            return None
    if cursor != end:
        return None
    else:
        return result


def read_external_model(data: bytes, start: int, size: int, schema: Schema,
                        known_ids: set[int]) -> dict[str, Any] | None:
    """Read a Modelica or FMU instance, retaining its binary attributes.

    :param data: Decoded PFD bytes.
    :param start: Source record offset.
    :param size: Source record size.
    :param schema: Embedded object schema.
    :param known_ids: Local and external object identifiers.
    :return: Decoded source fields, or None if the layout is invalid.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    expected: list[tuple[str, int]] = [("arrayName", 302), ("desc", 302), ("checksum", 302),
                                      ("attrs", 303), ("dataExtBlob", 303), ("root_id", 400),
                                      ("fold_id", 400), ("typ_id", 400), ("arrayObject", 401),
                                      ("charact", 500), ("contents", 500)]
    if (start < 0 or size < 0 or start > len(data) or size > len(data) - start or not fields
            or fields[0].offset < 0 or fields[0].offset > size
            or [(field.name, field.kind) for field in fields] != expected):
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
            value: bytes = data[cursor:cursor + length]
            result[field.name] = decode_pfd_text(value) if field.kind == 302 else value
            cursor += length
    if cursor + 20 > end:
        return None
    else:
        root_id: int
        type_id: int
        count: int
        root_id, type_id, count = struct.unpack_from("<QQI", data, cursor)
        cursor += 20
    if count > (end - cursor) // 8 or cursor + count * 8 != end:
        return None
    else:
        references: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
    if (type_id and type_id not in known_ids) or any(value and value not in known_ids for value in references):
        return None
    else:
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
        if type_id:
            result["typ_id"] = str(type_id)
        else:
            pass
        result["arrayObject"] = [str(value) if value else None for value in references]
        return result


def read_variable_text(data: bytes, start: int, size: int, schema: Schema,
                       known_ids: set[int]) -> dict[str, Any] | None:
    """Read numerical arrays and text only when the complete record validates.

    :param data: Decoded PFD bytes.
    :param start: Source record offset.
    :param size: Source record size.
    :param schema: Embedded class schema.
    :param known_ids: Local and external object identifiers.
    :return: Arrays and text fields, or None for an unsupported or malformed record.
    """
    fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if (start < 0 or size < 0 or start > len(data) or size > len(data) - start or not fields
            or fields[0].offset < 0 or fields[0].offset > size):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields:
        if field.kind in (300, 301):
            header: int = 8 if field.kind == 301 else 4
            if cursor + header > end:
                return None
            else:
                rows: int = struct.unpack_from("<I", data, cursor)[0]
                columns: int = struct.unpack_from("<I", data, cursor + 4)[0] if field.kind == 301 else 1
                cursor += header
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
                    result[f"{field.name}:SIZECOL"] = columns
        elif field.kind in (302, 303, 307):
            if cursor + 4 > end:
                return None
            else:
                length: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor or field.kind == 303 and length:
                return None
            else:
                if field.kind in (302, 307):
                    result[field.name] = decode_pfd_text(data[cursor:cursor + length])
                else:
                    pass
                cursor += length
        elif field.kind == 400 and field.name != "fold_id":
            if cursor + 8 > end:
                return None
            else:
                reference: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
            if reference and field.name != "root_id" and reference not in known_ids:
                return None
            elif reference:
                result[field.name] = str(reference)
            else:
                pass
        elif field.kind == 401:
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
            if any(reference and reference not in known_ids for reference in references):
                return None
            else:
                result[field.name] = [str(reference) if reference else None for reference in references]
        elif field.kind in (500, 400) and (field.kind == 500 or field.name == "fold_id"):
            pass
        else:
            return None
    if cursor != end:
        return None
    else:
        return result


def read_tower_references(data: bytes, start: int, size: int, schema: Schema,
                          known_ids: set[int]) -> dict[str, Any] | None:
    """Read tower numerical data and references from a validated record.

    :param data: Decoded PFD bytes.
    :param start: Beginning of the source record.
    :param size: Source record size.
    :param schema: Embedded tower schema.
    :param known_ids: Local and external object identifiers.
    :return: Numerical arrays and references, or None for an unsupported layout.
    """
    if start < 0 or size < 0 or start > len(data) or size > len(data) - start:
        return None
    else:
        fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
    if schema.name == "TypTow":
        names: tuple[str, ...] = ("ktrto", "nphas", "systpCct")
        matrices: tuple[str, ...] = ("xy_e", "xy_c", "R_c", "X_c", "R_c0", "X_c0", "R_c1", "X_c1",
                                     "L_c", "L_c0", "L_c1", "G_c", "B_c", "G_c0", "B_c0", "G_c1",
                                     "B_c1", "C_c", "C_c0", "C_c1")
        expected: list[tuple[str, int]] = [(name, 300) for name in names]
        expected.extend((name, 301) for name in matrices)
        expected.extend((name, 302) for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "desc"))
        alternate: list[tuple[str, int]] = expected + [("desc_c", 306)]
        suffix: list[tuple[str, int]] = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400),
                                         ("doc_id", 400), ("pStoch", 400), ("pcond_e", 401),
                                         ("pcond_c", 401), ("charact", 500)]
    elif schema.name == "ElmTow":
        names = ("towdist", "sag_e", "dpolar", "sag_c", "transp", "dphasing", "pos1", "pos2", "couplen",
                 "pzs", "pys", "pa", "pTa", "grpPoles", "dtmp", "adcFR", "polesZ_Re", "polesZ_Im",
                 "resZ_Re", "resZ_Im", "polesY_Re", "polesY_Im", "resY_Re", "resY_Im", "polesA_Re",
                 "polesA_Im", "resA_Re", "resA_Im", "delayIdx", "summandDelayIdx", "adc")
        matrices = ("tmat", "polesZ", "zerosZ", "polesA", "zerosA", "Rsvec", "Lsvec")
        expected = [(name, 300) for name in names]
        expected.extend((name, 301) for name in matrices)
        expected.append(("desc", 302))
        alternate = list(expected)
        suffix = [("dataExtBlob", 303), ("root_id", 400), ("fold_id", 400), ("typ_id", 400), ("pRoute", 400),
                  ("pGeo", 401), ("pCon_e", 401), ("plines", 401), ("pCon_c", 401), ("charact", 500)]
    else:
        return None
    expected.extend(suffix)
    alternate.extend(suffix)
    if not fields or fields[0].offset < 0 or [(field.name, field.kind) for field in fields] not in (expected, alternate):
        return None
    else:
        cursor: int = start + fields[0].offset
        end: int = start + size
        result: dict[str, Any] = dict()
    for field in fields:
        if field.kind in (300, 301):
            header: int = 8 if field.kind == 301 else 4
            if cursor + header > end:
                return None
            else:
                rows: int = struct.unpack_from("<I", data, cursor)[0]
                columns: int = struct.unpack_from("<I", data, cursor + 4)[0] if field.kind == 301 else 1
                cursor += header
            count: int = rows * columns
            if rows > size or columns > size or count > (end - cursor) // 8:
                return None
            else:
                values: tuple[float, ...] = struct.unpack_from(f"<{count}d", data, cursor)
                cursor += count * 8
                if not all(math.isfinite(value) for value in values):
                    return None
                elif field.name == "dphasing" and any(not value.is_integer() for value in values):
                    return None
                elif field.kind == 300:
                    result[field.name] = list(values)
                else:
                    result[field.name] = [list(values[row * columns:(row + 1) * columns]) for row in range(rows)]
                    result[f"{field.name}:SIZECOL"] = columns
        elif field.kind in (302, 303):
            if cursor + 4 > end:
                return None
            else:
                length: int = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if length > end - cursor:
                return None
            else:
                if field.kind == 302:
                    result[field.name] = decode_pfd_text(data[cursor:cursor + length])
                else:
                    result[field.name] = data[cursor:cursor + length]
                cursor += length
        elif field.kind == 306:
            if cursor + 4 > end:
                return None
            else:
                count = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 4:
                return None
            else:
                strings: list[str] = list()
                for index in range(count):
                    if cursor + 4 > end:
                        return None
                    else:
                        length = struct.unpack_from("<I", data, cursor)[0]
                        cursor += 4
                    if length > end - cursor:
                        return None
                    else:
                        strings.append(decode_pfd_text(data[cursor:cursor + length]))
                        cursor += length
                result[field.name] = strings
        elif field.kind == 400 and field.name != "fold_id":
            if cursor + 8 > end:
                return None
            else:
                reference: int = struct.unpack_from("<Q", data, cursor)[0]
                cursor += 8
            if reference and field.name != "root_id" and reference not in known_ids:
                return None
            elif reference:
                result[field.name] = str(reference)
            else:
                pass
        elif field.kind == 401:
            if cursor + 4 > end:
                return None
            else:
                count = struct.unpack_from("<I", data, cursor)[0]
                cursor += 4
            if count > (end - cursor) // 8:
                return None
            else:
                pointers: tuple[int, ...] = struct.unpack_from(f"<{count}Q", data, cursor)
                cursor += count * 8
            if any(value and value not in known_ids for value in pointers):
                return None
            else:
                result[field.name] = [str(value) if value else None for value in pointers]
        else:
            pass
    if cursor != end:
        return None
    else:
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
        variable_fields: list[Field] = [field for field in schema.fields if field.kind >= 300]
        root_position: int | None = next((index for index, field in enumerate(variable_fields)
                                          if field.name == "root_id" and field.kind == 400), None)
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
        result: dict[str, str] = {field.name: str(value) for field, value in zip(references, values) if value}
    if root_position is not None:
        tail_fields: list[Field] = variable_fields[root_position:]
        tail_layout: list[tuple[str, int]] = [(field.name, field.kind) for field in tail_fields]
        expected_tail: list[tuple[str, int]] = [("root_id", 400), ("fold_id", 400)]
        expected_tail.extend((field.name, 400) for field in references)
        expected_tail.extend((field.name, field.kind) for field in tail_fields if field.kind in (401, 500))
        if tail_layout != expected_tail or reference_start - 8 < start + first_variable:
            return None
        else:
            source_root: int = struct.unpack_from("<Q", data, reference_start - 8)[0]
            if source_root:
                result["root_id"] = str(source_root)
            else:
                pass
    else:
        pass
    return result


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
                if value:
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
    legacy_layout: list[tuple[str, int]] = [(name, 302) for name in text_names]
    legacy_layout.extend((name, 306) for name in array_names)
    modern_layout: list[tuple[str, int]] = [(name, 302) for name in text_names[:5]]
    modern_layout.extend((name, 302) for name in array_names)
    modern_layout.append(("xNotes", 302))
    actual_layout: list[tuple[str, int]] = [(field.name, field.kind) for field in fields[:19]]
    if (schema.name != "ComDpl" or len(fields) != 30 or fields[0].offset < 0
            or actual_layout not in (legacy_layout, modern_layout)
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
    for field in fields[:19]:
        if cursor + 4 > end:
            return None
        else:
            length: int = struct.unpack_from("<I", data, cursor)[0]
            cursor += 4
        if field.kind == 302:
            if length > end - cursor:
                return None
            else:
                value: str = decode_pfd_text(data[cursor:cursor + length])
                cursor += length
            if field.name in array_names:
                lines: list[str] = value.split("\n") if value else list()
                result[f"{field.name}:SIZEROW"] = len(lines)
                for index, line in enumerate(lines):
                    result[f"{field.name}:{index}"] = line
            else:
                result[field.name] = value
        elif length > (end - cursor) // 4:
            return None
        else:
            result[f"{field.name}:SIZEROW"] = length
            for index in range(length):
                if cursor + 4 > end:
                    return None
                else:
                    item_length: int = struct.unpack_from("<I", data, cursor)[0]
                    cursor += 4
                if item_length > end - cursor:
                    return None
                else:
                    result[f"{field.name}:{index}"] = decode_pfd_text(data[cursor:cursor + item_length])
                    cursor += item_length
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
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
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
        if root_id:
            result["root_id"] = str(root_id)
        else:
            pass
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
    expected_without_filter: list[tuple[str, int]] = [item for item in expected if item[0] != "filterPtr"]
    if [(field.name, field.kind) for field in fields] not in (expected, expected_without_filter):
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
    reference_fields: list[Field] = [field for field in fields if field.kind == 400 and field.name != "fold_id"]
    if cursor + 8 * len(reference_fields) != end:
        return None
    else:
        references: tuple[int, ...] = struct.unpack_from(f"<{len(reference_fields)}Q", data, cursor)
    if references[0] != 0 and references[0] not in object_ids:
        return None
    else:
        if references[0]:
            result["root_id"] = str(references[0])
        else:
            pass
        for field, reference in zip(reference_fields[1:], references[1:]):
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


def pfd_to_dgs_circuit(source: str | Path, library_source: str | Path | None = None,
                       logger: Logger | None = None) -> DgsCircuit:
    """Extract the supported PFD objects into a DGS circuit.

    Extract scalar fields, parent IDs and validated variable fields and references.
    Unsupported layouts and source data that cannot be exported are reported in the circuit logger.

    :param source: Path to an encrypted PowerFactory PFD file.
    :param library_source: Optional PowerFactory library PFD for verified external definitions.
    :param logger: Optional logger to receive conversion diagnostics and reference details.
    :return: DGS circuit with conversion diagnostics in its logger.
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
    if logger is not None:
        log_pfd_diagnostics(circuit, {str(record["id"]) for record in objects})
        if logger is not circuit.logger:
            logger.entries.extend(circuit.logger.entries)
            logger.debug_entries.extend(circuit.logger.debug_entries)
        else:
            pass
    else:
        pass
    return circuit


def log_pfd_diagnostics(circuit: DgsCircuit, source_ids: set[str]) -> None:
    """Record unmapped counts and identify unresolved decoded references.

    :param circuit: Converted circuit, including any resolved library objects.
    :param source_ids: Identifiers of objects in the original PFD.
    :return: None.
    """
    # Check decoded reference columns after optional library objects are attached.
    object_ids: set[str] = set(source_ids)
    object_ids.update(element.ID for element in circuit.get_all_elements_iter())
    missing_ids: set[str] = set()
    for reference, path in circuit.pfd_external_references.items():
        if reference not in object_ids:
            missing_ids.add(reference)
            circuit.logger.add_warning("PFD external reference is unresolved", device=reference, value=path)
        else:
            pass
    for element in circuit.get_all_elements_iter():
        row: list[str] = next(csv.reader([element.to_dgs_line()], delimiter=";"))
        for prop, value in zip(element.properties_list, row):
            if prop.dgs_type.startswith("p") and value.isdecimal() and value != "0" and value not in object_ids:
                missing_ids.add(value)
                circuit.logger.add_warning("PFD object reference is unresolved", device=element.ID,
                                           device_class=element.element_type, device_property=prop.name,
                                           value=value, expected_value=circuit.pfd_external_references.get(value, ""))
            else:
                pass
    # Report totals even when the model has no missing objects or references.
    unmapped_counts: Counter[str] = Counter(item.class_name for item in circuit.unmapped_objects)
    circuit.logger.add_info("PFD unmapped objects", value=len(circuit.unmapped_objects))
    for class_name, count in sorted(unmapped_counts.items()):
        circuit.logger.add_warning("PFD unmapped object class", device_class=class_name, value=count)
    circuit.logger.add_info("PFD unresolved references", value=len(missing_ids))
    return None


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
                                   "BlkRef", "BlkSlot", "RelFrq", "RelUlim", "RelFmeas", "ElmGndswt", "StaVmea", "StaPqmea",
                                   "StaImea", "IntGrfnet", "BlkDef", "StaVt", "ElmCoup", "ElmScap", "TypTr2",
                                   "TypSym", "TypTr3", "TypLne", "TypFuse", "ChaRef", "ElmTr3", "ElmAsm", "ElmBranch", "ElmXnet", "StaSwitch", "ElmNet", "ComLdf", "ElmFeeder", "ElmLnesec", "ElmNec", "ElmSind",
                                   "ElmSite", "ElmSvs", "ElmTr4", "ElmVscmono", "ElmVsc", "RelFuse", "TypAsmo",
                                   "TypCon", "TypCt", "TypGeo", "TypLod", "TypTr4", "TypVt", "TypSwitch", "ElmZpu", "ElmVac",
                                   "IntRef", "ElmPhi__pll", "ElmPhi__Pll", "ChaVec", "StaCt", "ElmValve"}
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
    harmonic_type_invalid: int = 0
    equipment_folder_invalid: int = 0
    frequency_scale_invalid: int = 0
    layer_external_refs: int = 0
    characteristic_invalid: int = 0
    characteristic_external_refs: int = 0
    characteristic_unknown_refs: int = 0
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
            legend_raw: bytes | None = None
            clock_raw: bytes | None = None
            cable_raw: bytes | None = None
            symbol_raw: bytes | None = None
            frequency_scale_raw: bytes | None = None
            mutual_raw: bytes | None = None
            secondary_raw: bytes | None = None
            rectifier_raw: bytes | None = None
            load_characteristic_raw: bytes | None = None
            if class_name in ("TypLodind", "ChaScalar", "IntFaultgrp"):
                load_characteristic_start: int = record["offset"]
                load_characteristic_size: int = struct.unpack_from("<I", data, load_characteristic_start - 4)[0]
                load_characteristic_schema: Schema = schemas[record["class_id"]]
                load_characteristic_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, load_characteristic_start, load_characteristic_size, load_characteristic_schema)
                load_characteristic_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                load_characteristic_fixed.difference_update(field.name for field in load_characteristic_schema.fields if field.kind >= 300)
                load_characteristic_fixed.difference_update(("ID", "fold_id"))
                load_characteristic_actual: set[str] = {field.name for field in load_characteristic_schema.fields if field.kind < 300}
                if load_characteristic_fields is not None and load_characteristic_fixed == load_characteristic_actual:
                    attributes.update(load_characteristic_fields)
                else:
                    load_characteristic_raw = data[load_characteristic_start:load_characteristic_start + load_characteristic_size]
                    circuit.logger.add_warning("PFD load-type or characteristic layout could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            fault_start_raw: bytes | None = None
            if class_name in ("RelFdetaegalst", "TypFdetaegalst", "SetTrigger", "RelFdetalst", "TypFdetalst"):
                fault_start_offset: int = record["offset"]
                fault_start_size: int = struct.unpack_from("<I", data, fault_start_offset - 4)[0]
                fault_start_schema: Schema = schemas[record["class_id"]]
                fault_start_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, fault_start_offset, fault_start_size, fault_start_schema)
                fault_start_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                fault_start_fixed.difference_update(field.name for field in fault_start_schema.fields if field.kind >= 300)
                fault_start_fixed.difference_update(("ID", "fold_id"))
                fault_start_actual: set[str] = {field.name for field in fault_start_schema.fields if field.kind < 300}
                if (fault_start_fields is not None and fault_start_fixed == fault_start_actual
                        and all(int(value) in known_reference_ids for value in fault_start_fields.values())):
                    attributes.update(fault_start_fields)
                else:
                    fault_start_raw = data[fault_start_offset:fault_start_offset + fault_start_size]
                    circuit.logger.add_warning("PFD fault-start or trigger layout or references could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("ElmRec", "TypRec", "ElmDcu"):
                rectifier_start: int = record["offset"]
                rectifier_size: int = struct.unpack_from("<I", data, rectifier_start - 4)[0]
                rectifier_schema: Schema = schemas[record["class_id"]]
                rectifier_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, rectifier_start, rectifier_size, rectifier_schema)
                expected_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                expected_fixed.difference_update(field.name for field in rectifier_schema.fields if field.kind >= 300)
                expected_fixed.difference_update(("ID", "fold_id"))
                actual_fixed: set[str] = {field.name for field in rectifier_schema.fields if field.kind < 300}
                if rectifier_fields is not None and actual_fixed == expected_fixed:
                    for name, value in rectifier_fields.items():
                        if name in ("Im_iv", "Vm_iv"):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, entry in enumerate(value):
                                attributes[f"{name}:{index}"] = entry
                        else:
                            attributes[name] = value
                else:
                    rectifier_raw = data[rectifier_start:rectifier_start + rectifier_size]
                    circuit.logger.add_warning("PFD rectifier or DC-unit layout could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            legacy_dynamic_raw: bytes | None = None
            if class_name in ("ElmPco__4", "ElmPco__17", "ElmPmu__6", "ElmVco__1", "ElmPco__2", "ElmPmu__1", "ElmPmu__17"):
                legacy_start: int = record["offset"]
                legacy_size: int = struct.unpack_from("<I", data, legacy_start - 4)[0]
                legacy_schema: Schema = schemas[record["class_id"]]
                legacy_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, legacy_start, legacy_size, legacy_schema)
                expected_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                expected_fixed.difference_update(("ID", "fold_id", "root_id", "typ_id"))
                actual_fixed: set[str] = {field.name for field in legacy_schema.fields if field.kind < 300}
                if (legacy_fields is not None and actual_fixed == expected_fixed
                        and all(int(value) in known_reference_ids for value in legacy_fields.values())):
                    attributes.update(legacy_fields)
                else:
                    legacy_dynamic_raw = data[legacy_start:legacy_start + legacy_size]
                    circuit.logger.add_warning("PFD legacy dynamic-model layout or references could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            project_raw: bytes | None = None
            if class_name == "IntPrj":
                project_start: int = record["offset"]
                project_size: int = struct.unpack_from("<I", data, project_start - 4)[0]
                project_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, project_start, project_size, schemas[record["class_id"]])
                if project_fields is not None:
                    for name in ("desc", "archivingComments", "archivedBy", "customPrjDir", "pfm_files", "root_id", "pCase", "pfm_data_path",
                                 "pfm_plots_path", "pfm_func_path", "pfm_online", "pfm_onlineDig", "pfm_auto_path", "pMigrPrj"):
                        if name in project_fields:
                            attributes[name] = project_fields[name]
                        else:
                            pass
                    for name in ("share_a", "share_g", "project_id", "version_id", "project_mapped", "fkey_prefix"):
                        project_vector: list[Any] = project_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(project_vector)
                        for index, value in enumerate(project_vector):
                            attributes[f"{name}:{index}"] = value if value is not None else ""
                else:
                    project_raw = data[project_start:project_start + project_size]
                    circuit.logger.add_warning("PFD project layout could not be validated",
                                               device=attributes["loc_name"], device_class="IntPrj")
            else:
                pass
            study_case_raw: bytes | None = None
            result_export_raw: bytes | None = None
            dgs_export_raw: bytes | None = None
            import_check_raw: bytes | None = None
            analysis_raw: bytes | None = None
            vector_command_raw: bytes | None = None
            harmonic_modal_raw: bytes | None = None
            typasm_raw: bytes | None = None
            if class_name == "TypAsm":
                typasm_start: int = record["offset"]
                typasm_size: int = struct.unpack_from("<I", data, typasm_start - 4)[0]
                typasm_schema: Schema = schemas[record["class_id"]]
                typasm_fields: dict[str, Any] | None = read_electrical_matrix_data(data, typasm_start, typasm_size, typasm_schema)
                typasm_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                typasm_fixed.difference_update(field.name for field in typasm_schema.fields if field.kind >= 300)
                typasm_fixed.difference_update(("ID", "fold_id"))
                typasm_actual: set[str] = {field.name for field in typasm_schema.fields if field.kind < 300 and field.kind != 202}
                typasm_arrays: dict[str, list[float]] = dict()
                for field in typasm_schema.fields:
                    if field.kind == 202 and field.name in ("rrttb", "x1stb", "x2stb") and field.width == 8 and field.offset >= 0 and field.offset + 32 <= typasm_size:
                        array: tuple[float, ...] = struct.unpack_from("<8f", data, typasm_start + field.offset)
                        if all(math.isfinite(value) for value in array):
                            typasm_arrays[field.name] = list(array)
                        else:
                            pass
                    else:
                        pass
                typasm_array_fields: list[str] = [field.name for field in typasm_schema.fields if field.kind == 202]
                if (typasm_fields is not None and typasm_fixed == typasm_actual
                        and typasm_array_fields == ["rrttb", "x1stb", "x2stb"]
                        and set(typasm_arrays) == {"rrttb", "x1stb", "x2stb"}):
                    attributes.update(typasm_fields)
                    for name, vector in typasm_arrays.items():
                        attributes[f"{name}:SIZEROW"] = len(vector)
                        for index, value in enumerate(vector):
                            attributes[f"{name}:{index}"] = value
                else:
                    typasm_raw = data[typasm_start:typasm_start + typasm_size]
                    circuit.logger.add_warning("PFD induction machine type layout could not be decoded",
                                               device=attributes["loc_name"], device_class="TypAsm")
            else:
                pass
            elmfile_raw: bytes | None = None
            if class_name == "ElmFile":
                elmfile_start: int = record["offset"]
                elmfile_size: int = struct.unpack_from("<I", data, elmfile_start - 4)[0]
                elmfile_schema: Schema = schemas[record["class_id"]]
                elmfile_fields: dict[str, Any] | None = read_electrical_matrix_data(data, elmfile_start, elmfile_size, elmfile_schema)
                elmfile_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                elmfile_fixed.difference_update(field.name for field in elmfile_schema.fields if field.kind >= 300)
                elmfile_fixed.difference_update(("ID", "fold_id"))
                elmfile_actual: set[str] = {field.name for field in elmfile_schema.fields if field.kind < 300 and field.kind not in (201, 202)}
                elmfile_array_fields: list[tuple[str, int]] = [(field.name, field.kind) for field in elmfile_schema.fields if field.kind in (201, 202)]
                elmfile_arrays: dict[str, list[int] | list[float]] = dict()
                for field in elmfile_schema.fields:
                    if field.name in ("icol", "afac", "bfac") and field.width == 24 and field.offset >= 0 and field.offset + 96 <= elmfile_size:
                        if field.name == "icol" and field.kind == 201:
                            elmfile_arrays[field.name] = list(struct.unpack_from("<24i", data, elmfile_start + field.offset))
                        elif field.name in ("afac", "bfac") and field.kind == 202:
                            elmfile_values: tuple[float, ...] = struct.unpack_from("<24f", data, elmfile_start + field.offset)
                            if all(math.isfinite(value) for value in elmfile_values):
                                elmfile_arrays[field.name] = list(elmfile_values)
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                if (elmfile_fields is not None and elmfile_fixed == elmfile_actual
                        and elmfile_array_fields == [("icol", 201), ("afac", 202), ("bfac", 202)]
                        and set(elmfile_arrays) == {"icol", "afac", "bfac"}):
                    for name, value in elmfile_fields.items():
                        if name == "object":
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                    for name, vector in elmfile_arrays.items():
                        attributes[f"{name}:SIZEROW"] = len(vector)
                        for index, value in enumerate(vector):
                            attributes[f"{name}:{index}"] = value
                else:
                    elmfile_raw = data[elmfile_start:elmfile_start + elmfile_size]
                    circuit.logger.add_warning("PFD file-backed element layout could not be decoded",
                                               device=attributes["loc_name"], device_class="ElmFile")
            else:
                pass
            elmcompare_raw: bytes | None = None
            if class_name == "ElmCompare":
                elmcompare_start: int = record["offset"]
                elmcompare_size: int = struct.unpack_from("<I", data, elmcompare_start - 4)[0]
                elmcompare_schema: Schema = schemas[record["class_id"]]
                elmcompare_fields: dict[str, Any] | None = read_electrical_matrix_data(data, elmcompare_start, elmcompare_size, elmcompare_schema)
                elmcompare_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                elmcompare_fixed.difference_update(field.name for field in elmcompare_schema.fields if field.kind >= 300)
                elmcompare_fixed.difference_update(("ID", "fold_id"))
                elmcompare_actual: set[str] = {field.name for field in elmcompare_schema.fields if field.kind < 300 and field.kind != 202}
                elmcompare_array_fields: list[Field] = [field for field in elmcompare_schema.fields if field.kind == 202]
                elmcompare_values: tuple[float, ...] | None = None
                if len(elmcompare_array_fields) == 1:
                    elmcompare_array: Field = elmcompare_array_fields[0]
                    if (elmcompare_array.name == "qz" and elmcompare_array.width == 10
                            and elmcompare_array.offset >= 0 and elmcompare_array.offset + 40 <= elmcompare_size):
                        elmcompare_values = struct.unpack_from("<10f", data, elmcompare_start + elmcompare_array.offset)
                    else:
                        pass
                else:
                    pass
                if (elmcompare_fields is not None and elmcompare_fixed == elmcompare_actual
                        and elmcompare_values is not None and all(math.isfinite(value) for value in elmcompare_values)):
                    attributes["qz:SIZEROW"] = len(elmcompare_values)
                    for index, value in enumerate(elmcompare_values):
                        attributes[f"qz:{index}"] = value
                    for name, value in elmcompare_fields.items():
                        if name == "tmpVals":
                            attributes["tmpVals:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"tmpVals:{index}"] = item
                        else:
                            attributes[name] = value
                else:
                    elmcompare_raw = data[elmcompare_start:elmcompare_start + elmcompare_size]
                    circuit.logger.add_warning("PFD signal-comparison layout could not be decoded",
                                               device=attributes["loc_name"], device_class="ElmCompare")
            else:
                pass
            option_raw: bytes | None = None
            if class_name.startswith("Opt") and issubclass(element_class, DgsOption):
                option_start: int = record["offset"]
                option_size: int = struct.unpack_from("<I", data, option_start - 4)[0]
                option_schema: Schema = schemas[record["class_id"]]
                option_fields: dict[str, Any] | None = read_electrical_matrix_data(data, option_start, option_size, option_schema)
                if option_fields is not None and [(field.name, field.kind) for field in option_schema.fields] == element_class.pfd_field_kinds:
                    attributes.update(option_fields)
                else:
                    option_raw = data[option_start:option_start + option_size]
                    circuit.logger.add_warning("PFD equipment-option layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            visual_marker_raw: bytes | None = None
            if class_name in ("VisMeas", "VisValue", "VisXvalue", "VisCursor"):
                marker_start: int = record["offset"]
                marker_size: int = struct.unpack_from("<I", data, marker_start - 4)[0]
                marker_schema: Schema = schemas[record["class_id"]]
                marker_fields: dict[str, Any] | None = read_electrical_matrix_data(data, marker_start, marker_size, marker_schema)
                marker_positions: list[Field] = [field for field in marker_schema.fields if field.kind == 202]
                marker_coordinates: tuple[float, ...] | None = None
                if len(marker_positions) == 1:
                    marker_position: Field = marker_positions[0]
                    if (marker_position.name == "Position" and marker_position.width == 4
                            and marker_position.offset >= 0 and marker_position.offset + 16 <= marker_size):
                        marker_coordinates = struct.unpack_from("<4f", data, marker_start + marker_position.offset)
                    else:
                        pass
                else:
                    pass
                marker_layout: list[tuple[str, int]] = [(field.name, field.kind) for field in marker_schema.fields]
                marker_expected: list[tuple[str, int]] = element_class.pfd_field_kinds
                if class_name == "VisXvalue" and marker_layout != marker_expected:
                    # Older PowerFactory versions omit the tolerance settings.
                    marker_expected = [field for field in marker_expected
                                       if field[0] not in ("showTolerance", "toleranceFillStyle", "tolerance")]
                else:
                    pass
                if (marker_fields is not None and marker_layout == marker_expected
                        and marker_coordinates is not None and all(math.isfinite(value) for value in marker_coordinates)):
                    attributes.update(marker_fields)
                    for index, value in enumerate(marker_coordinates):
                        attributes[f"Position:{index}"] = value
                else:
                    visual_marker_raw = data[marker_start:marker_start + marker_size]
                    circuit.logger.add_warning("PFD plot display layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            colscheme_raw: bytes | None = None
            if class_name == "SetColscheme":
                colscheme_start: int = record["offset"]
                colscheme_size: int = struct.unpack_from("<I", data, colscheme_start - 4)[0]
                colscheme_schema: Schema = schemas[record["class_id"]]
                colscheme_fields: dict[str, Any] | None = read_electrical_matrix_data(data, colscheme_start, colscheme_size, colscheme_schema)
                colscheme_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                colscheme_fixed.difference_update(field.name for field in colscheme_schema.fields if field.kind >= 300)
                colscheme_fixed.difference_update(("ID", "fold_id"))
                colscheme_actual: set[str] = {field.name for field in colscheme_schema.fields if field.kind < 300 and field.kind != 201}
                colscheme_array_fields: list[tuple[str, int]] = [(field.name, field.kind) for field in colscheme_schema.fields if field.kind == 201]
                colscheme_arrays: dict[str, list[int]] = dict()
                for field in colscheme_schema.fields:
                    if (field.kind == 201 and field.name in ("energizing", "alarm", "colouring") and field.width in (42, 43)
                            and field.offset >= 0 and field.offset + 4 * field.width <= colscheme_size):
                        colscheme_arrays[field.name] = list(struct.unpack_from(f"<{field.width}i", data, colscheme_start + field.offset))
                    else:
                        pass
                if (colscheme_fields is not None and colscheme_fixed == colscheme_actual
                        and colscheme_array_fields == [("energizing", 201), ("alarm", 201), ("colouring", 201)]
                        and set(colscheme_arrays) == {"energizing", "alarm", "colouring"}
                        and len({len(vector) for vector in colscheme_arrays.values()}) == 1):
                    for name, value in colscheme_fields.items():
                        if name == "udefColouring":
                            attributes["udefColouring:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"udefColouring:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                    for name, vector in colscheme_arrays.items():
                        attributes[f"{name}:SIZEROW"] = len(vector)
                        for index, value in enumerate(vector):
                            attributes[f"{name}:{index}"] = value
                else:
                    colscheme_raw = data[colscheme_start:colscheme_start + colscheme_size]
                    circuit.logger.add_warning("PFD colouring-scheme layout could not be decoded",
                                               device=attributes["loc_name"], device_class="SetColscheme")
            else:
                pass
            colours_raw: bytes | None = None
            if class_name == "SetColours":
                colours_start: int = record["offset"]
                colours_size: int = struct.unpack_from("<I", data, colours_start - 4)[0]
                colours_schema: Schema = schemas[record["class_id"]]
                colours_fields: dict[str, Any] | None = read_electrical_matrix_data(data, colours_start, colours_size, colours_schema)
                colours_kinds: list[tuple[str, int]] = [(field.name, field.kind) for field in colours_schema.fields]
                colours_array_fields: list[tuple[str, int, int]] = [(field.name, field.kind, field.width) for field in colours_schema.fields if field.kind in (201, 202)]
                colours_arrays: dict[str, list[int] | list[float]] = dict()
                for field in colours_schema.fields:
                    if field.name in ("tripcol", "iBBCol") and field.kind == 201 and field.width == 6 and field.offset >= 0 and field.offset + 24 <= colours_size:
                        colours_arrays[field.name] = list(struct.unpack_from("<6i", data, colours_start + field.offset))
                    elif field.name == "triprg" and field.kind == 202 and field.width == 5 and field.offset >= 0 and field.offset + 20 <= colours_size:
                        trip_ranges: tuple[float, ...] = struct.unpack_from("<5f", data, colours_start + field.offset)
                        if all(math.isfinite(value) for value in trip_ranges):
                            colours_arrays[field.name] = list(trip_ranges)
                        else:
                            pass
                    else:
                        pass
                if (colours_fields is not None and colours_kinds in (SetColours.pfd_field_kinds, SetColours.pfd_legacy_field_kinds)
                        and colours_array_fields == [("tripcol", 201, 6), ("iBBCol", 201, 6), ("triprg", 202, 5)]
                        and set(colours_arrays) == {"tripcol", "iBBCol", "triprg"}):
                    for name, value in colours_fields.items():
                        if name in SetColours.vector_names or name == "pBoundary":
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                    for name, vector in colours_arrays.items():
                        attributes[f"{name}:SIZEROW"] = len(vector)
                        for index, value in enumerate(vector):
                            attributes[f"{name}:{index}"] = value
                else:
                    colours_raw = data[colours_start:colours_start + colours_size]
                    circuit.logger.add_warning("PFD diagram-colouring layout could not be decoded",
                                               device=attributes["loc_name"], device_class="SetColours")
            else:
                pass
            graphics_command_raw: bytes | None = None
            if class_name in ("ComGrp", "ComHeatmap", "ComInterfconf", "ComLoadsnapshot", "ComModres", "ComSgllayout"):
                graphics_start: int = record["offset"]
                graphics_size: int = struct.unpack_from("<I", data, graphics_start - 4)[0]
                graphics_schema: Schema = schemas[record["class_id"]]
                graphics_fields: dict[str, Any] | None = read_electrical_matrix_data(data, graphics_start, graphics_size, graphics_schema)
                graphics_kinds: list[tuple[str, int]] = [(field.name, field.kind) for field in graphics_schema.fields]
                graphics_layout_valid: bool = graphics_kinds == element_class.pfd_field_kinds
                if class_name == "ComSgllayout" and graphics_kinds == ComSgllayout.pfd_new_field_kinds:
                    graphics_layout_valid = True
                else:
                    pass
                if graphics_fields is not None and graphics_layout_valid:
                    attributes.update(graphics_fields)
                else:
                    graphics_command_raw = data[graphics_start:graphics_start + graphics_size]
                    circuit.logger.add_warning("PFD command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            special_plot_raw: bytes | None = None
            if class_name in ("PltVectorplot", "PltEigenmode", "PltComplexdata", "PltEigenvalues", "IntVersion"):
                special_start: int = record["offset"]
                special_size: int = struct.unpack_from("<I", data, special_start - 4)[0]
                special_schema: Schema = schemas[record["class_id"]]
                special_fields: dict[str, Any] | None = read_electrical_matrix_data(data, special_start, special_size, special_schema)
                if special_fields is not None and [(field.name, field.kind) for field in special_schema.fields] == element_class.pfd_field_kinds:
                    for name, value in special_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    special_plot_raw = data[special_start:special_start + special_size]
                    circuit.logger.add_warning("PFD plot or version layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            shared_command_raw: bytes | None = None
            if class_name in ("ComCk", "ComCoordreport", "ComFeedertool", "ComFreqresp", "ComProtreport", "ComShcsweep"):
                shared_start: int = record["offset"]
                shared_size: int = struct.unpack_from("<I", data, shared_start - 4)[0]
                shared_schema: Schema = schemas[record["class_id"]]
                shared_fields: dict[str, Any] | None = read_electrical_matrix_data(data, shared_start, shared_size, shared_schema)
                if shared_fields is not None and [(field.name, field.kind) for field in shared_schema.fields] == element_class.pfd_field_kinds:
                    attributes.update(shared_fields)
                else:
                    shared_command_raw = data[shared_start:shared_start + shared_size]
                    circuit.logger.add_warning("PFD command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            chile_command_raw: bytes | None = None
            if class_name in ("ComAddlabel", "ComAddon", "ComCntreport", "ComDiffoutage", "ComSeteval", "ComShctrace", "ComVsag", "SetTransf"):
                chile_start: int = record["offset"]
                chile_size: int = struct.unpack_from("<I", data, chile_start - 4)[0]
                chile_schema: Schema = schemas[record["class_id"]]
                chile_fields: dict[str, Any] | None = read_electrical_matrix_data(data, chile_start, chile_size, chile_schema)
                if chile_fields is not None and [(field.name, field.kind) for field in chile_schema.fields] == element_class.pfd_field_kinds:
                    attributes.update(chile_fields)
                else:
                    chile_command_raw = data[chile_start:chile_start + chile_size]
                    circuit.logger.add_warning("PFD command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            extra_command_raw: bytes | None = None
            if class_name in ("ComNntrain", "IntDislm", "SetChavec", "SetVariable", "IntSsfolder"):
                extra_start: int = record["offset"]
                extra_size: int = struct.unpack_from("<I", data, extra_start - 4)[0]
                extra_schema: Schema = schemas[record["class_id"]]
                extra_fields: dict[str, Any] | None = read_electrical_matrix_data(data, extra_start, extra_size, extra_schema)
                if extra_fields is not None and [(field.name, field.kind) for field in extra_schema.fields] == element_class.pfd_field_kinds:
                    attributes.update(extra_fields)
                else:
                    extra_command_raw = data[extra_start:extra_start + extra_size]
                    circuit.logger.add_warning("PFD command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            vector_class_raw: bytes | None = None
            if class_name in ('ComArcreport', 'ComStatsim', 'ComRndest', 'ComSto', 'ComAuditreport', 'SetFeedertools', 'SetScenariosel'):
                vector_class_start: int = record["offset"]
                vector_class_size: int = struct.unpack_from("<I", data, vector_class_start - 4)[0]
                vector_class_schema: Schema = schemas[record["class_id"]]
                vector_class_fields: dict[str, Any] | None = read_electrical_matrix_data(data, vector_class_start, vector_class_size, vector_class_schema)
                if vector_class_fields is not None and [(field.name, field.kind) for field in vector_class_schema.fields] == element_class.pfd_field_kinds:
                    for name, value in vector_class_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    vector_class_raw = data[vector_class_start:vector_class_start + vector_class_size]
                    circuit.logger.add_warning("PFD vector settings layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            switching_raw: bytes | None = None
            if class_name == "IntSwitching":
                switching_start: int = record["offset"]
                switching_size: int = struct.unpack_from("<I", data, switching_start - 4)[0]
                switching_schema: Schema = schemas[record["class_id"]]
                switching_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, switching_start, switching_size, switching_schema)
                if switching_fields is not None and [(field.name, field.kind) for field in switching_schema.fields] == IntSwitching.pfd_field_kinds:
                    matrix: list[list[float]] = switching_fields.pop("MyMatrix")
                    attributes["MyMatrix:SIZEROW"] = len(matrix)
                    for row_index, row in enumerate(matrix):
                        for column_index, value in enumerate(row):
                            attributes[f"MyMatrix:{row_index}:{column_index}"] = value
                    for name, value in switching_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    switching_raw = data[switching_start:switching_start + switching_size]
                    circuit.logger.add_warning("PFD switching layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            visual_vector_raw: bytes | None = None
            if class_name in ('VisBdia', 'VisDraw', 'VisDrawpq', 'VisEigen', 'VisFft', 'VisGrfnet', 'VisHrm', 'VisMagndiffplt', 'VisModbar', 'VisModphasor', 'VisOcplot', 'VisPath', 'VisPcompdiffplt', 'VisPdc', 'VisPlottz', 'VisSweepplot', 'VisSwitch', 'VisText', 'VisVec', 'VisVsag', 'VisBitmap', 'VisDefcrv'):
                visual_vector_start: int = record["offset"]
                visual_vector_size: int = struct.unpack_from("<I", data, visual_vector_start - 4)[0]
                visual_vector_schema: Schema = schemas[record["class_id"]]
                visual_vector_fields: dict[str, Any] | None = read_electrical_matrix_data(data, visual_vector_start, visual_vector_size, visual_vector_schema)
                positions: list[Field] = [field for field in visual_vector_schema.fields if field.kind == 202]
                expected_positions: list[tuple[str, int]] = [("Position", 4)]
                if class_name == "VisDefcrv":
                    expected_positions.extend((("x_end", 2), ("y_end", 2), ("xy_org", 2)))
                else:
                    pass
                fixed_vectors: dict[str, tuple[float, ...]] = dict()
                if ([(field.name, field.width) for field in positions] == expected_positions
                        and all(field.offset >= 0 and field.offset + 4 * field.width <= visual_vector_size for field in positions)):
                    for field in positions:
                        fixed_vectors[field.name] = struct.unpack_from(f"<{field.width}f", data, visual_vector_start + field.offset)
                else:
                    pass
                if (visual_vector_fields is not None and len(fixed_vectors) == len(expected_positions)
                        and all(math.isfinite(value) for vector in fixed_vectors.values() for value in vector)
                        and [(field.name, field.kind) for field in visual_vector_schema.fields] == element_class.pfd_field_kinds):
                    for name, vector in fixed_vectors.items():
                        if name != "Position":
                            attributes[f"{name}:SIZEROW"] = len(vector)
                        else:
                            pass
                        for index, value in enumerate(vector):
                            attributes[f"{name}:{index}"] = value
                    for name, value in visual_vector_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    visual_vector_raw = data[visual_vector_start:visual_vector_start + visual_vector_size]
                    circuit.logger.add_warning("PFD vector settings layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            last_vector_raw: bytes | None = None
            if class_name in ('TypLodwecc', 'TriCont', 'ComBoundary', 'EvtTap'):
                last_vector_start: int = record["offset"]
                last_vector_size: int = struct.unpack_from("<I", data, last_vector_start - 4)[0]
                last_vector_schema: Schema = schemas[record["class_id"]]
                last_vector_fields: dict[str, Any] | None = read_electrical_matrix_data(data, last_vector_start, last_vector_size, last_vector_schema)
                if last_vector_fields is not None and [(field.name, field.kind) for field in last_vector_schema.fields] == element_class.pfd_field_kinds:
                    for name, value in last_vector_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    last_vector_raw = data[last_vector_start:last_vector_start + last_vector_size]
                    circuit.logger.add_warning("PFD vector settings layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            tritime_raw: bytes | None = None
            if class_name == "TriTime":
                tritime_start: int = record["offset"]
                tritime_size: int = struct.unpack_from("<I", data, tritime_start - 4)[0]
                tritime_schema: Schema = schemas[record["class_id"]]
                tritime_fields: dict[str, Any] | None = read_electrical_matrix_data(data, tritime_start, tritime_size, tritime_schema)
                if tritime_fields is not None and [(field.name, field.kind) for field in tritime_schema.fields] == TriTime.pfd_field_kinds:
                    for name, value in tritime_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    tritime_raw = data[tritime_start:tritime_start + tritime_size]
                    circuit.logger.add_warning("PFD time scale layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            reliability_raw: bytes | None = None
            if class_name == "ComRel3":
                reliability_start: int = record["offset"]
                reliability_size: int = struct.unpack_from("<I", data, reliability_start - 4)[0]
                reliability_schema: Schema = schemas[record["class_id"]]
                reliability_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, reliability_start, reliability_size, reliability_schema)
                arrays: list[Field] = [field for field in reliability_schema.fields if field.kind == 201]
                if (reliability_fields is not None and [(field.name, field.kind) for field in reliability_schema.fields] == ComRel3.pfd_field_kinds
                        and len(arrays) == 1 and arrays[0].name == "restoration" and arrays[0].width == 3
                        and arrays[0].offset >= 0 and arrays[0].offset + 12 <= reliability_size):
                    values: tuple[int, ...] = struct.unpack_from("<3i", data, reliability_start + arrays[0].offset)
                    attributes.update(reliability_fields)
                    attributes["restoration:SIZEROW"] = len(values)
                    for index, value in enumerate(values):
                        attributes[f"restoration:{index}"] = value
                else:
                    reliability_raw = data[reliability_start:reliability_start + reliability_size]
                    circuit.logger.add_warning("PFD reliability command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            external_data_raw: bytes | None = None
            external_data_manager: bytes = bytes()
            if class_name == "SetDataext":
                external_data_start: int = record["offset"]
                external_data_size: int = struct.unpack_from("<I", data, external_data_start - 4)[0]
                external_data_schema: Schema = schemas[record["class_id"]]
                external_data_fields: tuple[bytes, str | None] | None = read_external_data_manager(
                    data, external_data_start, external_data_size, external_data_schema)
                fixed: set[str] = {prop.name for prop in SetDataext.properties_list}
                fixed.difference_update(("ID", "fold_id", "root_id"))
                actual: set[str] = {field.name for field in external_data_schema.fields if field.kind < 300}
                if external_data_fields is not None and fixed == actual:
                    external_data_manager, external_data_root = external_data_fields
                    if external_data_root is not None:
                        attributes["root_id"] = external_data_root
                    else:
                        pass
                else:
                    external_data_raw = data[external_data_start:external_data_start + external_data_size]
                    circuit.logger.add_warning("PFD external-data layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            photovoltaic_raw: bytes | None = None
            if class_name == "ElmPvsys":
                photovoltaic_start: int = record["offset"]
                photovoltaic_size: int = struct.unpack_from("<I", data, photovoltaic_start - 4)[0]
                photovoltaic_schema: Schema = schemas[record["class_id"]]
                photovoltaic_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, photovoltaic_start, photovoltaic_size, photovoltaic_schema)
                photovoltaic_fixed: list[Field] = [field for field in photovoltaic_schema.fields if field.kind < 300]
                photovoltaic_variable_start: int = next((field.offset for field in photovoltaic_schema.fields if field.kind >= 300), -1)
                photovoltaic_bounds_valid: bool = all(
                    field.offset >= 0 and field.offset + (field.width + 1 if field.kind == 200 else
                                                         4 if field.kind in (101, 102) else 8) <= photovoltaic_variable_start
                    for field in photovoltaic_fixed)
                if (photovoltaic_fields is not None and photovoltaic_bounds_valid
                        and [(field.name, field.kind, field.width) for field in photovoltaic_schema.fields] == ElmPvsys.pfd_field_layout
                        and all(field.name in record["attributes"] for field in photovoltaic_fixed)):
                    for name, value in photovoltaic_fields.items():
                        if isinstance(value, list):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    photovoltaic_raw = data[photovoltaic_start:photovoltaic_start + photovoltaic_size]
            else:
                pass
            lifecycle_raw: bytes | None = None
            if class_name in ('IntCmpfold', 'IntFilt', 'IntVersionman', 'SetFold', 'SetFoldflex', 'IntArea', 'IntBmu', 'IntBoundary', 'IntCircuit', 'IntFeeder', 'IntOperator', 'IntOwner', 'IntPath', 'IntRoute', 'IntZone', 'ComNew', 'ComReset', 'ComEd', 'SetTime', 'ComStepres', 'ComDocu', 'SetDesktop', 'ComPrjdiff', 'ComDsl2mod', 'IntDvar', 'ElmFrl', 'SetVilytpage', 'IntFont', 'IntTrigger', 'IntColouring', 'IntFltcases', 'IntFltgroups', 'IntMeteostat', 'IntOpt', 'IntScales', 'IntStyle', 'IntUnit', 'SetFoldform', 'SetFoldpage', 'SetSymbols', 'IntBbone', 'IntCablay', 'IntDependency', 'IntEvtqds', 'IntRasfolder', 'IntRasgroups', 'SetViewbookmark', 'IntFiltset', 'IntPlotstyles', 'SetScenario'):
                lifecycle_start: int = record["offset"]
                lifecycle_size: int = struct.unpack_from("<I", data, lifecycle_start - 4)[0]
                lifecycle_schema: Schema = schemas[record["class_id"]]
                lifecycle_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, lifecycle_start, lifecycle_size, lifecycle_schema)
                lifecycle_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                lifecycle_fixed.difference_update(field.name for field in lifecycle_schema.fields if field.kind >= 300)
                lifecycle_fixed.difference_update(("ID", "fold_id"))
                lifecycle_actual: set[str] = {field.name for field in lifecycle_schema.fields if field.kind < 300}
                layout_valid: bool = lifecycle_fixed == lifecycle_actual
                if class_name == "ComNew" and lifecycle_fixed - lifecycle_actual == {"mdlType"} and not lifecycle_actual - lifecycle_fixed:
                    layout_valid = True
                else:
                    pass
                if lifecycle_fields is not None and layout_valid:
                    attributes.update(lifecycle_fields)
                else:
                    lifecycle_raw = data[lifecycle_start:lifecycle_start + lifecycle_size]
                    circuit.logger.add_warning("PFD study-command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            pfd_file_command_raw: bytes | None = None
            if class_name in ("ComPfdimport", "ComWr"):
                pfd_file_start: int = record["offset"]
                pfd_file_size: int = struct.unpack_from("<I", data, pfd_file_start - 4)[0]
                pfd_file_schema: Schema = schemas[record["class_id"]]
                pfd_file_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, pfd_file_start, pfd_file_size, pfd_file_schema)
                pfd_file_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                pfd_file_fixed.difference_update(field.name for field in pfd_file_schema.fields if field.kind >= 300)
                pfd_file_fixed.difference_update(("ID", "fold_id"))
                pfd_file_actual: set[str] = {field.name for field in pfd_file_schema.fields if field.kind < 300}
                layout_valid: bool = pfd_file_fixed == pfd_file_actual
                if class_name == "ComWr" and pfd_file_fixed - pfd_file_actual == {"copyToClipboard"} and not pfd_file_actual - pfd_file_fixed:
                    layout_valid = True
                elif class_name == "ComPfdimport" and pfd_file_fixed - pfd_file_actual == {"g_selectedFiles"} and not pfd_file_actual - pfd_file_fixed:
                    layout_valid = True
                else:
                    pass
                if pfd_file_fields is not None and layout_valid:
                    for name, value in pfd_file_fields.items():
                        if name in ("cbFileImports", "fileNames"):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item
                        else:
                            attributes[name] = value
                else:
                    pfd_file_command_raw = data[pfd_file_start:pfd_file_start + pfd_file_size]
                    circuit.logger.add_warning("PFD file-command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("ComHldf", "ComMod", "ComDiff"):
                harmonic_modal_start: int = record["offset"]
                harmonic_modal_size: int = struct.unpack_from("<I", data, harmonic_modal_start - 4)[0]
                harmonic_modal_schema: Schema = schemas[record["class_id"]]
                harmonic_modal_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, harmonic_modal_start, harmonic_modal_size, harmonic_modal_schema)
                harmonic_modal_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                harmonic_modal_fixed.difference_update(field.name for field in harmonic_modal_schema.fields if field.kind >= 300)
                harmonic_modal_fixed.difference_update(("ID", "fold_id"))
                harmonic_modal_actual: set[str] = {field.name for field in harmonic_modal_schema.fields if field.kind < 300}
                if harmonic_modal_fields is not None and harmonic_modal_fixed == harmonic_modal_actual:
                    for name, value in harmonic_modal_fields.items():
                        if name in ("hrm_userdef1", "alpha_userdef1", "hrm_userdef2", "alpha_userdef2", "deltaval", "deltacol"):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item
                        else:
                            attributes[name] = value
                else:
                    harmonic_modal_raw = data[harmonic_modal_start:harmonic_modal_start + harmonic_modal_size]
                    circuit.logger.add_warning("PFD harmonic or modal command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("IntVec", "ComNmink", "ComDbupd", "ComHist", "SetTabgroup", "ComSh", "ElmShntctrl", "SetPrj", "IntColpalette", "ComPfdexport", "ComExppsse", "FunDistest", "ComIdent", "ComCosim", "ComCosimsetup"):
                vector_command_start: int = record["offset"]
                vector_command_size: int = struct.unpack_from("<I", data, vector_command_start - 4)[0]
                vector_command_schema: Schema = schemas[record["class_id"]]
                vector_command_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, vector_command_start, vector_command_size, vector_command_schema)
                vector_command_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                vector_command_fixed.difference_update(field.name for field in vector_command_schema.fields if field.kind >= 300)
                vector_command_fixed.difference_update(("ID", "fold_id"))
                vector_command_actual: set[str] = {field.name for field in vector_command_schema.fields if field.kind < 300}
                vector_layout_valid: bool = vector_command_fixed == vector_command_actual
                if class_name == "SetTabgroup" and vector_command_fixed - vector_command_actual == {"principalIndex", "orthoIndex", "orthoExtent"} and not vector_command_actual - vector_command_fixed:
                    vector_layout_valid = True
                elif (class_name in ("ComCosim", "ComCosimsetup")
                      and not vector_command_actual - vector_command_fixed
                      and vector_command_fixed - vector_command_actual <= {"keepLdfMeth", "doNotExeInc"}):
                    vector_layout_valid = True
                elif (class_name == "ComPfdexport" and not vector_command_actual - vector_command_fixed
                      and vector_command_fixed - vector_command_actual <= {"cbExportPrjData", "cbAskForFiles", "codepage"}):
                    vector_layout_valid = True
                elif (class_name == "SetPrj" and not vector_command_actual - vector_command_fixed
                      and vector_command_fixed - vector_command_actual <= {"useNewPlotFramework", "drawingToolbarStateModelica",
                                                                           "drawingToolbarStateModelicaClocked", "drawingToolbarStateModelicaHybrid", "odbcSettings"}):
                    vector_layout_valid = True
                else:
                    pass
                if vector_command_fields is not None and vector_layout_valid:
                    for name, value in vector_command_fields.items():
                        if name in ("V", "tabSet", "pSelGen", "pcap", "sSubstTyp", "sSiteTypes", "colours", "versionExport", "g_objects", "versionVersion", "cbFileExports", "fileNames", "tmpVals", "imode", "init", "imode_ldf", "init_ldf", "pelm", "pelm_ldf") or (class_name == "ComCosim" and name in ComCosim.numeric_names + ComCosim.reference_names) or (class_name == "ComCosimsetup" and name in ComCosimsetup.numeric_names + ComCosimsetup.reference_names):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item if item is not None else ""
                        else:
                            attributes[name] = value
                else:
                    vector_command_raw = data[vector_command_start:vector_command_start + vector_command_size]
                    circuit.logger.add_warning("PFD vector or contingency-command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("ComFsweep", "ComVstab", "ComOpf", "ComSimoutage"):
                analysis_start: int = record["offset"]
                analysis_size: int = struct.unpack_from("<I", data, analysis_start - 4)[0]
                analysis_schema: Schema = schemas[record["class_id"]]
                analysis_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, analysis_start, analysis_size, analysis_schema)
                analysis_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                analysis_fixed.difference_update(field.name for field in analysis_schema.fields if field.kind >= 300)
                analysis_fixed.difference_update(("ID", "fold_id"))
                analysis_actual: set[str] = {field.name for field in analysis_schema.fields if field.kind < 300}
                layout_valid: bool = analysis_fixed == analysis_actual
                if (class_name == "ComOpf" and analysis_fixed - analysis_actual == {"showFullLdfOutput"}
                        and not analysis_actual - analysis_fixed):
                    layout_valid = True
                elif (class_name == "ComSimoutage" and analysis_fixed - analysis_actual ==
                      {"calcPeriod", "date", "endTime", "isPlannedOutagesDummy", "month", "startTime", "stepSize", "stepUnit", "year"}
                      and not analysis_actual - analysis_fixed):
                    layout_valid = True
                else:
                    pass
                if analysis_fields is not None and layout_valid:
                    for name, value in analysis_fields.items():
                        if name in ("studyTime", "bIgnoreTime", "timePhases"):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item
                        else:
                            attributes[name] = value
                else:
                    analysis_raw = data[analysis_start:analysis_start + analysis_size]
                    circuit.logger.add_warning("PFD analysis-command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("ComImport", "ComPsse", "ComBalance", "ComCheck", "ComCheckctrl", "ComSet"):
                import_check_start: int = record["offset"]
                import_check_size: int = struct.unpack_from("<I", data, import_check_start - 4)[0]
                import_check_schema: Schema = schemas[record["class_id"]]
                import_check_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, import_check_start, import_check_size, import_check_schema)
                import_check_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                import_check_fixed.difference_update(field.name for field in import_check_schema.fields if field.kind >= 300)
                import_check_fixed.difference_update(("ID", "fold_id"))
                import_check_actual: set[str] = {field.name for field in import_check_schema.fields if field.kind < 300}
                if import_check_fields is not None and import_check_fixed == import_check_actual:
                    for name, value in import_check_fields.items():
                        if name in ("generalKey", "generalValue"):
                            attributes[f"{name}:SIZEROW"] = len(value)
                            for index, item in enumerate(value):
                                attributes[f"{name}:{index}"] = item
                        else:
                            attributes[name] = value
                else:
                    import_check_raw = data[import_check_start:import_check_start + import_check_size]
                    circuit.logger.add_warning("PFD import or check command layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name == "ComExport":
                dgs_export_start: int = record["offset"]
                dgs_export_size: int = struct.unpack_from("<I", data, dgs_export_start - 4)[0]
                dgs_export_schema: Schema = schemas[record["class_id"]]
                dgs_export_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, dgs_export_start, dgs_export_size, dgs_export_schema)
                dgs_export_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                dgs_export_fixed.difference_update(field.name for field in dgs_export_schema.fields if field.kind >= 300)
                dgs_export_fixed.difference_update(("ID", "fold_id"))
                dgs_export_actual: set[str] = {field.name for field in dgs_export_schema.fields if field.kind < 300}
                if dgs_export_fields is not None and dgs_export_fixed == dgs_export_actual:
                    for name in ("fFile", "root_id", "pDatabase", "pRes", "pWhitelist", "pBlacklist", "pPer", "pOp",
                                 "pDpl", "globTypeLib"):
                        if name in dgs_export_fields:
                            attributes[name] = dgs_export_fields[name]
                        else:
                            pass
                    for name in ("generalKey", "generalValue"):
                        export_vector: list[str] = dgs_export_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(export_vector)
                        for index, value in enumerate(export_vector):
                            attributes[f"{name}:{index}"] = value
                else:
                    dgs_export_raw = data[dgs_export_start:dgs_export_start + dgs_export_size]
                    circuit.logger.add_warning("PFD export-command layout or encrypted data could not be decoded",
                                               device=attributes["loc_name"], device_class="ComExport")
            else:
                pass
            report_raw: bytes | None = None
            if class_name == "ComReport":
                report_start: int = record["offset"]
                report_size: int = struct.unpack_from("<I", data, report_start - 4)[0]
                report_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, report_start, report_size, schemas[record["class_id"]])
                if report_fields is not None:
                    for name in ("vecCategories", "paramsId", "paramsValue", "dependencyIds", "root_id", "fmTemplate",
                                 "hfTemplate", "selFltPtr", "styleGeneral", "styleToc", "pgeFormat"):
                        if name in report_fields:
                            attributes[name] = report_fields[name]
                        else:
                            pass
                    for name in ("vecReports", "fltGroupings", "custFilters", "paramsReport", "dependencyObj"):
                        report_vector: list[str | None] = report_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(report_vector)
                        for index, value in enumerate(report_vector):
                            attributes[f"{name}:{index}"] = value if value is not None else ""
                else:
                    report_raw = data[report_start:report_start + report_size]
                    circuit.logger.add_warning("PFD report layout could not be validated",
                                               device=attributes["loc_name"], device_class="ComReport")
            else:
                pass
            if class_name == "ComRes":
                result_export_start: int = record["offset"]
                result_export_size: int = struct.unpack_from("<I", data, result_export_start - 4)[0]
                result_export_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, result_export_start, result_export_size, schemas[record["class_id"]])
                if result_export_fields is not None:
                    for name in ("tablename", "variable", "root_id", "pResult", "database", "timeSclObj", "timeRefObj"):
                        if name in result_export_fields:
                            attributes[name] = result_export_fields[name]
                        else:
                            pass
                    for name in ("element", "resultobj"):
                        result_vector: list[str | None] = result_export_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(result_vector)
                        for index, value in enumerate(result_vector):
                            attributes[f"{name}:{index}"] = value if value is not None else ""
                else:
                    result_export_raw = data[result_export_start:result_export_start + result_export_size]
                    circuit.logger.add_warning("PFD result-export layout could not be validated",
                                               device=attributes["loc_name"], device_class="ComRes")
            else:
                pass
            if class_name == "IntCase":
                study_case_start: int = record["offset"]
                study_case_size: int = struct.unpack_from("<I", data, study_case_start - 4)[0]
                study_case_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, study_case_start, study_case_size, schemas[record["class_id"]])
                if study_case_fields is not None:
                    for name in ("desc", "root_id", "DPL_sel", "pRecSstage"):
                        if name in study_case_fields:
                            attributes[name] = study_case_fields[name]
                        else:
                            pass
                    for name in ("toolbars", "toolboxgroups", "toolboxes"):
                        reference_vector: list[str | None] = study_case_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(reference_vector)
                        for index, value in enumerate(reference_vector):
                            attributes[f"{name}:{index}"] = value if value is not None else ""
                else:
                    study_case_raw = data[study_case_start:study_case_start + study_case_size]
                    circuit.logger.add_warning("PFD study-case layout could not be validated",
                                               device=attributes["loc_name"], device_class="IntCase")
            else:
                pass
            if class_name == "ElmSecctrl":
                secondary_start: int = record["offset"]
                secondary_size: int = struct.unpack_from("<I", data, secondary_start - 4)[0]
                secondary_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, secondary_start, secondary_size, schemas[record["class_id"]])
                if secondary_fields is not None:
                    secondary_refs: list[str | None] = secondary_fields["psym"]
                    secondary_scalar_refs: list[str] = [value for name, value in secondary_fields.items()
                                                        if name in ("root_id", "rembar", "pPmeas", "doc_id", "pOwner", "pOperator")]
                    if (all(value is None or int(value) in known_reference_ids for value in secondary_refs)
                            and all(int(value) in known_reference_ids for value in secondary_scalar_refs)):
                        for name in ("cimRdfId", "desc", "root_id", "rembar", "pPmeas", "doc_id", "pOwner", "pOperator"):
                            if name in secondary_fields:
                                attributes[name] = secondary_fields[name]
                            else:
                                pass
                        for name in ("vpp", "psym"):
                            vector: list[Any] = secondary_fields[name]
                            attributes[f"{name}:SIZEROW"] = len(vector)
                            for index, value in enumerate(vector):
                                attributes[f"{name}:{index}"] = value if value is not None else ""
                    else:
                        secondary_raw = data[secondary_start:secondary_start + secondary_size]
                else:
                    secondary_raw = data[secondary_start:secondary_start + secondary_size]
                if secondary_raw is not None:
                    circuit.logger.add_warning("PFD secondary controller layout or references could not be validated",
                                               device=attributes["loc_name"], device_class="ElmSecctrl")
                else:
                    pass
            else:
                pass
            source_settings_raw: bytes | None = None
            calculation_raw: bytes | None = None
            if class_name in ("ComShc", "ComSim", "ComInc", "ComStep", "ComEcho"):
                calculation_start: int = record["offset"]
                calculation_size: int = struct.unpack_from("<I", data, calculation_start - 4)[0]
                calculation_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, calculation_start, calculation_size, schemas[record["class_id"]])
                if calculation_fields is not None and all(int(value) in known_reference_ids
                                                          for value in calculation_fields.values()):
                    attributes.update(calculation_fields)
                else:
                    calculation_raw = data[calculation_start:calculation_start + calculation_size]
                    circuit.logger.add_warning("PFD calculation settings layout or references could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name in ("ElmOperator", "IntViewbookmark", "SetAutofilter", "IntPlot", "SetDeskpage", "GrpPage", "IntDplmap", "IntDplvec", "IntAcscheme", "IntEvtshc", "IntScn", "IntScenario"):
                settings_start: int = record["offset"]
                settings_size: int = struct.unpack_from("<I", data, settings_start - 4)[0]
                settings_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, settings_start, settings_size, schemas[record["class_id"]])
                if settings_fields is not None and all(
                        int(value) in known_reference_ids for name, value in settings_fields.items()
                        if name in ("root_id", "pDiagram", "colObject", "pGrph", "colourPalette", "resultFile", "plotStyle")):
                    attributes.update(settings_fields)
                else:
                    source_settings_raw = data[settings_start:settings_start + settings_size]
                    circuit.logger.add_warning("PFD settings layout or references could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            if class_name == "ElmMut":
                mutual_start: int = record["offset"]
                mutual_size: int = struct.unpack_from("<I", data, mutual_start - 4)[0]
                mutual_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, mutual_start, mutual_size, schemas[record["class_id"]])
                if mutual_fields is not None and all(
                        int(value) in known_reference_ids for name, value in mutual_fields.items()
                        if name in ("root_id", "bus1", "bus2", "doc_id", "pOwner", "pOperator")):
                    attributes.update(mutual_fields)
                else:
                    mutual_raw = data[mutual_start:mutual_start + mutual_size]
                    circuit.logger.add_warning("PFD mutual data layout or references could not be validated",
                                               device=attributes["loc_name"], device_class="ElmMut")
            else:
                pass
            if class_name == "TriFreq":
                frequency_start: int = record["offset"]
                frequency_size: int = struct.unpack_from("<I", data, frequency_start - 4)[0]
                frequency_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, frequency_start, frequency_size, schemas[record["class_id"]])
                if frequency_fields is not None:
                    frequencies: list[float] = frequency_fields["scale"]
                    attributes["scale:SIZEROW"] = len(frequencies)
                    for index, value in enumerate(frequencies):
                        attributes[f"scale:{index}"] = value
                    attributes["desc"] = frequency_fields["desc"]
                    frequency_root: str | None = frequency_fields.get("root_id", None)
                    if frequency_root is not None and int(frequency_root) in known_reference_ids:
                        attributes["root_id"] = frequency_root
                    elif frequency_root is not None:
                        frequency_scale_raw = data[frequency_start:frequency_start + frequency_size]
                        frequency_scale_invalid += 1
                    else:
                        pass
                else:
                    frequency_scale_raw = data[frequency_start:frequency_start + frequency_size]
                    frequency_scale_invalid += 1
            else:
                pass
            equipment_folder_raw: bytes | None = None
            if class_name == "ElmFolder":
                equipment_folder_start: int = record["offset"]
                equipment_folder_size: int = struct.unpack_from("<I", data, equipment_folder_start - 4)[0]
                equipment_folder_fields: dict[str, Any] | None = read_elmfolder_data(
                    data, equipment_folder_start, equipment_folder_size, schemas[record["class_id"]], known_reference_ids)
                if equipment_folder_fields is not None:
                    attributes.update(equipment_folder_fields)
                else:
                    equipment_folder_raw = data[equipment_folder_start:equipment_folder_start + equipment_folder_size]
                    equipment_folder_invalid += 1
            else:
                pass
            harmonic_raw: bytes | None = None
            if class_name == "TypHmccur":
                harmonic_start: int = record["offset"]
                harmonic_size: int = struct.unpack_from("<I", data, harmonic_start - 4)[0]
                harmonic_raw = data[harmonic_start:harmonic_start + harmonic_size]
                harmonic_schema: Schema = schemas[record["class_id"]]
                harmonic_fields: dict[str, Any] | None = read_electrical_matrix_data(
                    data, harmonic_start, harmonic_size, harmonic_schema)
                if harmonic_fields is not None:
                    # Clear the fallback only when the fixed fields are also represented and bounded.
                    harmonic_fixed: set[str] = {prop.name for prop in TypHmccur.properties_list}
                    harmonic_fixed.difference_update(("ID", "fold_id", "root_id", "doc_id"))
                    harmonic_actual: set[str] = {field.name for field in harmonic_schema.fields if field.kind < 300}
                    harmonic_variable_start: int = next((field.offset for field in harmonic_schema.fields
                                                         if field.kind >= 300), -1)
                    harmonic_fixed_valid: bool = all(
                        field.name in TypHmccur.properties
                        and ((field.kind == 200 and TypHmccur.properties[field.name].dgs_type.startswith("a"))
                             or (field.kind in (101, 104) and TypHmccur.properties[field.name].dgs_type.startswith("i")))
                        and field.offset >= 0
                        and field.offset + (field.width + 1 if field.kind == 200 else
                                            4 if field.kind == 101 else 8) <= harmonic_variable_start
                        for field in harmonic_schema.fields if field.kind < 300)
                    harmonic_refs_valid: bool = all(
                        harmonic_fields.get(name, None) is None or int(harmonic_fields[name]) in known_reference_ids
                        for name in ("root_id", "doc_id"))
                    if (harmonic_fixed == harmonic_actual and harmonic_fixed_valid and harmonic_refs_valid
                            and len(harmonic_actual) == sum(field.kind < 300 for field in harmonic_schema.fields)):
                        harmonic_raw = None
                    else:
                        harmonic_type_invalid += 1
                    for name in TypHmccur.vector_names:
                        harmonic_vector: list[float] = harmonic_fields[name]
                        attributes[f"{name}:SIZEROW"] = len(harmonic_vector)
                        for index, value in enumerate(harmonic_vector):
                            attributes[f"{name}:{index}"] = value
                    harmonic_matrix: list[list[float]] = harmonic_fields["k012mat"]
                    attributes["k012mat:SIZEROW"] = len(harmonic_matrix)
                    attributes["k012mat:SIZECOL"] = harmonic_fields["k012mat:SIZECOL"]
                    for row_index, row in enumerate(harmonic_matrix):
                        for column_index, value in enumerate(row):
                            attributes[f"k012mat:{row_index}:{column_index}"] = value
                    for name in TypHmccur.text_names:
                        attributes[name] = harmonic_fields[name]
                    for name in ("root_id", "doc_id"):
                        harmonic_reference: Any = harmonic_fields.get(name, None)
                        if harmonic_reference is not None:
                            attributes[name] = harmonic_reference
                        else:
                            pass
                else:
                    harmonic_type_invalid += 1
            else:
                pass
            if class_name == "IntSym":
                symbol_start: int = record["offset"]
                symbol_size: int = struct.unpack_from("<I", data, symbol_start - 4)[0]
                symbol_raw = data[symbol_start:symbol_start + symbol_size]
                symbol_schema: Schema = schemas[record["class_id"]]
                symbol_fields: dict[str, Any] | None = read_symbol_data(
                    data, symbol_start, symbol_size, symbol_schema, known_reference_ids)
                symbol_fixed: set[str] = {prop.name for prop in IntSym.properties_list}
                symbol_fixed.difference_update(field.name for field in symbol_schema.fields if field.kind >= 300)
                symbol_fixed.difference_update(("ID", "fold_id", "root_id"))
                symbol_actual: set[str] = {field.name for field in symbol_schema.fields if field.kind < 300 and field.kind != 202}
                symbol_arrays: list[tuple[str, int, int]] = [(field.name, field.kind, field.width)
                                                               for field in symbol_schema.fields if field.kind in (201, 202)]
                symbol_types_valid: bool = all(
                    (field.kind == 200 and IntSym.properties[field.name].dgs_type.startswith("a"))
                    or (field.kind in (101, 104) and IntSym.properties[field.name].dgs_type.startswith("i"))
                    or (field.kind in (102, 103) and IntSym.properties[field.name].dgs_type.startswith("r"))
                    for field in symbol_schema.fields if field.kind < 300 and field.kind != 202
                    and field.name in IntSym.properties)
                symbol_variable_start: int = next((field.offset for field in symbol_schema.fields if field.kind >= 300), -1)
                symbol_fixed_bounds_valid: bool = all(
                    field.offset >= 0 and field.offset + (field.width + 1 if field.kind == 200 else
                                                         4 if field.kind in (101, 102) else 8) <= symbol_variable_start
                    for field in symbol_schema.fields if field.kind < 300 and field.kind != 202)
                if (symbol_fields is not None and symbol_fixed == symbol_actual and symbol_types_valid and symbol_fixed_bounds_valid
                        and symbol_arrays == [("rX", 202, 15), ("rY", 202, 15)]):
                    symbol_raw = None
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
                    # Validate the complete source schema before discarding its fallback payload.
                    multicore_fixed: set[str] = {prop.name for prop in TypCabmult.properties_list}
                    multicore_fixed.difference_update(field.name for field in multicore_schema.fields if field.kind >= 300)
                    multicore_fixed.difference_update(("ID", "fold_id"))
                    multicore_actual: set[str] = {field.name for field in multicore_schema.fields if field.kind < 300 and field.kind != 202}
                    multicore_variable_start: int = next((field.offset for field in multicore_schema.fields
                                                          if field.kind >= 300), -1)
                    multicore_fixed_valid: bool = all(
                        field.name in TypCabmult.properties
                        and ((field.kind == 200 and TypCabmult.properties[field.name].dgs_type.startswith("a"))
                             or (field.kind in (101, 104) and TypCabmult.properties[field.name].dgs_type.startswith("i"))
                             or (field.kind in (102, 103) and TypCabmult.properties[field.name].dgs_type.startswith("r")))
                        and field.offset >= 0
                        and field.offset + (field.width + 1 if field.kind == 200 else
                                            4 if field.kind in (101, 102) else 8) <= multicore_variable_start
                        for field in multicore_schema.fields if field.kind < 300 and field.kind != 202)
                    multicore_array_names: list[str] = [field.name for field in multicore_schema.fields if field.kind == 202]
                    multicore_refs_valid: bool = all(
                        multicore_fields.get(name, None) is None or int(multicore_fields[name]) in known_reference_ids
                        for name in ("root_id", "FreqChar", "doc_id"))
                    if (multicore_fixed == multicore_actual and multicore_fixed_valid and multicore_refs_valid
                            and len(multicore_actual) == sum(field.kind < 300 and field.kind != 202 for field in multicore_schema.fields)
                            and multicore_array_names == list(TypCabmult.vector_names[:24])
                            and all(field.offset >= 0 and field.offset + field.width * 4 <= multicore_variable_start
                                    for field in multicore_schema.fields if field.kind == 202)
                            and bool(multicore_fields["Polar_c"])):
                        cable_raw = None
                    else:
                        pass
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
                    # Keep the raw record unless all stored fields and references are accounted for.
                    physical_variable_start: int = next((field.offset for field in physical_cable_schema.fields
                                                         if field.kind >= 300), -1)
                    physical_fixed: list[Field] = [field for field in physical_cable_schema.fields
                                                   if field.kind < 300 and field.kind != 202]
                    physical_fixed_valid: bool = all(
                        field.name in TypCab.properties and field.name in attributes
                        and ((field.kind == 200 and TypCab.properties[field.name].dgs_type.startswith("a"))
                             or (field.kind in (101, 104) and TypCab.properties[field.name].dgs_type.startswith("i"))
                             or (field.kind in (102, 103) and TypCab.properties[field.name].dgs_type.startswith("r")))
                        and field.offset >= 0
                        and field.offset + (field.width + 1 if field.kind == 200 else
                                            4 if field.kind in (101, 102) else 8) <= physical_variable_start
                        for field in physical_fixed)
                    physical_arrays: list[Field] = [field for field in physical_cable_schema.fields if field.kind == 202]
                    physical_refs_valid: bool = all(
                        physical_cable_fields.get(name, None) is None or int(physical_cable_fields[name]) in known_reference_ids
                        for name in ("root_id", "FreqChar", "doc_id"))
                    if (physical_fixed_valid and physical_refs_valid
                            and len({field.name for field in physical_fixed}) == len(physical_fixed)
                            and [field.name for field in physical_arrays] == ["thIns", "rho", "my", "epsr", "tand", "rhoT", "Cf", "ralpha", "rhoSc", "mySc", "epsrSc", "thSc"]
                            and all(field.offset >= 0 and field.offset + field.width * 4 <= physical_variable_start
                                    for field in physical_arrays)):
                        cable_raw = None
                    else:
                        pass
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
            discrete_scale_raw: bytes | None = None
            if class_name == "TriDisc":
                scale_start: int = record["offset"]
                scale_size: int = struct.unpack_from("<I", data, scale_start - 4)[0]
                scale_fields: dict[str, str] | None = read_discrete_scale(
                    data, scale_start, scale_size, schemas[record["class_id"]], known_reference_ids)
                if scale_fields is not None:
                    attributes.update(scale_fields)
                else:
                    discrete_scale_invalid += 1
                    discrete_scale_raw = data[scale_start:scale_start + scale_size]
            else:
                pass
            characteristic_raw: bytes | None = None
            if class_name in ("TypChatoc", "ChaMat"):
                characteristic_start: int = record["offset"]
                characteristic_size: int = struct.unpack_from("<I", data, characteristic_start - 4)[0]
                characteristic_fields: dict[str, Any] | None = read_characteristic_matrix(
                    data, characteristic_start, characteristic_size, schemas[record["class_id"]], known_reference_ids)
                if characteristic_fields is not None:
                    attributes.update(characteristic_fields)
                    for scale_name in ("scalecol", "scalerow"):
                        scale_id: Any = characteristic_fields.get(scale_name, None)
                        if isinstance(scale_id, str) and scale_id and int(scale_id) not in object_ids:
                            characteristic_external_refs += 1
                            if int(scale_id) not in known_reference_ids:
                                characteristic_unknown_refs += 1
                            else:
                                pass
                        else:
                            pass
                else:
                    characteristic_invalid += 1
                    characteristic_raw = data[characteristic_start:characteristic_start + characteristic_size]
            else:
                pass
            if class_name == "VisLegend":
                legend_start: int = record["offset"]
                legend_size: int = struct.unpack_from("<I", data, legend_start - 4)[0]
                legend_schema: Schema = schemas[record["class_id"]]
                legend_position: Field | None = next((field for field in legend_schema.fields
                                                       if field.name == "Position" and field.kind == 202), None)
                legend_refs: dict[str, str] | None = read_fixed_references(
                    data, legend_start, legend_size, legend_schema, object_ids)
                legend_fields: list[tuple[str, int]] = [(field.name, field.kind) for field in legend_schema.fields
                                                        if field.kind >= 300]
                if (legend_position is not None and legend_position.width == 4 and legend_position.offset >= 0
                        and legend_position.offset + 16 <= legend_size and legend_refs is not None
                        and legend_fields == [("root_id", 400), ("fold_id", 400), ("IntFormsel", 400),
                                              ("FormHead", 400), ("charact", 500), ("Utils", 500)]):
                    legend_values: tuple[float, ...] = struct.unpack_from("<4f", data, legend_start + legend_position.offset)
                    if all(math.isfinite(value) for value in legend_values):
                        for index, value in enumerate(legend_values):
                            attributes[f"Position:{index}"] = value
                        attributes.update(legend_refs)
                        legend_root: int = struct.unpack_from("<Q", data, legend_start + next(field.offset for field in legend_schema.fields if field.name == "root_id"))[0]
                        if legend_root:
                            attributes["root_id"] = str(legend_root)
                        else:
                            pass
                    else:
                        legend_raw = data[legend_start:legend_start + legend_size]
                else:
                    legend_raw = data[legend_start:legend_start + legend_size]
                if legend_raw is not None:
                    circuit.logger.add_warning("PFD legend layout could not be validated",
                                               device=attributes["loc_name"], device_class="VisLegend")
                else:
                    pass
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
            model_type_fields: dict[str, Any] | None = None
            model_type_raw: bytes | None = None
            if class_name == "TypMdl":
                model_type_start: int = record["offset"]
                model_type_size: int = struct.unpack_from("<I", data, model_type_start - 4)[0]
                model_type_raw = data[model_type_start:model_type_start + model_type_size]
                model_type_fields = read_model_type(data, model_type_start, model_type_size,
                                                    schemas[record["class_id"]], known_reference_ids)
                if model_type_fields is not None:
                    model_type_fixed: set[str] = {field.name for field in schemas[record["class_id"]].fields
                                                  if field.kind in (101, 102, 103, 104, 200)}
                    model_type_known: set[str] = {prop.name for prop in TypMdl.properties_list}
                    if model_type_fixed.issubset(model_type_known) and not model_type_fields["dataExtBlob"]:
                        model_type_raw = None
                    else:
                        pass
                    for field in schemas[record["class_id"]].fields:
                        if field.kind in (302, 307, 400) and field.name in model_type_fields:
                            attributes[field.name] = model_type_fields[field.name]
                        else:
                            pass
                else:
                    circuit.logger.add_warning("PFD model type layout could not be validated; source payload retained",
                                               device=attributes["loc_name"], device_class="TypMdl")
            else:
                pass
            model_fields: dict[str, Any] | None = None
            model_raw: bytes | None = None
            if class_name == "ElmMdl":
                model_start: int = record["offset"]
                model_size: int = struct.unpack_from("<I", data, model_start - 4)[0]
                model_fields = read_external_model(data, model_start, model_size, schemas[record["class_id"]], known_reference_ids)
                if model_fields is not None:
                    for name in ("arrayName", "desc", "checksum", "root_id", "typ_id"):
                        if name in model_fields:
                            attributes[name] = model_fields[name]
                        else:
                            pass
                else:
                    model_raw = data[model_start:model_start + model_size]
                    circuit.logger.add_warning("PFD external model layout could not be validated; source payload retained",
                                               device=attributes["loc_name"], device_class="ElmMdl")
            else:
                pass
            block_equations: str | None = None
            if class_name == "BlkDef":
                # DGS represents the stored multiline equation text as rows.
                equations: Any = attributes.get("sAddEquat", None)
                if isinstance(equations, str):
                    block_equations = equations
                    equation_lines: list[str] = equations.split("\n")
                    attributes["sAddEquat:SIZEROW"] = len(equation_lines)
                    for index, equation in enumerate(equation_lines):
                        attributes[f"sAddEquat:{index}"] = equation
                    del attributes["sAddEquat"]
                else:
                    pass
            else:
                pass
            if class_name in ("BlkFrom", "BlkGoto"):
                signal_text: Any = attributes.get("sSig", None)
                if isinstance(signal_text, str) and signal_text:
                    attributes["sSig:SIZEROW"] = 1
                    attributes["sSig:0"] = signal_text
                else:
                    pass
            else:
                pass
            if class_name == "IntGrf":
                graphic_attributes: Any = attributes.get("sAttr", None)
                if isinstance(graphic_attributes, str) and graphic_attributes:
                    graphic_rows: list[str] = graphic_attributes.split("\n")
                    attributes["sAttr:SIZEROW"] = len(graphic_rows)
                    for index, graphic_row in enumerate(graphic_rows):
                        attributes[f"sAttr:{index}"] = graphic_row
                else:
                    pass
            else:
                pass
            variable_fields: dict[str, Any] | None = None
            if class_name in ("ElmTr2", "ElmLne", "ElmSym", "ElmGenstat", "TypTr2", "TypSym", "TypTr3",
                              "ElmShnt", "ElmStactrl", "ElmBoundary", "ElmRelay", "ElmComp",
                              "ComCimexp", "ComFrequency", "ComFmuexport", "ElmVac", "ChaVec", "TypCt", "TypVt", "ElmScap", "ElmSind", "TypAsmo", "ElmAsm", "TypSwitch", "ElmValve"):
                text_start: int = record["offset"]
                text_size: int = struct.unpack_from("<I", data, text_start - 4)[0]
                variable_fields = read_variable_text(data, text_start, text_size,
                                                     schemas[record["class_id"]], known_reference_ids)
                if variable_fields is None and class_name == "ChaVec":
                    characteristic_schema: Schema = schemas[record["class_id"]]
                    characteristic_tail: list[tuple[str, int]] = [(field.name, field.kind)
                        for field in characteristic_schema.fields if field.kind >= 300]
                    if (characteristic_tail[-4:] == [("root_id", 400), ("fold_id", 400),
                                                     ("scale", 400), ("charact", 500)] and text_size >= 8
                            and text_start >= 0 and text_size <= len(data) - text_start):
                        candidate_scale: int = struct.unpack_from("<Q", data, text_start + text_size - 8)[0]
                        if candidate_scale and candidate_scale not in known_reference_ids:
                            variable_fields = read_variable_text(data, text_start, text_size,
                                                                 characteristic_schema, known_reference_ids | {candidate_scale})
                            if variable_fields is not None:
                                circuit.logger.add_warning("PFD characteristic scale reference is not identified",
                                                           device=attributes["loc_name"], value=str(candidate_scale),
                                                           device_class="ChaVec")
                            else:
                                pass
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
                if variable_fields is not None:
                    if class_name in ("TypCt", "TypVt"):
                        for tap_name in ("primtaps", "sectaps"):
                            if tap_name in variable_fields:
                                tap_values: list[float] = variable_fields[tap_name]
                                attributes[f"{tap_name}:SIZEROW"] = len(tap_values)
                                for tap_index, tap_value in enumerate(tap_values):
                                    attributes[f"{tap_name}:{tap_index}"] = tap_value
                            else:
                                pass
                    else:
                        pass
                    for text_field in schemas[record["class_id"]].fields:
                        if text_field.kind in (302, 307) or (class_name in ("ElmBoundary", "ElmRelay", "ElmComp", "ComCimexp", "ComFrequency", "ComFmuexport", "ChaVec")
                                                       and text_field.kind == 400 and text_field.name in variable_fields):
                            attributes[text_field.name] = variable_fields[text_field.name]
                        else:
                            pass
                else:
                    circuit.logger.add_warning("PFD numerical record text could not be validated",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            tower_fields: dict[str, Any] | None = None
            tower_raw: bytes | None = None
            if class_name in ("ElmTow", "TypTow"):
                tower_start: int = record["offset"]
                tower_size: int = struct.unpack_from("<I", data, tower_start - 4)[0]
                tower_raw = data[tower_start:tower_start + tower_size]
                tower_fields = read_tower_references(data, tower_start, tower_size,
                                                     schemas[record["class_id"]], known_reference_ids)
                if tower_fields is not None:
                    # Retain bytes only when source data has no supported DGS representation.
                    tower_scalar_names: set[str] = {prop.py_name for prop in element_class.properties_list}
                    if (not tower_fields["dataExtBlob"]
                            and all(field.kind in (101, 102, 103, 104, 200) and field.name in tower_scalar_names
                                    for field in schemas[record["class_id"]].fields if field.kind < 300)):
                        tower_raw = None
                    else:
                        pass
                    for tower_name, tower_value in tower_fields.items():
                        if tower_name in ("root_id", "doc_id", "pStoch", "typ_id", "pRoute"):
                            attributes[tower_name] = tower_value
                        else:
                            pass
                else:
                    circuit.logger.add_warning("PFD tower references could not be validated; source payload retained",
                                               device=attributes["loc_name"], device_class=class_name)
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
                if (generator_references is not None
                        and all(name == "root_id" or int(value) in known_reference_ids
                                for name, value in generator_references.items())):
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
            flicker_raw: bytes | None = None
            if class_name == "TypFlicker":
                flicker_start: int = record["offset"]
                flicker_size: int = struct.unpack_from("<I", data, flicker_start - 4)[0]
                flicker_schema: Schema = schemas[record["class_id"]]
                flicker_fields: dict[str, Any] | None = read_electrical_type_data(
                    data, flicker_start, flicker_size, flicker_schema)
                flicker_fixed: set[str] = {prop.name for prop in TypFlicker.properties_list}
                flicker_fixed.difference_update(("ID", "fold_id", "root_id", "doc_id"))
                flicker_actual: set[str] = {field.name for field in flicker_schema.fields if field.kind < 300}
                if flicker_fields is not None and flicker_fixed == flicker_actual:
                    attributes.update(flicker_fields)
                else:
                    flicker_raw = data[flicker_start:flicker_start + flicker_size]
                    circuit.logger.add_warning("PFD flicker type layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
            else:
                pass
            typfrl_raw: bytes | None = None
            if class_name == "TypFrl":
                shedding_start: int = record["offset"]
                shedding_size: int = struct.unpack_from("<I", data, shedding_start - 4)[0]
                shedding_schema: Schema = schemas[record["class_id"]]
                shedding_fields: dict[str, Any] | None = read_load_shedding_type(
                    data, shedding_start, shedding_size, shedding_schema)
                if shedding_fields is not None:
                    attributes.update(shedding_fields)
                else:
                    typfrl_raw = data[shedding_start:shedding_start + shedding_size]
                if typfrl_raw is not None:
                    circuit.logger.add_warning("PFD load-shedding type layout could not be decoded",
                                               device=attributes["loc_name"], device_class=class_name)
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
            plot2_raw: bytes | None = None
            if class_name in ("VisPlot2", "VisPlot", "VisXyplot", "PltDataseries"):
                plot_start: int = record["offset"]
                plot_size: int = struct.unpack_from("<I", data, plot_start - 4)[0]
                plot_schema: Schema = schemas[record["class_id"]]
                plot_fields: dict[str, Any] | None = read_plot_data(data, plot_start, plot_size, plot_schema)
                if class_name == "VisPlot2":
                    plot2_fixed: set[str] = {prop.name for prop in element_class.properties_list}
                    plot2_fixed.difference_update(field.name for field in plot_schema.fields if field.kind >= 300)
                    plot2_fixed.difference_update(("ID", "fold_id"))
                    plot2_actual: set[str] = {field.name for field in plot_schema.fields if field.kind < 300 and field.kind != 202}
                    plot2_positions: list[tuple[str, int]] = [(field.name, field.kind) for field in plot_schema.fields if field.kind == 202]
                    if plot_fields is None or plot2_fixed != plot2_actual or plot2_positions != [("Position", 202)]:
                        plot2_raw = data[plot_start:plot_start + plot_size]
                        plot_fields = None
                    else:
                        pass
                else:
                    pass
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
                if isinstance(element, (ComCimexp, ComFrequency, ComFmuexport)):
                    if variable_fields is None:
                        element.raw_pfd_payload = data[text_start:text_start + text_size]
                    elif isinstance(element, ComFrequency):
                        element.inputRes = variable_fields.get("inputRes", list())
                        element.inputElt = variable_fields.get("inputElt", list())
                    else:
                        pass
                else:
                    pass
                if isinstance(element, TypMdl):
                    element.raw_pfd_payload = model_type_raw
                    if model_type_fields is not None:
                        element.pfd_vectors = {name: model_type_fields[name] for name in TypMdl.pfd_vector_names}
                        element.pfd_text_vectors = {name: model_type_fields[name] for name in TypMdl.pfd_text_vector_names}
                        element.blockTypeRef = model_type_fields["blockTypeRef"]
                        element.dataExtBlob = model_type_fields["dataExtBlob"]
                        element.applyLocalInit = model_type_fields["applyLocalInit"]
                    else:
                        pass
                else:
                    pass
                if isinstance(element, ElmMdl):
                    element.raw_pfd_payload = model_raw
                    if model_fields is not None:
                        element.attrs = model_fields["attrs"]
                        element.dataExtBlob = model_fields["dataExtBlob"]
                        element.arrayObject = model_fields["arrayObject"]
                        try:
                            model_parameters: Any = json.loads(element.attrs)
                        except (UnicodeDecodeError, json.JSONDecodeError):
                            model_parameters = None
                        if (isinstance(model_parameters, list)
                                and all(isinstance(item, list) and len(item) == 2 and isinstance(item[0], str)
                                        and (item[1] is None or isinstance(item[1], (str, int, float, bool)))
                                        and (not isinstance(item[1], float) or math.isfinite(item[1]))
                                        for item in model_parameters)):
                            element.parameters = [(item[0], item[1]) for item in model_parameters]
                            element.parameterNames = ",".join(item[0] for item in model_parameters)
                        else:
                            pass
                    else:
                        pass
                else:
                    pass
                if isinstance(element, BlkDef):
                    element.pfd_equations = block_equations
                else:
                    pass
                if isinstance(element, (TypTr2, TypTr3, TypSym)) and variable_fields is not None:
                    element.pfd_vectors = {field.name: variable_fields[field.name]
                                           for field in schemas[record["class_id"]].fields if field.kind == 300}
                    if isinstance(element, TypSym):
                        element.saturation_voltage_points = element.pfd_vectors["satv"]
                        element.saturation_excitation_points = element.pfd_vectors["satse"]
                        element.saturation_q_voltage_points = element.pfd_vectors["satvq"]
                        element.saturation_q_excitation_points = element.pfd_vectors["satseq"]
                    else:
                        pass
                else:
                    pass
                if isinstance(element, (ElmSym, ElmStactrl, ElmGenstat)) and variable_fields is not None:
                    element.pfd_vectors = {field.name: variable_fields[field.name]
                                           for field in schemas[record["class_id"]].fields if field.kind == 300}
                    if isinstance(element, ElmSym):
                        element.cap_P = element.pfd_vectors.get("cap_P", list())
                        element.cap_Qmn = element.pfd_vectors.get("cap_Qmn", list())
                        element.cap_Qmx = element.pfd_vectors.get("cap_Qmx", list())
                    elif isinstance(element, ElmStactrl):
                        element.vqq = element.pfd_vectors["vqq"]
                        element.psym = variable_fields.get("psym", list())
                        element.pshunts = variable_fields.get("pshunts", list())
                    else:
                        pass
                    if isinstance(element, (ElmSym, ElmGenstat)):
                        element.pCharYrMW = variable_fields.get("pCharYrMW", list())
                        element.pCharYrWS = variable_fields.get("pCharYrWS", list())
                    else:
                        pass
                else:
                    pass
                if isinstance(element, ElmLne) and variable_fields is not None:
                    element.pfd_vectors = {field.name: variable_fields[field.name]
                                           for field in schemas[record["class_id"]].fields if field.kind == 300}
                    element.GPScoords = variable_fields.get("GPScoords", list())
                    element.GPScoords_SIZEROW = len(element.GPScoords)
                    element.GPScoords_SIZECOL = variable_fields.get("GPScoords:SIZECOL", 0)
                    element.tmat = variable_fields.get("tmat", list())
                    element.tmat_SIZECOL = variable_fields.get("tmat:SIZECOL", 0)
                elif isinstance(element, (ElmScap, ElmSind, TypAsmo, TypSwitch)) and variable_fields is not None:
                    element.pfd_vectors = {name: variable_fields[name] for name in element.pfd_vector_names if name in variable_fields}
                elif isinstance(element, ElmAsm) and variable_fields is not None:
                    element.pfd_vectors = {name: variable_fields[name] for name in element.pfd_vector_names if name in variable_fields}
                    element.pfd_matrices = {name: variable_fields[name] for name in element.pfd_extra_matrix_names if name in variable_fields}
                    element.pfd_matrix_columns = {name: variable_fields.get(f"{name}:SIZECOL", 0) for name in element.pfd_extra_matrix_names}
                    element.pCharYrMW = variable_fields.get("pCharYrMW", list())
                    element.pCharYrWS = variable_fields.get("pCharYrWS", list())
                elif isinstance(element, (ElmScap, TypCt, TypVt, ElmAsm, ElmSind, TypAsmo, TypSwitch, ElmValve)) and variable_fields is None:
                    element.raw_pfd_payload = data[text_start:text_start + text_size]
                elif isinstance(element, ChaVec) and variable_fields is not None:
                    element.vector = variable_fields.get("vector", list())
                    element.vector_SIZEROW = len(element.vector)
                    if element.vector:
                        element.vector_0 = element.vector[0]
                    else:
                        pass
                    if len(element.vector) > 1:
                        element.vector_1 = element.vector[1]
                    else:
                        pass
                    if len(element.vector) > 2:
                        element.vector_2 = element.vector[2]
                    else:
                        pass
                elif isinstance(element, ChaVec):
                    element.raw_pfd_payload = data[text_start:text_start + text_size]
                elif isinstance(element, ElmVac) and variable_fields is not None:
                    element.pfd_vectors = {name: variable_fields[name] for name in element.pfd_extra_vector_names if name in variable_fields}
                    element.pfd_matrices = {name: variable_fields[name] for name in element.pfd_extra_matrix_names if name in variable_fields}
                    element.pfd_matrix_columns = {name: variable_fields.get(f"{name}:SIZECOL", 0) for name in element.pfd_extra_matrix_names}
                elif isinstance(element, ElmVac):
                    element.raw_pfd_payload = data[text_start:text_start + text_size]
                else:
                    pass
                if isinstance(element, ElmBoundary) and variable_fields is not None:
                    element.iorient = variable_fields.get("iorient", list())
                    element.cubicles = variable_fields.get("cubicles", list())
                elif isinstance(element, ElmRelay) and variable_fields is not None:
                    element.pelm = variable_fields.get("pelm", list())
                elif isinstance(element, ElmComp) and variable_fields is not None:
                    element.pblk = variable_fields.get("pblk", list())
                    element.pelm = variable_fields.get("pelm", list())
                else:
                    pass
                if isinstance(element, (ElmShnt, ElmTr2)) and variable_fields is not None:
                    element.mTaps = variable_fields.get("mTaps", list())
                    element.pfd_matrix_columns["mTaps"] = variable_fields.get("mTaps:SIZECOL", 0)
                    if isinstance(element, ElmTr2):
                        element.mTaps_SIZEROW = len(element.mTaps)
                        element.mTaps_SIZECOL = element.pfd_matrix_columns["mTaps"]
                        element.coldloadtab2 = variable_fields.get("coldloadtab2", list())
                        element.pfd_matrix_columns["coldloadtab2"] = variable_fields.get("coldloadtab2:SIZECOL", 0)
                    else:
                        element.pfd_vectors = {field.name: variable_fields[field.name]
                                               for field in schemas[record["class_id"]].fields if field.kind == 300}
                else:
                    pass
                if isinstance(element, (IntMat, IntQlim, IntQpcurve)) and electrical_matrix_fields is None:
                    raw_matrix_start: int = record["offset"]
                    raw_matrix_size: int = struct.unpack_from("<I", data, raw_matrix_start - 4)[0]
                    element.raw_pfd_payload = data[raw_matrix_start:raw_matrix_start + raw_matrix_size]
                else:
                    pass
                if isinstance(element, SetDataext):
                    element.currentClassManager = external_data_manager
                    element.raw_pfd_payload = external_data_raw
                elif isinstance(element, ComRel3):
                    element.raw_pfd_payload = reliability_raw
                elif isinstance(element, TriTime):
                    element.raw_pfd_payload = tritime_raw
                elif isinstance(element, (TypLodwecc, TriCont, ComBoundary, EvtTap)):
                    element.raw_pfd_payload = last_vector_raw
                elif isinstance(element, (VisBdia, VisDraw, VisDrawpq, VisEigen, VisFft, VisGrfnet, VisHrm, VisMagndiffplt, VisModbar, VisModphasor, VisOcplot, VisPath, VisPcompdiffplt, VisPdc, VisPlottz, VisSweepplot, VisSwitch, VisText, VisVec, VisVsag, VisBitmap, VisDefcrv)):
                    element.raw_pfd_payload = visual_vector_raw
                elif isinstance(element, IntSwitching):
                    element.raw_pfd_payload = switching_raw
                elif isinstance(element, (ComArcreport, ComStatsim, ComRndest, ComSto, ComAuditreport, SetFeedertools, SetScenariosel)):
                    element.raw_pfd_payload = vector_class_raw
                elif isinstance(element, (PltVectorplot, PltEigenmode, PltComplexdata, PltEigenvalues, IntVersion)):
                    element.raw_pfd_payload = special_plot_raw
                elif isinstance(element, TypFlicker):
                    element.raw_pfd_payload = flicker_raw
                elif isinstance(element, TypFrl):
                    element.raw_pfd_payload = typfrl_raw
                elif isinstance(element, (ComAddlabel, ComAddon, ComCntreport, ComDiffoutage, ComSeteval, ComShctrace, ComVsag, SetTransf)):
                    element.raw_pfd_payload = extra_command_raw
                elif isinstance(element, (ComAddlabel, ComAddon, ComCntreport, ComDiffoutage, ComSeteval, ComShctrace, ComVsag, SetTransf)):
                    element.raw_pfd_payload = chile_command_raw
                elif isinstance(element, (ComCk, ComCoordreport, ComFeedertool, ComFreqresp, ComProtreport, ComShcsweep)):
                    element.raw_pfd_payload = shared_command_raw
                elif isinstance(element, (ComGrp, ComHeatmap, ComInterfconf, ComLoadsnapshot, ComModres, ComSgllayout)):
                    element.raw_pfd_payload = graphics_command_raw
                elif isinstance(element, SetColours):
                    element.raw_pfd_payload = colours_raw
                elif isinstance(element, SetColscheme):
                    element.raw_pfd_payload = colscheme_raw
                elif isinstance(element, (VisMeas, VisValue, VisXvalue, VisCursor)):
                    element.raw_pfd_payload = visual_marker_raw
                elif isinstance(element, VisPlot2):
                    element.raw_pfd_payload = plot2_raw
                elif isinstance(element, DgsOption):
                    element.raw_pfd_payload = option_raw
                elif isinstance(element, ElmCompare):
                    element.raw_pfd_payload = elmcompare_raw
                elif isinstance(element, ElmFile):
                    element.raw_pfd_payload = elmfile_raw
                elif isinstance(element, TypAsm):
                    element.raw_pfd_payload = typasm_raw
                elif isinstance(element, (IntNetworkFolder, ComNew, ComReset, ComEd, SetTime, ComStepres, ComDocu, SetDesktop, ComPrjdiff, ComDsl2mod, IntDvar, ElmFrl, SetVilytpage, IntFont)):
                    element.raw_pfd_payload = lifecycle_raw
                elif isinstance(element, (ComPfdimport, ComWr)):
                    element.raw_pfd_payload = pfd_file_command_raw
                    if isinstance(element, ComPfdimport) and pfd_file_fields is not None:
                        if "cbFileImports" not in pfd_file_fields:
                            element.cbFileImports = None
                        else:
                            pass
                        if "fileNames" not in pfd_file_fields:
                            element.fileNames = None
                        else:
                            pass
                    else:
                        pass
                elif isinstance(element, (ComHldf, ComMod, ComDiff)):
                    element.raw_pfd_payload = harmonic_modal_raw
                elif isinstance(element, (IntVec, ComNmink, ComDbupd, ComHist, SetTabgroup, ComSh, ElmShntctrl, SetPrj, IntColpalette, ComPfdexport, ComExppsse, FunDistest, ComIdent, ComCosim, ComCosimsetup)):
                    element.raw_pfd_payload = vector_command_raw
                elif isinstance(element, (ComFsweep, ComVstab, ComOpf, ComSimoutage)):
                    element.raw_pfd_payload = analysis_raw
                elif isinstance(element, (TypLodind, ChaScalar, IntFaultgrp)):
                    element.raw_pfd_payload = load_characteristic_raw
                elif isinstance(element, (RelFdetaegalst, TypFdetaegalst, SetTrigger, RelFdetalst, TypFdetalst)):
                    element.raw_pfd_payload = fault_start_raw
                elif isinstance(element, (ComImport, ComPsse, ComBalance, ComCheck, ComCheckctrl, ComSet)):
                    element.raw_pfd_payload = import_check_raw
                elif isinstance(element, ComExport):
                    element.raw_pfd_payload = dgs_export_raw
                elif isinstance(element, (ElmRec, TypRec, ElmDcu)):
                    element.raw_pfd_payload = rectifier_raw
                elif isinstance(element, (ElmPco__4, ElmPco__17, ElmPmu__6, ElmVco__1, ElmPco__2, ElmPmu__1, ElmPmu__17)):
                    element.raw_pfd_payload = legacy_dynamic_raw
                elif isinstance(element, IntPrj):
                    element.raw_pfd_payload = project_raw
                elif isinstance(element, ComReport):
                    element.raw_pfd_payload = report_raw
                elif isinstance(element, ComRes):
                    element.raw_pfd_payload = result_export_raw
                elif isinstance(element, IntCase):
                    element.raw_pfd_payload = study_case_raw
                elif isinstance(element, ElmSecctrl):
                    element.raw_pfd_payload = secondary_raw
                elif isinstance(element, (ComShc, ComSim, ComInc, ComStep, ComEcho)):
                    element.raw_pfd_payload = calculation_raw
                elif isinstance(element, (ElmOperator, IntViewbookmark, SetAutofilter, IntPlot, SetDeskpage, GrpPage, IntDplmap, IntDplvec, IntAcscheme, IntEvtshc, IntScn, IntScenario)):
                    element.raw_pfd_payload = source_settings_raw
                elif isinstance(element, ElmMut):
                    element.raw_pfd_payload = mutual_raw
                elif isinstance(element, TriFreq):
                    element.raw_pfd_payload = frequency_scale_raw
                elif isinstance(element, TriDisc):
                    element.raw_pfd_payload = discrete_scale_raw
                elif isinstance(element, ChaMat):
                    element.raw_pfd_payload = characteristic_raw
                elif isinstance(element, TypChatoc):
                    element.raw_pfd_payload = characteristic_raw
                elif isinstance(element, ElmFolder):
                    element.raw_pfd_payload = equipment_folder_raw
                elif isinstance(element, TypHmccur):
                    element.raw_pfd_payload = harmonic_raw
                elif isinstance(element, TypTow):
                    element.raw_pfd_payload = tower_raw
                    if tower_fields is not None:
                        element.pfd_vectors = {field.name: tower_fields[field.name] for field in schemas[record["class_id"]].fields if field.kind == 300}
                        element.pfd_matrices = {field.name: tower_fields[field.name] for field in schemas[record["class_id"]].fields if field.kind == 301}
                        element.pfd_matrix_columns = {field.name: tower_fields[f"{field.name}:SIZECOL"] for field in schemas[record["class_id"]].fields if field.kind == 301}
                        element.pfd_description = tower_fields["desc"]
                        element.pfd_description_components = tower_fields.get("desc_c", list())
                        element.pfd_metadata_version = tower_fields["typemetadata_version"]
                        element.pfd_metadata_key = tower_fields["typemetadata_key"]
                        element.pfd_metadata_change_log = tower_fields["typemetadata_changeLog"]
                        element.pfd_data_ext_blob = tower_fields["dataExtBlob"]
                        element.nphas = element.pfd_vectors["nphas"]
                        element.ktrto = element.pfd_vectors["ktrto"]
                        element.nphas_SIZEROW = len(element.nphas)
                        element.ktrto_SIZEROW = len(element.ktrto)
                        element.xy_e = element.pfd_matrices["xy_e"]
                        element.xy_e_SIZEROW = len(element.xy_e)
                        element.xy_e_SIZECOL = element.pfd_matrix_columns["xy_e"]
                        element.xy_c = element.pfd_matrices["xy_c"]
                        element.xy_c_SIZEROW = len(element.xy_c)
                        element.xy_c_SIZECOL = element.pfd_matrix_columns["xy_c"]
                        element.R_c0 = element.pfd_matrices["R_c0"]
                        element.R_c0_SIZEROW = len(element.R_c0)
                        element.R_c0_SIZECOL = element.pfd_matrix_columns["R_c0"]
                        element.X_c0 = element.pfd_matrices["X_c0"]
                        element.X_c0_SIZEROW = len(element.X_c0)
                        element.X_c0_SIZECOL = element.pfd_matrix_columns["X_c0"]
                        element.R_c1 = element.pfd_matrices["R_c1"]
                        element.R_c1_SIZEROW = len(element.R_c1)
                        element.R_c1_SIZECOL = element.pfd_matrix_columns["R_c1"]
                        element.X_c1 = element.pfd_matrices["X_c1"]
                        element.X_c1_SIZEROW = len(element.X_c1)
                        element.X_c1_SIZECOL = element.pfd_matrix_columns["X_c1"]
                        element.B_c0 = element.pfd_matrices["B_c0"]
                        element.B_c0_SIZEROW = len(element.B_c0)
                        element.B_c0_SIZECOL = element.pfd_matrix_columns["B_c0"]
                        element.B_c1 = element.pfd_matrices["B_c1"]
                        element.B_c1_SIZEROW = len(element.B_c1)
                        element.B_c1_SIZECOL = element.pfd_matrix_columns["B_c1"]
                        element.G_c0 = element.pfd_matrices["G_c0"]
                        element.G_c0_SIZEROW = len(element.G_c0)
                        element.G_c0_SIZECOL = element.pfd_matrix_columns["G_c0"]
                        element.G_c1 = element.pfd_matrices["G_c1"]
                        element.G_c1_SIZEROW = len(element.G_c1)
                        element.G_c1_SIZECOL = element.pfd_matrix_columns["G_c1"]
                        element.pcond_e = tower_fields["pcond_e"]
                        element.pcond_c = tower_fields["pcond_c"]
                        element.pcond_e_SIZEROW = len(element.pcond_e)
                        element.pcond_c_SIZEROW = len(element.pcond_c)
                    else:
                        pass
                elif isinstance(element, ElmTow):
                    element.raw_pfd_payload = tower_raw
                    if tower_fields is not None:
                        element.pfd_vectors = {field.name: tower_fields[field.name] for field in schemas[record["class_id"]].fields if field.kind == 300}
                        element.pfd_matrices = {field.name: tower_fields[field.name] for field in schemas[record["class_id"]].fields if field.kind == 301}
                        element.pfd_matrix_columns = {field.name: tower_fields[f"{field.name}:SIZECOL"] for field in schemas[record["class_id"]].fields if field.kind == 301}
                        element.pfd_description = tower_fields["desc"]
                        element.pfd_data_ext_blob = tower_fields["dataExtBlob"]
                        element.dpolar = element.pfd_vectors["dpolar"]
                        element.dphasing = [int(value) for value in element.pfd_vectors["dphasing"]]
                        element.pGeo = tower_fields["pGeo"]
                        element.pCon_e = tower_fields["pCon_e"]
                        element.plines = tower_fields["plines"]
                        element.pCon_c = tower_fields["pCon_c"]
                    else:
                        pass
                elif isinstance(element, IntSym):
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
                elif isinstance(element, VisLegend):
                    element.raw_pfd_payload = legend_raw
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
                    element.raw_pfd_payload = photovoltaic_raw
                    element.pfd_source_attributes = attributes.copy()
                    if photovoltaic_raw is not None:
                        photovoltaic_source_retained += 1
                    else:
                        pass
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
    if characteristic_unknown_refs:
        circuit.logger.add_warning("PFD characteristic scale references are absent from the external reference table",
                                   value=characteristic_unknown_refs, device_class="ChaMat")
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
    if frequency_scale_invalid:
        circuit.logger.add_warning("PFD frequency scale layouts could not be validated; source payload retained",
                                   value=frequency_scale_invalid, device_class="TriFreq")
    else:
        pass
    if equipment_folder_invalid:
        circuit.logger.add_warning("PFD equipment folder layouts could not be validated; source payload retained",
                                   value=equipment_folder_invalid, device_class="ElmFolder")
    else:
        pass
    if harmonic_type_invalid:
        circuit.logger.add_warning("PFD harmonic spectrum layouts could not be validated; source payload retained",
                                   value=harmonic_type_invalid, device_class="TypHmccur")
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

# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import csv
import io
import math
import struct
from enum import Enum, IntEnum
from typing import Any, Dict, List
from VeraGridEngine.IO.dgs.dgs_events import DgsEventDeclaration


class PowerFactoryVscType(IntEnum):
    """Identify the native PowerFactory PWM-converter topology.

    The numeric members are the declarative ``vsctype`` values exported by
    ``ElmVsc`` and ``ElmVscmono``.
    """

    TwoLevel = 0
    HalfBridgeMmc = 1
    FullBridgeMmc = 2


class PowerFactoryLineInstallationType(Enum):
    """Classify the physical installation declared by a DGS line type.

    PowerFactory has used both the legacy ``aohl_`` text field and the newer
    ``cohl_`` integer field for the same cable-versus-overhead distinction.
    ``Unknown`` and ``Conflict`` preserve source uncertainty instead of
    replacing it with a parser default.
    """

    Unknown = 'unknown'
    Cable = 'cable'
    Overhead = 'overhead'
    Conflict = 'conflict'


def _split_dgs_line(line: str) -> List[str]:
    """
    Split a DGS record honoring quoted semicolons.

    :param line: Raw DGS record line.
    :return: Parsed record fields.
    """
    return next(csv.reader([line.rstrip('\n')], delimiter=';', quotechar='"'))


def _parse_elm_dsl_param_value(raw: str | None) -> float | str | None:
    """
    Parse one ElmDsl parameter value from the DGS row.

    :param raw: Raw DGS text.
    :return: Parsed numeric value, raw text fallback, or ``None`` for empty placeholders.
    """
    if raw is None:
        return None
    else:
        pass

    text: str = raw.strip()
    if text in {'', '*'}:
        return None
    else:
        pass

    try:
        return float(text.replace(',', '.'))
    except ValueError:
        return text


class DgsProperty:
    """
    Dgs Property
    """

    __slots__ = (
        "name",
        "dgs_type",
        "description",
        "py_name",
        "optional",
        "py_type",
        "default_value",
    )

    def __init__(self,
                 name: str,
                 dgs_type: str,
                 description: str,
                 py_name: str,
                 optional: bool = False) -> None:
        """Describe one typed DGS column.

        :param name: Exact DGS header name.
        :param dgs_type: Native DGS scalar type declaration.
        :param description: Human-readable column description.
        :param py_name: Target Python attribute name.
        :param optional: Preserve missing placeholders as ``None``.
        :return: None.
        """
        self.name: str = name
        self.dgs_type: str = dgs_type
        self.description: str = description
        self.py_name: str = py_name
        self.optional: bool = bool(optional)
        self.py_type: type = str
        self.default_value: str | int | bool | float | None = None

        if dgs_type.startswith("b"):  # boolean
            self.py_type = bool
            self.default_value = False

        elif dgs_type.startswith("i"):  # integer
            self.py_type = int
            self.default_value = 0

        elif dgs_type.startswith("r"):  # real/float
            self.py_type = float
            self.default_value = 0.0

        elif dgs_type.startswith("a"):  # string
            self.py_type = str
            self.default_value = ""

        elif dgs_type.startswith("p"):  # object reference
            self.py_type = str
            self.default_value = None

        else:
            # Unknown/rare types: keep as string by default
            self.py_type = str
            self.default_value = None

    def parse(self, raw: str | None) -> str | int | bool | float | None:
        """

        :param raw: incoming value
        :return:
        """
        if raw is None:
            if self.optional:
                return None
            else:
                return self.default_value

        raw = raw.strip()

        # PowerFactory placeholders / missing values
        if raw == "" or raw == "*":
            if self.optional:
                return None
            else:
                return self.default_value

        # Boolean parsing
        if self.py_type is bool:
            v = raw.strip().lower()
            if v in {"1", "true", "t", "yes", "y"}:
                return True
            elif v in {"0", "false", "f", "no", "n"}:
                return False
            else:
                # Unexpected encoding → fallback
                return self.default_value

        # Numeric parsing (int/float) with decimal comma
        if self.py_type in (int, float):
            raw_norm = raw.replace(",", ".")
            try:
                if self.py_type is int:
                    # Preserve exact 64-bit integers before accepting decimal text.
                    try:
                        return int(raw_norm)
                    except ValueError:
                        return int(float(raw_norm))
                else:
                    return float(raw_norm)
            except (ValueError, OverflowError):
                if self.optional:
                    return None
                else:
                    return self.default_value

        # String/reference
        return raw

    def format(self, value: str | int | bool | float | None) -> str:
        """

        :param value:
        :return:
        """
        if value is None:
            return ''
        if self.dgs_type == 'b':
            return '1' if bool(value) else '0'
        return str(value)


class DGSElement:
    """
    Base class
    """
    __slots__ = ()
    element_type: str
    properties_list: List[DgsProperty]
    properties: Dict[str, DgsProperty]

    def __init_subclass__(cls):
        cls.properties = {p.name: p for p in cls.properties_list}
        slots = {slot for base in cls.__mro__ for slot in base.__dict__.get('__slots__', ())}
        if '__dict__' in cls.__dict__:
            return
        for prop in cls.properties_list:
            if prop.py_name in slots:
                continue
            parts = prop.name.split(':')
            if len(parts) > 1 and all(part.isdigit() for part in parts[1:]) and parts[0] in slots:
                continue
            raise TypeError(f"{cls.__name__}: DGS field {prop.name} has no declared attribute")

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "BlkSlot":
        """
        Parse a DGS data line using a header-derived column map.

        Parameters
        ----------
        line : str
            Raw data line from DGS
        header_map : dict[str, int]
            Mapping {property_name -> column_index}
            derived from the $$ header line
        """
        parts = _split_dgs_line(line)
        obj = cls()

        for prop in cls.properties_list:

            idx = header_map.get(prop.name, None)

            # Fix ID vs FID thing, internally it is always ID, and we handle the FID issue
            if idx is None and prop.name == "ID":
                idx = header_map.get("FID", None)
            elif idx is None and prop.name == "FID":
                idx = header_map.get("ID", None)
            else:
                pass

            if idx is not None:

                if -1 < idx < len(parts):
                    raw = parts[idx]
                    value = prop.parse(raw)
                    setattr(obj, prop.py_name, value)
                else:
                    # Column declared but missing in this line
                    pass
            else:
                # Property not present in this DGS version
                pass

        return obj

    def to_dgs_line(self) -> str:
        """
        Create DGS line
        :return:
        """
        values = []
        slots = {slot for base in type(self).__mro__ for slot in base.__dict__.get('__slots__', ())}
        for prop in self.properties_list:
            parts = prop.name.split(':')
            indexed_aggregate = (len(parts) > 1 and all(part.isdigit() for part in parts[1:])
                                 and prop.py_name not in slots and parts[0] in slots)
            if not indexed_aggregate:
                value = object.__getattribute__(self, prop.py_name)
            else:
                value = object.__getattribute__(self, parts[0])
                for index in parts[1:]:
                    if int(index) >= len(value):
                        value = prop.default_value
                        break
                    value = value[int(index)]
            values.append(prop.format(value))
        # PowerFactory requires quoting text with leading or trailing blanks.
        quoting: int = csv.QUOTE_ALL if any(value and value != value.strip() for value in values) else csv.QUOTE_MINIMAL
        output: io.StringIO = io.StringIO(newline="")
        csv.writer(output, delimiter=";", lineterminator="\n", quoting=quoting).writerow(values)
        return output.getvalue()[:-1]

    def __repr__(self):
        """

        :return:
        """
        if hasattr(self, "loc_name"):
            return self.loc_name
        else:
            return self.ID


class ChaRef(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
    )
    element_type = 'ChaRef'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""


class TriDisc(DGSElement):
    """PowerFactory discrete scale and its ordered case labels."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "gnrl_modif", "cases", "desc")
    element_type = "TriDisc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the discrete scale and its text fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.cases: str = ""
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TriDisc:
        """Read ordered case labels and descriptions without stripping spaces.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed discrete scale.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TriDisc = super().parse_line(line, header_map)
        cases: str | None = _parse_dgs_string_vector(parts, header_map, "cases")
        description: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if cases is not None:
            obj.cases = cases
        else:
            pass
        if description is not None:
            obj.desc = description
        else:
            pass
        return obj


class ChaMat(DGSElement):
    """PowerFactory matrix characteristic and its row and column scales."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "exponent",
                 "iSchemeStatus", "approx", "degree", "usage", "icolcha", "useExponent", "gnrl_modif",
                 "scalecol", "scalerow", "matrix", "typemetadata_version", "typemetadata_key",
                 "typemetadata_changeLog", "desc")
    element_type = "ChaMat"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("exponent", "a:6", "Exponent", py_name="exponent"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("approx", "i", "Approximation", py_name="approx"),
        DgsProperty("degree", "i", "Polynomial degree", py_name="degree"),
        DgsProperty("usage", "i", "Usage", py_name="usage"),
        DgsProperty("icolcha", "i", "Characteristic column", py_name="icolcha"),
        DgsProperty("useExponent", "i", "Exponent option", py_name="useExponent"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("scalecol", "p", "Column scale", py_name="scalecol"),
        DgsProperty("scalerow", "p", "Row scale", py_name="scalerow"),
    ]

    def __init__(self) -> None:
        """Initialize matrix characteristic settings and scales.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.exponent: str = ""
        self.iSchemeStatus: int = 0
        self.approx: int = 0
        self.degree: int = 0
        self.usage: int = 0
        self.icolcha: int = 0
        self.useExponent: int = 0
        self.gnrl_modif: int = 0
        self.scalecol: str | None = None
        self.scalerow: str | None = None
        self.matrix: List[List[float | None]] = list()
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ChaMat:
        """Read the matrix and its description/metadata lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed matrix characteristic.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ChaMat = super().parse_line(line, header_map)
        rows: int = _parse_dgs_size(_dgs_get(parts, header_map, "matrix:SIZEROW"))
        columns: int = _parse_dgs_size(_dgs_get(parts, header_map, "matrix:SIZECOL"))
        if rows <= len(header_map) and columns <= len(header_map) and rows * columns <= len(header_map):
            obj.matrix = _parse_dgs_real_matrix(parts, header_map, "matrix")
        else:
            pass
        version: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        key: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        log: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        description: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if version is not None:
            obj.typemetadata_version = version
        else:
            pass
        if key is not None:
            obj.typemetadata_key = key
        else:
            pass
        if log is not None:
            obj.typemetadata_changeLog = log
        else:
            pass
        if description is not None:
            obj.desc = description
        else:
            pass
        return obj


class ChaVec(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "scale",
        "usage",
        "approx",
        "vector_SIZEROW",
        "vector_0",
        "vector_1",
        "vector_2",
    )
    element_type = 'ChaVec'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('scale', 'p', 'DGS field scale (p)', py_name='scale'),
        DgsProperty('usage', 'i', 'DGS field usage (i)', py_name='usage'),
        DgsProperty('approx', 'i', 'DGS field approx (i)', py_name='approx'),
        DgsProperty('vector:SIZEROW', 'i', 'DGS field vector:SIZEROW (i)', py_name='vector_SIZEROW'),
        DgsProperty('vector:0', 'r', 'DGS field vector:0 (r)', py_name='vector_0'),
        DgsProperty('vector:1', 'r', 'DGS field vector:1 (r)', py_name='vector_1'),
        DgsProperty('vector:2', 'r', 'DGS field vector:2 (r)', py_name='vector_2'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.scale: str = ""
        self.usage: int = 0
        self.approx: int = 0
        self.vector_SIZEROW: int = 0
        self.vector_0: float = 0.0
        self.vector_1: float = 0.0
        self.vector_2: float = 0.0


class IntThrating(DGSElement):
    """PowerFactory thermal-rating table and its operating conditions."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "table_valid", "iopt_unit",
                 "optTa", "optWind", "optSolar", "PostRating", "PreRating", "preload", "duration",
                 "configTa", "configWind", "configSolar", "MyMatrix", "contRatMat", "pfd_desc",
                 "typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "pfd_root_id",
                 "raw_pfd_payload")
    element_type = "IntThrating"
    properties_list = [
        DgsProperty("ID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "In Folder", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Characteristic name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign key", py_name="for_name"),
        DgsProperty("table_valid", "i", "Table valid", py_name="table_valid"),
        DgsProperty("iopt_unit", "i", "Unit option", py_name="iopt_unit"),
        DgsProperty("optTa", "i", "Ambient temperature option", py_name="optTa"),
        DgsProperty("optWind", "i", "Wind option", py_name="optWind"),
        DgsProperty("optSolar", "i", "Solar radiation option", py_name="optSolar"),
        DgsProperty("PostRating", "r", "Post-fault rating", py_name="PostRating"),
        DgsProperty("PreRating", "r", "Pre-fault rating", py_name="PreRating"),
        DgsProperty("root_id", "p", "Source root", py_name="pfd_root_id", optional=True),
    ]

    def __init__(self) -> None:
        """Initialize the scalar settings and retained source tables.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.table_valid: int = 0
        self.iopt_unit: int = 0
        self.optTa: int = 0
        self.optWind: int = 0
        self.optSolar: int = 0
        self.PostRating: float = 0.0
        self.PreRating: float = 0.0
        self.preload: List[float | None] = list()
        self.duration: List[float | None] = list()
        self.configTa: List[float | None] = list()
        self.configWind: List[float | None] = list()
        self.configSolar: List[float | None] = list()
        self.MyMatrix: List[List[float | None]] = list()
        self.contRatMat: List[List[float | None]] = list()
        self.pfd_desc: str = ""
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.pfd_root_id: str | None = None
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntThrating":
        """Read the rating vectors, matrices and metadata from a DGS row.

        :param line: Raw DGS row.
        :param header_map: Column indices by attribute name.
        :return: Parsed thermal-rating object.
        """
        obj: IntThrating = super().parse_line(line, header_map)
        parts: List[str] = _split_dgs_line(line)
        obj.preload = _parse_dgs_bounded_float_vector(parts, header_map, "preload", len(header_map))
        obj.duration = _parse_dgs_bounded_float_vector(parts, header_map, "duration", len(header_map))
        obj.configTa = _parse_dgs_bounded_float_vector(parts, header_map, "configTa", len(header_map))
        obj.configWind = _parse_dgs_bounded_float_vector(parts, header_map, "configWind", len(header_map))
        obj.configSolar = _parse_dgs_bounded_float_vector(parts, header_map, "configSolar", len(header_map))
        obj.MyMatrix = _parse_dgs_real_matrix(parts, header_map, "MyMatrix")
        obj.contRatMat = _parse_dgs_real_matrix(parts, header_map, "contRatMat")
        obj.pfd_desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        obj.typemetadata_version = _parse_dgs_string_vector(parts, header_map, "typemetadata_version") or ""
        obj.typemetadata_key = _parse_dgs_string_vector(parts, header_map, "typemetadata_key") or ""
        obj.typemetadata_changeLog = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog") or ""
        return obj


class IntQpcurve(DGSElement):
    """Reactive-power versus active-power characteristic."""

    __slots__ = ("ID", "loc_name", "fold_id", "mtype", "inputmod", "iOrient", "smoothfac", "aP", "bP", "cP",
                 "P", "Q", "Ppu", "Qpu", "pfd_desc", "cimRdfId", "pfd_root_id", "raw_pfd_payload")
    element_type = "IntQpcurve"
    properties_list = [
        DgsProperty("ID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "In folder", py_name="fold_id"),
        DgsProperty("mtype", "i", "Characteristic type", py_name="mtype"),
        DgsProperty("inputmod", "i", "Input units", py_name="inputmod"),
        DgsProperty("iOrient", "i", "Characteristic orientation", py_name="iOrient"),
        DgsProperty("smoothfac", "r", "Smoothing factor", py_name="smoothfac"),
        DgsProperty("aP", "r", "First polynomial coefficient", py_name="aP"),
        DgsProperty("bP", "r", "Second polynomial coefficient", py_name="bP"),
        DgsProperty("cP", "r", "Third polynomial coefficient", py_name="cP"),
        DgsProperty("root_id", "p", "Source root", py_name="pfd_root_id", optional=True),
    ]

    def __init__(self) -> None:
        """Initialize the curve settings and its source data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.mtype: int = 0
        self.inputmod: int = 0
        self.iOrient: int = 0
        self.smoothfac: float = 0.0
        self.aP: float = 0.0
        self.bP: float = 0.0
        self.cP: float = 0.0
        self.P: List[float | None] = list()
        self.Q: List[float | None] = list()
        self.Ppu: List[float | None] = list()
        self.Qpu: List[float | None] = list()
        self.pfd_desc: str = ""
        self.cimRdfId: str = ""
        self.pfd_root_id: str | None = None
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntQpcurve":
        """Read the curve's numeric vectors and text metadata.

        :param line: Raw DGS row.
        :param header_map: Column indices by attribute name.
        :return: Parsed characteristic.
        """
        obj: IntQpcurve = super().parse_line(line, header_map)
        parts: List[str] = _split_dgs_line(line)
        obj.P = _parse_dgs_bounded_float_vector(parts, header_map, "P", len(header_map))
        obj.Q = _parse_dgs_bounded_float_vector(parts, header_map, "Q", len(header_map))
        obj.Ppu = _parse_dgs_bounded_float_vector(parts, header_map, "Ppu", len(header_map))
        obj.Qpu = _parse_dgs_bounded_float_vector(parts, header_map, "Qpu", len(header_map))
        obj.pfd_desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        obj.cimRdfId = _parse_dgs_string_vector(parts, header_map, "cimRdfId") or ""
        return obj


class IntQlim(DGSElement):
    """PowerFactory generator capability curve and voltage-dependent limits."""
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "inputmod",
        "voltagedep",
        "active_power",
        "reactive_power_min",
        "reactive_power_max",
        "cap_P", "cap_Qmn", "cap_Qmx", "cap_Ppu", "cap_Qmnpu", "cap_Qmxpu",
        "volevel", "volevelpu", "psetpoin", "psetpoinpu", "MatrixQmax", "MatQmaxpu", "MatrixQmin",
        "MatQminpu", "pfd_desc", "pfd_root_id", "raw_pfd_payload",
    )
    element_type = 'IntQlim'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('inputmod', 'i', 'Input mode: 1 in p.u. of the machine, 0 in MW and Mvar', py_name='inputmod'),
        DgsProperty('voltagedep', 'i', 'Voltage-dependent capability', py_name='voltagedep'),
        DgsProperty('root_id', 'p', 'Source root', py_name='pfd_root_id', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.inputmod: int = 0
        self.voltagedep: int = 0
        self.active_power: List[float] = list()
        self.reactive_power_min: List[float] = list()
        self.reactive_power_max: List[float] = list()
        self.cap_P: List[float | None] = list()
        self.cap_Qmn: List[float | None] = list()
        self.cap_Qmx: List[float | None] = list()
        self.cap_Ppu: List[float | None] = list()
        self.cap_Qmnpu: List[float | None] = list()
        self.cap_Qmxpu: List[float | None] = list()
        self.volevel: List[float | None] = list()
        self.volevelpu: List[float | None] = list()
        self.psetpoin: List[float | None] = list()
        self.psetpoinpu: List[float | None] = list()
        self.MatrixQmax: List[List[float | None]] = list()
        self.MatQmaxpu: List[List[float | None]] = list()
        self.MatrixQmin: List[List[float | None]] = list()
        self.MatQminpu: List[List[float | None]] = list()
        self.pfd_desc: str = ""
        self.pfd_root_id: str | None = None
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntQlim":
        """Read the capability points in the units the curve declares.

        A curve with a missing point is left empty, so its machines keep their
        declared limits instead of the import failing on an optional table.

        :param line: Raw DGS line.
        :param header_map: Column index by header name.
        :return: Parsed capability curve.
        """
        obj: IntQlim = super().parse_line(line, header_map)
        parts: List[str] = _split_dgs_line(line)
        obj.cap_P = _parse_dgs_bounded_float_vector(parts, header_map, "cap_P", len(header_map))
        obj.cap_Qmn = _parse_dgs_bounded_float_vector(parts, header_map, "cap_Qmn", len(header_map))
        obj.cap_Qmx = _parse_dgs_bounded_float_vector(parts, header_map, "cap_Qmx", len(header_map))
        obj.cap_Ppu = _parse_dgs_bounded_float_vector(parts, header_map, "cap_Ppu", len(header_map))
        obj.cap_Qmnpu = _parse_dgs_bounded_float_vector(parts, header_map, "cap_Qmnpu", len(header_map))
        obj.cap_Qmxpu = _parse_dgs_bounded_float_vector(parts, header_map, "cap_Qmxpu", len(header_map))
        obj.volevel = _parse_dgs_bounded_float_vector(parts, header_map, "volevel", len(header_map))
        obj.volevelpu = _parse_dgs_bounded_float_vector(parts, header_map, "volevelpu", len(header_map))
        obj.psetpoin = _parse_dgs_bounded_float_vector(parts, header_map, "psetpoin", len(header_map))
        obj.psetpoinpu = _parse_dgs_bounded_float_vector(parts, header_map, "psetpoinpu", len(header_map))
        obj.MatrixQmax = _parse_dgs_real_matrix(parts, header_map, "MatrixQmax")
        obj.MatQmaxpu = _parse_dgs_real_matrix(parts, header_map, "MatQmaxpu")
        obj.MatrixQmin = _parse_dgs_real_matrix(parts, header_map, "MatrixQmin")
        obj.MatQminpu = _parse_dgs_real_matrix(parts, header_map, "MatQminpu")
        obj.pfd_desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        suffix: str
        if obj.inputmod == 1:
            suffix = "pu"
        else:
            suffix = ""
        if suffix:
            active_power: List[float | None] = obj.cap_Ppu
            reactive_power_min: List[float | None] = obj.cap_Qmnpu
            reactive_power_max: List[float | None] = obj.cap_Qmxpu
        else:
            active_power = obj.cap_P
            reactive_power_min = obj.cap_Qmn
            reactive_power_max = obj.cap_Qmx
        if (len(active_power) == len(reactive_power_min) == len(reactive_power_max)
                and None not in active_power + reactive_power_min + reactive_power_max):
            obj.active_power = active_power
            obj.reactive_power_min = reactive_power_min
            obj.reactive_power_max = reactive_power_max
        else:
            pass
        return obj


class ElmComp(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "outserv",
        "pblk",
        "pelm",
        "contents",
    )
    element_type = 'ElmComp'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.outserv: int = 0
        self.pblk: List[str | None] = list()
        self.pelm: List[str | None] = list()
        self.contents: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        obj = super().parse_line(line, header_map)

        raw_pblk = _dgs_get(parts, header_map, 'pblk:SIZEROW')
        n_pblk = int(float(raw_pblk.replace(',', '.'))) if raw_pblk is not None and raw_pblk.strip() != '' else 0
        for i in range(n_pblk):
            raw_ptr = _dgs_get(parts, header_map, f'pblk:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pblk.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        raw_pelm = _dgs_get(parts, header_map, 'pelm:SIZEROW')
        n_pelm = int(float(raw_pelm.replace(',', '.'))) if raw_pelm is not None and raw_pelm.strip() != '' else 0
        for i in range(n_pelm):
            raw_ptr = _dgs_get(parts, header_map, f'pelm:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pelm.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        raw_contents = _dgs_get(parts, header_map, 'contents:SIZEROW')
        n_contents = int(
            float(raw_contents.replace(',', '.'))) if raw_contents is not None and raw_contents.strip() != '' else 0
        for i in range(n_contents):
            raw_text = _dgs_get(parts, header_map, f'contents:{i}')
            raw_text = raw_text.strip() if raw_text is not None else ''
            if raw_text != '' and raw_text != '*':
                obj.contents.append(raw_text)

        return obj


class ElmDsl(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "outserv",
        "params",
        "pelm",
        "signal",
        "parameter_names",
        "matrix",
        "matrix2",
        "oarrmat",
    )
    element_type = 'ElmDsl'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.outserv: int = 0
        self.params: List[float | str | None] = list()
        self.pelm: List[str | None] = list()
        self.signal: List[str] = list()
        self.parameter_names: List[str] = list()
        # Internal ``array_`` characteristics ("Advanced 1" page): every array
        # owns two adjacent columns and states its point count in row 0.
        self.matrix: List[List[float | None]] = list()
        # Second internal matrix (two-dimensional characteristics), retained as exported.
        self.matrix2: List[List[float | None]] = list()
        # External ``oarray_`` characteristics: references to child IntMat objects.
        self.oarrmat: List[str] = list()

    def get_parameter_map(self) -> Dict[str, float | str | None]:
        """
        Return the instance parameter mapping using the DGS order.

        :return: Dictionary keyed by PowerFactory parameter name.
        """
        return {
            name: value
            for name, value in zip(self.parameter_names, self.params)
        }

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        obj = super().parse_line(line, header_map)

        raw_params_size = _dgs_get(parts, header_map, 'params:SIZEROW')
        n_params = int(float(
            raw_params_size.replace(',', '.'))) if raw_params_size is not None and raw_params_size.strip() != '' else 0
        for i in range(n_params):
            # The ElmDsl row stores the concrete instance values that must later feed the generated event_dict.
            obj.params.append(_parse_elm_dsl_param_value(_dgs_get(parts, header_map, f'params:{i}')))

        raw_pelm = _dgs_get(parts, header_map, 'pelm:SIZEROW')
        n_pelm = int(float(raw_pelm.replace(',', '.'))) if raw_pelm is not None and raw_pelm.strip() != '' else 0
        for i in range(n_pelm):
            raw_ptr = _dgs_get(parts, header_map, f'pelm:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pelm.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        raw_signal = _dgs_get(parts, header_map, 'signal:SIZEROW')
        n_signal = int(
            float(raw_signal.replace(',', '.'))) if raw_signal is not None and raw_signal.strip() != '' else 0
        for i in range(n_signal):
            raw_sig = _dgs_get(parts, header_map, f'signal:{i}')
            raw_sig = raw_sig.strip() if raw_sig is not None else ''
            # Signal and equipment references use matching slot indices.
            if raw_sig == '*':
                obj.signal.append('')
            else:
                obj.signal.append(raw_sig)

        raw_params = _dgs_symbol_text(parts, header_map, 'parameterNames')
        if raw_params is not None and raw_params.strip() not in {'', '*'}:
            obj.parameter_names = [item.strip() for item in raw_params.split(',') if item.strip()]

        obj.matrix = _parse_dgs_real_matrix(parts=parts, header_map=header_map, field_name='matrix')
        obj.matrix2 = _parse_dgs_real_matrix(parts=parts, header_map=header_map, field_name='matrix2')

        n_oarrmat = _parse_dgs_size(_dgs_get(parts, header_map, 'oarrmat:SIZEROW'))
        for i in range(n_oarrmat):
            raw_ptr = _dgs_get(parts, header_map, f'oarrmat:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            if raw_ptr != '' and raw_ptr != '*':
                obj.oarrmat.append(raw_ptr)

        return obj


class IntMat(DGSElement):
    """PowerFactory matrix object holding an external ``oarray_``/``omatrix_`` characteristic."""

    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "matrix",
        "pfd_row_labels",
        "pfd_column_labels",
        "pfd_root_id",
        "raw_pfd_payload",
    )
    element_type = 'IntMat'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Owning object, e.g. the ElmDsl using the characteristic', py_name='fold_id'),
        DgsProperty('root_id', 'p', 'Source root', py_name='pfd_root_id', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.matrix: List[List[float | None]] = list()
        self.pfd_row_labels: str = ""
        self.pfd_column_labels: str = ""
        self.pfd_root_id: str | None = None
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntMat":
        """Read the numeric matrix and its row and column labels.

        :param line: Raw DGS row.
        :param header_map: Column indices by attribute name.
        :return: Parsed matrix object.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntMat = super().parse_line(line, header_map)
        obj.matrix = _parse_dgs_real_matrix(parts=parts, header_map=header_map, field_name='M')
        obj.pfd_row_labels = _parse_dgs_string_vector(parts, header_map, "RowLabels") or ""
        obj.pfd_column_labels = _parse_dgs_string_vector(parts, header_map, "ColLabels") or ""
        return obj


class BlkFrom(DGSElement):
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "sSig_SIZEROW",
        "sSig_0",
        "loc_name",
        "signals",
    )
    element_type = 'BlkFrom'
    properties_list = [
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('sSig:SIZEROW', 'i', 'DGS field sSig:SIZEROW (i)', py_name='sSig_SIZEROW'),
        DgsProperty('sSig:0', 'a', 'DGS field sSig:0 (a)', py_name='sSig_0'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
    ]

    def __init__(self) -> None:
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.sSig_SIZEROW: int = 0
        self.sSig_0: str = ''
        self.loc_name: str = ''
        self.signals: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        obj = super().parse_line(line, header_map)
        if obj.sSig_0.strip() not in {'', '*'}:
            obj.signals = [item.strip() for item in obj.sSig_0.split(',') if item.strip()]
        return obj


class BlkGoto(DGSElement):
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
        "sSig_SIZEROW",
        "sSig_0",
        "signals",
    )
    element_type = 'BlkGoto'
    properties_list = [
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('sSig:SIZEROW', 'i', 'DGS field sSig:SIZEROW (i)', py_name='sSig_SIZEROW'),
        DgsProperty('sSig:0', 'a', 'DGS field sSig:0 (a)', py_name='sSig_0'),
    ]

    def __init__(self) -> None:
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.sSig_SIZEROW: int = 0
        self.sSig_0: str = ''
        self.signals: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> BlkGoto:
        """
        Parse the routing signal vector owned by one graphical goto node.

        :param line: Raw DGS record.
        :param header_map: Column-name to position mapping.
        :return: Parsed graphical goto object.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: BlkGoto = cls()

        # Load the identifier with the PowerFactory FID compatibility rule.
        identifier_value: str | None = _dgs_get(parts, header_map, 'ID')
        if identifier_value is None:
            identifier_value = _dgs_get(parts, header_map, 'FID')
        else:
            pass
        if identifier_value is None or identifier_value.strip() in {'', '*'}:
            obj.ID = ''
        else:
            obj.ID = identifier_value.strip()

        # Load the remaining scalar fields without losing the concrete type.
        operation_value: str | None = _dgs_get(parts, header_map, 'OP')
        if operation_value is None or operation_value.strip() in {'', '*'}:
            obj.OP = ''
        else:
            obj.OP = operation_value.strip()
        location_value: str | None = _dgs_get(parts, header_map, 'loc_name')
        if location_value is None or location_value.strip() in {'', '*'}:
            obj.loc_name = ''
        else:
            obj.loc_name = location_value.strip()
        signal_count_value: str | None = _dgs_get(parts, header_map, 'sSig:SIZEROW')
        parsed_signal_count: str | int | bool | float | None = (
            obj.properties['sSig:SIZEROW'].parse(
                '' if signal_count_value is None else signal_count_value
            )
        )
        if isinstance(parsed_signal_count, int):
            obj.sSig_SIZEROW = parsed_signal_count
        else:
            obj.sSig_SIZEROW = 0
        signal_vector_value: str | None = _dgs_get(parts, header_map, 'sSig:0')
        if signal_vector_value is None or signal_vector_value.strip() in {'', '*'}:
            obj.sSig_0 = ''
        else:
            obj.sSig_0 = signal_vector_value.strip()

        # Preserve the ordered routed names for structural graph resolution.
        if obj.sSig_0.strip() in {'', '*'}:
            pass
        else:
            signal_name: str
            for signal_name in obj.sSig_0.split(','):
                normalized_signal_name: str = signal_name.strip()
                if normalized_signal_name == '':
                    pass
                else:
                    obj.signals.append(normalized_signal_name)
        return obj


class BlkDiv(DGSElement):
    """Represent one native graphical division node from an ASCII DGS file."""
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
    )

    element_type: str = 'BlkDiv'
    properties_list: List[DgsProperty] = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
    ]

    def __init__(self) -> None:
        """Initialize an empty native graphical division record."""
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''


class BlkMul(DGSElement):
    """Represent one native graphical multiplication node from an ASCII DGS file."""
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
    )

    element_type: str = 'BlkMul'
    properties_list: List[DgsProperty] = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
    ]

    def __init__(self) -> None:
        """Initialize an empty native graphical multiplication record."""
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''


class BlkSwt(DGSElement):
    """Represent one native graphical switch node from an ASCII DGS file."""
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
        "iNeg",
    )

    element_type: str = 'BlkSwt'
    properties_list: List[DgsProperty] = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('iNeg', 'i', 'Inverted zero position', py_name='iNeg'),
    ]

    def __init__(self) -> None:
        """Initialize an empty native graphical switch record."""
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.iNeg: int = 0


class BlkRef(DGSElement):
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
        "typ_id",
        "cdisName",
        "upper_limit_params",
        "lower_limit_params",
        "params",
        "states",
        "internals",
    )
    element_type = 'BlkRef'
    properties_list = [
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
        DgsProperty('cdisName', 'a', 'DGS field cdisName (a)', py_name='cdisName'),
    ]

    def __init__(self) -> None:
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.typ_id: str = ''
        self.cdisName: str = ''
        self.upper_limit_params: List[str] = list()
        self.lower_limit_params: List[str] = list()
        self.params: List[str] = list()
        self.states: List[str] = list()
        self.internals: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        obj = super().parse_line(line, header_map)

        raw_upper_limit_params = _dgs_symbol_text(parts, header_map, 'sUpLimPar')
        if (
                raw_upper_limit_params is not None
                and raw_upper_limit_params.strip() not in {'', '*'}
        ):
            obj.upper_limit_params = [
                item.strip()
                for item in raw_upper_limit_params.split(',')
                if item.strip()
            ]

        raw_lower_limit_params = _dgs_symbol_text(parts, header_map, 'sLowLimPar')
        if (
                raw_lower_limit_params is not None
                and raw_lower_limit_params.strip() not in {'', '*'}
        ):
            obj.lower_limit_params = [
                item.strip()
                for item in raw_lower_limit_params.split(',')
                if item.strip()
            ]

        raw_params = _dgs_symbol_text(parts, header_map, 'sParams')
        if raw_params is not None and raw_params.strip() not in {'', '*'}:
            obj.params = [item.strip() for item in raw_params.split(',') if item.strip()]

        raw_states = _dgs_symbol_text(parts, header_map, 'sStates')
        if raw_states is not None and raw_states.strip() not in {'', '*'}:
            obj.states = [item.strip() for item in raw_states.split(',') if item.strip()]

        raw_internals = _dgs_symbol_text(parts, header_map, 'sIntern')
        if raw_internals is not None and raw_internals.strip() not in {'', '*'}:
            obj.internals = [item.strip() for item in raw_internals.split(',') if item.strip()]

        return obj


class BlkSig(DGSElement):
    __slots__ = ("root_id",
        "fold_id",
        "ID",
        "OP",
        "inodfrom",
        "loc_name",
        "iconfrom",
        "inodto",
        "iconto",
        "pnodfrom",
        "pnodto",
    )
    element_type = 'BlkSig'
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('inodfrom', 'i', 'DGS field inodfrom (i)', py_name='inodfrom'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('iconfrom', 'i', 'DGS field iconfrom (i)', py_name='iconfrom'),
        DgsProperty('inodto', 'i', 'DGS field inodto (i)', py_name='inodto'),
        DgsProperty('iconto', 'i', 'DGS field iconto (i)', py_name='iconto'),
        DgsProperty('pnodfrom', 'p', 'DGS field pnodfrom (p)', py_name='pnodfrom'),
        DgsProperty('pnodto', 'p', 'DGS field pnodto (p)', py_name='pnodto'),
    ]

    def __init__(self) -> None:
        self.root_id: str | None = None
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.inodfrom: int = 0
        self.loc_name: str = ''
        self.iconfrom: int = 0
        self.inodto: int = 0
        self.iconto: int = 0
        self.pnodfrom: str = ''
        self.pnodto: str = ''


class BlkSlot(DGSElement):
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
        "element",
        "filtmod",
        "outputs",
        "inputs",
    )
    element_type = 'BlkSlot'
    properties_list = [
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('element', 'p', 'DGS field element (p)', py_name='element'),
        DgsProperty('filtmod', 'a:80', 'DGS field filtmod (a:80)', py_name='filtmod'),
    ]

    def __init__(self) -> None:
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.element: str = ''
        self.filtmod: str = ''
        self.outputs: List[str] = list()
        self.inputs: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        # Preserve the original quoting while the base parser resolves every
        # header column. Rejoining already-decoded fields would turn embedded
        # semicolons into false delimiters and shift ``element``/``filtmod``.
        obj: BlkSlot = super().parse_line(line, header_map)
        # In a slot filter '*' permits every class; it is not a missing value.
        # Keep this exception local so other DGS fields retain their defaults.
        raw_filter: str | None = _dgs_get(parts, header_map, 'filtmod')
        if raw_filter is not None:
            obj.filtmod = raw_filter.strip()
        else:
            pass
        raw_outputs = _dgs_symbol_text(parts, header_map, 'sOutput')
        if raw_outputs is not None and raw_outputs.strip() not in {'', '*'}:
            obj.outputs = [item.strip() for item in raw_outputs.split(',') if item.strip()]
        raw_inputs = _dgs_symbol_text(parts, header_map, 'sInput')
        if raw_inputs is not None and raw_inputs.strip() not in {'', '*'}:
            obj.inputs = [item.strip() for item in raw_inputs.split(',') if item.strip()]
        return obj


class BlkSum(DGSElement):
    __slots__ = (
        "fold_id",
        "ID",
        "OP",
        "loc_name",
        "iInput0",
        "iInput0_act",
        "iInput1",
        "iInput1_act",
        "iInput3",
        "iInput3_act",
        "iInput2",
        "iInput2_act",
    )
    element_type = 'BlkSum'
    properties_list = [
        DgsProperty("fold_id", "p", "Owning graphical definition", py_name="fold_id", optional=True),
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('iInput0', 'i', 'DGS field iInput0 (i)', py_name='iInput0'),
        DgsProperty('iInput0:act', 'i', 'DGS field iInput0:act (i)', py_name='iInput0_act', optional=True),
        DgsProperty('iInput1', 'i', 'DGS field iInput1 (i)', py_name='iInput1'),
        DgsProperty('iInput1:act', 'i', 'DGS field iInput1:act (i)', py_name='iInput1_act', optional=True),
        DgsProperty('iInput3', 'i', 'DGS field iInput3 (i)', py_name='iInput3'),
        DgsProperty('iInput3:act', 'i', 'DGS field iInput3:act (i)', py_name='iInput3_act', optional=True),
        DgsProperty('iInput2', 'i', 'DGS field iInput2 (i)', py_name='iInput2'),
        DgsProperty('iInput2:act', 'i', 'DGS field iInput2:act (i)', py_name='iInput2_act', optional=True),
    ]

    def __init__(self) -> None:
        self.fold_id: str | None = None
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.iInput0: int = 0
        self.iInput0_act: int | None = None
        self.iInput1: int = 0
        self.iInput1_act: int | None = None
        self.iInput3: int = 0
        self.iInput3_act: int | None = None
        self.iInput2: int = 0
        self.iInput2_act: int | None = None


class ElmAsm(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "typ_id",
        "ngnum",
        "i_mot",
        "outserv",
        "pgini",
        "qgini",
        "chr_name",
        "idfig",
        "bustp",
        "cCategory",
        "pmode",
        "c_pmod",
        "Jme",
        "gratio",
        "mdmex",
        "iAstabint",
        "iconfed",
        "iopt_slip",
        "iUseStart",
        "slipset",
    )
    element_type = 'ElmAsm'
    properties_list = [
        DgsProperty('c_pmod', 'p', 'Assigned composite model', py_name='c_pmod', optional=True),
        DgsProperty('FID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypAsmo', py_name='typ_id'),
        DgsProperty('ngnum', 'i', 'Number of Parallel Machines', py_name='ngnum'),
        DgsProperty('i_mot', 'i', 'Operating Mode: Generator:Motor', py_name='i_mot'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('pgini', 'r', 'Active Power Setpoint in MW', py_name='pgini'),
        DgsProperty('qgini', 'r', 'Reactive Power Setpoint in MVAr', py_name='qgini'),
        DgsProperty('chr_name', 'a', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('idfig', 'i', 'Machine type', py_name='idfig'),
        DgsProperty('bustp', 'a:4', 'Bus type: AS:PQ', py_name='bustp'),
        DgsProperty('cCategory', 'a', 'Plant Category', py_name='cCategory'),
        DgsProperty('pmode', 'i', 'Electrical power:Mechanical power:Mechanical torque', py_name='pmode'),
        DgsProperty('Jme', 'r', 'Mechanical load inertia in kgm2', py_name='Jme', optional=True),
        DgsProperty('gratio', 'r', 'Mechanical load gear ratio', py_name='gratio', optional=True),
        DgsProperty('mdmex', 'r', 'Driven load torque speed exponent', py_name='mdmex', optional=True),
        DgsProperty('iAstabint', 'i', 'Native induction model selector', py_name='iAstabint', optional=True),
        DgsProperty('iconfed', 'i', 'Native induction model selector', py_name='iconfed', optional=True),
        DgsProperty('iopt_slip', 'i', 'Native induction model selector', py_name='iopt_slip', optional=True),
        DgsProperty('slipset', 'r', 'Fixed operating slip magnitude in percent', py_name='slipset', optional=True),
        DgsProperty('iUseStart', 'i', 'Use native motor-starting method', py_name='iUseStart', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str = ''
        self.typ_id: str = ''
        self.ngnum: int = 0
        self.i_mot: int = 0
        self.outserv: int = 0
        self.pgini: float = 0.0
        self.qgini: float = 0.0
        self.chr_name: str = ''
        self.idfig: int = 0
        self.bustp: str = ''
        self.cCategory: str = ''
        self.pmode: int = 0
        self.c_pmod: str | None = None
        self.Jme: float | None = None
        self.gratio: float | None = None
        self.mdmex: float | None = None
        self.iAstabint: int | None = None
        self.iconfed: int | None = None
        self.iopt_slip: int | None = None
        self.iUseStart: int | None = None
        self.slipset: float | None = None


class ElmCoup(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "aUsage",
        "nneutral",
        "nphase",
        "on_off",
        "for_name",
    )
    element_type = 'ElmCoup'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypSwitch', py_name='typ_id'),
        DgsProperty('chr_name', 'a', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('aUsage', 'a', 'Switch Usage Code', py_name='aUsage'),
        DgsProperty('nneutral', 'i', 'Number of Neutral Conductors', py_name='nneutral'),
        DgsProperty('nphase', 'i', 'Number of Phases', py_name='nphase'),
        DgsProperty('on_off', 'i', 'Switch Position: Open:Closed', py_name='on_off'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.aUsage: str = ""
        self.nneutral: int = 0
        self.nphase: int = 3
        self.on_off: int = 0
        self.for_name: str = ""


class ElmBranch(DGSElement):
    """
    Branch element container (PowerFactory/DGS).

    Notes
    -----
    ElmBranch is a hierarchical container used to organize the project/model and
    the single-line diagram. It does NOT define electrical connectivity.
    """
    __slots__ = (
        "ID",
        "loc_name",
        "for_name",
        "fold_id",
        "iDatCon0",
        "iDatCon1",
    )
    element_type = 'ElmBranch'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'DGS field for_name (a:100)', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('iDatCon0', 'i', 'DGS field iDatCon0 (i)', py_name='iDatCon0'),
        DgsProperty('iDatCon1', 'i', 'DGS field iDatCon1 (i)', py_name='iDatCon1'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.iDatCon0: int = 0
        self.iDatCon1: int = 0


class ElmFeeder(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "obj_id",
        "iorient",
        "i_scale",
        "Iset",
        "icolor",
        "outserv",
    )
    element_type = 'ElmFeeder'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('obj_id', 'p', 'DGS field obj_id (p)', py_name='obj_id'),
        DgsProperty('iorient', 'i', 'DGS field iorient (i)', py_name='iorient'),
        DgsProperty('i_scale', 'i', 'DGS field i_scale (i)', py_name='i_scale'),
        DgsProperty('Iset', 'r', 'DGS field Iset (r)', py_name='Iset'),
        DgsProperty('icolor', 'i', 'DGS field icolor (i)', py_name='icolor'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.obj_id: str = ""
        self.iorient: int = 0
        self.i_scale: int = 0
        self.Iset: float = 0.0
        self.icolor: int = 0
        self.outserv: int = 0


class PowerFactoryGeneratorTechnology(IntEnum):
    """Native ElmGenstat technology selector, in PowerFactory's declared order."""

    ThreePhase = 0
    ThreePhaseEarth = 1
    SinglePhaseEarth = 2
    SinglePhaseNeutral = 3
    SinglePhasePhase = 4


class ElmPvsys(DGSElement):
    """Photovoltaic system settings retained from PowerFactory."""

    __slots__ = ("ID", "loc_name", "fold_id", "typ_id", "bus1", "bus1n", "pQlimType", "pStoch",
                 "outserv", "ngnum", "npnum", "mode_inp", "sgn", "cosn", "pini", "qini", "cosini",
                 "scale0", "usetp", "usp_min", "usp_max", "q_min", "q_max", "Pmin_uc", "Pmax_uc",
                 "ip_ctrl", "iv_mode", "inveff", "orient", "tilt", "ghi", "dhi", "dni", "Tamb",
                 "pfd_source_attributes", "raw_pfd_payload")
    element_type = "ElmPvsys"
    properties_list = [
        DgsProperty("ID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "In folder", py_name="fold_id"),
        DgsProperty("typ_id", "p", "Photovoltaic type", py_name="typ_id"),
        DgsProperty("bus1", "p", "Connected cubicle", py_name="bus1"),
        DgsProperty("bus1n", "p", "Neutral cubicle", py_name="bus1n"),
        DgsProperty("pQlimType", "p", "Reactive capability curve", py_name="pQlimType"),
        DgsProperty("pStoch", "p", "Stochastic model", py_name="pStoch"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("ngnum", "i", "Number of parallel inverters", py_name="ngnum"),
        DgsProperty("npnum", "i", "Number of parallel panels", py_name="npnum"),
        DgsProperty("mode_inp", "a:6", "Input mode", py_name="mode_inp"),
        DgsProperty("sgn", "r", "Rated apparent power", py_name="sgn"),
        DgsProperty("cosn", "r", "Rated power factor", py_name="cosn"),
        DgsProperty("pini", "r", "Initial active power", py_name="pini"),
        DgsProperty("qini", "r", "Initial reactive power", py_name="qini"),
        DgsProperty("cosini", "r", "Initial power factor", py_name="cosini"),
        DgsProperty("scale0", "r", "Scaling factor", py_name="scale0"),
        DgsProperty("usetp", "r", "Voltage setpoint", py_name="usetp"),
        DgsProperty("usp_min", "r", "Minimum voltage setpoint", py_name="usp_min"),
        DgsProperty("usp_max", "r", "Maximum voltage setpoint", py_name="usp_max"),
        DgsProperty("q_min", "r", "Minimum reactive power", py_name="q_min"),
        DgsProperty("q_max", "r", "Maximum reactive power", py_name="q_max"),
        DgsProperty("Pmin_uc", "r", "Minimum active power", py_name="Pmin_uc"),
        DgsProperty("Pmax_uc", "r", "Maximum active power", py_name="Pmax_uc"),
        DgsProperty("ip_ctrl", "i", "Active power control", py_name="ip_ctrl"),
        DgsProperty("iv_mode", "i", "Voltage control mode", py_name="iv_mode"),
        DgsProperty("inveff", "r", "Inverter efficiency", py_name="inveff"),
        DgsProperty("orient", "r", "Panel orientation", py_name="orient"),
        DgsProperty("tilt", "r", "Panel tilt", py_name="tilt"),
        DgsProperty("ghi", "r", "Global horizontal irradiance", py_name="ghi"),
        DgsProperty("dhi", "r", "Diffuse horizontal irradiance", py_name="dhi"),
        DgsProperty("dni", "r", "Direct normal irradiance", py_name="dni"),
        DgsProperty("Tamb", "r", "Ambient temperature", py_name="Tamb"),
    ]

    def __init__(self) -> None:
        """Initialize photovoltaic settings and retained PFD source data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.bus1: str = ""
        self.bus1n: str = ""
        self.pQlimType: str = ""
        self.pStoch: str = ""
        self.outserv: int = 0
        self.ngnum: int = 1
        self.npnum: int = 1
        self.mode_inp: str = ""
        self.sgn: float = 0.0
        self.cosn: float = 0.0
        self.pini: float = 0.0
        self.qini: float = 0.0
        self.cosini: float = 0.0
        self.scale0: float = 0.0
        self.usetp: float = 0.0
        self.usp_min: float = 0.0
        self.usp_max: float = 0.0
        self.q_min: float = 0.0
        self.q_max: float = 0.0
        self.Pmin_uc: float = 0.0
        self.Pmax_uc: float = 0.0
        self.ip_ctrl: int = 0
        self.iv_mode: int = 0
        self.inveff: float = 0.0
        self.orient: float = 0.0
        self.tilt: float = 0.0
        self.ghi: float = 0.0
        self.dhi: float = 0.0
        self.dni: float = 0.0
        self.Tamb: float = 0.0
        self.pfd_source_attributes: Dict[str, Any] = dict()
        self.raw_pfd_payload: bytes | None = None


class ElmGenstat(DGSElement):
    __slots__ = (
        "uonthr",
        "Tondelay",
        "uk",
        "Pcu",
        "umin",
        "Tdelay",
        "iDelay",
        "iSimModel",
        "ID",
        "loc_name",
        "fold_id",
        "bus1",
        "outserv",
        "sgn",
        "cosn",
        "ngnum",
        "pgini",
        "load_flow_p_mw", "load_flow_q_mvar",
        "qgini",
        "av_mode",
        "mode_inp",
        "iv_mode",
        "ip_mode",
        "mode_pgi",
        "phiini",
        "aCategory",
        "aSubCategory",
        "nphase",
        "ip_ctrl",
        "iAstabint",
        "cCategory",
        "c_pmod",
        "pQlimType",
        "pQPcurve",
        "pQVcurve",
        "pStorage",
        "scale0",
        "scaleQmin",
        "scaleQmax",
        "ddroop",
        "usp_max",
        "usp_min",
        "usetp",
        "cQ_min",
        "cQ_max",
        "q_min",
        "q_max",
        "phtech",
        "nneutral",
        "r0",
        "x0",
        "r2",
        "x2",
    )
    element_type = 'ElmGenstat'
    properties_list = [
        DgsProperty('uonthr', 'r', 'Minimum voltage switch-on threshold', py_name='uonthr', optional=True),
        DgsProperty('Tondelay', 'r', 'Minimum voltage switch-on delay in seconds', py_name='Tondelay', optional=True),
        DgsProperty('uk', 'r', 'Series reactor short-circuit impedance in percent', py_name='uk', optional=True),
        DgsProperty('Pcu', 'r', 'Series reactor copper losses in kW', py_name='Pcu', optional=True),
        DgsProperty('umin', 'r', 'Minimum operating voltage switch-off threshold', py_name='umin', optional=True),
        DgsProperty('Tdelay', 'r', 'Internal dq-reference delay time constant in seconds', py_name='Tdelay', optional=True),
        DgsProperty('iDelay', 'i', 'Enable internal dq-reference angle delay', py_name='iDelay', optional=True),
        DgsProperty('iSimModel', 'i', 'Native RMS model selector', py_name='iSimModel', optional=True),
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('bus1', 'p', 'Connected Terminal Cubicle', py_name='bus1'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('sgn', 'r', 'Rated Apparent Power in MVA', py_name='sgn'),
        DgsProperty('cosn', 'r', 'Rated Power Factor', py_name='cosn'),
        DgsProperty('ngnum', 'i', 'Number of Parallel Units', py_name='ngnum'),
        DgsProperty('m:P:bus1', 'r', 'Native solved total active power (MW)', py_name='load_flow_p_mw', optional=True),
        DgsProperty('m:Q:bus1', 'r', 'Native solved total reactive power (Mvar)', py_name='load_flow_q_mvar', optional=True),
        DgsProperty('pgini', 'r', 'Active Power Setpoint in MW', py_name='pgini'),
        DgsProperty('qgini', 'r', 'Reactive Power Setpoint in MVAr', py_name='qgini'),
        DgsProperty('av_mode', 'a', 'Active Power Control Mode', py_name='av_mode'),
        DgsProperty('mode_inp', 'a:6', 'Dispatch: Input mode', py_name='mode_inp'),
        DgsProperty('iv_mode', 'i', 'Voltage control mode code', py_name='iv_mode', optional=True),
        DgsProperty('ip_mode', 'i', 'Active power control mode code', py_name='ip_mode', optional=True),
        DgsProperty('mode_pgi', 'i', 'Active power input selector', py_name='mode_pgi', optional=True),
        DgsProperty('phiini', 'r', 'Initial power factor angle', py_name='phiini', optional=True),
        DgsProperty('aCategory', 'a:40', 'Source category code', py_name='aCategory', optional=True),
        DgsProperty('aSubCategory', 'a:40', 'Source subcategory code', py_name='aSubCategory', optional=True),
        DgsProperty('nphase', 'i', 'Number of phases', py_name='nphase', optional=True),
        DgsProperty('ip_ctrl', 'i', 'Reference Machine Flag', py_name='ip_ctrl'),
        DgsProperty('iAstabint', 'i', 'A-stable integration algorithm', py_name='iAstabint', optional=True),
        DgsProperty('cCategory', 'a:40', 'plant types', py_name='cCategory'),
        DgsProperty('c_pmod', 'a:40', 'plant model', py_name='c_pmod'),
        DgsProperty('pQlimType', 'p', 'Capability curve in IntQlim', py_name='pQlimType'),
        DgsProperty('pQPcurve', 'p', 'Reactive power versus active power curve', py_name='pQPcurve', optional=True),
        DgsProperty('pQVcurve', 'p', 'Reactive power versus voltage curve', py_name='pQVcurve', optional=True),
        DgsProperty('pStorage', 'p', 'Storage object', py_name='pStorage', optional=True),
        DgsProperty('scale0', 'r', 'DGS field scale0 (r)', py_name='scale0'),
        DgsProperty('scaleQmin', 'r', 'Scaling of the lower reactive limit in percent', py_name='scaleQmin',
                    optional=True),
        DgsProperty('scaleQmax', 'r', 'Scaling of the upper reactive limit in percent', py_name='scaleQmax',
                    optional=True),
        DgsProperty('ddroop', 'r', 'Voltage droop value [%]', py_name='ddroop'),
        DgsProperty('usp_max', 'r', 'Maximum voltage setpoint [pu]', py_name='usp_max'),
        DgsProperty('usp_min', 'r', 'Minimum voltage setpoint [pu]', py_name='usp_min'),
        DgsProperty('usetp', 'r', 'Specified voltage setpoint [pu]', py_name='usetp'),
        DgsProperty('cQ_min', 'r', 'Minimum reactive power to inject/absorb [MVAr]', py_name='cQ_min'),
        DgsProperty('cQ_max', 'r', 'Maximum reactive power to inject/absorb [MVAr]', py_name='cQ_max'),
        DgsProperty('q_min', 'r', 'Declared lower reactive power limit', py_name='q_min', optional=True),
        DgsProperty('q_max', 'r', 'Declared upper reactive power limit', py_name='q_max', optional=True),
        DgsProperty('phtech', 'i', 'Generator phase technology', py_name='phtech', optional=True),
        DgsProperty('nneutral', 'i', 'Neutral conductor connection', py_name='nneutral', optional=True),
        DgsProperty('r0', 'r', 'Zero-sequence resistance on machine base [pu]', py_name='r0', optional=True),
        DgsProperty('x0', 'r', 'Zero-sequence reactance on machine base [pu]', py_name='x0', optional=True),
        DgsProperty('r2', 'r', 'Load-flow negative-sequence resistance on machine base [pu]', py_name='r2', optional=True),
        DgsProperty('x2', 'r', 'Load-flow negative-sequence reactance on machine base [pu]', py_name='x2', optional=True),
    ]

    def __init__(self) -> None:
        self.uonthr: float | None = None
        self.Tondelay: float | None = None
        self.uk: float | None = None
        self.Pcu: float | None = None
        self.umin: float | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.bus1: str = ""
        self.outserv: int = 0
        self.sgn: float = 0.0
        self.cosn: float = 0.0
        self.ngnum: int = 0
        self.pgini: float = 0.0
        self.load_flow_p_mw: float | None = None
        self.load_flow_q_mvar: float | None = None
        self.qgini: float = 0.0
        self.av_mode: str = ""
        self.mode_inp: str = ""
        self.iv_mode: int | None = None
        self.ip_mode: int | None = None
        self.mode_pgi: int | None = None
        self.phiini: float | None = None
        self.aCategory: str | None = None
        self.aSubCategory: str | None = None
        self.nphase: int | None = None
        self.ip_ctrl: int = 0
        self.iAstabint: int | None = None
        self.cCategory: str = ""
        self.c_pmod: str = ""
        self.pQlimType: str | None = None
        self.pQPcurve: str | None = None
        self.pQVcurve: str | None = None
        self.pStorage: str | None = None
        self.scale0: float = 1.0
        self.scaleQmin: float | None = None
        self.scaleQmax: float | None = None
        self.iSimModel: int = 0
        self.iDelay: int = 0
        self.Tdelay: float = 0.0
        self.ddroop: float = 0.0
        self.usp_max: float = 0.0
        self.usp_min: float = 0.0
        self.usetp: float = 0.0
        self.cQ_min: float = 0.0
        self.cQ_max: float = 0.0
        self.q_min: float | None = None
        self.q_max: float | None = None
        self.phtech: int | None = None
        self.nneutral: int | None = None
        self.r0: float | None = None
        self.x0: float | None = None
        self.r2: float | None = None
        self.x2: float | None = None


# Alex review required: minimal source schema used to build the final three-phase VSC.
class ElmVsc(DGSElement):
    """Represent one native three-terminal voltage-source converter.

    DGS cubicles identify terminal zero as AC, terminal one as positive DC and
    terminal two as negative DC. The row keeps the exact native steady-state
    and equipment parameters needed to build the final VeraGrid ``VSC``.
    """

    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "c_pmod",
        "outserv",
        "Unom",
        "usetp",
        "psetp",
        "qsetp",
        "Pnold",
        "P_max",
        "Snom",
        "Pcu",
        "uk",
        "Rarm",
        "Larm",
        "mmcCmod",
        "NmmcSM",
        "MmmcSM",
        "iZarmDCside",
        "swtLossFactor",
        "resLossFactor",
        "usetpdc",
        "Unomdc",
        "vsctype",
        "Cdc",
        "i_acdc",
        "phisetp",
        "i_ctrl",
        "i_mod",
        "iVIsource",
        "iVacMax",
        "Pmmax",
        "Kd",
        "Td",
        "Kq",
        "Tq",
        "i_det",
        "m_p_busac",
        "m_q_busac",
        "p_pctrl",
        "iQorient",
    )

    element_type = "ElmVsc"
    properties_list = [
        DgsProperty("c_pmod", "p", "Assigned composite dynamic model", py_name="c_pmod", optional=True),
        DgsProperty("FID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("for_name", "a:100", "Foreign key", py_name="for_name"),
        DgsProperty("fold_id", "p", "Parent folder", py_name="fold_id"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("Unom", "r", "Nominal AC voltage in kV", py_name="Unom"),
        DgsProperty("usetp", "r", "AC voltage setpoint in p.u.", py_name="usetp"),
        DgsProperty("psetp", "r", "Active-power setpoint in MW", py_name="psetp"),
        DgsProperty("qsetp", "r", "Reactive-power setpoint in MVAr", py_name="qsetp"),
        DgsProperty("Pnold", "r", "No-load loss in kW", py_name="Pnold"),
        DgsProperty("P_max", "r", "Maximum active power in MW", py_name="P_max"),
        DgsProperty("Snom", "r", "Rated converter power in MVA", py_name="Snom", optional=True),
        DgsProperty("Pcu", "r", "Series-reactor copper losses in kW", py_name="Pcu", optional=True),
        DgsProperty("uk", "r", "Series-reactor short-circuit voltage in percent", py_name="uk", optional=True),
        DgsProperty("Rarm", "r", "MMC arm-reactor resistance in ohm", py_name="Rarm", optional=True),
        DgsProperty("Larm", "r", "MMC arm-reactor inductance in mH", py_name="Larm", optional=True),
        DgsProperty("mmcCmod", "r", "MMC submodule capacitance in uF", py_name="mmcCmod", optional=True),
        DgsProperty("NmmcSM", "i", "Number of MMC submodules per arm", py_name="NmmcSM", optional=True),
        DgsProperty("MmmcSM", "i", "Legacy MMC submodule count", py_name="MmmcSM", optional=True),
        DgsProperty("iZarmDCside", "i", "Place MMC arm reactor on the DC side", py_name="iZarmDCside", optional=True),
        DgsProperty("swtLossFactor", "r", "Switching loss factor in kW/A", py_name="swtLossFactor", optional=True),
        DgsProperty("resLossFactor", "r", "Resistive loss factor in ohm", py_name="resLossFactor", optional=True),
        DgsProperty("usetpdc", "r", "DC voltage setpoint in p.u.", py_name="usetpdc", optional=True),
        DgsProperty("Unomdc", "r", "Nominal DC voltage in kV", py_name="Unomdc", optional=True),
        DgsProperty("vsctype", "i", "Native converter topology selector", py_name="vsctype", optional=True),
        DgsProperty("Cdc", "r", "Two-level DC-link capacitance in uF", py_name="Cdc", optional=True),
        DgsProperty("i_acdc", "i", "Native AC/DC control-mode selector", py_name="i_acdc"),
        DgsProperty("phisetp", "r", "AC terminal phase setpoint in degrees", py_name="phisetp", optional=True),
        DgsProperty("i_ctrl", "i", "Use integrated current controller", py_name="i_ctrl", optional=True),
        DgsProperty("i_mod", "i", "Native modulation selector", py_name="i_mod", optional=True),
        DgsProperty("iVIsource", "i", "Independent AC and DC voltage/current source model", py_name="iVIsource", optional=True),
        DgsProperty("iVacMax", "i", "Consider modulation index limit", py_name="iVacMax", optional=True),
        DgsProperty("Pmmax", "r", "Maximum PWM factor", py_name="Pmmax", optional=True),
        DgsProperty("Kd", "r", "Integrated current controller d-axis proportional gain", py_name="Kd", optional=True),
        DgsProperty("Td", "r", "Integrated current controller d-axis integration time constant", py_name="Td", optional=True),
        DgsProperty("Kq", "r", "Integrated current controller q-axis proportional gain", py_name="Kq", optional=True),
        DgsProperty("Tq", "r", "Integrated current controller q-axis integration time constant", py_name="Tq", optional=True),
        DgsProperty("i_det", "i", "Native two-level EMT model selector", py_name="i_det", optional=True),
        DgsProperty("p_pctrl", "p", "Cubicle measuring the controlled AC flow", py_name="p_pctrl", optional=True),
        DgsProperty("iQorient", "i", "Native reactive-flow orientation", py_name="iQorient", optional=True),
        DgsProperty(
            "m:P:busac", "r", "Optional solved AC active-power evidence in MW",
            py_name="m_p_busac", optional=True,
        ),
        DgsProperty(
            "m:Q:busac", "r", "Optional solved AC reactive-power evidence in MVAr",
            py_name="m_q_busac", optional=True,
        ),
    ]

    def __init__(self) -> None:
        self.c_pmod: str | None = None
        """Initialize one empty typed three-terminal converter row.

        :return: None.
        """
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.outserv: int = 0
        self.Unom: float = 0.0
        self.usetp: float = 1.0
        self.psetp: float = 0.0
        self.qsetp: float = 0.0
        self.Pnold: float = 0.0
        self.P_max: float = 0.0
        self.Snom: float | None = None
        self.Pcu: float | None = None
        self.uk: float | None = None
        self.Rarm: float | None = None
        self.Larm: float | None = None
        self.mmcCmod: float | None = None
        self.NmmcSM: int | None = None
        self.MmmcSM: int | None = None
        self.iZarmDCside: int | None = None
        self.swtLossFactor: float | None = None
        self.resLossFactor: float | None = None
        self.usetpdc: float | None = None
        self.Unomdc: float | None = None
        self.vsctype: int | None = None
        self.Cdc: float | None = None
        self.i_acdc: int = 5
        self.phisetp: float | None = None
        self.i_ctrl: int | None = None
        self.i_mod: int | None = None
        self.iVIsource: int | None = None
        self.iVacMax: int | None = None
        self.Pmmax: float | None = None
        self.Kd: float | None = None
        self.Td: float | None = None
        self.Kq: float | None = None
        self.Tq: float | None = None
        self.i_det: int | None = None
        self.m_p_busac: float | None = None
        self.m_q_busac: float | None = None
        self.p_pctrl: str | None = None
        self.iQorient: int | None = None


# Alex review required: minimal source schema used to build the final monopolar VSC.
class ElmVscmono(DGSElement):
    """Represent one native two-terminal monopolar voltage-source converter."""

    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "c_pmod",
        "outserv",
        "Unom",
        "usetp",
        "psetp",
        "qsetp",
        "Pnold",
        "P_max",
        "Snom",
        "Pcu",
        "uk",
        "Rarm",
        "Larm",
        "mmcCmod",
        "NmmcSM",
        "MmmcSM",
        "iZarmDCside",
        "swtLossFactor",
        "resLossFactor",
        "usetpdc",
        "Unomdc",
        "vsctype",
        "Cdc",
        "i_acdc",
        "phisetp",
        "i_ctrl",
        "i_mod",
        "iVIsource",
        "iVacMax",
        "Rac",
        "Lac",
        "Rdc",
        "Ldc",
        "Pmmax",
        "Kd",
        "Td",
        "Kq",
        "Tq",
        "i_det",
        "m_p_busac",
        "m_q_busac",
        "m_p_busdc",
        "m_q_busdc",
    )

    element_type = "ElmVscmono"
    properties_list = [
        DgsProperty("c_pmod", "p", "Assigned composite dynamic model", py_name="c_pmod", optional=True),
        DgsProperty("FID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("for_name", "a:100", "Foreign key", py_name="for_name"),
        DgsProperty("fold_id", "p", "Parent folder", py_name="fold_id"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("Unom", "r", "Nominal converter voltage in kV", py_name="Unom"),
        DgsProperty("usetp", "r", "Voltage setpoint in p.u.", py_name="usetp"),
        DgsProperty("psetp", "r", "Active-power setpoint in MW", py_name="psetp"),
        DgsProperty("qsetp", "r", "Reactive-power setpoint in MVAr", py_name="qsetp"),
        DgsProperty("Pnold", "r", "No-load loss in kW", py_name="Pnold"),
        DgsProperty("P_max", "r", "Maximum active power in MW", py_name="P_max"),
        DgsProperty("Snom", "r", "Rated converter power in MVA", py_name="Snom", optional=True),
        DgsProperty("Pcu", "r", "Series-reactor copper losses in kW", py_name="Pcu", optional=True),
        DgsProperty("uk", "r", "Series-reactor short-circuit voltage in percent", py_name="uk", optional=True),
        DgsProperty("Rarm", "r", "MMC arm-reactor resistance in ohm", py_name="Rarm", optional=True),
        DgsProperty("Larm", "r", "MMC arm-reactor inductance in mH", py_name="Larm", optional=True),
        DgsProperty("mmcCmod", "r", "MMC submodule capacitance in uF", py_name="mmcCmod", optional=True),
        DgsProperty("NmmcSM", "i", "Number of MMC submodules per arm", py_name="NmmcSM", optional=True),
        DgsProperty("MmmcSM", "i", "Legacy MMC submodule count", py_name="MmmcSM", optional=True),
        DgsProperty("iZarmDCside", "i", "Place MMC arm reactor on the DC side", py_name="iZarmDCside", optional=True),
        DgsProperty("swtLossFactor", "r", "Switching loss factor in kW/A", py_name="swtLossFactor", optional=True),
        DgsProperty("resLossFactor", "r", "Resistive loss factor in ohm", py_name="resLossFactor", optional=True),
        DgsProperty("usetpdc", "r", "DC voltage setpoint in p.u.", py_name="usetpdc", optional=True),
        DgsProperty("Unomdc", "r", "Nominal DC voltage in kV", py_name="Unomdc", optional=True),
        DgsProperty("vsctype", "i", "Native converter topology selector", py_name="vsctype", optional=True),
        DgsProperty("Cdc", "r", "Two-level DC-link capacitance in uF", py_name="Cdc", optional=True),
        DgsProperty("i_acdc", "i", "Native AC/DC control-mode selector", py_name="i_acdc"),
        DgsProperty("phisetp", "r", "AC terminal phase setpoint in degrees", py_name="phisetp", optional=True),
        DgsProperty("i_ctrl", "i", "Use integrated current controller", py_name="i_ctrl", optional=True),
        DgsProperty("i_mod", "i", "Native modulation selector", py_name="i_mod", optional=True),
        DgsProperty("iVIsource", "i", "Independent AC and DC voltage/current source model", py_name="iVIsource", optional=True),
        DgsProperty("iVacMax", "i", "Consider modulation index limit", py_name="iVacMax", optional=True),
        DgsProperty("Rac", "r", "Independent AC source resistance in ohm", py_name="Rac", optional=True),
        DgsProperty("Lac", "r", "Independent AC source inductance in mH", py_name="Lac", optional=True),
        DgsProperty("Rdc", "r", "Independent DC source resistance in ohm", py_name="Rdc", optional=True),
        DgsProperty("Ldc", "r", "Independent DC source inductance in mH", py_name="Ldc", optional=True),
        DgsProperty("Pmmax", "r", "Maximum PWM factor", py_name="Pmmax", optional=True),
        DgsProperty("Kd", "r", "Integrated current controller d-axis proportional gain", py_name="Kd", optional=True),
        DgsProperty("Td", "r", "Integrated current controller d-axis integration time constant", py_name="Td", optional=True),
        DgsProperty("Kq", "r", "Integrated current controller q-axis proportional gain", py_name="Kq", optional=True),
        DgsProperty("Tq", "r", "Integrated current controller q-axis integration time constant", py_name="Tq", optional=True),
        DgsProperty("i_det", "i", "Native two-level EMT model selector", py_name="i_det", optional=True),
        DgsProperty(
            "m:P:busac", "r", "Optional solved AC active-power evidence in MW",
            py_name="m_p_busac", optional=True,
        ),
        DgsProperty(
            "m:Q:busac", "r", "Optional solved AC reactive-power evidence in MVAr",
            py_name="m_q_busac", optional=True,
        ),
        DgsProperty(
            "m:P:busdc", "r", "Optional solved DC active-power evidence in MW",
            py_name="m_p_busdc", optional=True,
        ),
        DgsProperty(
            "m:Q:busdc", "r", "Optional solved DC reactive-power evidence in MVAr",
            py_name="m_q_busdc", optional=True,
        ),
    ]

    def __init__(self) -> None:
        self.c_pmod: str | None = None
        """Initialize one empty typed monopolar converter row.

        :return: None.
        """
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.outserv: int = 0
        self.Unom: float = 0.0
        self.usetp: float = 1.0
        self.psetp: float = 0.0
        self.qsetp: float = 0.0
        self.Pnold: float = 0.0
        self.P_max: float = 0.0
        self.Snom: float | None = None
        self.Pcu: float | None = None
        self.uk: float | None = None
        self.Rarm: float | None = None
        self.Larm: float | None = None
        self.mmcCmod: float | None = None
        self.NmmcSM: int | None = None
        self.MmmcSM: int | None = None
        self.iZarmDCside: int | None = None
        self.swtLossFactor: float | None = None
        self.resLossFactor: float | None = None
        self.usetpdc: float | None = None
        self.Unomdc: float | None = None
        self.vsctype: int | None = None
        self.Cdc: float | None = None
        self.i_acdc: int = 5
        self.phisetp: float | None = None
        self.i_ctrl: int | None = None
        self.i_mod: int | None = None
        self.iVIsource: int | None = None
        self.iVacMax: int | None = None
        self.Rac: float | None = None
        self.Lac: float | None = None
        self.Rdc: float | None = None
        self.Ldc: float | None = None
        self.Pmmax: float | None = None
        self.Kd: float | None = None
        self.Td: float | None = None
        self.Kq: float | None = None
        self.Tq: float | None = None
        self.i_det: int | None = None
        self.m_p_busac: float | None = None
        self.m_q_busac: float | None = None
        self.m_p_busdc: float | None = None
        self.m_q_busdc: float | None = None


class ElmLne(DGSElement):
    __slots__ = (
        "R1", "X1", "G1", "B1", "R0", "X0", "G0", "B0",
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "dline",
        "chr_name",
        "fline",
        "outserv",
        "pStoch",
        "pRating",
        "for_name",
        "GPScoords_SIZEROW",
        "GPScoords_SIZECOL",
        "nlnum",
        "inAir",
        "i_dist",
    )
    element_type = 'ElmLne'
    properties_list = [
        DgsProperty('R1', 'r', 'Native total line R1 (Ohm)', py_name='R1', optional=True),
        DgsProperty('X1', 'r', 'Native total line X1 (Ohm)', py_name='X1', optional=True),
        DgsProperty('G1', 'r', 'Native total line G1 (microSiemens)', py_name='G1', optional=True),
        DgsProperty('B1', 'r', 'Native total line B1 (microSiemens)', py_name='B1', optional=True),
        DgsProperty('R0', 'r', 'Native total line R0 (Ohm)', py_name='R0', optional=True),
        DgsProperty('X0', 'r', 'Native total line X0 (Ohm)', py_name='X0', optional=True),
        DgsProperty('G0', 'r', 'Native total line G0 (microSiemens)', py_name='G0', optional=True),
        DgsProperty('B0', 'r', 'Native total line B0 (microSiemens)', py_name='B0', optional=True),

        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypLne', py_name='typ_id'),
        DgsProperty('dline', 'r', 'Line Length in km', py_name='dline'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('fline', 'r', 'Derating factor', py_name='fline'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('pStoch', 'p', 'Reference to Stochastic Model', py_name='pStoch'),
        DgsProperty('pRating', 'p', 'Thermal rating table', py_name='pRating', optional=True),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('GPScoords:SIZEROW', 'i', 'Number of Stored GPS Coordinate Rows', py_name='GPScoords_SIZEROW'),
        DgsProperty('GPScoords:SIZECOL', 'i', 'Number of Stored GPS Coordinate Columns', py_name='GPScoords_SIZECOL'),
        DgsProperty('nlnum', 'i', 'Number of Parallel Line Systems', py_name='nlnum'),
        DgsProperty('inAir', 'i', 'Installation Flag: In Air: Underground/Other', py_name='inAir'),
        DgsProperty('i_dist', 'i', 'Distributed-parameter line model enabled', py_name='i_dist', optional=True),
    ]

    def __init__(self) -> None:
        self.R1: float | None = None
        self.X1: float | None = None
        self.G1: float | None = None
        self.B1: float | None = None
        self.R0: float | None = None
        self.X0: float | None = None
        self.G0: float | None = None
        self.B0: float | None = None

        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.dline: float = 0.0
        self.chr_name: str = ""
        self.fline: float = 1.0
        self.outserv: int = 0
        self.pStoch: str = ""
        self.pRating: str = ""
        self.for_name: str = ""
        self.GPScoords_SIZEROW: int = 0
        self.GPScoords_SIZECOL: int = 0
        self.nlnum: int = 1
        self.inAir: int = 0
        self.i_dist: int | None = None


class ElmZpu(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "Sn",
        "ratfac",
        "r_pu",
        "x_pu",
        "r0_pu", "x0_pu", "r2_pu", "x2_pu", "iz2eqz1", "iequalz",
        "outserv",
    )
    element_type = 'ElmZpu'
    properties_list = [
        DgsProperty('FID', 'a:40', 'DGS field FID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),

        DgsProperty('Sn', 'r', 'Rated Power in MVA', py_name='Sn'),
        DgsProperty('ratfac', 'r', 'Rating Factor', py_name='ratfac'),
        DgsProperty('r_pu', 'r', 'Positive-Sequence Impedance i-j: Real Part in p.u.',
                    py_name='r_pu'),
        DgsProperty('x_pu', 'r', 'Positive-Sequence Impedance i-j: Imaginary Part in p.u.',
                    py_name='x_pu'),
        DgsProperty('r0_pu', 'r', 'Zero-sequence resistance in p.u.', py_name='r0_pu', optional=True),
        DgsProperty('x0_pu', 'r', 'Zero-sequence reactance in p.u.', py_name='x0_pu', optional=True),
        DgsProperty('r2_pu', 'r', 'Negative-sequence resistance in p.u.', py_name='r2_pu', optional=True),
        DgsProperty('x2_pu', 'r', 'Negative-sequence reactance in p.u.', py_name='x2_pu', optional=True),
        DgsProperty('iz2eqz1', 'i', 'Negative-sequence impedance equals positive sequence',
                    py_name='iz2eqz1', optional=True),
        DgsProperty('iequalz', 'i', 'Equal forward and reverse series impedances',
                    py_name='iequalz', optional=True),

        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
    ]

    def __init__(self):
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""

        self.Sn: float = 0.0
        self.ratfac: float = 0.0
        self.r_pu: float = 0.0
        self.x_pu: float = 0.0
        self.r0_pu: float | None = None
        self.x0_pu: float | None = None
        self.r2_pu: float | None = None
        self.x2_pu: float | None = None
        self.iz2eqz1: int | None = None
        self.iequalz: int | None = None

        self.outserv: int = 0


class ElmScap(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "ucn",
        "Curn",
        "xcap",
        "ccap",
        "gcap",
        "nphases",
        "outserv",
    )
    element_type = 'ElmScap'
    properties_list = [
        DgsProperty('FID', 'a:40', 'DGS field FID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),

        DgsProperty('ucn', 'r', 'Rated Voltage in kV', py_name='ucn'),
        DgsProperty('Curn', 'r', 'Rated Current in kA', py_name='Curn'),
        DgsProperty('xcap', 'r', 'Reactance 1/B in Ohm', py_name='xcap'),
        DgsProperty('ccap', 'r', 'Capacitance in F', py_name='ccap', optional=True),
        DgsProperty('gcap', 'r', 'Parallel conductance in S', py_name='gcap', optional=True),
        DgsProperty('nphases', 'i', 'Number of phases', py_name='nphases', optional=True),

        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
    ]

    def __init__(self):
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""

        self.ucn: float = 0.0
        self.Curn: float = 0.0
        self.xcap: float = 0.0
        self.ccap: float | None = None
        self.gcap: float | None = None
        self.nphases: int | None = None

        self.outserv: int = 0


class ElmSind(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "typ_id",
        "ucn",
        "Sn",
        "Curn",
        "systp",
        "uk",
        "ukr",
        "Pcu",
        "Zd",
        "rrea",
        "xrea",
        "lrea",
        "R0toR1",
        "X0toX1",
        "Rin",
        "initial_resistance_column_declared",
        "outserv",
    )
    element_type = 'ElmSind'
    properties_list = [
        # test_export_v5.dgs uses FID(...) not ID(...)
        DgsProperty('FID', 'a:40', 'DGS field FID (a:40)', py_name='ID'),
        # Optional alias (harmless if missing)
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),

        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),

        DgsProperty('ucn', 'r', 'Rated Voltage in kV', py_name='ucn'),
        DgsProperty('Sn', 'r', 'Rated Power in MVA', py_name='Sn'),
        DgsProperty('Curn', 'r', 'Rated Current in kA', py_name='Curn', optional=True),
        DgsProperty('systp', 'i', 'AC, DC or AC/BI system type', py_name='systp', optional=True),
        DgsProperty('uk', 'r', 'Short-Circuit Voltage uk in %', py_name='uk'),
        DgsProperty('ukr', 'r', 'Real part of short-circuit voltage in %', py_name='ukr', optional=True),
        DgsProperty('Pcu', 'r', 'Copper Losses in kW', py_name='Pcu'),
        DgsProperty('Zd', 'r', 'Absolute impedance in Ohm', py_name='Zd', optional=True),
        DgsProperty('rrea', 'r', 'Series resistance in Ohm', py_name='rrea', optional=True),
        DgsProperty('xrea', 'r', 'Series reactance in Ohm', py_name='xrea', optional=True),
        DgsProperty('lrea', 'r', 'Series inductance in mH', py_name='lrea', optional=True),
        DgsProperty('R0toR1', 'r', 'Zero-to-positive resistance ratio', py_name='R0toR1', optional=True),
        DgsProperty('X0toX1', 'r', 'Zero-to-positive reactance ratio', py_name='X0toX1', optional=True),
        DgsProperty(
            's:Rin',
            'r',
            'Initial series resistance in Ohm',
            py_name='Rin',
            optional=True,
        ),

        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
    ]

    def __init__(self):
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""

        self.ucn: float = 0.0
        self.Sn: float = 0.0
        self.Curn: float | None = None
        self.systp: int | None = None
        self.uk: float = 0.0
        self.ukr: float | None = None
        self.Pcu: float = 0.0
        self.Zd: float | None = None
        self.rrea: float | None = None
        self.xrea: float | None = None
        self.lrea: float | None = None
        self.R0toR1: float | None = None
        self.X0toX1: float | None = None
        self.Rin: float | None = None
        self.initial_resistance_column_declared: bool = False

        self.outserv: int = 0


class TypSind(DGSElement):
    """PowerFactory Series Reactor type (TypSind)."""
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "Re",
        "Xe",
    )
    element_type = 'TypSind'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),

        # Type impedance parameters (same naming as ElmSind in many exports)
        DgsProperty('Re', 'r', 'Type series resistance (Re)', py_name='Re'),
        DgsProperty('Xe', 'r', 'Type series reactance (Xe)', py_name='Xe'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.Re: float = 0.0
        self.Xe: float = 0.0


class ComLdf(DGSElement):
    """PowerFactory Load Flow Calculation type (ComLdf)."""
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "iopt_pq",
    )
    element_type = 'ComLdf'
    properties_list = [
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('iopt_pq', 'i', 'Consider Voltage Dependency of Loads', py_name='iopt_pq'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.iopt_pq: int = 0


class ElmLnesec(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "dline",
        "fline",
        "index",
    )
    element_type = 'ElmLnesec'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Parent Line Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypLne', py_name='typ_id'),
        DgsProperty('chr_name', 'a', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('dline', 'r', 'Section Length in km', py_name='dline'),
        DgsProperty('fline', 'r', 'Section Derating Factor', py_name='fline'),
        DgsProperty('index', 'r', 'Section Order Index', py_name='index'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.dline: float = 0.0
        self.fline: float = 0.0
        self.index: float = 0.0


class ElmVac(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "for_name",
        "fold_id",
        "outserv",
        "itype",
        "usetp",
        "phisetp",
        "R1",
        "X1",
        "R0",
        "X0",
        "R2",
        "X2",
        "Unom",
        "freq",
        "contbar",
        "c_pmod",

        "Pload",
        "Qload",
        "Pgen",
        "Qgen",
        "Pzload",
        "Qzload",
        "nphase",
    )
    element_type = 'ElmVac'
    properties_list = [
        DgsProperty('FID', 'a:40', 'DGS field FID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),

        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('itype', 'i',
                    '0=Voltage Source, 1=Ideal RC-Source, 2=Ward Equivalent, 3=Extended Ward Equivalent',
                    py_name='itype'),

        DgsProperty('usetp', 'r', 'Internal positive-sequence voltage magnitude in p.u.', py_name='usetp'),
        DgsProperty('phisetp', 'r', 'Internal positive-sequence voltage angle in degrees', py_name='phisetp'),
        DgsProperty('R1', 'r', 'Positive-sequence resistance in ohms', py_name='R1'),
        DgsProperty('X1', 'r', 'Positive-sequence reactance in ohms', py_name='X1'),
        DgsProperty('R0', 'r', 'Zero-sequence resistance in ohms', py_name='R0'),
        DgsProperty('X0', 'r', 'Zero-sequence reactance in ohms', py_name='X0'),
        DgsProperty('R2', 'r', 'Negative-sequence resistance in ohms', py_name='R2'),
        DgsProperty('X2', 'r', 'Negative-sequence reactance in ohms', py_name='X2'),
        DgsProperty('Unom', 'r', 'Nominal line-to-line voltage in kV', py_name='Unom'),
        DgsProperty('freq', 'r', 'Nominal source frequency in Hz', py_name='freq'),
        DgsProperty('contbar', 'p', 'Controlled ElmTerm reference', py_name='contbar'),
        DgsProperty('c_pmod', 'p', 'Associated ElmComp reference', py_name='c_pmod'),

        DgsProperty('Pload', 'r', 'Constant P Load - Active Power in MW', py_name='Pload'),
        DgsProperty('Qload', 'r', 'Constant Q Load - Reactive Power in Mvar', py_name='Qload'),
        DgsProperty('Pgen', 'r', 'Generated Active Power in MW', py_name='Pgen'),
        DgsProperty('Qgen', 'r', 'Generated Reactive Power in Mvar', py_name='Qgen'),
        DgsProperty('Pzload', 'r', 'Constant Z Load - Active Power in MW', py_name='Pzload'),
        DgsProperty('Qzload', 'r', 'Constant Z Load - Reactive Power in Mvar', py_name='Qzload'),
        DgsProperty('nphase', 'i', 'Number of phases', py_name='nphase', optional=True),
    ]

    def __init__(self):
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""

        self.outserv: int = 0
        self.itype: int = 0
        self.usetp: float = 1.0
        self.phisetp: float = 0.0
        self.R1: float = 0.0
        self.X1: float = 0.0
        self.R0: float = 0.0
        self.X0: float = 0.0
        self.R2: float = 0.0
        self.X2: float = 0.0
        self.Unom: float = 0.0
        self.freq: float = 0.0
        self.contbar: str = ''
        self.c_pmod: str = ''


        self.Pload: float = 0.0
        self.Qload: float = 0.0
        self.Pgen: float = 0.0
        self.Qgen: float = 0.0
        self.Pzload: float = 0.0
        self.Qzload: float = 0.0
        self.nphase: int | None = None


class ElmBattery(DGSElement):
    """Native DC battery voltage source with physical internal R/L."""

    __slots__ = ('ID', 'OP', 'loc_name', 'for_name', 'fold_id', 'outserv',
                 'Unom', 'uset', 'Ri', 'Li')
    element_type = 'ElmBattery'
    properties_list = [
        DgsProperty('FID', 'a:40', 'Unique identifier', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'Parent folder', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'Out of service', py_name='outserv'),
        DgsProperty('Unom', 'r', 'Nominal voltage in kV', py_name='Unom', optional=True),
        DgsProperty('uset', 'r', 'Configured voltage setpoint in pu', py_name='uset', optional=True),
        DgsProperty('Ri', 'r', 'Internal resistance in ohms', py_name='Ri', optional=True),
        DgsProperty('Li', 'r', 'Internal inductance in mH', py_name='Li', optional=True),
    ]

    def __init__(self) -> None:
        """Preserve absent physical fields rather than inventing source data.

        :return: None.
        """
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.for_name: str = ''
        self.fold_id: str = ''
        self.outserv: int = 0
        self.Unom: float | None = None
        self.uset: float | None = None
        self.Ri: float | None = None
        self.Li: float | None = None


class ElmDcibi(DGSElement):
    """Retain a two-terminal native DC current source without solved targets."""

    __slots__ = ('ID', 'OP', 'loc_name', 'for_name', 'fold_id', 'outserv',
                 'Inom', 'isetp', 'Gi', 'Ci', 'iBlock', 'c_pmod')
    element_type = 'ElmDcibi'
    properties_list = [
        DgsProperty('FID', 'a:40', 'Unique identifier', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'Parent folder', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'Out of service', py_name='outserv'),
        DgsProperty('Inom', 'r', 'Nominal current in A', py_name='Inom', optional=True),
        DgsProperty('isetp', 'r', 'Configured current in pu', py_name='isetp', optional=True),
        DgsProperty('Gi', 'r', 'Internal conductance in S', py_name='Gi', optional=True),
        DgsProperty('Ci', 'r', 'Internal capacitance in uF', py_name='Ci', optional=True),
        DgsProperty('iBlock', 'i', 'Block if part of isolated area', py_name='iBlock', optional=True),
        DgsProperty('c_pmod', 'p', 'Optional current-input composite model', py_name='c_pmod', optional=True),
    ]

    def __init__(self) -> None:
        """Initialize empty source data, preserving absent physical values.

        :return: None.
        """
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.for_name: str = ''
        self.fold_id: str = ''
        self.outserv: int = 0
        self.Inom: float | None = None
        self.isetp: float | None = None
        self.Gi: float | None = None
        self.Ci: float | None = None
        self.iBlock: int | None = None
        self.c_pmod: str | None = None


class ElmValve(DGSElement):
    """Retain the physical state needed to recognize an open DC IGBT."""

    __slots__ = ('ID', 'OP', 'loc_name', 'for_name', 'fold_id', 'outserv',
                 'swtch', 'iblock', 'igate', 'iopt_apdiode', 'iopt_snubber',
                 'Ron', 'Uf', 'Goff', 'Cp', 'Gp', 'inom')
    element_type = 'ElmValve'
    properties_list = [
        DgsProperty('FID', 'a:40', 'Unique identifier', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('for_name', 'a:100', 'Foreign key', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'Parent folder', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'Out of service', py_name='outserv'),
        DgsProperty('swtch', 'i', 'Native valve topology', py_name='swtch', optional=True),
        DgsProperty('iblock', 'i', 'Initial blocked state', py_name='iblock', optional=True),
        DgsProperty('igate', 'i', 'Initial gate signal', py_name='igate', optional=True),
        DgsProperty('iopt_apdiode', 'i', 'Antiparallel diode enabled', py_name='iopt_apdiode', optional=True),
        DgsProperty('iopt_snubber', 'i', 'Snubber enabled', py_name='iopt_snubber', optional=True),
        DgsProperty('Ron', 'r', 'On resistance in Ohm', py_name='Ron', optional=True),
        DgsProperty('Uf', 'r', 'Forward voltage in V', py_name='Uf', optional=True),
        DgsProperty('Goff', 'r', 'Off conductance in S', py_name='Goff', optional=True),
        DgsProperty('Cp', 'r', 'Snubber capacitance in uF', py_name='Cp', optional=True),
        DgsProperty('Gp', 'r', 'Snubber conductance in S', py_name='Gp', optional=True),
        DgsProperty('inom', 'r', 'Rated current in A', py_name='inom', optional=True),
    ]

    def __init__(self) -> None:
        """Initialize an unclassified valve without assuming its state.

        :return: None.
        """
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.for_name: str = ''
        self.fold_id: str = ''
        self.outserv: int = 0
        self.swtch: int | None = None
        self.iblock: int | None = None
        self.igate: int | None = None
        self.iopt_apdiode: int | None = None
        self.iopt_snubber: int | None = None
        self.Ron: float | None = None
        self.Uf: float | None = None
        self.Goff: float | None = None
        self.Cp: float | None = None
        self.Gp: float | None = None
        self.inom: float | None = None


class ElmLod(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "plini",
        "plinir",
        "plinis",
        "plinit",
        "qlini",
        "qlinir",
        "qlinis",
        "qlinit",
        "scale0",
        "outserv",
        "i_sym",
        "for_name",
        "mode_inp",
        "slini",
        "coslini",
        "pf_recap",
        "i_scale",
        "classif",
        "phtech",
    )
    element_type = 'ElmLod'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
        DgsProperty('chr_name', 'a:20', 'DGS field chr_name (a:20)', py_name='chr_name'),
        DgsProperty('plini', 'r', 'DGS field plini (r)', py_name='plini'),
        DgsProperty('plinir', 'r', 'DGS field plinir (r)', py_name='plinir'),
        DgsProperty('plinis', 'r', 'DGS field plinis (r)', py_name='plinis'),
        DgsProperty('plinit', 'r', 'DGS field plinit (r)', py_name='plinit'),
        DgsProperty('qlini', 'r', 'DGS field qlini (r)', py_name='qlini'),
        DgsProperty('qlinir', 'r', 'DGS field qlinir (r)', py_name='qlinir'),
        DgsProperty('qlinis', 'r', 'DGS field qlinis (r)', py_name='qlinis'),
        DgsProperty('qlinit', 'r', 'DGS field qlinit (r)', py_name='qlinit'),
        DgsProperty('scale0', 'r', 'DGS field scale0 (r)', py_name='scale0'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
        DgsProperty('i_sym', 'i', 'DGS field i_sym (i)', py_name='i_sym'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('mode_inp', 'a:3', 'DGS field mode_inp (a:3)', py_name='mode_inp'),
        DgsProperty('slini', 'r', 'DGS field slini (r)', py_name='slini'),
        DgsProperty('coslini', 'r', 'DGS field coslini (r)', py_name='coslini'),
        DgsProperty('pf_recap', 'i', 'DGS field pf_recap (i)', py_name='pf_recap'),
        DgsProperty('i_scale', 'i', 'DGS field i_scale (i)', py_name='i_scale'),
        DgsProperty('classif', 'a:20', 'DGS field classif (a:20)', py_name='classif'),
        DgsProperty('phtech', 'a', 'Phase and connection technology', py_name='phtech'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.plini: float = 0.0
        self.plinir: float = 0.0
        self.plinis: float = 0.0
        self.plinit: float = 0.0
        self.qlini: float = 0.0
        self.qlinir: float = 0.0
        self.qlinis: float = 0.0
        self.qlinit: float = 0.0
        self.scale0: float = 0.0
        self.outserv: int = 0
        self.i_sym: int = 0
        self.for_name: str = ""
        self.mode_inp: str = ""
        self.slini: float = 0.0
        self.coslini: float = 0.0
        self.pf_recap: int = 0
        self.i_scale: int = 0
        self.classif: str = ""
        self.phtech: str = ""


class ElmLodlv(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "for_name",
        "ulini",
    )
    element_type = 'ElmLodlv'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
        DgsProperty('chr_name', 'a', 'DGS field chr_name (a)', py_name='chr_name'),
        DgsProperty('for_name', 'a', 'DGS field for_name (a)', py_name='for_name'),
        DgsProperty('ulini', 'r', 'DGS field ulini (r)', py_name='ulini'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.ulini: float = 0.0


class ElmLodlvp(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "for_name",
        "lneposkm",
        "outserv",
        "ulini",
    )
    element_type = 'ElmLodlvp'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
        DgsProperty('chr_name', 'a', 'DGS field chr_name (a)', py_name='chr_name'),
        DgsProperty('for_name', 'a', 'DGS field for_name (a)', py_name='for_name'),
        DgsProperty('lneposkm', 'r', 'DGS field lneposkm (r)', py_name='lneposkm'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
        DgsProperty('ulini', 'r', 'DGS field ulini (r)', py_name='ulini'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.lneposkm: float = 0.0
        self.outserv: int = 0
        self.ulini: float = 0.0


class ElmNet(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "frnom",
        "for_name",
        "pDiagram",
    )
    element_type = 'ElmNet'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('frnom', 'r', 'Nominal Frequency in Hz', py_name='frnom'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('pDiagram', 'p', 'Diagram in IntGrfnet', py_name='pDiagram'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.frnom: float = 0.0
        self.for_name: str = ""
        self.pDiagram: str = ""


class ElmShnt(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "chr_name",
        "shtype",
        "ushnm",
        "qcapn",
        "ncapx",
        "ncapa",
        "outserv",
        "qrean",
        "ctech",
        "capsa",
        "nshph",
        "systp",
        "ilcph",
        "ignd",
        "iintgnd",
        "iZeConfig",
        "bus1",
        "bus1n",
        "pStoch",
        "pOwner",
        "pOperator",
        "fres",
        "greaf0",
        "grea",
        "iswitch",
        "qtotn",
        "tandc",
        "usetp",
        "rpara",
        "i_cont",
        "usetp_mx",
        "usetp_mn",
        "cgnd",
        "gparac",
        "c2",
        "c1",
        "ccap",
        "xrea",
        "rrea",
        "pf_recap_mx",
        "pf_recap_mn",
        "pfsetp_mx",
        "pfsetp_mn",
        "iQorient",
        "qsetp_mx",
        "qsetp_mn",
        "p_cub",
        "p_rem",
        "i_rem",
        "uset_mode",
        "imldc",
        "Kctrl",
        "Tctrl",
        "iIntTapCtrl",
    )
    element_type = 'ElmShnt'
    properties_list = [
        DgsProperty('pf_recap_mx', 'i', 'Upper power-factor reactive quadrant', py_name='pf_recap_mx', optional=True),
        DgsProperty('pf_recap_mn', 'i', 'Lower power-factor reactive quadrant', py_name='pf_recap_mn', optional=True),
        DgsProperty('pfsetp_mx', 'r', 'Upper power-factor bound', py_name='pfsetp_mx', optional=True),
        DgsProperty('pfsetp_mn', 'r', 'Lower power-factor bound', py_name='pfsetp_mn', optional=True),
        DgsProperty('iQorient', 'i', 'Measured reactive power orientation', py_name='iQorient', optional=True),
        DgsProperty('qsetp_mx', 'r', 'Upper reactive-power control band in Mvar', py_name='qsetp_mx', optional=True),
        DgsProperty('qsetp_mn', 'r', 'Lower reactive-power control band in Mvar', py_name='qsetp_mn', optional=True),
        DgsProperty('p_cub', 'p', 'Reactive-power or power-factor measuring cubicle', py_name='p_cub', optional=True),
        DgsProperty('p_rem', 'p', 'Remote controlled terminal', py_name='p_rem', optional=True),
        DgsProperty('i_rem', 'i', 'Remote measurement enabled', py_name='i_rem', optional=True),
        DgsProperty('uset_mode', 'i', 'Voltage setpoint source: local or bus target', py_name='uset_mode', optional=True),
        DgsProperty('imldc', 'a', 'Native control mode', py_name='imldc', optional=True),
        DgsProperty('Kctrl', 'r', 'Load-flow controller sensitivity in pu per percent', py_name='Kctrl', optional=True),
        DgsProperty('Tctrl', 'r', 'RMS time between step changes in seconds', py_name='Tctrl', optional=True),
        DgsProperty('iIntTapCtrl', 'i', 'Use integrated RMS step controller', py_name='iIntTapCtrl', optional=True),
        DgsProperty('gparac', 'r', 'Parallel capacitor conductance per step in microsiemens', py_name='gparac', optional=True),
        DgsProperty('c2', 'r', 'C-type main capacitance per step in microfarads', py_name='c2', optional=True),
        DgsProperty('c1', 'r', 'C-type auxiliary capacitance per step in microfarads', py_name='c1', optional=True),
        DgsProperty('ccap', 'r', 'Capacitance per step in microfarads', py_name='ccap', optional=True),
        DgsProperty('xrea', 'r', 'Series reactance per step in ohms', py_name='xrea', optional=True),
        DgsProperty('rrea', 'r', 'Series resistance per step in ohms', py_name='rrea', optional=True),
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('shtype', 'i', 'Shunt Type Code', py_name='shtype'),
        DgsProperty('ushnm', 'r', 'Rated Voltage in kV', py_name='ushnm'),
        DgsProperty('qcapn', 'r', 'Rated Capacitive Reactive Power per Step in MVAr', py_name='qcapn'),
        DgsProperty('ncapx', 'i', 'Maximum Number of Capacitor Steps', py_name='ncapx'),
        DgsProperty('ncapa', 'i', 'Actual Number of Switched Capacitor Steps', py_name='ncapa'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('qrean', 'r', 'Rated Inductive Reactive Power per Step in MVAr', py_name='qrean'),
        DgsProperty('ctech', 'i', 'Connection Technology Code', py_name='ctech', optional=True),
        DgsProperty('capsa', 'a:4', 'Stored winding connection', py_name='capsa', optional=True),
        DgsProperty('nshph', 'i', 'Number of shunt phases', py_name='nshph', optional=True),
        DgsProperty('systp', 'i', 'System type', py_name='systp', optional=True),
        DgsProperty('ilcph', 'i', 'Connected phase selection', py_name='ilcph', optional=True),
        DgsProperty('ignd', 'i', 'Grounding option', py_name='ignd', optional=True),
        DgsProperty('iintgnd', 'i', 'Internal grounding option', py_name='iintgnd', optional=True),
        DgsProperty('iZeConfig', 'i', 'Ground impedance configuration', py_name='iZeConfig', optional=True),
        DgsProperty('bus1', 'p', 'Connected terminal cubicle', py_name='bus1', optional=True),
        DgsProperty('bus1n', 'p', 'Neutral cubicle', py_name='bus1n', optional=True),
        DgsProperty('pStoch', 'p', 'Stochastic model', py_name='pStoch', optional=True),
        DgsProperty('pOwner', 'p', 'Owner', py_name='pOwner', optional=True),
        DgsProperty('pOperator', 'p', 'Operator', py_name='pOperator', optional=True),
        DgsProperty('fres', 'r', 'Resonance Frequency in Hz', py_name='fres'),
        DgsProperty('greaf0', 'r', 'Zero-Sequence Conductance in S', py_name='greaf0'),
        DgsProperty('grea', 'r', 'Positive-Sequence Conductance in S', py_name='grea'),
        DgsProperty('iswitch', 'i', 'Automatic Step Switching Enabled', py_name='iswitch'),
        DgsProperty('qtotn', 'r', 'Rated Reactive Power per Step in MVAr', py_name='qtotn'),
        DgsProperty('tandc', 'r', 'Loss Factor tan(delta)', py_name='tandc'),
        # Voltage setpoint for controlled operation (p.u.). Not always present in the DGS header.
        # If absent in the file, it will remain at its default value (1.0).
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),
        DgsProperty('rpara', 'r', 'Parallel Damping Resistance in Ohm', py_name='rpara'),
        DgsProperty('i_cont', 'i', 'Tap Changer (Discrete=0, Continuous=1)', py_name='i_cont'),
        DgsProperty('usetp_mx', 'r', 'Upper Voltage Limit in p.u.', py_name='usetp_mx'),
        DgsProperty('usetp_mn', 'r', 'Lower Voltage Limit in p.u.', py_name='usetp_mn'),
        DgsProperty('cgnd', 'i', 'Star Point (Grounded=0, Neutral=1)', py_name='cgnd'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.shtype: int = 0
        self.ushnm: float = 0.0
        self.qcapn: float = 0.0
        self.ncapx: int = 0
        self.ncapa: int = 0
        self.outserv: int = 0
        self.qrean: float = 0.0
        self.ctech: int | None = 0
        self.capsa: str | None = None
        self.nshph: int | None = None
        self.systp: int | None = None
        self.ilcph: int | None = None
        self.ignd: int | None = None
        self.iintgnd: int | None = None
        self.iZeConfig: int | None = None
        self.bus1: str | None = None
        self.bus1n: str | None = None
        self.pStoch: str | None = None
        self.pOwner: str | None = None
        self.pOperator: str | None = None
        self.fres: float = 0.0
        self.greaf0: float = 0.0
        self.grea: float = 0.0
        self.iswitch: int = 0
        self.qtotn: float = 0.0
        self.tandc: float = 0.0
        self.usetp: float = 1.0
        self.rpara: float = 0.0
        self.i_cont: int = 0
        self.usetp_mx: float = 1.0
        self.usetp_mn: float = 1.0
        self.cgnd: int = 0
        self.gparac: float | None = None
        self.c2: float | None = None
        self.c1: float | None = None
        self.ccap: float | None = None
        self.xrea: float | None = None
        self.rrea: float | None = None
        self.pf_recap_mx: int = 0
        self.pf_recap_mn: int = 0
        self.pfsetp_mx: float = 1.0
        self.pfsetp_mn: float = 1.0
        self.iQorient: int = 0
        self.qsetp_mx: float = 0.0
        self.qsetp_mn: float = 0.0
        self.p_cub: str = ''
        self.p_rem: str = ''
        self.i_rem: int = 0
        self.uset_mode: int = 0
        self.imldc: str = 'V'
        self.Kctrl: float = 0.1
        self.Tctrl: float = 0.5
        self.iIntTapCtrl: int = 0


class ElmStactrl(DGSElement):
    """Read-only station ownership and voltage-control metadata.

    Source references are not written back to DGS. Without an exported control
    mode the controller owns no sources (-1).
    """
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "outserv",
        "i_ctrl",
        "imode",
        "cpCtrlNode",
        "rembar",
        "refbar",
        "usetp",
        "uset_mode",
        "psym",
    )
    element_type = 'ElmStactrl'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'Out of service', py_name='outserv'),
        DgsProperty('i_ctrl', 'i', 'Control mode: 0 voltage control', py_name='i_ctrl'),
        DgsProperty('imode', 'i', 'Reactive power distribution', py_name='imode', optional=True),
        DgsProperty('cpCtrlNode', 'p', 'Controlled station bus', py_name='cpCtrlNode', optional=True),
        DgsProperty('rembar', 'p', 'Remote controlled station bus', py_name='rembar', optional=True),
        DgsProperty('refbar', 'p', 'Reference station bus', py_name='refbar', optional=True),
        DgsProperty('usetp', 'r', 'Station voltage target', py_name='usetp', optional=True),
        DgsProperty('uset_mode', 'i', 'Station voltage target selection', py_name='uset_mode', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.outserv: int = 0
        self.i_ctrl: int = -1
        self.imode: int = 3
        self.cpCtrlNode: str = ""
        self.rembar: str = ""
        self.refbar: str = ""
        self.usetp: float = 1.0
        self.uset_mode: int = 0
        self.psym: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "ElmStactrl":
        """Read the controller and the reactive power sources it acts on.

        :param line: Raw DGS line.
        :param header_map: Column index by header name.
        :return: Parsed station controller.
        """
        obj: ElmStactrl = super().parse_line(line, header_map)
        parts: List[str] = _split_dgs_line(line)
        n_sources: int = _parse_dgs_size(_dgs_get(parts, header_map, 'psym:SIZEROW'))
        i: int
        for i in range(n_sources):
            raw_ptr: str | None = _dgs_get(parts, header_map, f'psym:{i}')
            if raw_ptr is None or raw_ptr.strip() in {'', '*'}:
                pass
            else:
                obj.psym.append(raw_ptr.strip())
        return obj


class ElmSvs(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "c_pmod",
        "chr_name",
        "qmin",
        "qmax",
        "tcrmax",
        "nxcap",
        "nfixcap",
        "Qfixcap",
        "outserv",
        "usetp",
        "ddroop",
        "Srated",
        "i_ctrl",
        "i_droop",
        "nncap",
        "tcrqact",
        "qsetp",
        "uset_mode",
        "cpCtrlNode",
    )
    element_type = 'ElmSvs'
    properties_list = [
        DgsProperty("c_pmod", "p", "Assigned composite dynamic model", py_name="c_pmod", optional=True),
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),

        # Reactive limits (MVAr @ v=1 p.u.)
        DgsProperty('qmin', 'r', 'Minimum Reactive Power at 1.0 p.u. in MVAr', py_name='qmin'),
        DgsProperty('qmax', 'r', 'Maximum Reactive Power at 1.0 p.u. in MVAr', py_name='qmax'),

        # PF SVS/SVC model-specific fields (kept for completeness)
        DgsProperty('tcrmax', 'r', 'Maximum TCR Reactive Absorption in MVAr', py_name='tcrmax'),
        DgsProperty('nxcap', 'i', 'Maximum Number of Switched Capacitor Steps', py_name='nxcap'),
        DgsProperty('nfixcap', 'i', 'Number of Fixed Capacitor Steps', py_name='nfixcap'),
        DgsProperty('Qfixcap', 'r', 'Reactive Power of Fixed Capacitor Part in MVAr', py_name='Qfixcap'),

        # Out of service flag (0/1)
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),

        # Voltage setpoint for controlled operation (p.u.). Not always present in the DGS header.
        # If absent in the file, it will remain at its default value (1.0).
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),

        DgsProperty('i_ctrl', 'i', 'Control mode', py_name='i_ctrl'),
        DgsProperty('i_droop', 'i', 'Droop control enabled?', py_name='i_droop'),
        DgsProperty('ddroop', 'r', 'Droop [%]', py_name='ddroop'),
        DgsProperty('Srated', 'r', 'Rated reactive power [Mvar]', py_name='Srated'),
        DgsProperty('nncap', 'i', 'Actual number of capacitors', py_name='nncap'),
        DgsProperty('tcrqact', 'r', 'Actual value of TCR [Mvar]', py_name='tcrqact'),
        DgsProperty('qsetp', 'r', 'Reactive Power Setpoint [Mvar]', py_name='qsetp'),
        DgsProperty('uset_mode', 'i', 'Voltage setpoint source: 0 usetp, 1 target of the controlled node',
                    py_name='uset_mode', optional=True),
        DgsProperty('cpCtrlNode', 'p', 'Controlled node', py_name='cpCtrlNode', optional=True),
    ]

    def __init__(self) -> None:
        self.c_pmod: str | None = None
        # Identifiers
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""

        # Operating limits (MVAr @ v=1 p.u.)
        self.qmin: float = 0.0
        self.qmax: float = 0.0

        # Thyristor controlled reactor max (PF SVC/SVS model-specific, may be unused in VeraGrid)
        self.tcrmax: float = 0.0

        # Step / block data (PF model-specific, may be used to infer an equivalent stepped model)
        self.nxcap: int = 0
        self.nfixcap: int = 0
        self.Qfixcap: float = 0.0

        # Status
        self.outserv: int = 0

        # Voltage setpoint (p.u.) for controlled shunts
        self.usetp: float = 1.0

        self.ddroop: float = 0.0  # Droop [%]
        self.Srated: float = 0.0  # Rated reactive power [Mvar]
        self.i_ctrl: int = 0  # Control mode
        self.i_droop: int = 0  # Droop control
        self.nncap: int = 0  # Actual number of capacitors
        self.tcrqact: float = 0.0  # Actual value of TCR [Mvar]
        self.qsetp: float = 0.0  # Reactive Power Setpoint [Mvar]
        self.uset_mode: int | None = None  # Voltage setpoint source
        self.cpCtrlNode: str | None = None  # Controlled node


class ElmSite(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "for_name",
        "fold_id",
        "sType",
        "GPSlat",
        "GPSlon",
        "pDiagram",
    )
    element_type = 'ElmSite'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('sType', 'a:80', 'DGS field sType (a:80)', py_name='sType'),
        DgsProperty('GPSlat', 'r', 'DGS field GPSlat (r)', py_name='GPSlat'),
        DgsProperty('GPSlon', 'r', 'DGS field GPSlon (r)', py_name='GPSlon'),
        DgsProperty('pDiagram', 'p', 'Preferred static diagram in IntGrfnet', py_name='pDiagram'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.sType: str = ""
        self.GPSlat: float = 0.0
        self.GPSlon: float = 0.0
        self.pDiagram: str = ""


class ElmSubstat(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "Unom",
        "pRA",
        "for_name",
        "sShort",
        "sType",
        "GPSlat",
        "GPSlon",
        "cpArea",
        "cpZone",
        "pZone",
        "pArea",
        "pDiagram",
    )
    element_type = 'ElmSubstat'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation flag', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('Unom', 'r', 'DGS field Unom (r)', py_name='Unom'),
        DgsProperty('pRA', 'p', 'DGS field pRA (p)', py_name='pRA'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('sShort', 'a:24', 'DGS field sShort (a:6)', py_name='sShort'),
        DgsProperty('sType', 'a:160', 'DGS field sType (a:80)', py_name='sType'),
        DgsProperty('GPSlat', 'r', 'Latitude / Northing in deg', py_name='GPSlat'),
        DgsProperty('GPSlon', 'r', 'Longitude / Easting in deg', py_name='GPSlon'),
        DgsProperty('cpArea', 'p', 'Default Area in ElmArea', py_name='cpArea'),
        DgsProperty('cpZone', 'p', 'Default Zone in ElmZone', py_name='cpZone'),
        DgsProperty('pZone', 'p', 'Stored default zone', py_name='pZone', optional=True),
        DgsProperty('pArea', 'p', 'Stored default area', py_name='pArea', optional=True),
        DgsProperty('pDiagram', 'p', 'Preferred static diagram in IntGrfnet', py_name='pDiagram'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.Unom: float = 0.0
        self.pRA: str = ""
        self.for_name: str = ""
        self.sShort: str = ""
        self.sType: str = ""
        self.GPSlat: float = 0.0
        self.GPSlon: float = 0.0
        self.cpArea: str = ""
        self.cpZone: str = ""
        self.pZone: str | None = None
        self.pArea: str | None = None
        self.pDiagram: str = ""


class ElmSym(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "ngnum",
        "i_mot",
        "chr_name",
        "outserv",
        "pgini",
        "qgini",
        "usetp",
        "iv_mode",
        "ip_mode",
        "mode_pgi",
        "mode_inp",
        "phiini",
        "aCategory",
        "aSubCategory",
        "q_min",
        "q_max",
        "Pmin_uc",
        "Pmax_uc",
        "iqtype",
        "for_name",
        "cCategory",
        "cosgini",
        "pf_recap",
        "av_mode",
        "ddroop",
        "phtech",
        "ip_ctrl",
        "c_pmod",
        "pQlimType",
        "scaleQmin",
        "scaleQmax",
        "cgnd",
        "iintgnd",
        "resy",
        "xesy",
        "bus1n",
        "excitation_base_mode",
        "excitation_current_base",
        "excitation_voltage_base_ratio",
        "constant_field_voltage",
        "rated_field_voltage",
    )
    element_type = 'ElmSym'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypSym', py_name='typ_id'),
        DgsProperty('ngnum', 'i', 'Number of Parallel Machines', py_name='ngnum'),
        DgsProperty('i_mot', 'i', 'Operating Mode: Generator:Motor', py_name='i_mot'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('pgini', 'r', 'Active Power Setpoint in MW', py_name='pgini'),
        DgsProperty('qgini', 'r', 'Reactive Power Setpoint in MVAr', py_name='qgini'),
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),
        DgsProperty('iv_mode', 'i', 'Voltage Control Mode Code', py_name='iv_mode'),
        DgsProperty('ip_mode', 'i', 'Active power control mode code', py_name='ip_mode', optional=True),
        DgsProperty('mode_pgi', 'i', 'Active power input selector', py_name='mode_pgi', optional=True),
        DgsProperty('mode_inp', 'a:6', 'Dispatch input mode', py_name='mode_inp', optional=True),
        DgsProperty('phiini', 'r', 'Initial power factor angle', py_name='phiini', optional=True),
        DgsProperty('aCategory', 'a:40', 'Source category code', py_name='aCategory', optional=True),
        DgsProperty('aSubCategory', 'a:40', 'Source subcategory code', py_name='aSubCategory', optional=True),
        DgsProperty('q_min', 'r', 'Minimum Reactive Power Limit in pu on machine nominal MVA', py_name='q_min'),
        DgsProperty('q_max', 'r', 'Maximum Reactive Power Limit in pu on machine nominal MVA', py_name='q_max'),
        DgsProperty('Pmin_uc', 'r', 'Minimum Active Power Limit in MW', py_name='Pmin_uc'),
        DgsProperty('Pmax_uc', 'r', 'Maximum Active Power Limit in MW', py_name='Pmax_uc'),
        DgsProperty('iqtype', 'i', 'Use fixed reactive power limits specified in type', py_name='iqtype'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('cCategory', 'a', 'Generator Category', py_name='cCategory'),
        DgsProperty('cosgini', 'r', 'Initial Power Factor', py_name='cosgini'),
        DgsProperty('pf_recap', 'i', 'Power Factor Sign: Overexcited:Underexcited', py_name='pf_recap'),
        DgsProperty('av_mode', 'a', 'Local Controller Mode', py_name='av_mode'),
        DgsProperty('ddroop', 'r', 'Voltage droop in percent on rated apparent power', py_name='ddroop', optional=True),
        DgsProperty('phtech', 'i', 'Phase Technology Code', py_name='phtech'),
        DgsProperty('ip_ctrl', 'i', 'Reference machine', py_name='ip_ctrl'),
        DgsProperty('c_pmod', 'a:40', 'plant model', py_name='c_pmod'),
        DgsProperty('pQlimType', 'p', 'Capability curve in IntQlim', py_name='pQlimType'),
        DgsProperty('scaleQmin', 'r', 'Scaling of the lower reactive limit in percent', py_name='scaleQmin',
                    optional=True),
        DgsProperty('scaleQmax', 'r', 'Scaling of the upper reactive limit in percent', py_name='scaleQmax',
                    optional=True),
        DgsProperty('cgnd', 'i', 'Star Point:Connected:Not connected', py_name='cgnd', optional=True),
        DgsProperty('iintgnd', 'i', 'N-Connection:None:At terminal:Separate terminal',
                    py_name='iintgnd', optional=True),
        DgsProperty('resy', 'r', 'Internal Grounding Resistance in Ohm', py_name='resy', optional=True),
        DgsProperty('xesy', 'r', 'Internal Grounding Reactance in Ohm', py_name='xesy', optional=True),
        DgsProperty('bus1n', 'p', 'Separate Neutral Cubicle', py_name='bus1n', optional=True),
        DgsProperty('ifdBaseType', 'a:10', 'Field-current base selector', py_name='excitation_base_mode', optional=True),
        DgsProperty('ifdBaseValue', 'r', 'Field-current base value', py_name='excitation_current_base', optional=True),
        DgsProperty('efdBaseRatio', 'r', 'Field-voltage base ratio', py_name='excitation_voltage_base_ratio', optional=True),
        DgsProperty('ve_const', 'r', 'Constant field voltage', py_name='constant_field_voltage', optional=True),
        DgsProperty('ve_rated', 'r', 'Rated field voltage', py_name='rated_field_voltage', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.ngnum: int = 1
        self.i_mot: int = 0
        self.chr_name: str = ""
        self.outserv: int = 0
        self.pgini: float = 0.0
        self.qgini: float = 0.0
        self.usetp: float = 0.0
        self.iv_mode: int = 0
        self.ip_mode: int | None = None
        self.mode_pgi: int | None = None
        self.mode_inp: str | None = None
        self.phiini: float | None = None
        self.aCategory: str | None = None
        self.aSubCategory: str | None = None
        self.q_min: float = 0.0
        self.q_max: float = 0.0
        self.Pmin_uc: float = 0.0
        self.Pmax_uc: float = 0.0
        self.iqtype: int = 0
        self.for_name: str = ""
        self.cCategory: str = ""
        self.cosgini: float = 0.0
        self.pf_recap: int = 0
        self.av_mode: str = ""
        self.ddroop: float | None = None
        self.phtech: int = 0
        self.ip_ctrl: int = 0
        self.c_pmod: str = ""
        self.pQlimType: str | None = None
        self.scaleQmin: float | None = None
        self.scaleQmax: float | None = None
        self.cgnd: int | None = None
        self.iintgnd: int | None = None
        self.resy: float | None = None
        self.xesy: float | None = None
        self.bus1n: str | None = None
        self.excitation_base_mode: str | None = None
        self.excitation_current_base: float | None = None
        self.excitation_voltage_base_ratio: float | None = None
        self.constant_field_voltage: float | None = None
        self.rated_field_voltage: float | None = None


class ElmTerm(DGSElement):
    """

    *  FID: Unique identifier for DGS file
    *  OP: Operation (C=create, U=update, D=delete, M=merge, I=ignore)
    *  loc_name: Name
    *  fold_id: In Folder
    *  typ_id: Type in TypBar
    *  systype: System Type:AC:DC:AC/BI
    *  iUsage: Usage:Busbar:Junction Node:Internal Node
    *  uknom: Nominal Voltage: Line-Line in kV
    *  unknom: Nominal Voltage: Line-Ground in kV
    *  iminus: Nominal Voltage: DC-Polarity:positive (+):negative (-):neutral
    *  outserv: Out of Service
    *  GPSlat: Geographical Position: Latitude / Northing in deg
    *  GPSlon: Geographical Position: Longitude / Easting in deg
    *  vtarget: Voltage Control: Target Voltage in p.u.

    """
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "iUsage",
        "uknom",
        "chr_name",
        "outserv",
        "phtech",
        "nphase",
        "nneutral",
        "for_name",
        "systype",
        "unknom",
        "iminus",
        "GPSlat",
        "GPSlon",
        "vtarget",
        "m_u",
        "m_phiu",
        "cpArea",
        "cpZone",
        "pZone",
        "pArea",
        "pRating",
        "cpGrid",
        "cpSubstat",
        "cpSite",
        "bustp"
    )
    element_type = 'ElmTerm'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypBar', py_name='typ_id'),
        DgsProperty('iUsage', 'i', 'Usage: Busbar:Junction Node:Internal Node', py_name='iUsage'),
        DgsProperty('uknom', 'r', 'Nominal Voltage Line-Line in kV', py_name='uknom'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('cpArea', 'p', 'Area in ElmArea', py_name='cpArea'),
        DgsProperty('cpZone', 'p', 'Zone in ElmZone', py_name='cpZone'),
        DgsProperty('pZone', 'p', 'Stored zone override', py_name='pZone', optional=True),
        DgsProperty('pArea', 'p', 'Stored area override', py_name='pArea', optional=True),
        DgsProperty('pRating', 'p', 'Thermal rating table', py_name='pRating', optional=True),
        DgsProperty('cpGrid', 'p', 'Owning network in ElmNet', py_name='cpGrid'),
        DgsProperty('cpSubstat', 'p', 'Owning substation in ElmSubstat', py_name='cpSubstat'),
        DgsProperty('cpSite', 'p', 'Owning site in ElmSite', py_name='cpSite'),
        DgsProperty('phtech', 'i', 'Phase Technology Code', py_name='phtech'),
        DgsProperty('nphase', 'i', 'Number of phases', py_name='nphase', optional=True),
        DgsProperty('nneutral', 'i', 'Number of neutral conductors', py_name='nneutral', optional=True),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('systype', 'i', 'System Type: AC:DC:AC/BI', py_name='systype'),
        DgsProperty('unknom', 'r', 'Nominal Voltage Line-Ground in kV', py_name='unknom', optional=True),
        DgsProperty('iminus', 'i', 'DC Polarity: Positive:Negative:Neutral', py_name='iminus'),
        DgsProperty('GPSlat', 'r', 'Latitude / Northing in deg', py_name='GPSlat'),
        DgsProperty('GPSlon', 'r', 'Longitude / Easting in deg', py_name='GPSlon'),
        DgsProperty('vtarget', 'r', 'Voltage Control Target in p.u.', py_name='vtarget'),
        DgsProperty('m:u', 'r', 'Measured Voltage Magnitude in p.u.', py_name='m_u'),
        DgsProperty('m:phiu', 'r', 'Measured Voltage Angle in deg', py_name='m_phiu'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.iUsage: int = 0
        self.uknom: float = 0.0
        self.chr_name: str = ""
        self.outserv: int = 0
        self.phtech: int = 0
        self.nphase: int | None = None
        self.nneutral: int | None = None
        self.for_name: str = ""
        self.systype: int = 0
        self.unknom: float | None = 0.0
        self.iminus: int = 0
        self.GPSlat: float = 0.0
        self.GPSlon: float = 0.0
        self.vtarget: float = 0.0
        self.m_u: float = 0.0
        self.m_phiu: float = 0.0
        self.cpArea: str = ""
        self.cpZone: str = ""
        self.pZone: str | None = None
        self.pArea: str | None = None
        self.pRating: str | None = None
        self.cpGrid: str = ""
        self.cpSubstat: str = ""
        self.cpSite: str = ""
        self.bustp = ""


class ElmTr2(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "pRating",
        "outserv",
        "nntap",
        "sernum",
        "constr",
        "chr_name",
        "cgnd_h",
        "cgnd_l",
        "i_auto",
        "ntrcn",
        "ratfac",
        "for_name",
        "ntnum",
        "usetp",
        "usp_low",
        "usp_up",
        "t2ldc",
        "mTaps_SIZEROW",
        "mTaps_SIZECOL",
        "i_eahv",
        "i_ealv",
        "c_nntap",
        "iIntTapCtrl",
        "Tctrl",
        "Kqctrl",
        "Kpctrl",
        "imldc",
        "psetp",
        "psp_low",
        "psp_up",
        "qsetp",
        "qsp_low",
        "qsp_up",
        "i_cont",
        "i_rem",
        "p_rem",
        "p_cub",
        "uset_mode",
        "iMeasLoc",
        "nntap2",
    )
    element_type = 'ElmTr2'
    properties_list = [
        DgsProperty('iIntTapCtrl', 'i', 'Use integrated RMS tap controller', py_name='iIntTapCtrl', optional=True),
        DgsProperty('Tctrl', 'r', 'Tap controller time constant in seconds', py_name='Tctrl', optional=True),
        DgsProperty('Kqctrl', 'r', 'Tap sensitivity in tap per MVAr', py_name='Kqctrl', optional=True),
        DgsProperty('Kpctrl', 'r', 'Tap sensitivity in tap per MW', py_name='Kpctrl', optional=True),
        DgsProperty('imldc', 'a:8', 'Native tap control mode: V, P or Q', py_name='imldc', optional=True),
        DgsProperty('psetp', 'r', 'Active-power setpoint in MW', py_name='psetp', optional=True),
        DgsProperty('psp_low', 'r', 'Lower active-power bound in MW', py_name='psp_low', optional=True),
        DgsProperty('psp_up', 'r', 'Upper active-power bound in MW', py_name='psp_up', optional=True),
        DgsProperty('qsetp', 'r', 'Reactive-power setpoint in MVAr', py_name='qsetp', optional=True),
        DgsProperty('qsp_low', 'r', 'Lower reactive-power bound in MVAr', py_name='qsp_low', optional=True),
        DgsProperty('qsp_up', 'r', 'Upper reactive-power bound in MVAr', py_name='qsp_up', optional=True),
        DgsProperty('i_cont', 'i', 'Continuous rather than discrete tap adjustment', py_name='i_cont', optional=True),
        DgsProperty('i_rem', 'i', 'Use remote controlled node', py_name='i_rem', optional=True),
        DgsProperty('p_rem', 'p', 'Remote controlled terminal', py_name='p_rem', optional=True),
        DgsProperty('p_cub', 'p', 'Controlled branch cubicle', py_name='p_cub', optional=True),
        DgsProperty('uset_mode', 'i', 'Voltage setpoint source: local or bus target', py_name='uset_mode', optional=True),
        DgsProperty('iMeasLoc', 'i', 'Tap controller measurement location', py_name='iMeasLoc', optional=True),
        DgsProperty('nntap2', 'i', 'Second tap changer position', py_name='nntap2', optional=True),
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypTr2', py_name='typ_id'),
        DgsProperty('pRating', 'p', 'Thermal rating table', py_name='pRating', optional=True),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('nntap', 'i', 'Tap Changer 1: Tap Position', py_name='nntap'),
        DgsProperty('sernum', 'a:20', 'Serial Number (a:20)', py_name='sernum'),
        DgsProperty('constr', 'i', 'Year of Construction', py_name='constr'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('cgnd_h', 'i', 'Internal Grounding Impedance, HV Side: Star Point:Connected:Not connected',
                    py_name='cgnd_h'),
        DgsProperty('cgnd_l', 'i', 'Internal Grounding Impedance, LV Side: Star Point:Connected:Not connected',
                    py_name='cgnd_l'),
        DgsProperty('i_auto', 'i', 'Auto Transformer', py_name='i_auto'),
        DgsProperty('ntrcn', 'i', 'Controller, Tap Changer 1: Automatic Tap Changing', py_name='ntrcn'),
        DgsProperty('ratfac', 'r', 'Rating Factor', py_name='ratfac'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('ntnum', 'i', 'Number of Parallel Transformers', py_name='ntnum'),
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),
        DgsProperty('usp_low', 'r', 'Lower Voltage Band in p.u.', py_name='usp_low'),
        DgsProperty('usp_up', 'r', 'Upper Voltage Band in p.u.', py_name='usp_up'),
        DgsProperty('t2ldc', 'i', 'Line Drop Compensation Enabled', py_name='t2ldc'),
        DgsProperty('mTaps_SIZEROW', 'i', 'Number of Stored Tap Table Rows', py_name='mTaps_SIZEROW'),
        DgsProperty('mTaps_SIZECOL', 'i', 'Number of Stored Tap Table Columns', py_name='mTaps_SIZECOL'),
        DgsProperty('i_eahv', 'i', 'HV-side, phase 2 internally grounded.', py_name='i_eahv'),
        DgsProperty('i_ealv', 'i', 'LV-side, phase 2 internally grounded.', py_name='i_ealv'),
        DgsProperty('c:nntap', 'i', 'Optional tap position solved by the exported load flow', py_name='c_nntap',
                    optional=True),
    ]

    def __init__(self) -> None:
        # Retain optional native controller selectors even before dynamic binding.
        self.iIntTapCtrl: int = 0
        self.Tctrl: float = 0.5
        self.Kqctrl: float = 0.1
        self.Kpctrl: float = 0.1
        self.imldc: str = "V"
        self.psetp: float = 0.0
        self.psp_low: float = 0.0
        self.psp_up: float = 0.0
        self.qsetp: float = 0.0
        self.qsp_low: float = 0.0
        self.qsp_up: float = 0.0
        self.i_cont: int = 0
        self.i_rem: int = 0
        self.p_rem: str = ""
        self.p_cub: str = ""
        self.uset_mode: int = 0
        self.iMeasLoc: int = 0
        self.nntap2: int = 0
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.pRating: str = ""
        self.outserv: int = 0
        self.c_nntap: int | None = None
        self.nntap: int = 0
        self.sernum: str = ""
        self.constr: int = 0
        self.chr_name: str = ""
        self.cgnd_h: int = 0
        self.cgnd_l: int = 0
        self.i_auto: int = 0
        self.ntrcn: int = 0
        self.ratfac: float = 1.0
        self.for_name: str = ""
        self.ntnum: int = 1
        self.usetp: float = 0.0
        self.usp_low: float = 0.0
        self.usp_up: float = 0.0
        self.t2ldc: int = 0
        self.mTaps_SIZEROW: int = 0
        self.mTaps_SIZECOL: int = 0
        self.i_eahv: int = 0
        self.i_ealv: int = 0


class ElmTr3(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "outserv",
        "nt3nm",
        "n3tap_h",
        "n3tap_m",
        "n3tap_l",
        "chr_name",
        "for_name",
        "i_auto_hl",
        "ictrlside",
        "ntrcn",
        "t3ldc",
        "usetp",
        "usp_low",
        "usp_up",
        "mTaps_SIZEROW",
        "mTaps_SIZECOL",
        "mTaps_0_0",
        "mTaps_0_1",
        "mTaps_0_2",
        "mTaps_0_3",
        "mTaps_0_4",
        "mTaps_0_5",
        "mTaps_0_6",
        "mTaps_0_7",
        "mTaps_1_0",
        "mTaps_1_1",
        "mTaps_1_2",
        "mTaps_1_3",
        "mTaps_1_4",
        "mTaps_1_5",
        "mTaps_1_6",
        "mTaps_1_7",
        "mTaps_2_0",
        "mTaps_2_1",
        "mTaps_2_2",
        "mTaps_2_3",
        "mTaps_2_4",
        "mTaps_2_5",
        "mTaps_2_6",
        "mTaps_2_7",
        "iMeasTap",
    )
    element_type = 'ElmTr3'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypTr3', py_name='typ_id'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('nt3nm', 'i', 'Number of Parallel Transformers', py_name='nt3nm'),
        DgsProperty('n3tap_h', 'i', 'Tap Position at HV Side', py_name='n3tap_h'),
        DgsProperty('n3tap_m', 'i', 'Tap Position at MV Side', py_name='n3tap_m'),
        DgsProperty('n3tap_l', 'i', 'Tap Position at LV Side', py_name='n3tap_l'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('i_auto_hl', 'i', 'Autotransformer Flag for HV-LV Coupling', py_name='i_auto_hl'),
        DgsProperty('ictrlside', 'i', 'Controlled Side for Automatic Tap Changing', py_name='ictrlside'),
        DgsProperty('ntrcn', 'i', 'Automatic Tap Changing Enabled', py_name='ntrcn'),
        DgsProperty('t3ldc', 'i', 'Line Drop Compensation Enabled', py_name='t3ldc'),
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),
        DgsProperty('usp_low', 'r', 'Lower Voltage Band in p.u.', py_name='usp_low'),
        DgsProperty('usp_up', 'r', 'Upper Voltage Band in p.u.', py_name='usp_up'),
        DgsProperty('mTaps:SIZEROW', 'i', 'Number of Stored Tap Table Rows', py_name='mTaps_SIZEROW'),
        DgsProperty('mTaps:SIZECOL', 'i', 'Number of Stored Tap Table Columns', py_name='mTaps_SIZECOL'),
        DgsProperty('mTaps:0:0', 'r', 'Tap Table Entry Row 0 Column 0', py_name='mTaps_0_0'),
        DgsProperty('mTaps:0:1', 'r', 'Tap Table Entry Row 0 Column 1', py_name='mTaps_0_1'),
        DgsProperty('mTaps:0:2', 'r', 'Tap Table Entry Row 0 Column 2', py_name='mTaps_0_2'),
        DgsProperty('mTaps:0:3', 'r', 'Tap Table Entry Row 0 Column 3', py_name='mTaps_0_3'),
        DgsProperty('mTaps:0:4', 'r', 'Tap Table Entry Row 0 Column 4', py_name='mTaps_0_4'),
        DgsProperty('mTaps:0:5', 'r', 'Tap Table Entry Row 0 Column 5', py_name='mTaps_0_5'),
        DgsProperty('mTaps:0:6', 'r', 'Tap Table Entry Row 0 Column 6', py_name='mTaps_0_6'),
        DgsProperty('mTaps:0:7', 'r', 'Tap Table Entry Row 0 Column 7', py_name='mTaps_0_7'),
        DgsProperty('mTaps:1:0', 'r', 'Tap Table Entry Row 1 Column 0', py_name='mTaps_1_0'),
        DgsProperty('mTaps:1:1', 'r', 'Tap Table Entry Row 1 Column 1', py_name='mTaps_1_1'),
        DgsProperty('mTaps:1:2', 'r', 'Tap Table Entry Row 1 Column 2', py_name='mTaps_1_2'),
        DgsProperty('mTaps:1:3', 'r', 'Tap Table Entry Row 1 Column 3', py_name='mTaps_1_3'),
        DgsProperty('mTaps:1:4', 'r', 'Tap Table Entry Row 1 Column 4', py_name='mTaps_1_4'),
        DgsProperty('mTaps:1:5', 'r', 'Tap Table Entry Row 1 Column 5', py_name='mTaps_1_5'),
        DgsProperty('mTaps:1:6', 'r', 'Tap Table Entry Row 1 Column 6', py_name='mTaps_1_6'),
        DgsProperty('mTaps:1:7', 'r', 'Tap Table Entry Row 1 Column 7', py_name='mTaps_1_7'),
        DgsProperty('mTaps:2:0', 'r', 'Tap Table Entry Row 2 Column 0', py_name='mTaps_2_0'),
        DgsProperty('mTaps:2:1', 'r', 'Tap Table Entry Row 2 Column 1', py_name='mTaps_2_1'),
        DgsProperty('mTaps:2:2', 'r', 'Tap Table Entry Row 2 Column 2', py_name='mTaps_2_2'),
        DgsProperty('mTaps:2:3', 'r', 'Tap Table Entry Row 2 Column 3', py_name='mTaps_2_3'),
        DgsProperty('mTaps:2:4', 'r', 'Tap Table Entry Row 2 Column 4', py_name='mTaps_2_4'),
        DgsProperty('mTaps:2:5', 'r', 'Tap Table Entry Row 2 Column 5', py_name='mTaps_2_5'),
        DgsProperty('mTaps:2:6', 'r', 'Tap Table Entry Row 2 Column 6', py_name='mTaps_2_6'),
        DgsProperty('mTaps:2:7', 'r', 'Tap Table Entry Row 2 Column 7', py_name='mTaps_2_7'),
        DgsProperty('iMeasTap', 'i', 'Tap Position Used for Measurement', py_name='iMeasTap'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.outserv: int = 0
        self.nt3nm: int = 0
        self.n3tap_h: int = 0
        self.n3tap_m: int = 0
        self.n3tap_l: int = 0
        self.chr_name: str = ""
        self.for_name: str = ""
        self.i_auto_hl: int = 0
        self.ictrlside: int = 0
        self.ntrcn: int = 0
        self.t3ldc: int = 0
        self.usetp: float = 0.0
        self.usp_low: float = 0.0
        self.usp_up: float = 0.0
        self.mTaps_SIZEROW: int = 0
        self.mTaps_SIZECOL: int = 0
        self.mTaps_0_0: float = 0.0
        self.mTaps_0_1: float = 0.0
        self.mTaps_0_2: float = 0.0
        self.mTaps_0_3: float = 0.0
        self.mTaps_0_4: float = 0.0
        self.mTaps_0_5: float = 0.0
        self.mTaps_0_6: float = 0.0
        self.mTaps_0_7: float = 0.0
        self.mTaps_1_0: float = 0.0
        self.mTaps_1_1: float = 0.0
        self.mTaps_1_2: float = 0.0
        self.mTaps_1_3: float = 0.0
        self.mTaps_1_4: float = 0.0
        self.mTaps_1_5: float = 0.0
        self.mTaps_1_6: float = 0.0
        self.mTaps_1_7: float = 0.0
        self.mTaps_2_0: float = 0.0
        self.mTaps_2_1: float = 0.0
        self.mTaps_2_2: float = 0.0
        self.mTaps_2_3: float = 0.0
        self.mTaps_2_4: float = 0.0
        self.mTaps_2_5: float = 0.0
        self.mTaps_2_6: float = 0.0
        self.mTaps_2_7: float = 0.0
        self.iMeasTap: int = 0


class ElmTr4(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "typ_id",
        "outserv",
        "nt4nm",
        "ictrlside",
        "ntrcn",
        "usetp",
        "usp_low",
        "usp_up",
        "chr_name",
        "for_name",
        "Inom_l3",
        "Inom_l2",
        "Inom_l1",
        "Inom_h0",
        "Snom_l3",
        "Snom_l2",
        "Snom_l1",
        "Snom_h0",
        "Snom_l3_a",
        "Snom_l2_a",
        "Snom_l1_a",
        "Snom_h0_a",
        "xSbasepu_lv3",
        "xSbasepu_lv2",
        "xSbasepu_lv1",
        "xSbasepu_hv0",
        "rSbasepu_lv3",
        "rSbasepu_lv2",
        "rSbasepu_lv1",
        "rSbasepu_hv0",
        "xSbasepu_l2l3",
        "xSbasepu_l1l3",
        "xSbasepu_l1l2",
        "xSbasepu_h0l3",
        "xSbasepu_h0l2",
        "xSbasepu_h0l1",
        "rSbasepu_l2l3",
        "rSbasepu_l1l3",
        "rSbasepu_l1l2",
        "rSbasepu_h0l3",
        "rSbasepu_h0l2",
        "rSbasepu_h0l1",
        "x0Sbasepu_lv3",
        "x0Sbasepu_lv2",
        "x0Sbasepu_lv1",
        "x0Sbasepu_hv0",
        "r0Sbasepu_lv3",
        "r0Sbasepu_lv2",
        "r0Sbasepu_lv1",
        "r0Sbasepu_hv0",
        "bSbasepu",
        "pT_lv3",
        "pT_lv2",
        "pT_lv1",
        "pT_hv0",
        "i_tapini_lv3",
        "i_tapini_lv2",
        "i_tapini_lv1",
        "i_tapini_hv0",
        "ntap_h0",
        "ntap_l1",
        "ntap_l2",
        "ntap_l3",
        "busl3",
        "busl2",
        "busl1",
        "bush0",
        "cpSubstat",
        "cpArea",
        "cpZone",
        "cpGrid",
        "GPSlon",
        "GPSlat",
        "maxload",
        "ratfac_l3",
        "ratfac_l2",
        "ratfac_l1",
        "ratfac_h0",
        "desc_0",
        "desc_1",
        "desc_2",
        "desc_3",
        "commissionDate",
        "sernum",
        "dat_src",
    )
    element_type = 'ElmTr4'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation flag', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'Type in TypTr4', py_name='typ_id'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('nt4nm', 'i', 'Number of parallel transformers', py_name='nt4nm'),

        DgsProperty('ictrlside', 'i', 'Controlled Side', py_name='ictrlside'),
        DgsProperty('ntrcn', 'i', 'Control Node Number', py_name='ntrcn'),
        DgsProperty('usetp', 'r', 'Voltage Setpoint in p.u.', py_name='usetp'),
        DgsProperty('usp_low', 'r', 'Lower Voltage Setpoint Limit in p.u.', py_name='usp_low'),
        DgsProperty('usp_up', 'r', 'Upper Voltage Setpoint Limit in p.u.', py_name='usp_up'),
        DgsProperty('chr_name', 'a:40', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),

        DgsProperty('Inom_l3', 'r', 'Nominal Current LV3 in kA', py_name='Inom_l3'),
        DgsProperty('Inom_l2', 'r', 'Nominal Current LV2 in kA', py_name='Inom_l2'),
        DgsProperty('Inom_l1', 'r', 'Nominal Current LV1 in kA', py_name='Inom_l1'),
        DgsProperty('Inom_h0', 'r', 'Nominal Current HV in kA', py_name='Inom_h0'),

        DgsProperty('Snom_l3', 'r', 'Nominal Power LV3 in MVA', py_name='Snom_l3'),
        DgsProperty('Snom_l2', 'r', 'Nominal Power LV2 in MVA', py_name='Snom_l2'),
        DgsProperty('Snom_l1', 'r', 'Nominal Power LV1 in MVA', py_name='Snom_l1'),
        DgsProperty('Snom_h0', 'r', 'Nominal Power HV in MVA', py_name='Snom_h0'),

        DgsProperty('Snom_l3_a', 'r', 'Actual Nominal Power LV3 in MVA', py_name='Snom_l3_a'),
        DgsProperty('Snom_l2_a', 'r', 'Actual Nominal Power LV2 in MVA', py_name='Snom_l2_a'),
        DgsProperty('Snom_l1_a', 'r', 'Actual Nominal Power LV1 in MVA', py_name='Snom_l1_a'),
        DgsProperty('Snom_h0_a', 'r', 'Actual Nominal Power HV in MVA', py_name='Snom_h0_a'),

        DgsProperty('xSbasepu_lv3', 'r', 'Positive Sequence Reactance LV3 in p.u.', py_name='xSbasepu_lv3'),
        DgsProperty('xSbasepu_lv2', 'r', 'Positive Sequence Reactance LV2 in p.u.', py_name='xSbasepu_lv2'),
        DgsProperty('xSbasepu_lv1', 'r', 'Positive Sequence Reactance LV1 in p.u.', py_name='xSbasepu_lv1'),
        DgsProperty('xSbasepu_hv0', 'r', 'Positive Sequence Reactance HV in p.u.', py_name='xSbasepu_hv0'),

        DgsProperty('rSbasepu_lv3', 'r', 'Positive Sequence Resistance LV3 in p.u.', py_name='rSbasepu_lv3'),
        DgsProperty('rSbasepu_lv2', 'r', 'Positive Sequence Resistance LV2 in p.u.', py_name='rSbasepu_lv2'),
        DgsProperty('rSbasepu_lv1', 'r', 'Positive Sequence Resistance LV1 in p.u.', py_name='rSbasepu_lv1'),
        DgsProperty('rSbasepu_hv0', 'r', 'Positive Sequence Resistance HV in p.u.', py_name='rSbasepu_hv0'),

        DgsProperty('xSbasepu_l2l3', 'r', 'Positive Sequence Reactance LV2-LV3 in p.u.', py_name='xSbasepu_l2l3'),
        DgsProperty('xSbasepu_l1l3', 'r', 'Positive Sequence Reactance LV1-LV3 in p.u.', py_name='xSbasepu_l1l3'),
        DgsProperty('xSbasepu_l1l2', 'r', 'Positive Sequence Reactance LV1-LV2 in p.u.', py_name='xSbasepu_l1l2'),
        DgsProperty('xSbasepu_h0l3', 'r', 'Positive Sequence Reactance HV-LV3 in p.u.', py_name='xSbasepu_h0l3'),
        DgsProperty('xSbasepu_h0l2', 'r', 'Positive Sequence Reactance HV-LV2 in p.u.', py_name='xSbasepu_h0l2'),
        DgsProperty('xSbasepu_h0l1', 'r', 'Positive Sequence Reactance HV-LV1 in p.u.', py_name='xSbasepu_h0l1'),

        DgsProperty('rSbasepu_l2l3', 'r', 'Positive Sequence Resistance LV2-LV3 in p.u.', py_name='rSbasepu_l2l3'),
        DgsProperty('rSbasepu_l1l3', 'r', 'Positive Sequence Resistance LV1-LV3 in p.u.', py_name='rSbasepu_l1l3'),
        DgsProperty('rSbasepu_l1l2', 'r', 'Positive Sequence Resistance LV1-LV2 in p.u.', py_name='rSbasepu_l1l2'),
        DgsProperty('rSbasepu_h0l3', 'r', 'Positive Sequence Resistance HV-LV3 in p.u.', py_name='rSbasepu_h0l3'),
        DgsProperty('rSbasepu_h0l2', 'r', 'Positive Sequence Resistance HV-LV2 in p.u.', py_name='rSbasepu_h0l2'),
        DgsProperty('rSbasepu_h0l1', 'r', 'Positive Sequence Resistance HV-LV1 in p.u.', py_name='rSbasepu_h0l1'),

        DgsProperty('x0Sbasepu_lv3', 'r', 'Zero Sequence Reactance LV3 in p.u.', py_name='x0Sbasepu_lv3'),
        DgsProperty('x0Sbasepu_lv2', 'r', 'Zero Sequence Reactance LV2 in p.u.', py_name='x0Sbasepu_lv2'),
        DgsProperty('x0Sbasepu_lv1', 'r', 'Zero Sequence Reactance LV1 in p.u.', py_name='x0Sbasepu_lv1'),
        DgsProperty('x0Sbasepu_hv0', 'r', 'Zero Sequence Reactance HV in p.u.', py_name='x0Sbasepu_hv0'),

        DgsProperty('r0Sbasepu_lv3', 'r', 'Zero Sequence Resistance LV3 in p.u.', py_name='r0Sbasepu_lv3'),
        DgsProperty('r0Sbasepu_lv2', 'r', 'Zero Sequence Resistance LV2 in p.u.', py_name='r0Sbasepu_lv2'),
        DgsProperty('r0Sbasepu_lv1', 'r', 'Zero Sequence Resistance LV1 in p.u.', py_name='r0Sbasepu_lv1'),
        DgsProperty('r0Sbasepu_hv0', 'r', 'Zero Sequence Resistance HV in p.u.', py_name='r0Sbasepu_hv0'),

        DgsProperty('bSbasepu', 'r', 'Magnetizing Susceptance in p.u.', py_name='bSbasepu'),

        DgsProperty('pT_lv3', 'a', 'Tap Position LV3', py_name='pT_lv3'),
        DgsProperty('pT_lv2', 'a', 'Tap Position LV2', py_name='pT_lv2'),
        DgsProperty('pT_lv1', 'a', 'Tap Position LV1', py_name='pT_lv1'),
        DgsProperty('pT_hv0', 'a', 'Tap Position HV', py_name='pT_hv0'),

        DgsProperty('ntap_h0', 'i', 'Tap position HV', py_name='ntap_h0'),
        DgsProperty('ntap_l1', 'i', 'Tap position LV1', py_name='ntap_l1'),
        DgsProperty('ntap_l2', 'i', 'Tap position LV2', py_name='ntap_l2'),
        DgsProperty('ntap_l3', 'i', 'Tap position LV3', py_name='ntap_l3'),

        DgsProperty('i_tapini_lv3', 'i', 'Initial Tap Position LV3', py_name='i_tapini_lv3'),
        DgsProperty('i_tapini_lv2', 'i', 'Initial Tap Position LV2', py_name='i_tapini_lv2'),
        DgsProperty('i_tapini_lv1', 'i', 'Initial Tap Position LV1', py_name='i_tapini_lv1'),
        DgsProperty('i_tapini_hv0', 'i', 'Initial Tap Position HV', py_name='i_tapini_hv0'),

        DgsProperty('busl3', 'p', 'LV3 Terminal in ElmTerm', py_name='busl3'),
        DgsProperty('busl2', 'p', 'LV2 Terminal in ElmTerm', py_name='busl2'),
        DgsProperty('busl1', 'p', 'LV1 Terminal in ElmTerm', py_name='busl1'),
        DgsProperty('bush0', 'p', 'HV Terminal in ElmTerm', py_name='bush0'),

        DgsProperty('cpSubstat', 'p', 'Substation in ElmSubstat', py_name='cpSubstat'),
        DgsProperty('cpArea', 'p', 'Area in ElmArea', py_name='cpArea'),
        DgsProperty('cpZone', 'p', 'Zone in ElmZone', py_name='cpZone'),
        DgsProperty('cpGrid', 'p', 'Grid Reference', py_name='cpGrid'),

        DgsProperty('GPSlon', 'r', 'Longitude / Easting in deg', py_name='GPSlon'),
        DgsProperty('GPSlat', 'r', 'Latitude / Northing in deg', py_name='GPSlat'),

        DgsProperty('maxload', 'r', 'Maximum Loading in percent', py_name='maxload'),
        DgsProperty('ratfac_l3', 'r', 'Rating Factor LV3', py_name='ratfac_l3'),
        DgsProperty('ratfac_l2', 'r', 'Rating Factor LV2', py_name='ratfac_l2'),
        DgsProperty('ratfac_l1', 'r', 'Rating Factor LV1', py_name='ratfac_l1'),
        DgsProperty('ratfac_h0', 'r', 'Rating Factor HV', py_name='ratfac_h0'),

        DgsProperty('desc:0', 'a', 'Description Line 0', py_name='desc_0'),
        DgsProperty('desc:1', 'a', 'Description Line 1', py_name='desc_1'),
        DgsProperty('desc:2', 'a', 'Description Line 2', py_name='desc_2'),
        DgsProperty('desc:3', 'a', 'Description Line 3', py_name='desc_3'),

        DgsProperty('commissionDate', 'a:21', 'Commissioning Date', py_name='commissionDate'),
        DgsProperty('sernum', 'a:40', 'Serial Number', py_name='sernum'),
        DgsProperty('dat_src', 'a:6', 'Data Source', py_name='dat_src'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.outserv: int = 0
        self.nt4nm: int = 1

        self.ictrlside: int = 0
        self.ntrcn: int = 0
        self.usetp: float = 0.0
        self.usp_low: float = 0.0
        self.usp_up: float = 0.0
        self.chr_name: str = ""
        self.for_name: str = ""

        self.Inom_l3: float = 0.0
        self.Inom_l2: float = 0.0
        self.Inom_l1: float = 0.0
        self.Inom_h0: float = 0.0

        self.Snom_l3: float = 0.0
        self.Snom_l2: float = 0.0
        self.Snom_l1: float = 0.0
        self.Snom_h0: float = 0.0

        self.Snom_l3_a: float = 0.0
        self.Snom_l2_a: float = 0.0
        self.Snom_l1_a: float = 0.0
        self.Snom_h0_a: float = 0.0

        self.xSbasepu_lv3: float = 0.0
        self.xSbasepu_lv2: float = 0.0
        self.xSbasepu_lv1: float = 0.0
        self.xSbasepu_hv0: float = 0.0

        self.rSbasepu_lv3: float = 0.0
        self.rSbasepu_lv2: float = 0.0
        self.rSbasepu_lv1: float = 0.0
        self.rSbasepu_hv0: float = 0.0

        self.xSbasepu_l2l3: float = 0.0
        self.xSbasepu_l1l3: float = 0.0
        self.xSbasepu_l1l2: float = 0.0
        self.xSbasepu_h0l3: float = 0.0
        self.xSbasepu_h0l2: float = 0.0
        self.xSbasepu_h0l1: float = 0.0

        self.rSbasepu_l2l3: float = 0.0
        self.rSbasepu_l1l3: float = 0.0
        self.rSbasepu_l1l2: float = 0.0
        self.rSbasepu_h0l3: float = 0.0
        self.rSbasepu_h0l2: float = 0.0
        self.rSbasepu_h0l1: float = 0.0

        self.x0Sbasepu_lv3: float = 0.0
        self.x0Sbasepu_lv2: float = 0.0
        self.x0Sbasepu_lv1: float = 0.0
        self.x0Sbasepu_hv0: float = 0.0

        self.r0Sbasepu_lv3: float = 0.0
        self.r0Sbasepu_lv2: float = 0.0
        self.r0Sbasepu_lv1: float = 0.0
        self.r0Sbasepu_hv0: float = 0.0

        self.bSbasepu: float = 0.0

        self.pT_lv3: str = ""
        self.pT_lv2: str = ""
        self.pT_lv1: str = ""
        self.pT_hv0: str = ""

        self.i_tapini_lv3: int = 0
        self.i_tapini_lv2: int = 0
        self.i_tapini_lv1: int = 0
        self.i_tapini_hv0: int = 0

        self.ntap_h0: int = 0
        self.ntap_l1: int = 0
        self.ntap_l2: int = 0
        self.ntap_l3: int = 0

        self.busl3: str = ""
        self.busl2: str = ""
        self.busl1: str = ""
        self.bush0: str = ""

        self.cpSubstat: str = ""
        self.cpArea: str = ""
        self.cpZone: str = ""
        self.cpGrid: str = ""

        self.GPSlon: float = 0.0
        self.GPSlat: float = 0.0

        self.maxload: float = 0.0
        self.ratfac_l3: float = 0.0
        self.ratfac_l2: float = 0.0
        self.ratfac_l1: float = 0.0
        self.ratfac_h0: float = 0.0

        self.desc_0: str = ""
        self.desc_1: str = ""
        self.desc_2: str = ""
        self.desc_3: str = ""

        self.commissionDate: str = ""
        self.sernum: str = ""
        self.dat_src: str = ""


class ElmXnet(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "outserv",
        "snss",
        "rntxn",
        "z2tz1",
        "snssmin",
        "rntxnmin",
        "z2tz1min",
        "chr_name",
        "bustp",
        "pgini",
        "qgini",
        "phiini",
        "usetp",
        "cgnd",
        "iintgnd",
        "ikssmin",
        "r0tx0",
        "r0tx0min",
        "cmax",
        "xd",
        "xq",
    )
    element_type = 'ElmXnet'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('outserv', 'i', 'Out of Service', py_name='outserv'),
        DgsProperty('snss', 'r', 'Maximum Short-Circuit Power in MVA', py_name='snss'),
        DgsProperty('rntxn', 'r', 'R/X Ratio for Maximum Short-Circuit Power', py_name='rntxn'),
        DgsProperty('z2tz1', 'r', 'Ratio Z2 / Z1', py_name='z2tz1'),
        DgsProperty('snssmin', 'r', 'Minimum Short-Circuit Power in MVA', py_name='snssmin'),
        DgsProperty('rntxnmin', 'r', 'R/X Ratio for Minimum Short-Circuit Power', py_name='rntxnmin'),
        DgsProperty('z2tz1min', 'r', 'Minimum Ratio Z2 / Z1', py_name='z2tz1min'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('bustp', 'a:2', 'Bus Type: SL:PV:PQ', py_name='bustp'),
        DgsProperty('pgini', 'r', 'Active Power Setpoint in MW', py_name='pgini'),
        DgsProperty('qgini', 'r', 'Reactive Power Setpoint in MVAr', py_name='qgini'),
        DgsProperty('phiini', 'r', 'Voltage Angle Setpoint in deg', py_name='phiini'),
        DgsProperty('usetp', 'r', 'Voltage Magnitude Setpoint in p.u.', py_name='usetp'),
        DgsProperty('cgnd', 'i', 'Neutral Grounded: Connected:Not connected', py_name='cgnd'),
        DgsProperty('iintgnd', 'i', 'Internal Grounding Impedance Enabled', py_name='iintgnd'),
        DgsProperty('ikssmin', 'r', 'Minimum Initial Symmetrical Short-Circuit Current in kA', py_name='ikssmin'),
        DgsProperty('r0tx0', 'r', 'Ratio R0 / X0', py_name='r0tx0'),
        DgsProperty('r0tx0min', 'r', 'Minimum Ratio R0 / X0', py_name='r0tx0min'),
        DgsProperty('cmax', 'r', 'Maximum voltage factor', py_name='cmax'),
        DgsProperty('xd', 'r', 'd synchronous reactance', py_name='xd'),
        DgsProperty('xq', 'r', 'q synchronous reactance', py_name='xq'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.outserv: int = 0
        self.snss: float = 0.0
        self.rntxn: float = 0.0
        self.z2tz1: float = 0.0
        self.snssmin: float = 0.0
        self.rntxnmin: float = 0.0
        self.z2tz1min: float = 0.0
        self.chr_name: str = ""
        self.bustp: str = ""
        self.pgini: float = 0.0
        self.qgini: float = 0.0
        self.phiini: float = 0.0
        self.usetp: float = 0.0
        self.cgnd: int = 0
        self.iintgnd: int = 0
        self.ikssmin: float = 0.0
        self.r0tx0: float = 0.0
        self.r0tx0min: float = 0.0
        self.cmax: float = 1.0
        self.xd: float = 0.2
        self.xq: float = 0.2


class ElmZone(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "for_name",
        "fold_id",
        "icolor",
        "curscale",
    )
    element_type = 'ElmZone'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('icolor', 'i', 'DGS field icolor (i)', py_name='icolor'),
        DgsProperty('curscale', 'r', 'DGS field curscale (r)', py_name='curscale'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.for_name: str = ""
        self.fold_id: str = ""
        self.icolor: int = 0
        self.curscale: float = 0.0


class ElmBoundary(DGSElement):
    """PowerFactory network boundary."""

    __slots__ = ("ID", "loc_name", "fold_id", "for_name", "chr_name", "outserv", "icolor", "iSwitchStates", "iNeutral", "iInterChg")
    element_type = "ElmBoundary"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("icolor", "i", "Colour", py_name="icolor"),
        DgsProperty("iSwitchStates", "i", "Switch states option", py_name="iSwitchStates"),
        DgsProperty("iNeutral", "i", "Neutral option", py_name="iNeutral"),
        DgsProperty("iInterChg", "i", "Interchange option", py_name="iInterChg"),
    ]

    def __init__(self) -> None:
        """Initialize boundary fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.for_name: str = ""
        self.chr_name: str = ""
        self.outserv: int = 0
        self.icolor: int = 0
        self.iSwitchStates: int = 0
        self.iNeutral: int = 0
        self.iInterChg: int = 0


class ElmRelay(DGSElement):
    """PowerFactory protection relay."""

    __slots__ = ("ID", "loc_name", "fold_id", "for_name", "chr_name", "outserv", "dev_no", "actset",
                 "application", "ctprim", "ctsec", "vtprim", "vtsec", "typ_id")
    element_type = "ElmRelay"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("dev_no", "i", "Device number", py_name="dev_no"),
        DgsProperty("actset", "i", "Active settings", py_name="actset"),
        DgsProperty("application", "i", "Application", py_name="application"),
        DgsProperty("ctprim", "r", "Current transformer primary", py_name="ctprim"),
        DgsProperty("ctsec", "r", "Current transformer secondary", py_name="ctsec"),
        DgsProperty("vtprim", "r", "Voltage transformer primary", py_name="vtprim"),
        DgsProperty("vtsec", "r", "Voltage transformer secondary", py_name="vtsec"),
        DgsProperty("typ_id", "p", "Relay type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize relay fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.for_name: str = ""
        self.chr_name: str = ""
        self.outserv: int = 0
        self.dev_no: int = 0
        self.actset: int = 0
        self.application: int = 0
        self.ctprim: float = 0.0
        self.ctsec: float = 0.0
        self.vtprim: float = 0.0
        self.vtsec: float = 0.0
        self.typ_id: str = ""


class ElmOwner(DGSElement):
    """PowerFactory equipment owner."""

    __slots__ = ("ID", "loc_name", "fold_id", "for_name", "chr_name", "icolor")
    element_type = "ElmOwner"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("icolor", "i", "Colour", py_name="icolor"),
    ]

    def __init__(self) -> None:
        """Initialize the owner fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.for_name: str = ""
        self.chr_name: str = ""
        self.icolor: int = 0


class ElmNec(DGSElement):
    """PowerFactory neutral earthing connection."""

    __slots__ = ("ID", "loc_name", "fold_id", "for_name", "chr_name", "outserv", "iintgnd", "ignd",
                 "Unom", "Curn", "Ithlim", "Tkr", "R0", "X0", "Re", "Xe", "bus1", "bus1n")
    element_type = "ElmNec"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("iintgnd", "i", "Internal grounding", py_name="iintgnd"),
        DgsProperty("ignd", "i", "Grounding option", py_name="ignd"),
        DgsProperty("Unom", "r", "Nominal voltage", py_name="Unom"),
        DgsProperty("Curn", "r", "Nominal current", py_name="Curn"),
        DgsProperty("Ithlim", "r", "Thermal current limit", py_name="Ithlim"),
        DgsProperty("Tkr", "r", "Thermal time", py_name="Tkr"),
        DgsProperty("R0", "r", "Zero-sequence resistance", py_name="R0"),
        DgsProperty("X0", "r", "Zero-sequence reactance", py_name="X0"),
        DgsProperty("Re", "r", "Earthing resistance", py_name="Re"),
        DgsProperty("Xe", "r", "Earthing reactance", py_name="Xe"),
        DgsProperty("bus1", "p", "Terminal", py_name="bus1"),
        DgsProperty("bus1n", "p", "Neutral terminal", py_name="bus1n"),
    ]

    def __init__(self) -> None:
        """Initialize the neutral earthing fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.for_name: str = ""
        self.chr_name: str = ""
        self.outserv: int = 0
        self.iintgnd: int = 0
        self.ignd: int = 0
        self.Unom: float = 0.0
        self.Curn: float = 0.0
        self.Ithlim: float = 0.0
        self.Tkr: float = 0.0
        self.R0: float = 0.0
        self.X0: float = 0.0
        self.Re: float = 0.0
        self.Xe: float = 0.0
        self.bus1: str = ""
        self.bus1n: str = ""


class ElmArea(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "icolor",
        "for_name",
    )
    element_type = 'ElmArea'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field FID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS field OP (a:1)', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'DGS field loc_name (a:80)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('icolor', 'i', 'DGS field icolor (i)', py_name='icolor'),
        DgsProperty('for_name', 'a:100', 'DGS field for_name (a:100)', py_name='for_name'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.icolor: int = 0
        self.for_name: str = ""


class General(DGSElement):
    __slots__ = (
        "ID",
        "Descr",
        "Val",
    )
    element_type = 'General'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('Descr', 'a:40', 'DGS field Descr (a:40)', py_name='Descr'),
        DgsProperty('Val', 'a:40', 'DGS field Val (a:40)', py_name='Val'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.Descr: str = ""
        self.Val: str = ""


DSL_ARRAY_PREFIXES: tuple[str, ...] = ("array_", "oarray_", "matrix_", "omatrix_")


class DgsDslInterface:
    """Parameter contract of one DSL Model Type, built from its declared lists only.

    PowerFactory 2025 User Manual, Chapter 30:
    - a DSL Model lists its parameters as the Block Reference parameters, the Additional Parameters, the lower
      limitation and the upper limitation parameters, in that order (section 30.6.1.2, pages 797-798);
    - a Block Reference binds the declared parameters and limitation parameters of its type by position, with the
      same number (section 30.6.1.2, page 799);
    - parameters named array_, oarray_, matrix_ or omatrix_ are characteristics, not scalar values (section 30.3,
      pages 765-766; section 30.4.5, page 775).
    The compiled list (cParams) is kept only to report a recompiled definition; it never decides a binding.
    """

    __slots__ = ("declared_parameters", "additional_parameters", "lower_limit_parameters", "upper_limit_parameters",
                 "compiled_parameters", "problems")

    def __init__(self, declared: List[str], additional: List[str], lower: List[str], upper: List[str],
                 compiled: List[str]) -> None:
        """Store the declared lists and record every inconsistency instead of repairing it.

        :param declared: Declared parameters (DGS sParams), in declaration order.
        :param additional: Additional parameters (DGS sAddParam).
        :param lower: Lower limitation parameters (DGS sLowLimPar).
        :param upper: Upper limitation parameters (DGS sUpLimPar).
        :param compiled: Compiled parameters (DGS cParams), diagnostic only.
        :return: None.
        """
        self.declared_parameters: tuple[str, ...] = tuple(declared)
        self.additional_parameters: tuple[str, ...] = tuple(additional)
        self.lower_limit_parameters: tuple[str, ...] = tuple(lower)
        self.upper_limit_parameters: tuple[str, ...] = tuple(upper)
        self.compiled_parameters: tuple[str, ...] = tuple(compiled)
        problems: List[str] = list()
        label: str
        names: tuple[str, ...]
        for label, names in (("declared", self.declared_parameters), ("additional", self.additional_parameters),
                             ("lower limitation", self.lower_limit_parameters),
                             ("upper limitation", self.upper_limit_parameters)):
            if len(set(names)) != len(names):
                problems.append(f"duplicate {label} parameters {list(names)}")
            else:
                pass
        name: str
        for name in self.lower_limit_parameters + self.upper_limit_parameters:
            if name.startswith(DSL_ARRAY_PREFIXES):
                problems.append(f"limitation parameter {name} is a characteristic")
            elif name in self.declared_parameters:
                # Parameters and Limitation are distinct Block Reference fields (User Manual 2025, page 799).
                problems.append(f"limitation parameter {name} is also a declared parameter")
            else:
                pass
        if len(self.compiled_parameters) > 0 and len(self.declared_parameters) == 0:
            problems.append(f"compiled parameters {list(self.compiled_parameters)} without a declared list")
        else:
            pass
        self.problems: tuple[str, ...] = tuple(problems)

    @property
    def parameters(self) -> tuple[str, ...]:
        """Every parameter name of the type, in the documented DSL Model order, each name once.

        :return: Declared, additional, lower limitation and upper limitation parameters.
        """
        return tuple(dict.fromkeys(self.declared_parameters + self.additional_parameters
                                   + self.lower_limit_parameters + self.upper_limit_parameters))

    @property
    def arrays(self) -> frozenset[str]:
        """Characteristic parameters, resolved by name and never part of a value vector.

        :return: Names with a documented characteristic prefix.
        """
        return frozenset(name for name in self.parameters if name.startswith(DSL_ARRAY_PREFIXES))

    @property
    def scalars(self) -> frozenset[str]:
        """Scalar parameters that an instance of this type must name with a value.

        :return: Every parameter except the characteristics.
        """
        return frozenset(self.parameters) - self.arrays


class BlkDef(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "isMacro",
        "level",
        "outputs",
        "inputs",
        "states",
        "params",
        "declared_params",
        "additional_params",
        "compiled_params",
        "upper_limit_params",
        "lower_limit_params",
        "upper_limit_inputs",
        "lower_limit_inputs",
        "internals",
        "equations_raw",
        "event_source_signature",
        "normalized_events",
        "input_groups",
        "output_groups",
    )
    element_type = 'BlkDef'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the block definition', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the block definition', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the DSL frame or block definition', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the block definition', py_name='fold_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.isMacro: int = 0
        self.level: int = 0

        self.outputs: List[str] = list()
        self.inputs: List[str] = list()
        self.states: List[str] = list()
        # Every parameter name of the type (DgsDslInterface.parameters for a parsed row).
        self.params: List[str] = list()
        # Parsed rows set the declared lists; a definition built in code declares exactly its params.
        self.declared_params: List[str] | None = None
        self.additional_params: List[str] = list()
        self.compiled_params: List[str] = list()
        self.upper_limit_params: List[str] = list()
        self.lower_limit_params: List[str] = list()
        self.upper_limit_inputs: List[str] = list()
        self.lower_limit_inputs: List[str] = list()
        self.internals: List[str] = list()
        self.equations_raw: List[str] = list()
        self.event_source_signature: tuple[str, ...] | None = None
        self.normalized_events: List[DgsEventDeclaration] = list()
        # Retain connector boundaries in addition to the legacy scalar lists.
        self.input_groups: List[str] = list()
        self.output_groups: List[str] = list()

    @staticmethod
    def _split_symbol_field(raw: str | None) -> List[str]:
        if raw is None:
            return list()

        text = raw.strip().strip('"')
        if text == "" or text == "*":
            return list()

        values: List[str] = list()
        token: List[str] = list()

        for ch in text:
            if ch in {',', ';'}:
                item = ''.join(token).strip()
                if item:
                    values.append(item)
                token = list()
            else:
                token.append(ch)

        item = ''.join(token).strip()
        if item:
            values.append(item)

        return values

    @classmethod
    def _append_unique_symbols(cls, target: List[str], raw: str | None) -> None:
        """
        Append parsed symbols to a target list preserving order and uniqueness.

        :param target: Destination symbol list.
        :param raw: Raw DGS symbol field.
        :return: None.
        """
        parsed_values: List[str] = cls._split_symbol_field(raw)
        for value in parsed_values:
            if value not in target:
                target.append(value)
            else:
                pass

    def get_dsl_interface(self) -> DgsDslInterface:
        """Parameter contract of this definition.

        A parsed row carries its declared lists. A definition built in code has no declared list of its own: its
        params, without the limitation parameters, are its declaration.

        :return: Interface built from the declared lists.
        """
        declared: List[str]
        if self.declared_params is None:
            declared = list(name for name in self.params
                            if name not in self.upper_limit_params and name not in self.lower_limit_params)
        else:
            declared = list(self.declared_params)
        return DgsDslInterface(declared, self.additional_params, self.lower_limit_params, self.upper_limit_params,
                               self.compiled_params)

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = _split_dgs_line(line)
        obj = super().parse_line(line, header_map)

        is_macro = _dgs_get(parts, header_map, 'isMacro')
        level = _dgs_get(parts, header_map, 'level')
        obj.isMacro = int(float(is_macro.replace(',', '.'))) if is_macro is not None and is_macro.strip() != '' else 0
        obj.level = int(float(level.replace(',', '.'))) if level is not None and level.strip() != '' else 0

        obj.outputs = cls._split_symbol_field(
            _dgs_symbol_text(parts, header_map, 'cOutput')
            or _dgs_symbol_text(parts, header_map, 'sOutput')
        )
        obj.inputs = cls._split_symbol_field(
            _dgs_symbol_text(parts, header_map, 'cInput')
            or _dgs_symbol_text(parts, header_map, 'sInput')
        )
        raw_inputs: str = (_dgs_symbol_text(parts, header_map, 'cInput')
                           or _dgs_symbol_text(parts, header_map, 'sInput') or '')
        raw_outputs: str = (_dgs_symbol_text(parts, header_map, 'cOutput')
                            or _dgs_symbol_text(parts, header_map, 'sOutput') or '')
        obj.input_groups = [group.strip() for group in raw_inputs.split(',') if group.strip() not in {'', '*'}]
        obj.output_groups = [group.strip() for group in raw_outputs.split(',') if group.strip() not in {'', '*'}]
        obj.states = cls._split_symbol_field(
            _dgs_symbol_text(parts, header_map, 'cStates')
            or _dgs_symbol_text(parts, header_map, 'sStates')
        )
        obj.internals = cls._split_symbol_field(
            _dgs_symbol_text(parts, header_map, 'cIntern')
            or _dgs_symbol_text(parts, header_map, 'sIntern')
        )

        # Parameters come only from the declared lists (DgsDslInterface); cParams is a compilation cache that
        # PowerFactory refreshes when it recompiles a type, kept for diagnostics.
        obj.declared_params = cls._split_symbol_field(_dgs_symbol_text(parts, header_map, 'sParams'))
        obj.additional_params = cls._split_symbol_field(_dgs_symbol_text(parts, header_map, 'sAddParam'))
        obj.compiled_params = cls._split_symbol_field(_dgs_symbol_text(parts, header_map, 'cParams'))
        obj.upper_limit_params = cls._split_symbol_field(_dgs_symbol_text(parts, header_map, 'sUpLimPar'))
        obj.lower_limit_params = cls._split_symbol_field(_dgs_symbol_text(parts, header_map, 'sLowLimPar'))
        cls._append_unique_symbols(obj.upper_limit_inputs, _dgs_symbol_text(parts, header_map, 'sUpLimInp'))
        cls._append_unique_symbols(obj.lower_limit_inputs, _dgs_symbol_text(parts, header_map, 'sLowLimInp'))
        obj.params = list(obj.get_dsl_interface().parameters)

        raw_n_eq = _dgs_get(parts, header_map, 'sAddEquat:SIZEROW')
        n_eq = int(float(raw_n_eq.replace(',', '.'))) if raw_n_eq is not None and raw_n_eq.strip() != '' else 0
        for i in range(n_eq):
            raw_eq = _dgs_get(parts, header_map, f'sAddEquat:{i}')
            raw_eq = raw_eq.strip() if raw_eq is not None else ''
            if raw_eq != '' and raw_eq != '*':
                obj.equations_raw.append(raw_eq)

        return obj


class ElmCabsys(DGSElement):
    """PowerFactory cable system, its frequency data and line links."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "appr_modby",
        "iSchemeStatus",
        "outserv",
        "appr_status",
        "i_dist",
        "c_dist",
        "c_lumped",
        "iterVFZ",
        "iterVFA",
        "polesVFZ",
        "polesVFA",
        "disp_mode",
        "disp_col",
        "disp_row",
        "disp_eig",
        "iopt_tem",
        "i_model",
        "strategy",
        "outputPoles",
        "dcCorr",
        "useDCcorr",
        "tuneDelays",
        "methodVFZ",
        "methodVFA",
        "passivity",
        "fd_model",
        "fd_fit",
        "useZorY",
        "internalDataLayout",
        "writeMats",
        "freqDepPiModel",
        "numStates",
        "modelPiSec",
        "fittingMethod",
        "numPiSec",
        "ftau",
        "fmin",
        "fmax",
        "maxErrVFY",
        "maxErrVFZ",
        "maxErrVFA",
        "stMarginZ",
        "stMarginA",
        "maxResPoleRatioZ",
        "maxResPoleRatioA",
        "gnrl_modif",
        "appr_modif",
        "root_id",
        "typ_id",
        "pRoute",
        "plines",
        "desc",
        "raw_pfd_payload",
        "dpolar",
        "pzs",
        "pys",
        "pa",
        "pTa",
        "polesZ_Re",
        "polesZ_Im",
        "resZ_Re",
        "resZ_Im",
        "polesY_Re",
        "polesY_Im",
        "resY_Re",
        "resY_Im",
        "polesA_Re",
        "polesA_Im",
        "resA_Re",
        "resA_Im",
        "delayIdx",
        "summandDelayIdx",
        "adcFR",
        "adc",
        "grpPoles",
        "dtmp",
        "tmat",
        "polesA",
        "zerosA",
        "Rsvec",
        "Lsvec",
    )
    element_type = "ElmCabsys"
    vector_names: tuple[str, ...] = ("dpolar", "pzs", "pys", "pa", "pTa", "polesZ_Re", "polesZ_Im",
                                     "resZ_Re", "resZ_Im", "polesY_Re", "polesY_Im", "resY_Re", "resY_Im",
                                     "polesA_Re", "polesA_Im", "resA_Re", "resA_Im", "delayIdx",
                                     "summandDelayIdx", "adcFR", "adc", "grpPoles", "dtmp")
    matrix_names: tuple[str, ...] = ('tmat', 'polesA', 'zerosA', 'Rsvec', 'Lsvec')
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "PowerFactory field loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "PowerFactory field chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "PowerFactory field for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "PowerFactory field dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "PowerFactory field gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("appr_modby", "a:80", "PowerFactory field appr_modby", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "PowerFactory field iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "PowerFactory field outserv", py_name="outserv"),
        DgsProperty("appr_status", "i", "PowerFactory field appr_status", py_name="appr_status"),
        DgsProperty("i_dist", "i", "PowerFactory field i_dist", py_name="i_dist"),
        DgsProperty("c_dist", "i", "PowerFactory field c_dist", py_name="c_dist"),
        DgsProperty("c_lumped", "i", "PowerFactory field c_lumped", py_name="c_lumped"),
        DgsProperty("iterVFZ", "i", "PowerFactory field iterVFZ", py_name="iterVFZ"),
        DgsProperty("iterVFA", "i", "PowerFactory field iterVFA", py_name="iterVFA"),
        DgsProperty("polesVFZ", "i", "PowerFactory field polesVFZ", py_name="polesVFZ"),
        DgsProperty("polesVFA", "i", "PowerFactory field polesVFA", py_name="polesVFA"),
        DgsProperty("disp_mode", "i", "PowerFactory field disp_mode", py_name="disp_mode"),
        DgsProperty("disp_col", "i", "PowerFactory field disp_col", py_name="disp_col"),
        DgsProperty("disp_row", "i", "PowerFactory field disp_row", py_name="disp_row"),
        DgsProperty("disp_eig", "i", "PowerFactory field disp_eig", py_name="disp_eig"),
        DgsProperty("iopt_tem", "i", "PowerFactory field iopt_tem", py_name="iopt_tem"),
        DgsProperty("i_model", "i", "PowerFactory field i_model", py_name="i_model"),
        DgsProperty("strategy", "i", "PowerFactory field strategy", py_name="strategy"),
        DgsProperty("outputPoles", "i", "PowerFactory field outputPoles", py_name="outputPoles"),
        DgsProperty("dcCorr", "i", "PowerFactory field dcCorr", py_name="dcCorr"),
        DgsProperty("useDCcorr", "i", "PowerFactory field useDCcorr", py_name="useDCcorr"),
        DgsProperty("tuneDelays", "i", "PowerFactory field tuneDelays", py_name="tuneDelays"),
        DgsProperty("methodVFZ", "i", "PowerFactory field methodVFZ", py_name="methodVFZ"),
        DgsProperty("methodVFA", "i", "PowerFactory field methodVFA", py_name="methodVFA"),
        DgsProperty("passivity", "i", "PowerFactory field passivity", py_name="passivity"),
        DgsProperty("fd_model", "i", "PowerFactory field fd_model", py_name="fd_model"),
        DgsProperty("fd_fit", "i", "PowerFactory field fd_fit", py_name="fd_fit"),
        DgsProperty("useZorY", "i", "PowerFactory field useZorY", py_name="useZorY"),
        DgsProperty("internalDataLayout", "i", "PowerFactory field internalDataLayout", py_name="internalDataLayout"),
        DgsProperty("writeMats", "i", "PowerFactory field writeMats", py_name="writeMats"),
        DgsProperty("freqDepPiModel", "i", "PowerFactory field freqDepPiModel", py_name="freqDepPiModel"),
        DgsProperty("numStates", "i", "PowerFactory field numStates", py_name="numStates"),
        DgsProperty("modelPiSec", "i", "PowerFactory field modelPiSec", py_name="modelPiSec"),
        DgsProperty("fittingMethod", "i", "PowerFactory field fittingMethod", py_name="fittingMethod"),
        DgsProperty("numPiSec", "i", "PowerFactory field numPiSec", py_name="numPiSec"),
        DgsProperty("ftau", "r", "PowerFactory field ftau", py_name="ftau"),
        DgsProperty("fmin", "r", "PowerFactory field fmin", py_name="fmin"),
        DgsProperty("fmax", "r", "PowerFactory field fmax", py_name="fmax"),
        DgsProperty("maxErrVFY", "r", "PowerFactory field maxErrVFY", py_name="maxErrVFY"),
        DgsProperty("maxErrVFZ", "r", "PowerFactory field maxErrVFZ", py_name="maxErrVFZ"),
        DgsProperty("maxErrVFA", "r", "PowerFactory field maxErrVFA", py_name="maxErrVFA"),
        DgsProperty("stMarginZ", "r", "PowerFactory field stMarginZ", py_name="stMarginZ"),
        DgsProperty("stMarginA", "r", "PowerFactory field stMarginA", py_name="stMarginA"),
        DgsProperty("maxResPoleRatioZ", "r", "PowerFactory field maxResPoleRatioZ", py_name="maxResPoleRatioZ"),
        DgsProperty("maxResPoleRatioA", "r", "PowerFactory field maxResPoleRatioA", py_name="maxResPoleRatioA"),
        DgsProperty("gnrl_modif", "i", "PowerFactory field gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "PowerFactory field appr_modif", py_name="appr_modif"),
        DgsProperty("root_id", "p", "PowerFactory reference root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "PowerFactory reference typ_id", py_name="typ_id"),
        DgsProperty("pRoute", "p", "PowerFactory reference pRoute", py_name="pRoute"),
    ]

    def __init__(self) -> None:
        """Initialize cable-system fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.appr_status: int = 0
        self.i_dist: int = 0
        self.c_dist: int = 0
        self.c_lumped: int = 0
        self.iterVFZ: int = 0
        self.iterVFA: int = 0
        self.polesVFZ: int = 0
        self.polesVFA: int = 0
        self.disp_mode: int = 0
        self.disp_col: int = 0
        self.disp_row: int = 0
        self.disp_eig: int = 0
        self.iopt_tem: int = 0
        self.i_model: int = 0
        self.strategy: int = 0
        self.outputPoles: int = 0
        self.dcCorr: int = 0
        self.useDCcorr: int = 0
        self.tuneDelays: int = 0
        self.methodVFZ: int = 0
        self.methodVFA: int = 0
        self.passivity: int = 0
        self.fd_model: int = 0
        self.fd_fit: int = 0
        self.useZorY: int = 0
        self.internalDataLayout: int = 0
        self.writeMats: int = 0
        self.freqDepPiModel: int = 0
        self.numStates: int = 0
        self.modelPiSec: int = 0
        self.fittingMethod: int = 0
        self.numPiSec: int = 0
        self.ftau: float = 0.0
        self.fmin: float = 0.0
        self.fmax: float = 0.0
        self.maxErrVFY: float = 0.0
        self.maxErrVFZ: float = 0.0
        self.maxErrVFA: float = 0.0
        self.stMarginZ: float = 0.0
        self.stMarginA: float = 0.0
        self.maxResPoleRatioZ: float = 0.0
        self.maxResPoleRatioA: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.root_id: str | None = None
        self.typ_id: str | None = None
        self.pRoute: str | None = None
        self.plines: List[str | None] = list()
        self.desc: str = ""
        self.raw_pfd_payload: bytes | None = None
        self.dpolar: List[float | None] = list()
        self.pzs: List[float | None] = list()
        self.pys: List[float | None] = list()
        self.pa: List[float | None] = list()
        self.pTa: List[float | None] = list()
        self.polesZ_Re: List[float | None] = list()
        self.polesZ_Im: List[float | None] = list()
        self.resZ_Re: List[float | None] = list()
        self.resZ_Im: List[float | None] = list()
        self.polesY_Re: List[float | None] = list()
        self.polesY_Im: List[float | None] = list()
        self.resY_Re: List[float | None] = list()
        self.resY_Im: List[float | None] = list()
        self.polesA_Re: List[float | None] = list()
        self.polesA_Im: List[float | None] = list()
        self.resA_Re: List[float | None] = list()
        self.resA_Im: List[float | None] = list()
        self.delayIdx: List[float | None] = list()
        self.summandDelayIdx: List[float | None] = list()
        self.adcFR: List[float | None] = list()
        self.adc: List[float | None] = list()
        self.grpPoles: List[float | None] = list()
        self.dtmp: List[float | None] = list()
        self.tmat: List[List[float | None]] = list()
        self.polesA: List[List[float | None]] = list()
        self.zerosA: List[List[float | None]] = list()
        self.Rsvec: List[List[float | None]] = list()
        self.Lsvec: List[List[float | None]] = list()

    def vectors(self) -> tuple[List[float | None], ...]:
        """Return the named numeric vectors in their DGS order.

        :return: Numeric vectors.
        """
        return (self.dpolar, self.pzs, self.pys, self.pa, self.pTa, self.polesZ_Re, self.polesZ_Im,
                self.resZ_Re, self.resZ_Im, self.polesY_Re, self.polesY_Im, self.resY_Re, self.resY_Im,
                self.polesA_Re, self.polesA_Im, self.resA_Re, self.resA_Im, self.delayIdx, self.summandDelayIdx,
                self.adcFR, self.adc, self.grpPoles, self.dtmp)

    def matrices(self) -> tuple[List[List[float | None]], ...]:
        """Return the named numeric matrices in their DGS order.

        :return: Numeric matrices.
        """
        return (self.tmat, self.polesA, self.zerosA, self.Rsvec, self.Lsvec)

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ElmCabsys:
        """Read cable-system vectors, matrices and connected lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed cable system.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ElmCabsys = super().parse_line(line, header_map)
        obj.dpolar = _parse_dgs_float_vector(parts, header_map, "dpolar")
        obj.pzs = _parse_dgs_float_vector(parts, header_map, "pzs")
        obj.pys = _parse_dgs_float_vector(parts, header_map, "pys")
        obj.pa = _parse_dgs_float_vector(parts, header_map, "pa")
        obj.pTa = _parse_dgs_float_vector(parts, header_map, "pTa")
        obj.polesZ_Re = _parse_dgs_float_vector(parts, header_map, "polesZ_Re")
        obj.polesZ_Im = _parse_dgs_float_vector(parts, header_map, "polesZ_Im")
        obj.resZ_Re = _parse_dgs_float_vector(parts, header_map, "resZ_Re")
        obj.resZ_Im = _parse_dgs_float_vector(parts, header_map, "resZ_Im")
        obj.polesY_Re = _parse_dgs_float_vector(parts, header_map, "polesY_Re")
        obj.polesY_Im = _parse_dgs_float_vector(parts, header_map, "polesY_Im")
        obj.resY_Re = _parse_dgs_float_vector(parts, header_map, "resY_Re")
        obj.resY_Im = _parse_dgs_float_vector(parts, header_map, "resY_Im")
        obj.polesA_Re = _parse_dgs_float_vector(parts, header_map, "polesA_Re")
        obj.polesA_Im = _parse_dgs_float_vector(parts, header_map, "polesA_Im")
        obj.resA_Re = _parse_dgs_float_vector(parts, header_map, "resA_Re")
        obj.resA_Im = _parse_dgs_float_vector(parts, header_map, "resA_Im")
        obj.delayIdx = _parse_dgs_float_vector(parts, header_map, "delayIdx")
        obj.summandDelayIdx = _parse_dgs_float_vector(parts, header_map, "summandDelayIdx")
        obj.adcFR = _parse_dgs_float_vector(parts, header_map, "adcFR")
        obj.adc = _parse_dgs_float_vector(parts, header_map, "adc")
        obj.grpPoles = _parse_dgs_float_vector(parts, header_map, "grpPoles")
        obj.dtmp = _parse_dgs_float_vector(parts, header_map, "dtmp")
        obj.tmat = _parse_dgs_real_matrix(parts, header_map, "tmat")
        obj.polesA = _parse_dgs_real_matrix(parts, header_map, "polesA")
        obj.zerosA = _parse_dgs_real_matrix(parts, header_map, "zerosA")
        obj.Rsvec = _parse_dgs_real_matrix(parts, header_map, "Rsvec")
        obj.Lsvec = _parse_dgs_real_matrix(parts, header_map, "Lsvec")
        obj.plines = _parse_dgs_reference_vector(parts, header_map, "plines")
        obj.desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        return obj


class ElmClock(DGSElement):
    """PowerFactory clock used by protection and control models."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "iSchemeStatus", "outserv", "iopt_meas", "iAstabint", "Tp", "tonTp", "gnrl_modif",
                 "root_id", "typ_id", "raw_pfd_payload")
    element_type = "ElmClock"
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("iopt_meas", "i", "Measurement option", py_name="iopt_meas"),
        DgsProperty("iAstabint", "i", "Stability integration option", py_name="iAstabint"),
        DgsProperty("Tp", "r", "Clock period", py_name="Tp"),
        DgsProperty("tonTp", "r", "Timing parameter tonTp", py_name="tonTp"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("root_id", "p", "Source root", py_name="root_id"),
        DgsProperty("typ_id", "p", "Clock type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the clock data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.iopt_meas: int = 0
        self.iAstabint: int = 0
        self.Tp: float = 0.0
        self.tonTp: float = 0.0
        self.gnrl_modif: int = 0
        self.root_id: str | None = None
        self.typ_id: str | None = None
        self.raw_pfd_payload: bytes | None = None


class ElmGndswt(DGSElement):
    """PowerFactory grounding switch and its electrical connection."""

    __slots__ = ("ID", "loc_name", "fold_id", "outserv", "on_off", "constr", "nphase", "nneutral",
                 "idetail", "GPSlat", "GPSlon", "typ_id", "bus1", "doc_id", "pOwner", "pOperator")
    element_type = "ElmGndswt"
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Switch name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent object", py_name="fold_id"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("on_off", "i", "Switch state", py_name="on_off"),
        DgsProperty("constr", "i", "Construction", py_name="constr"),
        DgsProperty("nphase", "i", "Number of phases", py_name="nphase"),
        DgsProperty("nneutral", "i", "Number of neutrals", py_name="nneutral"),
        DgsProperty("idetail", "i", "Detailed representation", py_name="idetail"),
        DgsProperty("GPSlat", "r", "Latitude", py_name="GPSlat"),
        DgsProperty("GPSlon", "r", "Longitude", py_name="GPSlon"),
        DgsProperty("typ_id", "p", "Switch type", py_name="typ_id"),
        DgsProperty("bus1", "p", "Connected cubicle", py_name="bus1"),
        DgsProperty("doc_id", "p", "Documentation", py_name="doc_id"),
        DgsProperty("pOwner", "p", "Owner", py_name="pOwner"),
        DgsProperty("pOperator", "p", "Operator", py_name="pOperator"),
    ]

    def __init__(self) -> None:
        """Initialize the switch fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.outserv: int = 0
        self.on_off: int = 0
        self.constr: int = 0
        self.nphase: int = 0
        self.nneutral: int = 0
        self.idetail: int = 0
        self.GPSlat: float = 0.0
        self.GPSlon: float = 0.0
        self.typ_id: str | None = None
        self.bus1: str | None = None
        self.doc_id: str | None = None
        self.pOwner: str | None = None
        self.pOperator: str | None = None


class IntSym(DGSElement):
    """PowerFactory diagram symbol with its drawing and connection geometry."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "sSymNam",
                 "sClassTyp", "sVals", "iSchemeStatus", "iGrfTyp", "isNonConNode", "iShowVlA", "iFloatID",
                 "iMirror", "iInsRef", "resizeMod", "maxCons", "iCompSwt", "iCompGroup", "rBoundSzX",
                 "rBoundSzY", "gnrl_modif", "root_id", "sFileName", "sFileName90", "sFileName180",
                 "sFileName270", "sFileClos", "sFileClos90", "sFileClos180", "sFileClos270", "rX", "rY",
                 "sGeos", "raw_pfd_payload")
    element_type = "IntSym"
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("sSymNam", "a:512", "Symbol name", py_name="sSymNam"),
        DgsProperty("sClassTyp", "a:40", "Symbol class", py_name="sClassTyp"),
        DgsProperty("sVals", "a:512", "Symbol values", py_name="sVals"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iGrfTyp", "i", "Graphic type", py_name="iGrfTyp"),
        DgsProperty("isNonConNode", "i", "Non-connecting node", py_name="isNonConNode"),
        DgsProperty("iShowVlA", "i", "Value display", py_name="iShowVlA"),
        DgsProperty("iFloatID", "i", "Floating identifier option", py_name="iFloatID"),
        DgsProperty("iMirror", "i", "Mirror option", py_name="iMirror"),
        DgsProperty("iInsRef", "i", "Reference insertion option", py_name="iInsRef"),
        DgsProperty("resizeMod", "i", "Resize mode", py_name="resizeMod"),
        DgsProperty("maxCons", "i", "Maximum connections", py_name="maxCons"),
        DgsProperty("iCompSwt", "i", "Switch component option", py_name="iCompSwt"),
        DgsProperty("iCompGroup", "i", "Component group option", py_name="iCompGroup"),
        DgsProperty("rBoundSzX", "r", "Bounding width", py_name="rBoundSzX"),
        DgsProperty("rBoundSzY", "r", "Bounding height", py_name="rBoundSzY"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("root_id", "p", "Source root", py_name="root_id"),
        DgsProperty("sFileName", "a", "Image path", py_name="sFileName"),
        DgsProperty("sFileName90", "a", "Image path at 90 degrees", py_name="sFileName90"),
        DgsProperty("sFileName180", "a", "Image path at 180 degrees", py_name="sFileName180"),
        DgsProperty("sFileName270", "a", "Image path at 270 degrees", py_name="sFileName270"),
        DgsProperty("sFileClos", "a", "Closed-state image path", py_name="sFileClos"),
        DgsProperty("sFileClos90", "a", "Closed-state image path at 90 degrees", py_name="sFileClos90"),
        DgsProperty("sFileClos180", "a", "Closed-state image path at 180 degrees", py_name="sFileClos180"),
        DgsProperty("sFileClos270", "a", "Closed-state image path at 270 degrees", py_name="sFileClos270"),
    ]

    def __init__(self) -> None:
        """Initialize symbol data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sSymNam: str = ""
        self.sClassTyp: str = ""
        self.sVals: str = ""
        self.iSchemeStatus: int = 0
        self.iGrfTyp: int = 0
        self.isNonConNode: int = 0
        self.iShowVlA: int = 0
        self.iFloatID: int = 0
        self.iMirror: int = 0
        self.iInsRef: int = 0
        self.resizeMod: int = 0
        self.maxCons: int = 0
        self.iCompSwt: int = 0
        self.iCompGroup: int = 0
        self.rBoundSzX: float = 0.0
        self.rBoundSzY: float = 0.0
        self.gnrl_modif: int = 0
        self.root_id: str | None = None
        self.sFileName: str = ""
        self.sFileName90: str = ""
        self.sFileName180: str = ""
        self.sFileName270: str = ""
        self.sFileClos: str = ""
        self.sFileClos90: str = ""
        self.sFileClos180: str = ""
        self.sFileClos270: str = ""
        self.rX: List[float | None] = list()
        self.rY: List[float | None] = list()
        self.sGeos: str = ""
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntSym:
        """Read coordinates and drawing text.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed symbol.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntSym = super().parse_line(line, header_map)
        obj.rX = _parse_dgs_float_vector(parts, header_map, "rX")
        obj.rY = _parse_dgs_float_vector(parts, header_map, "rY")
        obj.sGeos = _parse_dgs_string_vector(parts, header_map, "sGeos") or ""
        obj.sSymNam = _dgs_get(parts, header_map, "sSymNam") or ""
        obj.sClassTyp = _dgs_get(parts, header_map, "sClassTyp") or ""
        obj.sVals = _dgs_get(parts, header_map, "sVals") or ""
        obj.sFileName = _dgs_get(parts, header_map, "sFileName") or ""
        obj.sFileName90 = _dgs_get(parts, header_map, "sFileName90") or ""
        obj.sFileName180 = _dgs_get(parts, header_map, "sFileName180") or ""
        obj.sFileName270 = _dgs_get(parts, header_map, "sFileName270") or ""
        obj.sFileClos = _dgs_get(parts, header_map, "sFileClos") or ""
        obj.sFileClos90 = _dgs_get(parts, header_map, "sFileClos90") or ""
        obj.sFileClos180 = _dgs_get(parts, header_map, "sFileClos180") or ""
        obj.sFileClos270 = _dgs_get(parts, header_map, "sFileClos270") or ""
        return obj


class IntPrjfolder(DGSElement):
    """PowerFactory project folder and its hierarchy settings."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iopt_typ",
                 "filter", "iopt_icon", "iSchemeStatus", "share", "recnetdatonly", "gnrl_modif", "dat_date",
                 "root_id", "desc", "raw_pfd_payload")
    element_type = "IntPrjfolder"
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iopt_typ", "a:12", "Folder type", py_name="iopt_typ"),
        DgsProperty("filter", "a:80", "Folder filter", py_name="filter"),
        DgsProperty("iopt_icon", "a:12", "Folder icon", py_name="iopt_icon"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("share", "i", "Sharing option", py_name="share"),
        DgsProperty("recnetdatonly", "i", "Network data option", py_name="recnetdatonly"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("dat_date", "i", "Data timestamp", py_name="dat_date"),
        DgsProperty("root_id", "p", "Source root", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize project folder attributes.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iopt_typ: str = ""
        self.filter: str = ""
        self.iopt_icon: str = ""
        self.iSchemeStatus: int = 0
        self.share: int = 0
        self.recnetdatonly: int = 0
        self.gnrl_modif: int = 0
        self.dat_date: int = 0
        self.root_id: str | None = None
        self.desc: str = ""
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntPrjfolder:
        """Read project folder data and its description lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed project folder.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntPrjfolder = super().parse_line(line, header_map)
        obj.desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        return obj


class IntFolder(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "iopt_typ",
    )
    element_type = 'IntFolder'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('iopt_typ', 'i', 'DGS field iopt_typ (i)', py_name='iopt_typ'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.iopt_typ: int = 0


class IntRef(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "obj_id",
    )
    element_type = 'IntRef'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the internal reference object', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the internal reference object', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the internal reference object', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the internal reference object', py_name='fold_id'),
        DgsProperty('obj_id', 'p', 'Referenced PowerFactory object', py_name='obj_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.obj_id: str = ""


class IntTemplate(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
    )
    element_type = 'IntTemplate'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the internal template', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the internal template', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the internal template object', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the internal template object', py_name='fold_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""


class Matrix(DGSElement):
    __slots__ = (
        "ID",
        "MatRow",
        "MatColumn",
        "Val",
    )
    element_type = 'Matrix'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Identifier of the matrix object', py_name='ID'),
        DgsProperty('MatRow', 'i', 'Row index of the matrix entry', py_name='MatRow'),
        DgsProperty('MatColumn', 'i', 'Column index of the matrix entry', py_name='MatColumn'),
        DgsProperty('Val', 'r', 'Numeric value stored at the given matrix row and column', py_name='Val'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.MatRow: int = 0
        self.MatColumn: int = 0
        self.Val: float = 0.0


class IntGrf(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "iCol",
        "iVis",
        "iLevel",
        "rCenterX",
        "rCenterY",
        "sSymNam",
        "pDataObj",
        "iRot",
        "rSizeX",
        "rSizeY",
        "iIndLS",
        "iCollapsed",
        "sAttr_SIZEROW",
        "sAttr_0",
        "sAttr_1",
        "sAttr_2",
        "sAttr",
    )
    element_type = 'IntGrf'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker', py_name='OP'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('iCol', 'i', 'DGS field iCol (i)', py_name='iCol'),
        DgsProperty('iVis', 'i', 'DGS field iVis (i)', py_name='iVis'),
        DgsProperty('iLevel', 'i', 'DGS field iLevel (i)', py_name='iLevel'),
        DgsProperty('rCenterX', 'r', 'DGS field rCenterX (r)', py_name='rCenterX'),
        DgsProperty('rCenterY', 'r', 'DGS field rCenterY (r)', py_name='rCenterY'),
        DgsProperty('sSymNam', 'a:40', 'DGS field sSymNam (a:40)', py_name='sSymNam'),
        DgsProperty('pDataObj', 'p', 'DGS field pDataObj (p)', py_name='pDataObj'),
        DgsProperty('iRot', 'i', 'DGS field iRot (i)', py_name='iRot'),
        DgsProperty('rSizeX', 'r', 'DGS field rSizeX (r)', py_name='rSizeX'),
        DgsProperty('rSizeY', 'r', 'DGS field rSizeY (r)', py_name='rSizeY'),
        DgsProperty('iIndLS', 'i', 'Individual line-style flag', py_name='iIndLS'),
        DgsProperty('iCollapsed', 'i', 'Collapsed compound-graphic flag', py_name='iCollapsed'),
        DgsProperty('sAttr:SIZEROW', 'i', 'DGS field sAttr:SIZEROW (i)', py_name='sAttr_SIZEROW'),
        DgsProperty('sAttr:0', 'a', 'DGS field sAttr:0 (a)', py_name='sAttr_0'),
        DgsProperty('sAttr:1', 'a', 'DGS field sAttr:1 (a)', py_name='sAttr_1'),
        DgsProperty('sAttr:2', 'a', 'DGS field sAttr:2 (a)', py_name='sAttr_2'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.iCol: int = 0
        self.iVis: int = 0
        self.iLevel: int = 0
        self.rCenterX: float = 0.0
        self.rCenterY: float = 0.0
        self.sSymNam: str = ""
        self.pDataObj: str = ""
        self.iRot: int = 0
        self.rSizeX: float = 0.0
        self.rSizeY: float = 0.0
        self.iIndLS: int = 0
        self.iCollapsed: int = 0
        self.sAttr_SIZEROW: int = 0
        self.sAttr_0: str = ""
        self.sAttr_1: str = ""
        self.sAttr_2: str = ""
        self.sAttr: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntGrf":
        """Parse the scalar graphic fields and its variable-length attribute vector."""
        obj: IntGrf = super().parse_line(line=line, header_map=header_map)
        parts: List[str] = _split_dgs_line(line)
        attributes: List[str] = list()

        for index in range(int(obj.sAttr_SIZEROW)):
            raw_value: str | None = _dgs_get(parts=parts, header_map=header_map, key=f"sAttr:{index}")
            attributes.append("" if raw_value is None or raw_value == "*" else raw_value)

        obj.sAttr = attributes
        return obj


def _parse_intgrfcon_float_vector(
        parts: List[str],
        header_map: dict[str, int],
        prefix: str,
        size: int,
) -> List[float]:
    """
    Parse a contiguous prefix-indexed float vector from one DGS row.

    :param parts: Split row fields.
    :param header_map: Column name to index map.
    :param prefix: Column prefix (e.g. ``rX`` or ``rY``).
    :param size: Maximum number of indexed elements.
    :return: Parsed floating-point values up to the first blank or invalid slot.
    """
    values: List[float] = list()
    for index in range(size):
        raw_value: str | None = _dgs_get(parts=parts, header_map=header_map, key=f"{prefix}:{index}")
        if raw_value is None or raw_value.strip() in {"", "*"}:
            break
        try:
            values.append(float(raw_value.replace(",", ".")))
        except ValueError:
            break
    return values


class IntGrfcon(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "rX_SIZEROW",
        "rX_0",
        "rX_1",
        "rX_2",
        "rX_3",
        "rY_SIZEROW",
        "rY_0",
        "rY_1",
        "rY_2",
        "rY_3",
        "rX_4",
        "rX_5",
        "rX_6",
        "rX_7",
        "rX_8",
        "rX_9",
        "rY_4",
        "rY_5",
        "rY_6",
        "rY_7",
        "rY_8",
        "rY_9",
        "iDatConNr",
        "iLinSt",
        "rLinWd",
        "points_SIZEROW",
        "points_SIZECOL",
        "rX",
        "rY",
        "points",
    )
    element_type = 'IntGrfcon'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker', py_name='OP'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('rX:SIZEROW', 'i', 'DGS field rX:SIZEROW (i)', py_name='rX_SIZEROW'),
        DgsProperty('rX:0', 'r', 'DGS field rX:0 (r)', py_name='rX_0'),
        DgsProperty('rX:1', 'r', 'DGS field rX:1 (r)', py_name='rX_1'),
        DgsProperty('rX:2', 'r', 'DGS field rX:2 (r)', py_name='rX_2'),
        DgsProperty('rX:3', 'r', 'DGS field rX:3 (r)', py_name='rX_3'),
        DgsProperty('rY:SIZEROW', 'i', 'DGS field rY:SIZEROW (i)', py_name='rY_SIZEROW'),
        DgsProperty('rY:0', 'r', 'DGS field rY:0 (r)', py_name='rY_0'),
        DgsProperty('rY:1', 'r', 'DGS field rY:1 (r)', py_name='rY_1'),
        DgsProperty('rY:2', 'r', 'DGS field rY:2 (r)', py_name='rY_2'),
        DgsProperty('rY:3', 'r', 'DGS field rY:3 (r)', py_name='rY_3'),
        DgsProperty('rX:4', 'r', 'DGS field rX:4 (r)', py_name='rX_4'),
        DgsProperty('rX:5', 'r', 'DGS field rX:5 (r)', py_name='rX_5'),
        DgsProperty('rX:6', 'r', 'DGS field rX:6 (r)', py_name='rX_6'),
        DgsProperty('rX:7', 'r', 'DGS field rX:7 (r)', py_name='rX_7'),
        DgsProperty('rX:8', 'r', 'DGS field rX:8 (r)', py_name='rX_8'),
        DgsProperty('rX:9', 'r', 'DGS field rX:9 (r)', py_name='rX_9'),
        DgsProperty('rY:4', 'r', 'DGS field rY:4 (r)', py_name='rY_4'),
        DgsProperty('rY:5', 'r', 'DGS field rY:5 (r)', py_name='rY_5'),
        DgsProperty('rY:6', 'r', 'DGS field rY:6 (r)', py_name='rY_6'),
        DgsProperty('rY:7', 'r', 'DGS field rY:7 (r)', py_name='rY_7'),
        DgsProperty('rY:8', 'r', 'DGS field rY:8 (r)', py_name='rY_8'),
        DgsProperty('rY:9', 'r', 'DGS field rY:9 (r)', py_name='rY_9'),
        DgsProperty('iDatConNr', 'i', 'Graphic connector or terminal ordinal', py_name='iDatConNr'),
        DgsProperty('iLinSt', 'i', 'Graphic connector line style', py_name='iLinSt'),
        DgsProperty('rLinWd', 'r', 'Graphic connector line width', py_name='rLinWd'),
        DgsProperty('points:SIZEROW', 'i', 'Number of point-matrix rows', py_name='points_SIZEROW'),
        DgsProperty('points:SIZECOL', 'i', 'Number of point-matrix columns', py_name='points_SIZECOL'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.rX_SIZEROW: int = 0
        self.rX_0: float = 0.0
        self.rX_1: float = 0.0
        self.rX_2: float = 0.0
        self.rX_3: float = 0.0
        self.rY_SIZEROW: int = 0
        self.rY_0: float = 0.0
        self.rY_1: float = 0.0
        self.rY_2: float = 0.0
        self.rY_3: float = 0.0
        self.rX_4: float = 0.0
        self.rX_5: float = 0.0
        self.rX_6: float = 0.0
        self.rX_7: float = 0.0
        self.rX_8: float = 0.0
        self.rX_9: float = 0.0
        self.rY_4: float = 0.0
        self.rY_5: float = 0.0
        self.rY_6: float = 0.0
        self.rY_7: float = 0.0
        self.rY_8: float = 0.0
        self.rY_9: float = 0.0
        self.iDatConNr: int = -1
        self.iLinSt: int = 0
        self.rLinWd: float = 0.0
        self.points_SIZEROW: int = 0
        self.points_SIZECOL: int = 0
        self.rX: List[float] = list()
        self.rY: List[float] = list()
        self.points: List[tuple[float, float]] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntGrfcon":
        """Parse connector geometry without imposing a fixed vector length."""
        obj: IntGrfcon = super().parse_line(line=line, header_map=header_map)
        parts: List[str] = _split_dgs_line(line)

        obj.rX = _parse_intgrfcon_float_vector(parts=parts, header_map=header_map, prefix="rX", size=int(obj.rX_SIZEROW))
        obj.rY = _parse_intgrfcon_float_vector(parts=parts, header_map=header_map, prefix="rY", size=int(obj.rY_SIZEROW))

        matrix_points: List[tuple[float, float]] = list()
        for row_index in range(int(obj.points_SIZEROW)):
            raw_x: str | None = _dgs_get(parts=parts, header_map=header_map, key=f"points:{row_index}:0")
            raw_y: str | None = _dgs_get(parts=parts, header_map=header_map, key=f"points:{row_index}:1")
            if raw_x is None or raw_y is None or raw_x.strip() in {"", "*"} or raw_y.strip() in {"", "*"}:
                break
            try:
                matrix_points.append((float(raw_x.replace(",", ".")), float(raw_y.replace(",", "."))))
            except ValueError:
                break
        obj.points = matrix_points
        return obj


class IntGrfnet(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "snap_on",
        "grid_on",
        "ortho_on",
        "pDataFolder",
        "iType",
        "rScalFac",
        "rXFak",
        "rYFak",
        "rRTopXc",
        "rRTopYc",
        "rLBotXc",
        "rLBotYc",
    )
    element_type = 'IntGrfnet'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker', py_name='OP'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('snap_on', 'i', 'DGS field snap_on (i)', py_name='snap_on'),
        DgsProperty('grid_on', 'i', 'DGS field grid_on (i)', py_name='grid_on'),
        DgsProperty('ortho_on', 'i', 'DGS field ortho_on (i)', py_name='ortho_on'),
        DgsProperty('pDataFolder', 'p', 'DGS field pDataFolder (p)', py_name='pDataFolder'),
        DgsProperty('iType', 'i', 'PowerFactory diagram type', py_name='iType'),
        DgsProperty('rScalFac', 'r', 'Diagram scale factor', py_name='rScalFac'),
        DgsProperty('rXFak', 'r', 'Diagram X factor', py_name='rXFak'),
        DgsProperty('rYFak', 'r', 'Diagram Y factor', py_name='rYFak'),
        DgsProperty('rRTopXc', 'r', 'Content right/top X bound', py_name='rRTopXc'),
        DgsProperty('rRTopYc', 'r', 'Content right/top Y bound', py_name='rRTopYc'),
        DgsProperty('rLBotXc', 'r', 'Content left/bottom X bound', py_name='rLBotXc'),
        DgsProperty('rLBotYc', 'r', 'Content left/bottom Y bound', py_name='rLBotYc'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.snap_on: int = 0
        self.grid_on: int = 0
        self.ortho_on: int = 0
        self.pDataFolder: str = ""
        self.iType: int = -1
        self.rScalFac: float = 1.0
        self.rXFak: float = 1.0
        self.rYFak: float = 1.0
        self.rRTopXc: float = 0.0
        self.rRTopYc: float = 0.0
        self.rLBotXc: float = 0.0
        self.rLBotYc: float = 0.0


class IntGrfgroup(DGSElement):
    """Optional PowerFactory graphic grouping node."""
    element_type = 'IntGrfgroup'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Graphic group name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Parent graphic container', py_name='fold_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.raw_attributes: Dict[str, str] = dict()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "IntGrfgroup":
        obj: IntGrfgroup = super().parse_line(line=line, header_map=header_map)
        parts: List[str] = _split_dgs_line(line)
        known_names: set[str] = set(obj.properties)
        known_names.add("FID")
        for column_name, column_index in header_map.items():
            if column_name not in known_names and 0 <= column_index < len(parts):
                obj.raw_attributes[column_name] = parts[column_index]
        return obj


class TypIoc(DGSElement):
    """PowerFactory instantaneous overcurrent protection type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "sfiec",
                 "sfansi", "rIpset", "atype", "rTset", "rTrelblock", "iSchemeStatus", "iunit", "irecltarget",
                 "idirpos", "iextstart", "iincTs", "itunit", "ienabled", "tmcunit", "imcunit", "iinclbreakt",
                 "inegout", "iblockmode", "Ts", "Kr", "Tr", "tshifter", "ishifter", "tmultiplier",
                 "imultiplier", "gnrl_modif", "pIref", "ptref")
    element_type = "TypIoc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("sfiec", "a:20", "IEC designation", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "ANSI designation", py_name="sfansi"),
        DgsProperty("rIpset", "a:80", "Current setting expression", py_name="rIpset"),
        DgsProperty("atype", "a:4", "Characteristic type", py_name="atype"),
        DgsProperty("rTset", "a:80", "Time setting expression", py_name="rTset"),
        DgsProperty("rTrelblock", "a:80", "Blocking release expression", py_name="rTrelblock"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iunit", "i", "Current unit option", py_name="iunit"),
        DgsProperty("irecltarget", "i", "Reclosing target", py_name="irecltarget"),
        DgsProperty("idirpos", "i", "Direction option", py_name="idirpos"),
        DgsProperty("iextstart", "i", "External starting option", py_name="iextstart"),
        DgsProperty("iincTs", "i", "Time inclusion option", py_name="iincTs"),
        DgsProperty("itunit", "i", "Time unit option", py_name="itunit"),
        DgsProperty("ienabled", "i", "Enabled option", py_name="ienabled"),
        DgsProperty("tmcunit", "i", "Time multiplier unit", py_name="tmcunit"),
        DgsProperty("imcunit", "i", "Current multiplier unit", py_name="imcunit"),
        DgsProperty("iinclbreakt", "i", "Breaker time option", py_name="iinclbreakt"),
        DgsProperty("inegout", "i", "Negated output", py_name="inegout"),
        DgsProperty("iblockmode", "i", "Blocking mode", py_name="iblockmode"),
        DgsProperty("Ts", "r", "Time setting", py_name="Ts"),
        DgsProperty("Kr", "r", "Reset setting", py_name="Kr"),
        DgsProperty("Tr", "r", "Reset time", py_name="Tr"),
        DgsProperty("tshifter", "r", "Time shift", py_name="tshifter"),
        DgsProperty("ishifter", "r", "Current shift", py_name="ishifter"),
        DgsProperty("tmultiplier", "r", "Time multiplier", py_name="tmultiplier"),
        DgsProperty("imultiplier", "r", "Current multiplier", py_name="imultiplier"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("pIref", "p", "Current reference", py_name="pIref"),
        DgsProperty("ptref", "p", "Time reference", py_name="ptref"),
    ]

    def __init__(self) -> None:
        """Initialize the instantaneous overcurrent type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rIpset: str = ""
        self.atype: str = ""
        self.rTset: str = ""
        self.rTrelblock: str = ""
        self.iSchemeStatus: int = 0
        self.iunit: int = 0
        self.irecltarget: int = 0
        self.idirpos: int = 0
        self.iextstart: int = 0
        self.iincTs: int = 0
        self.itunit: int = 0
        self.ienabled: int = 0
        self.tmcunit: int = 0
        self.imcunit: int = 0
        self.iinclbreakt: int = 0
        self.inegout: int = 0
        self.iblockmode: int = 0
        self.Ts: float = 0.0
        self.Kr: float = 0.0
        self.Tr: float = 0.0
        self.tshifter: float = 0.0
        self.ishifter: float = 0.0
        self.tmultiplier: float = 0.0
        self.imultiplier: float = 0.0
        self.gnrl_modif: int = 0
        self.pIref: str = ""
        self.ptref: str = ""


class TypRelay(DGSElement):
    """PowerFactory relay type and its ordered block and type references."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "intVersion",
                 "manuf", "appr_modby", "iSchemeStatus", "cat_curr", "cat_dist", "cat_diff", "cat_volt",
                 "cat_freq", "category", "iRangeUnit", "appr_status", "gnrl_modif", "appr_modif", "typ_id",
                 "doc_id", "typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "sCopyright",
                 "desc", "pblk", "ptyp")
    element_type = "TypRelay"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("intVersion", "a:40", "Internal version", py_name="intVersion"),
        DgsProperty("manuf", "a:40", "Manufacturer", py_name="manuf"),
        DgsProperty("appr_modby", "a:80", "Approving user", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("cat_curr", "i", "Current protection category", py_name="cat_curr"),
        DgsProperty("cat_dist", "i", "Distance protection category", py_name="cat_dist"),
        DgsProperty("cat_diff", "i", "Differential protection category", py_name="cat_diff"),
        DgsProperty("cat_volt", "i", "Voltage protection category", py_name="cat_volt"),
        DgsProperty("cat_freq", "i", "Frequency protection category", py_name="cat_freq"),
        DgsProperty("category", "i", "Category", py_name="category"),
        DgsProperty("iRangeUnit", "i", "Range unit", py_name="iRangeUnit"),
        DgsProperty("appr_status", "i", "Approval status", py_name="appr_status"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "Approval timestamp", py_name="appr_modif"),
        DgsProperty("typ_id", "p", "Base type", py_name="typ_id"),
        DgsProperty("doc_id", "p", "Documentation", py_name="doc_id"),
    ]

    def __init__(self) -> None:
        """Initialize relay type fields and ordered references.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.intVersion: str = ""
        self.manuf: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.cat_curr: int = 0
        self.cat_dist: int = 0
        self.cat_diff: int = 0
        self.cat_volt: int = 0
        self.cat_freq: int = 0
        self.category: int = 0
        self.iRangeUnit: int = 0
        self.appr_status: int = 0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.typ_id: str | None = None
        self.doc_id: str | None = None
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.sCopyright: str = ""
        self.desc: str = ""
        self.pblk: List[str | None] = list()
        self.ptyp: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypRelay:
        """Read relay metadata and reference vectors.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed relay type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypRelay = super().parse_line(line, header_map)
        for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "sCopyright", "desc"):
            value: str | None = _parse_dgs_string_vector(parts, header_map, name)
            if value is not None:
                if name == "typemetadata_version":
                    obj.typemetadata_version = value
                elif name == "typemetadata_key":
                    obj.typemetadata_key = value
                elif name == "typemetadata_changeLog":
                    obj.typemetadata_changeLog = value
                elif name == "sCopyright":
                    obj.sCopyright = value
                else:
                    obj.desc = value
            else:
                pass
        for name in ("pblk", "ptyp"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                values: List[str | None] = list()
                for index in range(size):
                    raw: str | None = _dgs_get(parts, header_map, f"{name}:{index}")
                    values.append(raw.strip() if raw is not None and raw.strip() not in {"", "*"} else None)
                if name == "pblk":
                    obj.pblk = values
                else:
                    obj.ptyp = values
            else:
                pass
        return obj


class TypChatoc(DGSElement):
    """PowerFactory time-overcurrent characteristic, including its curve matrix."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "rTp", "rResetT",
                 "rudeftmin", "rudeftmax", "iSchemeStatus", "i_use", "i_type", "i_multx", "i_curves", "i_drawt",
                 "tresunit", "imin", "imax", "tmin", "gnrl_modif", "typemetadata_version", "typemetadata_key",
                 "typemetadata_changeLog", "vmat", "expr")
    element_type = "TypChatoc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("rTp", "a:80", "Time multiplier range", py_name="rTp"),
        DgsProperty("rResetT", "a:80", "Reset time range", py_name="rResetT"),
        DgsProperty("rudeftmin", "a:80", "Minimum time range", py_name="rudeftmin"),
        DgsProperty("rudeftmax", "a:80", "Maximum time range", py_name="rudeftmax"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("i_use", "i", "Use option", py_name="i_use"),
        DgsProperty("i_type", "i", "Characteristic type", py_name="i_type"),
        DgsProperty("i_multx", "i", "Current multiplier option", py_name="i_multx"),
        DgsProperty("i_curves", "i", "Curve count", py_name="i_curves"),
        DgsProperty("i_drawt", "i", "Drawing option", py_name="i_drawt"),
        DgsProperty("tresunit", "i", "Reset time unit", py_name="tresunit"),
        DgsProperty("imin", "r", "Minimum current", py_name="imin"),
        DgsProperty("imax", "r", "Maximum current", py_name="imax"),
        DgsProperty("tmin", "r", "Minimum time", py_name="tmin"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize characteristic fields and variable-length data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.rTp: str = ""
        self.rResetT: str = ""
        self.rudeftmin: str = ""
        self.rudeftmax: str = ""
        self.iSchemeStatus: int = 0
        self.i_use: int = 0
        self.i_type: int = 0
        self.i_multx: int = 0
        self.i_curves: int = 0
        self.i_drawt: int = 0
        self.tresunit: int = 0
        self.imin: float = 0.0
        self.imax: float = 0.0
        self.tmin: float = 0.0
        self.gnrl_modif: int = 0
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.vmat: List[List[float | None]] = list()
        self.expr: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypChatoc:
        """Read the characteristic matrix and expression lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed protection characteristic.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypChatoc = super().parse_line(line, header_map)
        version: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        key: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        change_log: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        if version is not None:
            obj.typemetadata_version = version
        else:
            pass
        if key is not None:
            obj.typemetadata_key = key
        else:
            pass
        if change_log is not None:
            obj.typemetadata_changeLog = change_log
        else:
            pass
        rows: int = _parse_dgs_size(_dgs_get(parts, header_map, "vmat:SIZEROW"))
        columns: int = _parse_dgs_size(_dgs_get(parts, header_map, "vmat:SIZECOL"))
        if rows <= len(header_map) and columns <= len(header_map) and rows * columns <= len(header_map):
            obj.vmat = _parse_dgs_real_matrix(parts, header_map, "vmat")
        else:
            pass
        raw_expr: str | None = _parse_dgs_string_vector(parts, header_map, "expr")
        if raw_expr is not None:
            obj.expr = raw_expr
        else:
            pass
        return obj


class TypToc(DGSElement):
    """PowerFactory time-overcurrent protection type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "sfiec",
                 "sfansi", "rIpset", "rTadder", "rminresptime", "rTshift", "atype", "rTrelblock",
                 "iSchemeStatus", "itaddunit", "imrtunit", "cpslayout", "iunit", "irecltarget", "idirpos",
                 "iextstart", "iincTs", "iresetconf", "ienabled", "tmcunit", "imcunit", "iinclbreakt",
                 "inegout", "iblockmode", "Ts", "Kr", "Tr", "tshifter", "ishifter", "tmultiplier",
                 "imultiplier", "gnrl_modif", "pIref", "pcharac", "prcharac")
    element_type = "TypToc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("sfiec", "a:20", "IEC designation", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "ANSI designation", py_name="sfansi"),
        DgsProperty("rIpset", "a:80", "Current setting expression", py_name="rIpset"),
        DgsProperty("rTadder", "a:80", "Time adder expression", py_name="rTadder"),
        DgsProperty("rminresptime", "a:80", "Minimum response time expression", py_name="rminresptime"),
        DgsProperty("rTshift", "a:80", "Time shift expression", py_name="rTshift"),
        DgsProperty("atype", "a:9", "Characteristic type", py_name="atype"),
        DgsProperty("rTrelblock", "a:80", "Blocking release expression", py_name="rTrelblock"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("itaddunit", "i", "Time adder unit", py_name="itaddunit"),
        DgsProperty("imrtunit", "i", "Minimum response time unit", py_name="imrtunit"),
        DgsProperty("cpslayout", "i", "Characteristic layout", py_name="cpslayout"),
        DgsProperty("iunit", "i", "Current unit option", py_name="iunit"),
        DgsProperty("irecltarget", "i", "Reclosing target", py_name="irecltarget"),
        DgsProperty("idirpos", "i", "Direction option", py_name="idirpos"),
        DgsProperty("iextstart", "i", "External starting option", py_name="iextstart"),
        DgsProperty("iincTs", "i", "Time inclusion option", py_name="iincTs"),
        DgsProperty("iresetconf", "i", "Reset configuration", py_name="iresetconf"),
        DgsProperty("ienabled", "i", "Enabled option", py_name="ienabled"),
        DgsProperty("tmcunit", "i", "Time multiplier unit", py_name="tmcunit"),
        DgsProperty("imcunit", "i", "Current multiplier unit", py_name="imcunit"),
        DgsProperty("iinclbreakt", "i", "Breaker time option", py_name="iinclbreakt"),
        DgsProperty("inegout", "i", "Negated output", py_name="inegout"),
        DgsProperty("iblockmode", "i", "Blocking mode", py_name="iblockmode"),
        DgsProperty("Ts", "r", "Time setting", py_name="Ts"),
        DgsProperty("Kr", "r", "Reset setting", py_name="Kr"),
        DgsProperty("Tr", "r", "Reset time", py_name="Tr"),
        DgsProperty("tshifter", "r", "Time shift", py_name="tshifter"),
        DgsProperty("ishifter", "r", "Current shift", py_name="ishifter"),
        DgsProperty("tmultiplier", "r", "Time multiplier", py_name="tmultiplier"),
        DgsProperty("imultiplier", "r", "Current multiplier", py_name="imultiplier"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("pIref", "p", "Current reference", py_name="pIref"),
    ]

    def __init__(self) -> None:
        """Initialize the time-overcurrent type fields and references.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rIpset: str = ""
        self.rTadder: str = ""
        self.rminresptime: str = ""
        self.rTshift: str = ""
        self.atype: str = ""
        self.rTrelblock: str = ""
        self.iSchemeStatus: int = 0
        self.itaddunit: int = 0
        self.imrtunit: int = 0
        self.cpslayout: int = 0
        self.iunit: int = 0
        self.irecltarget: int = 0
        self.idirpos: int = 0
        self.iextstart: int = 0
        self.iincTs: int = 0
        self.iresetconf: int = 0
        self.ienabled: int = 0
        self.tmcunit: int = 0
        self.imcunit: int = 0
        self.iinclbreakt: int = 0
        self.inegout: int = 0
        self.iblockmode: int = 0
        self.Ts: float = 0.0
        self.Kr: float = 0.0
        self.Tr: float = 0.0
        self.tshifter: float = 0.0
        self.ishifter: float = 0.0
        self.tmultiplier: float = 0.0
        self.imultiplier: float = 0.0
        self.gnrl_modif: int = 0
        self.pIref: str = ""
        self.pcharac: List[str | None] = list()
        self.prcharac: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypToc:
        """Read characteristic references while retaining empty slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed time-overcurrent type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypToc = super().parse_line(line, header_map)
        for name in ("pcharac", "prcharac"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                for index in range(size):
                    raw_ref: str | None = _dgs_get(parts, header_map, f"{name}:{index}")
                    value: str | None = raw_ref.strip() if raw_ref is not None and raw_ref.strip() not in {"", "*"} else None
                    if name == "pcharac":
                        obj.pcharac.append(value)
                    else:
                        obj.prcharac.append(value)
            else:
                pass
        return obj


class RelIoc(DGSElement):
    """PowerFactory instantaneous overcurrent protection element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "outserv", "idir", "iacceptblock", "calcuse", "Ipset", "Ipsetr", "Tset", "Trelblock",
                 "gnrl_modif", "typ_id")
    element_type = "RelIoc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("idir", "i", "Direction option", py_name="idir"),
        DgsProperty("iacceptblock", "i", "Blocking option", py_name="iacceptblock"),
        DgsProperty("calcuse", "i", "Calculation option", py_name="calcuse"),
        DgsProperty("Ipset", "r", "Current setting", py_name="Ipset"),
        DgsProperty("Ipsetr", "r", "Current reset setting", py_name="Ipsetr"),
        DgsProperty("Tset", "r", "Time setting", py_name="Tset"),
        DgsProperty("Trelblock", "r", "Release blocking time", py_name="Trelblock"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the overcurrent protection settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.iacceptblock: int = 0
        self.calcuse: int = 0
        self.Ipset: float = 0.0
        self.Ipsetr: float = 0.0
        self.Tset: float = 0.0
        self.Trelblock: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str = ""


class RelToc(DGSElement):
    """PowerFactory time-overcurrent protection element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "outserv", "idir", "iacceptblock", "ModFrame", "resetdis", "calcuse", "Ipset", "Ipsetr",
                 "Tpset", "ResetT", "udeftmin", "udeftmax", "Tshift", "Tadder", "minresptime", "Trelblock",
                 "gnrl_modif", "typ_id", "pcharac")
    element_type = "RelToc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("idir", "i", "Direction option", py_name="idir"),
        DgsProperty("iacceptblock", "i", "Blocking option", py_name="iacceptblock"),
        DgsProperty("ModFrame", "i", "Model frame option", py_name="ModFrame"),
        DgsProperty("resetdis", "i", "Reset option", py_name="resetdis"),
        DgsProperty("calcuse", "i", "Calculation option", py_name="calcuse"),
        DgsProperty("Ipset", "r", "Current setting", py_name="Ipset"),
        DgsProperty("Ipsetr", "r", "Current reset setting", py_name="Ipsetr"),
        DgsProperty("Tpset", "r", "Time setting", py_name="Tpset"),
        DgsProperty("ResetT", "r", "Reset time", py_name="ResetT"),
        DgsProperty("udeftmin", "r", "Minimum definite time", py_name="udeftmin"),
        DgsProperty("udeftmax", "r", "Maximum definite time", py_name="udeftmax"),
        DgsProperty("Tshift", "r", "Time shift", py_name="Tshift"),
        DgsProperty("Tadder", "r", "Time adder", py_name="Tadder"),
        DgsProperty("minresptime", "r", "Minimum response time", py_name="minresptime"),
        DgsProperty("Trelblock", "r", "Release blocking time", py_name="Trelblock"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
        DgsProperty("pcharac", "p", "Characteristic reference", py_name="pcharac"),
    ]

    def __init__(self) -> None:
        """Initialize the time-overcurrent protection settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.iacceptblock: int = 0
        self.ModFrame: int = 0
        self.resetdis: int = 0
        self.calcuse: int = 0
        self.Ipset: float = 0.0
        self.Ipsetr: float = 0.0
        self.Tpset: float = 0.0
        self.ResetT: float = 0.0
        self.udeftmin: float = 0.0
        self.udeftmax: float = 0.0
        self.Tshift: float = 0.0
        self.Tadder: float = 0.0
        self.minresptime: float = 0.0
        self.Trelblock: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str = ""
        self.pcharac: str = ""


class IntMon(DGSElement):
    """PowerFactory monitor and its selected variables."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "classnm",
                 "filtvar", "filtbus", "iSchemeStatus", "iopt_out", "iopt_all", "iopt_var", "iopt_loc",
                 "iopt_rec", "gnrl_modif", "obj_id", "setFilt", "vars")
    element_type = "IntMon"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("classnm", "a:15", "Monitored class", py_name="classnm"),
        DgsProperty("filtvar", "a:80", "Variable filter", py_name="filtvar"),
        DgsProperty("filtbus", "a:80", "Bus filter", py_name="filtbus"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iopt_out", "i", "Output option", py_name="iopt_out"),
        DgsProperty("iopt_all", "i", "All-object option", py_name="iopt_all"),
        DgsProperty("iopt_var", "i", "Variable option", py_name="iopt_var"),
        DgsProperty("iopt_loc", "i", "Location option", py_name="iopt_loc"),
        DgsProperty("iopt_rec", "i", "Recording option", py_name="iopt_rec"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("obj_id", "p", "Monitored object", py_name="obj_id"),
        DgsProperty("setFilt", "p", "Object filter", py_name="setFilt"),
    ]

    def __init__(self) -> None:
        """Initialize the monitor fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.classnm: str = ""
        self.filtvar: str = ""
        self.filtbus: str = ""
        self.iSchemeStatus: int = 0
        self.iopt_out: int = 0
        self.iopt_all: int = 0
        self.iopt_var: int = 0
        self.iopt_loc: int = 0
        self.iopt_rec: int = 0
        self.gnrl_modif: int = 0
        self.obj_id: str = ""
        self.setFilt: str = ""
        self.vars: List[str] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntMon:
        """Parse the monitored-variable vector, preserving its slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed monitor.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntMon = super().parse_line(line, header_map)
        # A star is a monitor filter wildcard, not a missing-value placeholder.
        class_filter: str | None = _dgs_get(parts, header_map, "classnm")
        variable_filter: str | None = _dgs_get(parts, header_map, "filtvar")
        bus_filter: str | None = _dgs_get(parts, header_map, "filtbus")
        if class_filter is not None:
            obj.classnm = class_filter.strip()
        else:
            pass
        if variable_filter is not None:
            obj.filtvar = variable_filter.strip()
        else:
            pass
        if bus_filter is not None:
            obj.filtbus = bus_filter.strip()
        else:
            pass
        raw_size: str | None = _dgs_get(parts, header_map, "vars:SIZEROW")
        if raw_size is None or raw_size.strip() in {"", "*"}:
            size: int = _infer_dgs_vector_size(header_map, "vars")
        else:
            size = _parse_dgs_size(raw_size)
        if size <= len(header_map) and _infer_dgs_vector_size(header_map, "vars") <= len(header_map):
            for index in range(size):
                value: str | None = _dgs_get(parts, header_map, f"vars:{index}")
                obj.vars.append(value if value is not None else "")
        else:
            pass
        return obj


class ComPython(DGSElement):
    """PowerFactory Python command and its interface definitions."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'addoptions', 'shortDesc', 'version', 'company', 'author', 'iSchemeStatus', 'isRemoteScriptSet', 'tempRemoteExec', 'scriptSourceChoice', 'interfaceVersion', 'order', 'gnrl_modif', 'modifytime', 'digBuiltIn', 'fold_id', 'root_id', 'script_id', 'filePath', 'typemetadata_version', 'typemetadata_key', 'typemetadata_changeLog', 'xScript', 'xDesc', 'xNotes', 'IntType', 'IntName', 'IntExpr', 'IntUnit', 'IntDesc', 'obj_name', 'obj_desc', 'IntResType', 'IntResName', 'IntResExpr', 'IntResUnit', 'IntResDesc', 'obj_id', 'dataExtBlob', 'raw_pfd_payload')
    element_type = "ComPython"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("addoptions", "a:512", "addoptions", py_name="addoptions"),
        DgsProperty("shortDesc", "a:120", "shortDesc", py_name="shortDesc"),
        DgsProperty("version", "a:20", "version", py_name="version"),
        DgsProperty("company", "a:60", "company", py_name="company"),
        DgsProperty("author", "a:60", "author", py_name="author"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("isRemoteScriptSet", "i", "isRemoteScriptSet", py_name="isRemoteScriptSet"),
        DgsProperty("tempRemoteExec", "i", "tempRemoteExec", py_name="tempRemoteExec"),
        DgsProperty("scriptSourceChoice", "i", "scriptSourceChoice", py_name="scriptSourceChoice"),
        DgsProperty("interfaceVersion", "i", "interfaceVersion", py_name="interfaceVersion"),
        DgsProperty("order", "r", "order", py_name="order"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("modifytime", "i", "modifytime", py_name="modifytime"),
        DgsProperty("digBuiltIn", "i", "digBuiltIn", py_name="digBuiltIn"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("script_id", "p", "script_id", py_name="script_id"),
        DgsProperty("filePath", "a", "filePath", py_name="filePath"),
    ]

    def __init__(self) -> None:
        """Initialize Python command fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.addoptions: str = ""
        self.shortDesc: str = ""
        self.version: str = ""
        self.company: str = ""
        self.author: str = ""
        self.iSchemeStatus: int = 0
        self.isRemoteScriptSet: int = 0
        self.tempRemoteExec: int = 0
        self.scriptSourceChoice: int = 0
        self.interfaceVersion: int = 0
        self.order: float = 0.0
        self.gnrl_modif: int = 0
        self.modifytime: int = 0
        self.digBuiltIn: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.script_id: str | None = None
        self.filePath: str = ""
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.xScript: str = ""
        self.xDesc: str = ""
        self.xNotes: str = ""
        self.IntType: List[str] = list()
        self.IntName: List[str] = list()
        self.IntExpr: List[str] = list()
        self.IntUnit: List[str] = list()
        self.IntDesc: List[str] = list()
        self.obj_name: List[str] = list()
        self.obj_desc: List[str] = list()
        self.IntResType: List[str] = list()
        self.IntResName: List[str] = list()
        self.IntResExpr: List[str] = list()
        self.IntResUnit: List[str] = list()
        self.IntResDesc: List[str] = list()
        self.obj_id: List[str | None] = list()
        self.dataExtBlob: bytes = bytes()
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ComPython:
        """Parse script text, interface arrays and references.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed Python command.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ComPython = super().parse_line(line, header_map)
        typemetadata_version_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        if typemetadata_version_text is not None:
            obj.typemetadata_version = typemetadata_version_text
        else:
            pass
        typemetadata_key_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        if typemetadata_key_text is not None:
            obj.typemetadata_key = typemetadata_key_text
        else:
            pass
        typemetadata_changeLog_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        if typemetadata_changeLog_text is not None:
            obj.typemetadata_changeLog = typemetadata_changeLog_text
        else:
            pass
        xScript_text: str | None = _parse_dgs_string_vector(parts, header_map, "xScript")
        if xScript_text is not None:
            obj.xScript = xScript_text
        else:
            pass
        xDesc_text: str | None = _parse_dgs_string_vector(parts, header_map, "xDesc")
        if xDesc_text is not None:
            obj.xDesc = xDesc_text
        else:
            pass
        xNotes_text: str | None = _parse_dgs_string_vector(parts, header_map, "xNotes")
        if xNotes_text is not None:
            obj.xNotes = xNotes_text
        else:
            pass
        obj.IntType = _parse_dgs_text_array(parts, header_map, "IntType")
        obj.IntName = _parse_dgs_text_array(parts, header_map, "IntName")
        obj.IntExpr = _parse_dgs_text_array(parts, header_map, "IntExpr")
        obj.IntUnit = _parse_dgs_text_array(parts, header_map, "IntUnit")
        obj.IntDesc = _parse_dgs_text_array(parts, header_map, "IntDesc")
        obj.obj_name = _parse_dgs_text_array(parts, header_map, "obj_name")
        obj.obj_desc = _parse_dgs_text_array(parts, header_map, "obj_desc")
        obj.IntResType = _parse_dgs_text_array(parts, header_map, "IntResType")
        obj.IntResName = _parse_dgs_text_array(parts, header_map, "IntResName")
        obj.IntResExpr = _parse_dgs_text_array(parts, header_map, "IntResExpr")
        obj.IntResUnit = _parse_dgs_text_array(parts, header_map, "IntResUnit")
        obj.IntResDesc = _parse_dgs_text_array(parts, header_map, "IntResDesc")
        obj.obj_id = _parse_dgs_reference_vector(parts, header_map, "obj_id")
        return obj


class ComDpl(DGSElement):
    """PowerFactory DPL command, source text and parameter definitions."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "addoptions",
        "shortDesc",
        "version",
        "company",
        "author",
        "iSchemeStatus",
        "isRemoteScriptSet",
        "tempRemoteExec",
        "licenceExt",
        "order",
        "gnrl_modif",
        "modifytime",
        "digBuiltIn",
        "script_id",
        "sel_id",
        "obj",
        "typemetadata_version",
        "typemetadata_key",
        "typemetadata_changeLog",
        "xDesc",
        "xScript",
        "xNotes",
        "obj_name",
        "obj_desc",
        "IntType",
        "IntName",
        "IntExpr",
        "IntUnit",
        "IntDesc",
        "IntResType",
        "IntResName",
        "IntResExpr",
        "IntResDynModPar",
        "IntResUnit",
        "IntResDesc",
        "obj_id",
        "encScript",
        "encScriptExt",
        "dataExtBlob",
        "raw_pfd_payload",
    )
    element_type = "ComDpl"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("addoptions", "a:512", "addoptions", py_name="addoptions"),
        DgsProperty("shortDesc", "a:120", "shortDesc", py_name="shortDesc"),
        DgsProperty("version", "a:70", "version", py_name="version"),
        DgsProperty("company", "a:70", "company", py_name="company"),
        DgsProperty("author", "a:70", "author", py_name="author"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("isRemoteScriptSet", "i", "isRemoteScriptSet", py_name="isRemoteScriptSet"),
        DgsProperty("tempRemoteExec", "i", "tempRemoteExec", py_name="tempRemoteExec"),
        DgsProperty("licenceExt", "i", "licenceExt", py_name="licenceExt"),
        DgsProperty("order", "r", "order", py_name="order"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("modifytime", "i", "modifytime", py_name="modifytime"),
        DgsProperty("digBuiltIn", "i", "digBuiltIn", py_name="digBuiltIn"),
        DgsProperty("script_id", "p", "script_id", py_name="script_id"),
        DgsProperty("sel_id", "p", "sel_id", py_name="sel_id"),
        DgsProperty("obj", "p", "obj", py_name="obj"),
    ]

    def __init__(self) -> None:
        """Initialize the script, parameter arrays and references.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.addoptions: str = ""
        self.shortDesc: str = ""
        self.version: str = ""
        self.company: str = ""
        self.author: str = ""
        self.iSchemeStatus: int = 0
        self.isRemoteScriptSet: int = 0
        self.tempRemoteExec: int = 0
        self.licenceExt: int = 0
        self.order: float = 0.0
        self.gnrl_modif: int = 0
        self.modifytime: int = 0
        self.digBuiltIn: int = 0
        self.script_id: str | None = None
        self.sel_id: str | None = None
        self.obj: str | None = None
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.xDesc: str = ""
        self.xScript: str = ""
        self.xNotes: str = ""
        self.obj_name: List[str] = list()
        self.obj_desc: List[str] = list()
        self.IntType: List[str] = list()
        self.IntName: List[str] = list()
        self.IntExpr: List[str] = list()
        self.IntUnit: List[str] = list()
        self.IntDesc: List[str] = list()
        self.IntResType: List[str] = list()
        self.IntResName: List[str] = list()
        self.IntResExpr: List[str] = list()
        self.IntResDynModPar: List[str] = list()
        self.IntResUnit: List[str] = list()
        self.IntResDesc: List[str] = list()
        self.obj_id: List[str | None] = list()
        self.encScript: bytes = bytes()
        self.encScriptExt: bytes = bytes()
        self.dataExtBlob: bytes = bytes()
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ComDpl:
        """Read script lines, parameter arrays and object references.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed DPL command.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ComDpl = super().parse_line(line, header_map)
        obj.typemetadata_version = _parse_dgs_string_vector(parts, header_map, "typemetadata_version") or ""
        obj.typemetadata_key = _parse_dgs_string_vector(parts, header_map, "typemetadata_key") or ""
        obj.typemetadata_changeLog = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog") or ""
        obj.xDesc = _parse_dgs_string_vector(parts, header_map, "xDesc") or ""
        obj.xScript = _parse_dgs_string_vector(parts, header_map, "xScript") or ""
        obj.xNotes = _parse_dgs_string_vector(parts, header_map, "xNotes") or ""
        obj.obj_name = _parse_dgs_text_array(parts, header_map, "obj_name")
        obj.obj_desc = _parse_dgs_text_array(parts, header_map, "obj_desc")
        obj.IntType = _parse_dgs_text_array(parts, header_map, "IntType")
        obj.IntName = _parse_dgs_text_array(parts, header_map, "IntName")
        obj.IntExpr = _parse_dgs_text_array(parts, header_map, "IntExpr")
        obj.IntUnit = _parse_dgs_text_array(parts, header_map, "IntUnit")
        obj.IntDesc = _parse_dgs_text_array(parts, header_map, "IntDesc")
        obj.IntResType = _parse_dgs_text_array(parts, header_map, "IntResType")
        obj.IntResName = _parse_dgs_text_array(parts, header_map, "IntResName")
        obj.IntResExpr = _parse_dgs_text_array(parts, header_map, "IntResExpr")
        obj.IntResDynModPar = _parse_dgs_text_array(parts, header_map, "IntResDynModPar")
        obj.IntResUnit = _parse_dgs_text_array(parts, header_map, "IntResUnit")
        obj.IntResDesc = _parse_dgs_text_array(parts, header_map, "IntResDesc")
        obj.obj_id = _parse_dgs_reference_vector(parts, header_map, "obj_id")
        return obj


class IntFormsel(DGSElement):
    """PowerFactory result-format selection and ordered form references."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "usedfor",
        "iSchemeStatus",
        "gnrl_modif",
        "otar_bas_s",
        "otar_ldf_s",
        "otar_ldf_r",
        "otar_shc_s",
        "otar_shc_r",
        "otar_pro_s",
        "otar_pro_r",
        "otar_hrm_s",
        "otar_hrm_r",
        "otar_rms_s",
        "otar_rms_r",
        "otar_emt_r",
        "otar_opf_s",
        "otar_opf_r",
        "otar_shcf_s",
        "otar_shcf_r",
        "otar_rel_s",
        "otar_sans_s",
        "otar_sans_r",
        "otar_s613_s",
        "form_bas_s",
        "form_ldf_s",
        "form_ldf_r",
        "form_shc_s",
        "form_shc_r",
        "form_pro_s",
        "form_pro_r",
        "form_hrm_s",
        "form_hrm_r",
        "form_rms_s",
        "form_rms_r",
        "form_emt_r",
        "form_opf_s",
        "form_opf_r",
        "form_shcf_s",
        "form_shcf_r",
        "all_forms",
        "brc_forms",
        "nod_forms",
        "form_this",
        "form_rel_s",
        "form_sans_s",
        "form_sans_r",
        "form_s613_s",
    )
    element_type = "IntFormsel"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("usedfor", "a:80", "usedfor", py_name="usedfor"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize format selection fields and vectors.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.usedfor: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.otar_bas_s: str = ""
        self.otar_ldf_s: str = ""
        self.otar_ldf_r: str = ""
        self.otar_shc_s: str = ""
        self.otar_shc_r: str = ""
        self.otar_pro_s: str = ""
        self.otar_pro_r: str = ""
        self.otar_hrm_s: str = ""
        self.otar_hrm_r: str = ""
        self.otar_rms_s: str = ""
        self.otar_rms_r: str = ""
        self.otar_emt_r: str = ""
        self.otar_opf_s: str = ""
        self.otar_opf_r: str = ""
        self.otar_shcf_s: str = ""
        self.otar_shcf_r: str = ""
        self.otar_rel_s: str = ""
        self.otar_sans_s: str = ""
        self.otar_sans_r: str = ""
        self.otar_s613_s: str = ""
        self.form_bas_s: List[str | None] = list()
        self.form_ldf_s: List[str | None] = list()
        self.form_ldf_r: List[str | None] = list()
        self.form_shc_s: List[str | None] = list()
        self.form_shc_r: List[str | None] = list()
        self.form_pro_s: List[str | None] = list()
        self.form_pro_r: List[str | None] = list()
        self.form_hrm_s: List[str | None] = list()
        self.form_hrm_r: List[str | None] = list()
        self.form_rms_s: List[str | None] = list()
        self.form_rms_r: List[str | None] = list()
        self.form_emt_r: List[str | None] = list()
        self.form_opf_s: List[str | None] = list()
        self.form_opf_r: List[str | None] = list()
        self.form_shcf_s: List[str | None] = list()
        self.form_shcf_r: List[str | None] = list()
        self.all_forms: List[str | None] = list()
        self.brc_forms: List[str | None] = list()
        self.nod_forms: List[str | None] = list()
        self.form_this: List[str | None] = list()
        self.form_rel_s: List[str | None] = list()
        self.form_sans_s: List[str | None] = list()
        self.form_sans_r: List[str | None] = list()
        self.form_s613_s: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntFormsel:
        """Read selection text and reference vectors with their empty slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed format selection.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntFormsel = super().parse_line(line, header_map)
        obj.otar_bas_s = _parse_dgs_string_vector(parts, header_map, "otar_bas_s") or ""
        obj.otar_ldf_s = _parse_dgs_string_vector(parts, header_map, "otar_ldf_s") or ""
        obj.otar_ldf_r = _parse_dgs_string_vector(parts, header_map, "otar_ldf_r") or ""
        obj.otar_shc_s = _parse_dgs_string_vector(parts, header_map, "otar_shc_s") or ""
        obj.otar_shc_r = _parse_dgs_string_vector(parts, header_map, "otar_shc_r") or ""
        obj.otar_pro_s = _parse_dgs_string_vector(parts, header_map, "otar_pro_s") or ""
        obj.otar_pro_r = _parse_dgs_string_vector(parts, header_map, "otar_pro_r") or ""
        obj.otar_hrm_s = _parse_dgs_string_vector(parts, header_map, "otar_hrm_s") or ""
        obj.otar_hrm_r = _parse_dgs_string_vector(parts, header_map, "otar_hrm_r") or ""
        obj.otar_rms_s = _parse_dgs_string_vector(parts, header_map, "otar_rms_s") or ""
        obj.otar_rms_r = _parse_dgs_string_vector(parts, header_map, "otar_rms_r") or ""
        obj.otar_emt_r = _parse_dgs_string_vector(parts, header_map, "otar_emt_r") or ""
        obj.otar_opf_s = _parse_dgs_string_vector(parts, header_map, "otar_opf_s") or ""
        obj.otar_opf_r = _parse_dgs_string_vector(parts, header_map, "otar_opf_r") or ""
        obj.otar_shcf_s = _parse_dgs_string_vector(parts, header_map, "otar_shcf_s") or ""
        obj.otar_shcf_r = _parse_dgs_string_vector(parts, header_map, "otar_shcf_r") or ""
        obj.otar_rel_s = _parse_dgs_string_vector(parts, header_map, "otar_rel_s") or ""
        obj.otar_sans_s = _parse_dgs_string_vector(parts, header_map, "otar_sans_s") or ""
        obj.otar_sans_r = _parse_dgs_string_vector(parts, header_map, "otar_sans_r") or ""
        obj.otar_s613_s = _parse_dgs_string_vector(parts, header_map, "otar_s613_s") or ""
        obj.form_bas_s = _parse_dgs_reference_vector(parts, header_map, "form_bas_s")
        obj.form_ldf_s = _parse_dgs_reference_vector(parts, header_map, "form_ldf_s")
        obj.form_ldf_r = _parse_dgs_reference_vector(parts, header_map, "form_ldf_r")
        obj.form_shc_s = _parse_dgs_reference_vector(parts, header_map, "form_shc_s")
        obj.form_shc_r = _parse_dgs_reference_vector(parts, header_map, "form_shc_r")
        obj.form_pro_s = _parse_dgs_reference_vector(parts, header_map, "form_pro_s")
        obj.form_pro_r = _parse_dgs_reference_vector(parts, header_map, "form_pro_r")
        obj.form_hrm_s = _parse_dgs_reference_vector(parts, header_map, "form_hrm_s")
        obj.form_hrm_r = _parse_dgs_reference_vector(parts, header_map, "form_hrm_r")
        obj.form_rms_s = _parse_dgs_reference_vector(parts, header_map, "form_rms_s")
        obj.form_rms_r = _parse_dgs_reference_vector(parts, header_map, "form_rms_r")
        obj.form_emt_r = _parse_dgs_reference_vector(parts, header_map, "form_emt_r")
        obj.form_opf_s = _parse_dgs_reference_vector(parts, header_map, "form_opf_s")
        obj.form_opf_r = _parse_dgs_reference_vector(parts, header_map, "form_opf_r")
        obj.form_shcf_s = _parse_dgs_reference_vector(parts, header_map, "form_shcf_s")
        obj.form_shcf_r = _parse_dgs_reference_vector(parts, header_map, "form_shcf_r")
        obj.all_forms = _parse_dgs_reference_vector(parts, header_map, "all_forms")
        obj.brc_forms = _parse_dgs_reference_vector(parts, header_map, "brc_forms")
        obj.nod_forms = _parse_dgs_reference_vector(parts, header_map, "nod_forms")
        obj.form_this = _parse_dgs_reference_vector(parts, header_map, "form_this")
        obj.form_rel_s = _parse_dgs_reference_vector(parts, header_map, "form_rel_s")
        obj.form_sans_s = _parse_dgs_reference_vector(parts, header_map, "form_sans_s")
        obj.form_sans_r = _parse_dgs_reference_vector(parts, header_map, "form_sans_r")
        obj.form_s613_s = _parse_dgs_reference_vector(parts, header_map, "form_s613_s")
        return obj


class IntForm(DGSElement):
    """PowerFactory diagram result-format definition."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "otarget",
                 "module", "subtar", "scriptname", "formName", "usercalc", "iSchemeStatus", "extLstr",
                 "gnrl_modif", "modulesym", "modulerst", "modulesymEx1", "modulerstEx1", "lstr")
    element_type = "IntForm"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("otarget", "a:15", "Target", py_name="otarget"),
        DgsProperty("module", "a:160", "Module", py_name="module"),
        DgsProperty("subtar", "a:80", "Subtarget", py_name="subtar"),
        DgsProperty("scriptname", "a:80", "Script name", py_name="scriptname"),
        DgsProperty("formName", "a:80", "Format name", py_name="formName"),
        DgsProperty("usercalc", "a:30", "User calculation", py_name="usercalc"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("extLstr", "i", "External format option", py_name="extLstr"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("modulesym", "i", "Symmetric module flags", py_name="modulesym"),
        DgsProperty("modulerst", "i", "Result module flags", py_name="modulerst"),
        DgsProperty("modulesymEx1", "i", "Extended symmetric module flags", py_name="modulesymEx1"),
        DgsProperty("modulerstEx1", "i", "Extended result module flags", py_name="modulerstEx1"),
    ]

    def __init__(self) -> None:
        """Initialize the format definition fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.otarget: str = ""
        self.module: str = ""
        self.subtar: str = ""
        self.scriptname: str = ""
        self.formName: str = ""
        self.usercalc: str = ""
        self.iSchemeStatus: int = 0
        self.extLstr: int = 0
        self.gnrl_modif: int = 0
        self.modulesym: int = 0
        self.modulerst: int = 0
        self.modulesymEx1: int = 0
        self.modulerstEx1: int = 0
        self.lstr: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntForm:
        """Read scalar or row-vector format text without stripping its spacing.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed format definition.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntForm = super().parse_line(line, header_map)
        scalar: str | None = _dgs_get(parts, header_map, "lstr")
        if scalar is not None:
            obj.lstr = scalar
        else:
            raw_size: str | None = _dgs_get(parts, header_map, "lstr:SIZEROW")
            size: int = _parse_dgs_size(raw_size)
            if size <= len(header_map):
                lines: List[str] = list()
                for index in range(size):
                    value: str | None = _dgs_get(parts, header_map, f"lstr:{index}")
                    lines.append(value if value is not None else "")
                obj.lstr = "\n".join(lines)
            else:
                pass
        return obj


class IntGrflayer(DGSElement):
    """PowerFactory diagram layer and its visual settings."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "actionTargetSymbolDesc",
        "iSchemeStatus",
        "layerId",
        "layerType",
        "systemLayer",
        "cSystemLayer",
        "cElementLayer",
        "cImageLayer",
        "cGeoLayer",
        "cFilterLayer",
        "iVis",
        "isNetworkTargetLayer",
        "layerColour",
        "defineMinZoom",
        "defineMinGeographicScale",
        "minZoomSchematic",
        "minGeographicScale",
        "defineMaxZoom",
        "defineMaxGeographicScale",
        "maxZoomSchematic",
        "maxGeographicScale",
        "allowInteraction",
        "actFiltLay",
        "showResultLegend",
        "showColorLegend",
        "mapProvider",
        "mapLayer",
        "localMapScaleLimit",
        "localMapEpsgCode",
        "iSetImageRect",
        "keepImageRatio",
        "isTargetLayer",
        "iInvariant",
        "actionTargetObjectType",
        "processImages",
        "imageOpacity",
        "imageSaturation",
        "imageBrightness",
        "drawPlotBackground",
        "plotBackgroundColor",
        "loadGenPQS",
        "loadGenForSubstats",
        "loadGenForTrafStats",
        "loadGenShowLoads",
        "loadGenLoadColor",
        "loadGenLoadType",
        "loadGenShowGens",
        "loadGenGenColor",
        "loadGenOpacity",
        "showHostingCap",
        "hostingCapColor",
        "bayShow",
        "bayLineStyle",
        "bayBrushStyle",
        "bayColor",
        "bayOpacity",
        "siteShow",
        "siteLineStyle",
        "siteBrushStyle",
        "siteColor",
        "siteOpacity",
        "interArrowsShow",
        "interPQ",
        "interColorP",
        "interColorQ",
        "decimalsPQ",
        "interNodesShow",
        "interNodesLineStyle",
        "interBrushStyle",
        "rOrder",
        "imageBottomLeftX",
        "imageBottomLeftY",
        "imageTopRightX",
        "imageTopRightY",
        "loadGenCircleScale",
        "hostCapCircleScale",
        "bayLineWidth",
        "siteLineWidth",
        "interSizeFactor",
        "interNodesLineWidth",
        "plotBackgroundOpacity",
        "gnrl_modif",
        "multiMapLayerConfStr",
        "annotationElementsStr",
        "localMapCatalogFile",
        "backgroundImageFile",
        "filterPtr",
        "mapProviderUrl",
        "pIntGrfnet",
        "loadGenPrioColsR",
        "loadGenPrioScalsR",
    )
    element_type = "IntGrflayer"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("actionTargetSymbolDesc", "a:120", "actionTargetSymbolDesc", py_name="actionTargetSymbolDesc"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("layerId", "i", "layerId", py_name="layerId"),
        DgsProperty("layerType", "i", "layerType", py_name="layerType"),
        DgsProperty("systemLayer", "i", "systemLayer", py_name="systemLayer"),
        DgsProperty("cSystemLayer", "i", "cSystemLayer", py_name="cSystemLayer"),
        DgsProperty("cElementLayer", "i", "cElementLayer", py_name="cElementLayer"),
        DgsProperty("cImageLayer", "i", "cImageLayer", py_name="cImageLayer"),
        DgsProperty("cGeoLayer", "i", "cGeoLayer", py_name="cGeoLayer"),
        DgsProperty("cFilterLayer", "i", "cFilterLayer", py_name="cFilterLayer"),
        DgsProperty("iVis", "i", "iVis", py_name="iVis"),
        DgsProperty("isNetworkTargetLayer", "i", "isNetworkTargetLayer", py_name="isNetworkTargetLayer"),
        DgsProperty("layerColour", "i", "layerColour", py_name="layerColour"),
        DgsProperty("defineMinZoom", "i", "defineMinZoom", py_name="defineMinZoom"),
        DgsProperty("defineMinGeographicScale", "i", "defineMinGeographicScale", py_name="defineMinGeographicScale"),
        DgsProperty("minZoomSchematic", "i", "minZoomSchematic", py_name="minZoomSchematic"),
        DgsProperty("minGeographicScale", "i", "minGeographicScale", py_name="minGeographicScale"),
        DgsProperty("defineMaxZoom", "i", "defineMaxZoom", py_name="defineMaxZoom"),
        DgsProperty("defineMaxGeographicScale", "i", "defineMaxGeographicScale", py_name="defineMaxGeographicScale"),
        DgsProperty("maxZoomSchematic", "i", "maxZoomSchematic", py_name="maxZoomSchematic"),
        DgsProperty("maxGeographicScale", "i", "maxGeographicScale", py_name="maxGeographicScale"),
        DgsProperty("allowInteraction", "i", "allowInteraction", py_name="allowInteraction"),
        DgsProperty("actFiltLay", "i", "actFiltLay", py_name="actFiltLay"),
        DgsProperty("showResultLegend", "i", "showResultLegend", py_name="showResultLegend"),
        DgsProperty("showColorLegend", "i", "showColorLegend", py_name="showColorLegend"),
        DgsProperty("mapProvider", "i", "mapProvider", py_name="mapProvider"),
        DgsProperty("mapLayer", "i", "mapLayer", py_name="mapLayer"),
        DgsProperty("localMapScaleLimit", "i", "localMapScaleLimit", py_name="localMapScaleLimit"),
        DgsProperty("localMapEpsgCode", "i", "localMapEpsgCode", py_name="localMapEpsgCode"),
        DgsProperty("iSetImageRect", "i", "iSetImageRect", py_name="iSetImageRect"),
        DgsProperty("keepImageRatio", "i", "keepImageRatio", py_name="keepImageRatio"),
        DgsProperty("isTargetLayer", "i", "isTargetLayer", py_name="isTargetLayer"),
        DgsProperty("iInvariant", "i", "iInvariant", py_name="iInvariant"),
        DgsProperty("actionTargetObjectType", "i", "actionTargetObjectType", py_name="actionTargetObjectType"),
        DgsProperty("processImages", "i", "processImages", py_name="processImages"),
        DgsProperty("imageOpacity", "i", "imageOpacity", py_name="imageOpacity"),
        DgsProperty("imageSaturation", "i", "imageSaturation", py_name="imageSaturation"),
        DgsProperty("imageBrightness", "i", "imageBrightness", py_name="imageBrightness"),
        DgsProperty("drawPlotBackground", "i", "drawPlotBackground", py_name="drawPlotBackground"),
        DgsProperty("plotBackgroundColor", "i", "plotBackgroundColor", py_name="plotBackgroundColor"),
        DgsProperty("loadGenPQS", "i", "loadGenPQS", py_name="loadGenPQS"),
        DgsProperty("loadGenForSubstats", "i", "loadGenForSubstats", py_name="loadGenForSubstats"),
        DgsProperty("loadGenForTrafStats", "i", "loadGenForTrafStats", py_name="loadGenForTrafStats"),
        DgsProperty("loadGenShowLoads", "i", "loadGenShowLoads", py_name="loadGenShowLoads"),
        DgsProperty("loadGenLoadColor", "i", "loadGenLoadColor", py_name="loadGenLoadColor"),
        DgsProperty("loadGenLoadType", "i", "loadGenLoadType", py_name="loadGenLoadType"),
        DgsProperty("loadGenShowGens", "i", "loadGenShowGens", py_name="loadGenShowGens"),
        DgsProperty("loadGenGenColor", "i", "loadGenGenColor", py_name="loadGenGenColor"),
        DgsProperty("loadGenOpacity", "i", "loadGenOpacity", py_name="loadGenOpacity"),
        DgsProperty("showHostingCap", "i", "showHostingCap", py_name="showHostingCap"),
        DgsProperty("hostingCapColor", "i", "hostingCapColor", py_name="hostingCapColor"),
        DgsProperty("bayShow", "i", "bayShow", py_name="bayShow"),
        DgsProperty("bayLineStyle", "i", "bayLineStyle", py_name="bayLineStyle"),
        DgsProperty("bayBrushStyle", "i", "bayBrushStyle", py_name="bayBrushStyle"),
        DgsProperty("bayColor", "i", "bayColor", py_name="bayColor"),
        DgsProperty("bayOpacity", "i", "bayOpacity", py_name="bayOpacity"),
        DgsProperty("siteShow", "i", "siteShow", py_name="siteShow"),
        DgsProperty("siteLineStyle", "i", "siteLineStyle", py_name="siteLineStyle"),
        DgsProperty("siteBrushStyle", "i", "siteBrushStyle", py_name="siteBrushStyle"),
        DgsProperty("siteColor", "i", "siteColor", py_name="siteColor"),
        DgsProperty("siteOpacity", "i", "siteOpacity", py_name="siteOpacity"),
        DgsProperty("interArrowsShow", "i", "interArrowsShow", py_name="interArrowsShow"),
        DgsProperty("interPQ", "i", "interPQ", py_name="interPQ"),
        DgsProperty("interColorP", "i", "interColorP", py_name="interColorP"),
        DgsProperty("interColorQ", "i", "interColorQ", py_name="interColorQ"),
        DgsProperty("decimalsPQ", "i", "decimalsPQ", py_name="decimalsPQ"),
        DgsProperty("interNodesShow", "i", "interNodesShow", py_name="interNodesShow"),
        DgsProperty("interNodesLineStyle", "i", "interNodesLineStyle", py_name="interNodesLineStyle"),
        DgsProperty("interBrushStyle", "i", "interBrushStyle", py_name="interBrushStyle"),
        DgsProperty("rOrder", "r", "rOrder", py_name="rOrder"),
        DgsProperty("imageBottomLeftX", "r", "imageBottomLeftX", py_name="imageBottomLeftX"),
        DgsProperty("imageBottomLeftY", "r", "imageBottomLeftY", py_name="imageBottomLeftY"),
        DgsProperty("imageTopRightX", "r", "imageTopRightX", py_name="imageTopRightX"),
        DgsProperty("imageTopRightY", "r", "imageTopRightY", py_name="imageTopRightY"),
        DgsProperty("loadGenCircleScale", "r", "loadGenCircleScale", py_name="loadGenCircleScale"),
        DgsProperty("hostCapCircleScale", "r", "hostCapCircleScale", py_name="hostCapCircleScale"),
        DgsProperty("bayLineWidth", "r", "bayLineWidth", py_name="bayLineWidth"),
        DgsProperty("siteLineWidth", "r", "siteLineWidth", py_name="siteLineWidth"),
        DgsProperty("interSizeFactor", "r", "interSizeFactor", py_name="interSizeFactor"),
        DgsProperty("interNodesLineWidth", "r", "interNodesLineWidth", py_name="interNodesLineWidth"),
        DgsProperty("plotBackgroundOpacity", "r", "plotBackgroundOpacity", py_name="plotBackgroundOpacity"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("multiMapLayerConfStr", "a", "multiMapLayerConfStr", py_name="multiMapLayerConfStr"),
        DgsProperty("annotationElementsStr", "a", "annotationElementsStr", py_name="annotationElementsStr"),
        DgsProperty("localMapCatalogFile", "a", "localMapCatalogFile", py_name="localMapCatalogFile"),
        DgsProperty("backgroundImageFile", "a", "backgroundImageFile", py_name="backgroundImageFile"),
        DgsProperty("filterPtr", "p", "filterPtr", py_name="filterPtr"),
        DgsProperty("mapProviderUrl", "p", "mapProviderUrl", py_name="mapProviderUrl"),
        DgsProperty("pIntGrfnet", "p", "pIntGrfnet", py_name="pIntGrfnet"),
    ]

    def __init__(self) -> None:
        """Initialize the diagram-layer fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.actionTargetSymbolDesc: str = ""
        self.iSchemeStatus: int = 0
        self.layerId: int = 0
        self.layerType: int = 0
        self.systemLayer: int = 0
        self.cSystemLayer: int = 0
        self.cElementLayer: int = 0
        self.cImageLayer: int = 0
        self.cGeoLayer: int = 0
        self.cFilterLayer: int = 0
        self.iVis: int = 0
        self.isNetworkTargetLayer: int = 0
        self.layerColour: int = 0
        self.defineMinZoom: int = 0
        self.defineMinGeographicScale: int = 0
        self.minZoomSchematic: int = 0
        self.minGeographicScale: int = 0
        self.defineMaxZoom: int = 0
        self.defineMaxGeographicScale: int = 0
        self.maxZoomSchematic: int = 0
        self.maxGeographicScale: int = 0
        self.allowInteraction: int = 0
        self.actFiltLay: int = 0
        self.showResultLegend: int = 0
        self.showColorLegend: int = 0
        self.mapProvider: int = 0
        self.mapLayer: int = 0
        self.localMapScaleLimit: int = 0
        self.localMapEpsgCode: int = 0
        self.iSetImageRect: int = 0
        self.keepImageRatio: int = 0
        self.isTargetLayer: int = 0
        self.iInvariant: int = 0
        self.actionTargetObjectType: int = 0
        self.processImages: int = 0
        self.imageOpacity: int = 0
        self.imageSaturation: int = 0
        self.imageBrightness: int = 0
        self.drawPlotBackground: int = 0
        self.plotBackgroundColor: int = 0
        self.loadGenPQS: int = 0
        self.loadGenForSubstats: int = 0
        self.loadGenForTrafStats: int = 0
        self.loadGenShowLoads: int = 0
        self.loadGenLoadColor: int = 0
        self.loadGenLoadType: int = 0
        self.loadGenShowGens: int = 0
        self.loadGenGenColor: int = 0
        self.loadGenOpacity: int = 0
        self.showHostingCap: int = 0
        self.hostingCapColor: int = 0
        self.bayShow: int = 0
        self.bayLineStyle: int = 0
        self.bayBrushStyle: int = 0
        self.bayColor: int = 0
        self.bayOpacity: int = 0
        self.siteShow: int = 0
        self.siteLineStyle: int = 0
        self.siteBrushStyle: int = 0
        self.siteColor: int = 0
        self.siteOpacity: int = 0
        self.interArrowsShow: int = 0
        self.interPQ: int = 0
        self.interColorP: int = 0
        self.interColorQ: int = 0
        self.decimalsPQ: int = 0
        self.interNodesShow: int = 0
        self.interNodesLineStyle: int = 0
        self.interBrushStyle: int = 0
        self.rOrder: float = 0.0
        self.imageBottomLeftX: float = 0.0
        self.imageBottomLeftY: float = 0.0
        self.imageTopRightX: float = 0.0
        self.imageTopRightY: float = 0.0
        self.loadGenCircleScale: float = 0.0
        self.hostCapCircleScale: float = 0.0
        self.bayLineWidth: float = 0.0
        self.siteLineWidth: float = 0.0
        self.interSizeFactor: float = 0.0
        self.interNodesLineWidth: float = 0.0
        self.plotBackgroundOpacity: float = 0.0
        self.gnrl_modif: int = 0
        self.multiMapLayerConfStr: str = ""
        self.annotationElementsStr: str = ""
        self.localMapCatalogFile: str = ""
        self.backgroundImageFile: str = ""
        self.filterPtr: str | None = None
        self.mapProviderUrl: str | None = None
        self.pIntGrfnet: str | None = None
        self.loadGenPrioColsR: List[float | None] = list()
        self.loadGenPrioScalsR: List[float | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntGrflayer:
        """Read layer text and numeric vectors without losing whitespace.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed diagram layer.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntGrflayer = super().parse_line(line, header_map)
        multiMapLayerConfStr: str | None = _dgs_get(parts, header_map, "multiMapLayerConfStr")
        if multiMapLayerConfStr is not None:
            obj.multiMapLayerConfStr = multiMapLayerConfStr
        else:
            pass
        annotationElementsStr: str | None = _dgs_get(parts, header_map, "annotationElementsStr")
        if annotationElementsStr is not None:
            obj.annotationElementsStr = annotationElementsStr
        else:
            pass
        localMapCatalogFile: str | None = _dgs_get(parts, header_map, "localMapCatalogFile")
        if localMapCatalogFile is not None:
            obj.localMapCatalogFile = localMapCatalogFile
        else:
            pass
        backgroundImageFile: str | None = _dgs_get(parts, header_map, "backgroundImageFile")
        if backgroundImageFile is not None:
            obj.backgroundImageFile = backgroundImageFile
        else:
            pass
        for name in ("loadGenPrioColsR", "loadGenPrioScalsR"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                if name == "loadGenPrioColsR":
                    obj.loadGenPrioColsR = _parse_dgs_float_vector(parts, header_map, name)
                else:
                    obj.loadGenPrioScalsR = _parse_dgs_float_vector(parts, header_map, name)
            else:
                pass
        return obj


class VisButton(DGSElement):
    """PowerFactory diagram button, including its action and target."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "Variable",
                 "aleg", "caption", "iSchemeStatus", "FrmVis", "Depth", "iBordFont", "ishort", "ileg",
                 "show_cap", "action", "Font", "color", "inv", "iedit", "temp", "iFreeze", "iExecMode",
                 "Stack", "gnrl_modif", "pObj", "pCmd", "Position", "raw_pfd_payload")
    element_type = "VisButton"
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("Variable", "a:512", "Variable", py_name="Variable"),
        DgsProperty("aleg", "a:512", "Legend", py_name="aleg"),
        DgsProperty("caption", "a:80", "Caption", py_name="caption"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("FrmVis", "i", "Frame visibility", py_name="FrmVis"),
        DgsProperty("Depth", "i", "Depth", py_name="Depth"),
        DgsProperty("iBordFont", "i", "Border font", py_name="iBordFont"),
        DgsProperty("ishort", "i", "Short display", py_name="ishort"),
        DgsProperty("ileg", "i", "Legend display", py_name="ileg"),
        DgsProperty("show_cap", "i", "Caption display", py_name="show_cap"),
        DgsProperty("action", "i", "Button action", py_name="action"),
        DgsProperty("Font", "i", "Font", py_name="Font"),
        DgsProperty("color", "i", "Colour", py_name="color"),
        DgsProperty("inv", "i", "Invert display", py_name="inv"),
        DgsProperty("iedit", "i", "Editing option", py_name="iedit"),
        DgsProperty("temp", "i", "Temporary flag", py_name="temp"),
        DgsProperty("iFreeze", "i", "Freeze option", py_name="iFreeze"),
        DgsProperty("iExecMode", "i", "Execution mode", py_name="iExecMode"),
        DgsProperty("Stack", "r", "Stack position", py_name="Stack"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("pObj", "p", "Target object", py_name="pObj"),
        DgsProperty("pCmd", "p", "Command", py_name="pCmd"),
    ]

    def __init__(self) -> None:
        """Initialize button data.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.Variable: str = ""
        self.aleg: str = ""
        self.caption: str = ""
        self.iSchemeStatus: int = 0
        self.FrmVis: int = 0
        self.Depth: int = 0
        self.iBordFont: int = 0
        self.ishort: int = 0
        self.ileg: int = 0
        self.show_cap: int = 0
        self.action: int = 0
        self.Font: int = 0
        self.color: int = 0
        self.inv: int = 0
        self.iedit: int = 0
        self.temp: int = 0
        self.iFreeze: int = 0
        self.iExecMode: int = 0
        self.Stack: float = 0.0
        self.gnrl_modif: int = 0
        self.pObj: str | None = None
        self.pCmd: str | None = None
        self.Position: List[float | None] = list()
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> VisButton:
        """Read button data and up to four position coordinates.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed button.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: VisButton = super().parse_line(line, header_map)
        count: int = _infer_dgs_vector_size(header_map, "Position")
        raw_size: str | None = _dgs_get(parts, header_map, "Position:SIZEROW")
        if raw_size is not None and raw_size.strip() not in {"", "*"}:
            count = max(count, _parse_dgs_size(raw_size))
        else:
            pass
        if count <= 4:
            obj.Position = _parse_dgs_float_vector(parts, header_map, "Position")
        else:
            pass
        return obj


class VisTitle(DGSElement):
    """PowerFactory graphic title, its position and title-block reference."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "FrmVis", "Depth", "iBordFont", "iFont", "iSize", "iPosInd", "Stack", "gnrl_modif", "SetTit",
                 "Position")
    element_type = "VisTitle"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("FrmVis", "i", "Frame visibility", py_name="FrmVis"),
        DgsProperty("Depth", "i", "Depth", py_name="Depth"),
        DgsProperty("iBordFont", "i", "Border font", py_name="iBordFont"),
        DgsProperty("iFont", "i", "Font", py_name="iFont"),
        DgsProperty("iSize", "i", "Font size", py_name="iSize"),
        DgsProperty("iPosInd", "i", "Position option", py_name="iPosInd"),
        DgsProperty("Stack", "r", "Stack position", py_name="Stack"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("SetTit", "p", "Title settings", py_name="SetTit"),
    ]

    def __init__(self) -> None:
        """Initialize title appearance, position and reference.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.FrmVis: int = 0
        self.Depth: int = 0
        self.iBordFont: int = 0
        self.iFont: int = 0
        self.iSize: int = 0
        self.iPosInd: int = 0
        self.Stack: float = 0.0
        self.gnrl_modif: int = 0
        self.SetTit: str | None = None
        self.Position: List[float | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> VisTitle:
        """Read fixed-position coordinates without losing missing slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed graphic title.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: VisTitle = super().parse_line(line, header_map)
        count: int = _infer_dgs_vector_size(header_map, "Position")
        raw_size: str | None = _dgs_get(parts, header_map, "Position:SIZEROW")
        if raw_size is not None and raw_size.strip() not in {"", "*"}:
            count = max(count, _parse_dgs_size(raw_size))
        else:
            pass
        if count <= 4:
            obj.Position = _parse_dgs_float_vector(parts, header_map, "Position")
        else:
            pass
        return obj


class PltAxis(DGSElement):
    """PowerFactory plot axis settings."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "axisDimension",
        "axisIndex",
        "axisMode",
        "axisTimeUnit",
        "axisDateFormat",
        "axisTimeOfDayFormat",
        "axisFrequencyUnit",
        "scaleType",
        "scaleRelativeMargin",
        "limitMinimumToOrigin",
        "centreOrigin",
        "scaleToIntExponents",
        "scaleOnDataChange",
        "scaleDuringLivePlot",
        "scaleConsiderConstants",
        "scaleConsiderCharacteristics",
        "scaleConsiderCalculated",
        "vectorCoords",
        "majorTickExtent",
        "majorGridlineStyle",
        "majorGridlineWidth",
        "majorGridlineColor",
        "minorTickExtent",
        "minorGridlineStyle",
        "minorGridlineWidth",
        "minorGridlineColor",
        "axisLineStyle",
        "axisLineWidth",
        "axisLineColor",
        "tickPositionFrame",
        "keepTicksCongruent",
        "useAutoTickSettings",
        "majorTickTimeStep",
        "majorTickTimeUnit",
        "minorTickTimeStep",
        "minorTickTimeUnit",
        "majorTickCount",
        "minorTickCount",
        "fontID",
        "labelColor",
        "showUnit",
        "numFormatMode",
        "numFormatDigits",
        "numFormatDecimals",
        "numExponentCase",
        "numFormatShowPlus",
        "rangeMin",
        "rangeMax",
        "rangeExponentMin",
        "rangeExponentMax",
        "tickReferenceValue",
        "majorTickStep",
        "minorTickStep",
        "labelOffset",
        "discreteTextAngle",
        "gnrl_modif",
    )
    element_type = "PltAxis"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("axisDimension", "i", "axisDimension", py_name="axisDimension"),
        DgsProperty("axisIndex", "i", "axisIndex", py_name="axisIndex"),
        DgsProperty("axisMode", "i", "axisMode", py_name="axisMode"),
        DgsProperty("axisTimeUnit", "i", "axisTimeUnit", py_name="axisTimeUnit"),
        DgsProperty("axisDateFormat", "i", "axisDateFormat", py_name="axisDateFormat"),
        DgsProperty("axisTimeOfDayFormat", "i", "axisTimeOfDayFormat", py_name="axisTimeOfDayFormat"),
        DgsProperty("axisFrequencyUnit", "i", "axisFrequencyUnit", py_name="axisFrequencyUnit"),
        DgsProperty("scaleType", "i", "scaleType", py_name="scaleType"),
        DgsProperty("scaleRelativeMargin", "i", "scaleRelativeMargin", py_name="scaleRelativeMargin"),
        DgsProperty("limitMinimumToOrigin", "i", "limitMinimumToOrigin", py_name="limitMinimumToOrigin"),
        DgsProperty("centreOrigin", "i", "centreOrigin", py_name="centreOrigin"),
        DgsProperty("scaleToIntExponents", "i", "scaleToIntExponents", py_name="scaleToIntExponents"),
        DgsProperty("scaleOnDataChange", "i", "scaleOnDataChange", py_name="scaleOnDataChange"),
        DgsProperty("scaleDuringLivePlot", "i", "scaleDuringLivePlot", py_name="scaleDuringLivePlot"),
        DgsProperty("scaleConsiderConstants", "i", "scaleConsiderConstants", py_name="scaleConsiderConstants"),
        DgsProperty("scaleConsiderCharacteristics", "i", "scaleConsiderCharacteristics", py_name="scaleConsiderCharacteristics"),
        DgsProperty("scaleConsiderCalculated", "i", "scaleConsiderCalculated", py_name="scaleConsiderCalculated"),
        DgsProperty("vectorCoords", "i", "vectorCoords", py_name="vectorCoords"),
        DgsProperty("majorTickExtent", "i", "majorTickExtent", py_name="majorTickExtent"),
        DgsProperty("majorGridlineStyle", "i", "majorGridlineStyle", py_name="majorGridlineStyle"),
        DgsProperty("majorGridlineWidth", "i", "majorGridlineWidth", py_name="majorGridlineWidth"),
        DgsProperty("majorGridlineColor", "i", "majorGridlineColor", py_name="majorGridlineColor"),
        DgsProperty("minorTickExtent", "i", "minorTickExtent", py_name="minorTickExtent"),
        DgsProperty("minorGridlineStyle", "i", "minorGridlineStyle", py_name="minorGridlineStyle"),
        DgsProperty("minorGridlineWidth", "i", "minorGridlineWidth", py_name="minorGridlineWidth"),
        DgsProperty("minorGridlineColor", "i", "minorGridlineColor", py_name="minorGridlineColor"),
        DgsProperty("axisLineStyle", "i", "axisLineStyle", py_name="axisLineStyle"),
        DgsProperty("axisLineWidth", "i", "axisLineWidth", py_name="axisLineWidth"),
        DgsProperty("axisLineColor", "i", "axisLineColor", py_name="axisLineColor"),
        DgsProperty("tickPositionFrame", "i", "tickPositionFrame", py_name="tickPositionFrame"),
        DgsProperty("keepTicksCongruent", "i", "keepTicksCongruent", py_name="keepTicksCongruent"),
        DgsProperty("useAutoTickSettings", "i", "useAutoTickSettings", py_name="useAutoTickSettings"),
        DgsProperty("majorTickTimeStep", "i", "majorTickTimeStep", py_name="majorTickTimeStep"),
        DgsProperty("majorTickTimeUnit", "i", "majorTickTimeUnit", py_name="majorTickTimeUnit"),
        DgsProperty("minorTickTimeStep", "i", "minorTickTimeStep", py_name="minorTickTimeStep"),
        DgsProperty("minorTickTimeUnit", "i", "minorTickTimeUnit", py_name="minorTickTimeUnit"),
        DgsProperty("majorTickCount", "i", "majorTickCount", py_name="majorTickCount"),
        DgsProperty("minorTickCount", "i", "minorTickCount", py_name="minorTickCount"),
        DgsProperty("fontID", "i", "fontID", py_name="fontID"),
        DgsProperty("labelColor", "i", "labelColor", py_name="labelColor"),
        DgsProperty("showUnit", "i", "showUnit", py_name="showUnit"),
        DgsProperty("numFormatMode", "i", "numFormatMode", py_name="numFormatMode"),
        DgsProperty("numFormatDigits", "i", "numFormatDigits", py_name="numFormatDigits"),
        DgsProperty("numFormatDecimals", "i", "numFormatDecimals", py_name="numFormatDecimals"),
        DgsProperty("numExponentCase", "i", "numExponentCase", py_name="numExponentCase"),
        DgsProperty("numFormatShowPlus", "i", "numFormatShowPlus", py_name="numFormatShowPlus"),
        DgsProperty("rangeMin", "r", "rangeMin", py_name="rangeMin"),
        DgsProperty("rangeMax", "r", "rangeMax", py_name="rangeMax"),
        DgsProperty("rangeExponentMin", "r", "rangeExponentMin", py_name="rangeExponentMin"),
        DgsProperty("rangeExponentMax", "r", "rangeExponentMax", py_name="rangeExponentMax"),
        DgsProperty("tickReferenceValue", "r", "tickReferenceValue", py_name="tickReferenceValue"),
        DgsProperty("majorTickStep", "r", "majorTickStep", py_name="majorTickStep"),
        DgsProperty("minorTickStep", "r", "minorTickStep", py_name="minorTickStep"),
        DgsProperty("labelOffset", "r", "labelOffset", py_name="labelOffset"),
        DgsProperty("discreteTextAngle", "r", "discreteTextAngle", py_name="discreteTextAngle"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize powerfactory plot axis settings.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.axisDimension: int = 0
        self.axisIndex: int = 0
        self.axisMode: int = 0
        self.axisTimeUnit: int = 0
        self.axisDateFormat: int = 0
        self.axisTimeOfDayFormat: int = 0
        self.axisFrequencyUnit: int = 0
        self.scaleType: int = 0
        self.scaleRelativeMargin: int = 0
        self.limitMinimumToOrigin: int = 0
        self.centreOrigin: int = 0
        self.scaleToIntExponents: int = 0
        self.scaleOnDataChange: int = 0
        self.scaleDuringLivePlot: int = 0
        self.scaleConsiderConstants: int = 0
        self.scaleConsiderCharacteristics: int = 0
        self.scaleConsiderCalculated: int = 0
        self.vectorCoords: int = 0
        self.majorTickExtent: int = 0
        self.majorGridlineStyle: int = 0
        self.majorGridlineWidth: int = 0
        self.majorGridlineColor: int = 0
        self.minorTickExtent: int = 0
        self.minorGridlineStyle: int = 0
        self.minorGridlineWidth: int = 0
        self.minorGridlineColor: int = 0
        self.axisLineStyle: int = 0
        self.axisLineWidth: int = 0
        self.axisLineColor: int = 0
        self.tickPositionFrame: int = 0
        self.keepTicksCongruent: int = 0
        self.useAutoTickSettings: int = 0
        self.majorTickTimeStep: int = 0
        self.majorTickTimeUnit: int = 0
        self.minorTickTimeStep: int = 0
        self.minorTickTimeUnit: int = 0
        self.majorTickCount: int = 0
        self.minorTickCount: int = 0
        self.fontID: int = 0
        self.labelColor: int = 0
        self.showUnit: int = 0
        self.numFormatMode: int = 0
        self.numFormatDigits: int = 0
        self.numFormatDecimals: int = 0
        self.numExponentCase: int = 0
        self.numFormatShowPlus: int = 0
        self.rangeMin: float = 0.0
        self.rangeMax: float = 0.0
        self.rangeExponentMin: float = 0.0
        self.rangeExponentMax: float = 0.0
        self.tickReferenceValue: float = 0.0
        self.majorTickStep: float = 0.0
        self.minorTickStep: float = 0.0
        self.labelOffset: float = 0.0
        self.discreteTextAngle: float = 0.0
        self.gnrl_modif: int = 0


class SetTitm(DGSElement):
    """PowerFactory title block settings."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "nproj",
        "order",
        "anex",
        "sub1z",
        "sub2z",
        "sub3z",
        "cong1",
        "cong2",
        "rev",
        "subt1",
        "subt2",
        "subt3",
        "subt4",
        "file",
        "datg",
        "annex",
        "date_str",
        "date_ssys",
        "iSchemeStatus",
        "date_user",
        "date_long",
        "gnrl_modif",
        "FileName",
        "tit_bmp",
    )
    element_type = "SetTitm"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("nproj", "a:20", "nproj", py_name="nproj"),
        DgsProperty("order", "a:20", "order", py_name="order"),
        DgsProperty("anex", "a:20", "anex", py_name="anex"),
        DgsProperty("sub1z", "a:150", "sub1z", py_name="sub1z"),
        DgsProperty("sub2z", "a:150", "sub2z", py_name="sub2z"),
        DgsProperty("sub3z", "a:150", "sub3z", py_name="sub3z"),
        DgsProperty("cong1", "a:30", "cong1", py_name="cong1"),
        DgsProperty("cong2", "a:30", "cong2", py_name="cong2"),
        DgsProperty("rev", "a:30", "rev", py_name="rev"),
        DgsProperty("subt1", "a:150", "subt1", py_name="subt1"),
        DgsProperty("subt2", "a:74", "subt2", py_name="subt2"),
        DgsProperty("subt3", "a:74", "subt3", py_name="subt3"),
        DgsProperty("subt4", "a:74", "subt4", py_name="subt4"),
        DgsProperty("file", "a:16", "file", py_name="file"),
        DgsProperty("datg", "a:20", "datg", py_name="datg"),
        DgsProperty("annex", "a:20", "annex", py_name="annex"),
        DgsProperty("date_str", "a:50", "date_str", py_name="date_str"),
        DgsProperty("date_ssys", "a:50", "date_ssys", py_name="date_ssys"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("date_user", "i", "date_user", py_name="date_user"),
        DgsProperty("date_long", "i", "date_long", py_name="date_long"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("FileName", "a", "Title image file", py_name="FileName"),
    ]

    def __init__(self) -> None:
        """Initialize powerfactory title block settings.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.nproj: str = ""
        self.order: str = ""
        self.anex: str = ""
        self.sub1z: str = ""
        self.sub2z: str = ""
        self.sub3z: str = ""
        self.cong1: str = ""
        self.cong2: str = ""
        self.rev: str = ""
        self.subt1: str = ""
        self.subt2: str = ""
        self.subt3: str = ""
        self.subt4: str = ""
        self.file: str = ""
        self.datg: str = ""
        self.annex: str = ""
        self.date_str: str = ""
        self.date_ssys: str = ""
        self.iSchemeStatus: int = 0
        self.date_user: int = 0
        self.date_long: int = 0
        self.gnrl_modif: int = 0
        self.FileName: str = ""
        self.tit_bmp: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> SetTitm:
        """Read title image data without stripping its text.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed title settings.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: SetTitm = super().parse_line(line, header_map)
        title_bitmap: str | None = _parse_dgs_string_vector(parts, header_map, "tit_bmp")
        image_path: str | None = _dgs_get(parts, header_map, "FileName")
        if title_bitmap is not None:
            obj.tit_bmp = title_bitmap
        else:
            pass
        if image_path is not None:
            obj.FileName = image_path
        else:
            pass
        return obj


class IntWdt(DGSElement):
    """PowerFactory window and docking settings."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "wintype",
                 "iSchemeStatus", "iXPos", "iYPos", "idX", "idY", "flag", "wdepth", "show", "dockingFlags",
                 "isplit", "gnrl_modif", "f_name")
    element_type = "IntWdt"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("wintype", "a:20", "Window type", py_name="wintype"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iXPos", "i", "Horizontal position", py_name="iXPos"),
        DgsProperty("iYPos", "i", "Vertical position", py_name="iYPos"),
        DgsProperty("idX", "i", "Width", py_name="idX"),
        DgsProperty("idY", "i", "Height", py_name="idY"),
        DgsProperty("flag", "i", "Window flags", py_name="flag"),
        DgsProperty("wdepth", "i", "Window depth", py_name="wdepth"),
        DgsProperty("show", "i", "Visibility", py_name="show"),
        DgsProperty("dockingFlags", "i", "Docking flags", py_name="dockingFlags"),
        DgsProperty("isplit", "r", "Split position", py_name="isplit"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("f_name", "a", "Window file path", py_name="f_name"),
    ]

    def __init__(self) -> None:
        """Initialize window settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.wintype: str = ""
        self.iSchemeStatus: int = 0
        self.iXPos: int = 0
        self.iYPos: int = 0
        self.idX: int = 0
        self.idY: int = 0
        self.flag: int = 0
        self.wdepth: int = 0
        self.show: int = 0
        self.dockingFlags: int = 0
        self.isplit: float = 0.0
        self.gnrl_modif: int = 0
        self.f_name: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntWdt:
        """Read window settings and preserve the path's spacing.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed window settings.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntWdt = super().parse_line(line, header_map)
        path: str | None = _dgs_get(parts, header_map, "f_name")
        if path is not None:
            obj.f_name = path
        else:
            pass
        return obj


class SetLevelvis(DGSElement):
    """PowerFactory diagram visibility settings."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aLevList",
        "aSymList",
        "iSchemeStatus",
        "showFuses",
        "iArrow",
        "showLdfAnimation",
        "iRmtSubCol",
        "iLayoutTieOpt",
        "iTieOptCol",
        "iTieOptFill",
        "iLayoutNorm",
        "iNormOpenCol",
        "iNormOpenFill",
        "iStandbyCol",
        "iStandbyFill",
        "iRecloseCol",
        "iRecloseFill",
        "iForWhat",
        "iBackgroundType",
        "iSetBGr",
        "iKRatio",
        "iMapProvider",
        "iMapType",
        "iBackgroundSaturation",
        "iBackgroundBrightness",
        "iSclBackLim",
        "localMapEpsgCode",
        "iPQS",
        "iShwCircSub",
        "iShwCircTrf",
        "iLods",
        "iLodCol",
        "iLodTot",
        "iGens",
        "iGenCol",
        "rTieOptSzFac",
        "rTieOptWd",
        "rNormOpenSzFac",
        "rNormOpenWd",
        "rStandbySzFac",
        "rStandbyWd",
        "rRecloseSzFac",
        "rRecloseWd",
        "rBGLBotX",
        "rBGLBotY",
        "rBGRTopX",
        "rBGRTopY",
        "rCircScal",
        "gnrl_modif",
        "sBackFilNam",
        "rPrioCols",
        "rPrioScals",
    )
    element_type = "SetLevelvis"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aLevList", "a:80", "aLevList", py_name="aLevList"),
        DgsProperty("aSymList", "a:120", "aSymList", py_name="aSymList"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("showFuses", "i", "showFuses", py_name="showFuses"),
        DgsProperty("iArrow", "i", "iArrow", py_name="iArrow"),
        DgsProperty("showLdfAnimation", "i", "showLdfAnimation", py_name="showLdfAnimation"),
        DgsProperty("iRmtSubCol", "i", "iRmtSubCol", py_name="iRmtSubCol"),
        DgsProperty("iLayoutTieOpt", "i", "iLayoutTieOpt", py_name="iLayoutTieOpt"),
        DgsProperty("iTieOptCol", "i", "iTieOptCol", py_name="iTieOptCol"),
        DgsProperty("iTieOptFill", "i", "iTieOptFill", py_name="iTieOptFill"),
        DgsProperty("iLayoutNorm", "i", "iLayoutNorm", py_name="iLayoutNorm"),
        DgsProperty("iNormOpenCol", "i", "iNormOpenCol", py_name="iNormOpenCol"),
        DgsProperty("iNormOpenFill", "i", "iNormOpenFill", py_name="iNormOpenFill"),
        DgsProperty("iStandbyCol", "i", "iStandbyCol", py_name="iStandbyCol"),
        DgsProperty("iStandbyFill", "i", "iStandbyFill", py_name="iStandbyFill"),
        DgsProperty("iRecloseCol", "i", "iRecloseCol", py_name="iRecloseCol"),
        DgsProperty("iRecloseFill", "i", "iRecloseFill", py_name="iRecloseFill"),
        DgsProperty("iForWhat", "i", "iForWhat", py_name="iForWhat"),
        DgsProperty("iBackgroundType", "i", "iBackgroundType", py_name="iBackgroundType"),
        DgsProperty("iSetBGr", "i", "iSetBGr", py_name="iSetBGr"),
        DgsProperty("iKRatio", "i", "iKRatio", py_name="iKRatio"),
        DgsProperty("iMapProvider", "i", "iMapProvider", py_name="iMapProvider"),
        DgsProperty("iMapType", "i", "iMapType", py_name="iMapType"),
        DgsProperty("iBackgroundSaturation", "i", "iBackgroundSaturation", py_name="iBackgroundSaturation"),
        DgsProperty("iBackgroundBrightness", "i", "iBackgroundBrightness", py_name="iBackgroundBrightness"),
        DgsProperty("iSclBackLim", "i", "iSclBackLim", py_name="iSclBackLim"),
        DgsProperty("localMapEpsgCode", "i", "localMapEpsgCode", py_name="localMapEpsgCode"),
        DgsProperty("iPQS", "i", "iPQS", py_name="iPQS"),
        DgsProperty("iShwCircSub", "i", "iShwCircSub", py_name="iShwCircSub"),
        DgsProperty("iShwCircTrf", "i", "iShwCircTrf", py_name="iShwCircTrf"),
        DgsProperty("iLods", "i", "iLods", py_name="iLods"),
        DgsProperty("iLodCol", "i", "iLodCol", py_name="iLodCol"),
        DgsProperty("iLodTot", "i", "iLodTot", py_name="iLodTot"),
        DgsProperty("iGens", "i", "iGens", py_name="iGens"),
        DgsProperty("iGenCol", "i", "iGenCol", py_name="iGenCol"),
        DgsProperty("rTieOptSzFac", "r", "rTieOptSzFac", py_name="rTieOptSzFac"),
        DgsProperty("rTieOptWd", "r", "rTieOptWd", py_name="rTieOptWd"),
        DgsProperty("rNormOpenSzFac", "r", "rNormOpenSzFac", py_name="rNormOpenSzFac"),
        DgsProperty("rNormOpenWd", "r", "rNormOpenWd", py_name="rNormOpenWd"),
        DgsProperty("rStandbySzFac", "r", "rStandbySzFac", py_name="rStandbySzFac"),
        DgsProperty("rStandbyWd", "r", "rStandbyWd", py_name="rStandbyWd"),
        DgsProperty("rRecloseSzFac", "r", "rRecloseSzFac", py_name="rRecloseSzFac"),
        DgsProperty("rRecloseWd", "r", "rRecloseWd", py_name="rRecloseWd"),
        DgsProperty("rBGLBotX", "r", "rBGLBotX", py_name="rBGLBotX"),
        DgsProperty("rBGLBotY", "r", "rBGLBotY", py_name="rBGLBotY"),
        DgsProperty("rBGRTopX", "r", "rBGRTopX", py_name="rBGRTopX"),
        DgsProperty("rBGRTopY", "r", "rBGRTopY", py_name="rBGRTopY"),
        DgsProperty("rCircScal", "r", "rCircScal", py_name="rCircScal"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("sBackFilNam", "a", "Background image path", py_name="sBackFilNam"),
    ]

    def __init__(self) -> None:
        """Initialize visibility settings and priority vectors.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aLevList: str = ""
        self.aSymList: str = ""
        self.iSchemeStatus: int = 0
        self.showFuses: int = 0
        self.iArrow: int = 0
        self.showLdfAnimation: int = 0
        self.iRmtSubCol: int = 0
        self.iLayoutTieOpt: int = 0
        self.iTieOptCol: int = 0
        self.iTieOptFill: int = 0
        self.iLayoutNorm: int = 0
        self.iNormOpenCol: int = 0
        self.iNormOpenFill: int = 0
        self.iStandbyCol: int = 0
        self.iStandbyFill: int = 0
        self.iRecloseCol: int = 0
        self.iRecloseFill: int = 0
        self.iForWhat: int = 0
        self.iBackgroundType: int = 0
        self.iSetBGr: int = 0
        self.iKRatio: int = 0
        self.iMapProvider: int = 0
        self.iMapType: int = 0
        self.iBackgroundSaturation: int = 0
        self.iBackgroundBrightness: int = 0
        self.iSclBackLim: int = 0
        self.localMapEpsgCode: int = 0
        self.iPQS: int = 0
        self.iShwCircSub: int = 0
        self.iShwCircTrf: int = 0
        self.iLods: int = 0
        self.iLodCol: int = 0
        self.iLodTot: int = 0
        self.iGens: int = 0
        self.iGenCol: int = 0
        self.rTieOptSzFac: float = 0.0
        self.rTieOptWd: float = 0.0
        self.rNormOpenSzFac: float = 0.0
        self.rNormOpenWd: float = 0.0
        self.rStandbySzFac: float = 0.0
        self.rStandbyWd: float = 0.0
        self.rRecloseSzFac: float = 0.0
        self.rRecloseWd: float = 0.0
        self.rBGLBotX: float = 0.0
        self.rBGLBotY: float = 0.0
        self.rBGRTopX: float = 0.0
        self.rBGRTopY: float = 0.0
        self.rCircScal: float = 0.0
        self.gnrl_modif: int = 0
        self.sBackFilNam: str = ""
        self.rPrioCols: List[float | None] = list()
        self.rPrioScals: List[float | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> SetLevelvis:
        """Read background path and priority vectors.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed visibility settings.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: SetLevelvis = super().parse_line(line, header_map)
        path: str | None = _dgs_get(parts, header_map, "sBackFilNam")
        if path is not None:
            obj.sBackFilNam = path
        else:
            pass
        for name in ("rPrioCols", "rPrioScals"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                if name == "rPrioCols":
                    obj.rPrioCols = _parse_dgs_float_vector(parts, header_map, name)
                else:
                    obj.rPrioScals = _parse_dgs_float_vector(parts, header_map, name)
            else:
                pass
        return obj


class SetSelect(DGSElement):
    """PowerFactory SetSelect selection or filtering object."""

    __slots__ = ('ID', 'loc_name', 'fold_id', 'root_id', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'gnrl_modif', 'iused', 'iusedSub')
    element_type = "SetSelect"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("iused", "i", "iused", py_name="iused"),
        DgsProperty("iusedSub", "i", "iusedSub", py_name="iusedSub"),
    ]

    def __init__(self) -> None:
        """Initialize SetSelect fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.iused: int = 0
        self.iusedSub: int = 0

class IntMonsel(DGSElement):
    """PowerFactory IntMonsel selection or filtering object."""

    __slots__ = ('ID', 'loc_name', 'fold_id', 'root_id', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'gnrl_modif', 'mon_ptrs')
    element_type = "IntMonsel"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize IntMonsel fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.mon_ptrs: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntMonsel:
        """Parse the variable fields alongside scalar properties.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed selection or filter.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntMonsel = super().parse_line(line, header_map)
        size: int = _parse_dgs_size(_dgs_get(parts, header_map, "mon_ptrs:SIZEROW"))
        if size <= len(header_map):
            for index in range(size):
                value: str | None = _dgs_get(parts, header_map, f"mon_ptrs:{index}")
                if value is not None and value.strip() not in {"", "*"}:
                    obj.mon_ptrs.append(value.strip())
                else:
                    obj.mon_ptrs.append(None)
        else:
            pass
        return obj

class SetFilt(DGSElement):
    """PowerFactory SetFilt selection or filtering object."""

    __slots__ = ('ID', 'loc_name', 'fold_id', 'root_id', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'gnrl_modif', 'varName', 'outserv', 'isubfold', 'icalcrel', 'iopt_sgl', 'color', 'iautocol', 'icolbr', 'icoups', 'istopmatch', 'isrchstr', 'invers', 'icase', 'ireg', 'iword', 'ibinsgl', 'filterFromNodes', 'order', 'pstart', 'pGraphic', 'cmpObj', 'objset', 'expr', 'sInFold', 'ptrName')
    element_type = "SetFilt"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("varName", "a:512", "varName", py_name="varName"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("isubfold", "i", "isubfold", py_name="isubfold"),
        DgsProperty("icalcrel", "i", "icalcrel", py_name="icalcrel"),
        DgsProperty("iopt_sgl", "i", "iopt_sgl", py_name="iopt_sgl"),
        DgsProperty("color", "i", "color", py_name="color"),
        DgsProperty("iautocol", "i", "iautocol", py_name="iautocol"),
        DgsProperty("icolbr", "i", "icolbr", py_name="icolbr"),
        DgsProperty("icoups", "i", "icoups", py_name="icoups"),
        DgsProperty("istopmatch", "i", "istopmatch", py_name="istopmatch"),
        DgsProperty("isrchstr", "i", "isrchstr", py_name="isrchstr"),
        DgsProperty("invers", "i", "invers", py_name="invers"),
        DgsProperty("icase", "i", "icase", py_name="icase"),
        DgsProperty("ireg", "i", "ireg", py_name="ireg"),
        DgsProperty("iword", "i", "iword", py_name="iword"),
        DgsProperty("ibinsgl", "i", "ibinsgl", py_name="ibinsgl"),
        DgsProperty("filterFromNodes", "i", "filterFromNodes", py_name="filterFromNodes"),
        DgsProperty("order", "r", "order", py_name="order"),
        DgsProperty("pstart", "p", "pstart", py_name="pstart"),
        DgsProperty("pGraphic", "p", "pGraphic", py_name="pGraphic"),
        DgsProperty("cmpObj", "p", "cmpObj", py_name="cmpObj"),
    ]

    def __init__(self) -> None:
        """Initialize SetFilt fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.varName: str = ""
        self.outserv: int = 0
        self.isubfold: int = 0
        self.icalcrel: int = 0
        self.iopt_sgl: int = 0
        self.color: int = 0
        self.iautocol: int = 0
        self.icolbr: int = 0
        self.icoups: int = 0
        self.istopmatch: int = 0
        self.isrchstr: int = 0
        self.invers: int = 0
        self.icase: int = 0
        self.ireg: int = 0
        self.iword: int = 0
        self.ibinsgl: int = 0
        self.filterFromNodes: int = 0
        self.order: float = 0.0
        self.pstart: str | None = None
        self.pGraphic: str | None = None
        self.cmpObj: str | None = None
        self.objset: str = ""
        self.expr: str = ""
        self.sInFold: str = ""
        self.ptrName: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> SetFilt:
        """Parse the variable fields alongside scalar properties.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed selection or filter.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: SetFilt = super().parse_line(line, header_map)
        objset: str | None = _parse_dgs_string_vector(parts, header_map, "objset")
        if objset is not None:
            obj.objset = objset
        else:
            pass
        expr: str | None = _parse_dgs_string_vector(parts, header_map, "expr")
        if expr is not None:
            obj.expr = expr
        else:
            pass
        sInFold: str | None = _parse_dgs_string_vector(parts, header_map, "sInFold")
        if sInFold is not None:
            obj.sInFold = sInFold
        else:
            pass
        ptrName: str | None = _parse_dgs_string_vector(parts, header_map, "ptrName")
        if ptrName is not None:
            obj.ptrName = ptrName
        else:
            pass
        return obj


class ChaPol(DGSElement):
    """PowerFactory ChaPol electrical type or characteristic."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'polyfunc', 'a', 'b', 'gnrl_modif', 'fold_id', 'root_id', 'typemetadata_version', 'typemetadata_key', 'typemetadata_changeLog', 'desc')
    element_type = "ChaPol"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("polyfunc", "i", "polyfunc", py_name="polyfunc"),
        DgsProperty("a", "r", "a", py_name="a"),
        DgsProperty("b", "r", "b", py_name="b"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize ChaPol fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.polyfunc: int = 0
        self.a: float = 0.0
        self.b: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ChaPol:
        """Parse characteristic metadata and optional tap values.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed type or characteristic.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ChaPol = super().parse_line(line, header_map)
        typemetadata_version_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        if typemetadata_version_text is not None:
            obj.typemetadata_version = typemetadata_version_text
        else:
            pass
        typemetadata_key_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        if typemetadata_key_text is not None:
            obj.typemetadata_key = typemetadata_key_text
        else:
            pass
        typemetadata_changeLog_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        if typemetadata_changeLog_text is not None:
            obj.typemetadata_changeLog = typemetadata_changeLog_text
        else:
            pass
        desc_text: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc_text is not None:
            obj.desc = desc_text
        else:
            pass
        return obj

class TypVtsec(DGSElement):
    """PowerFactory TypVtsec electrical type or characteristic."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'manuf', 'appr_modby', 'iSchemeStatus', 'iburdinp', 'appr_status', 'Snom', 'Zb', 'cosb', 'Rfsc', 'Lfsc', 'Cfsc', 'gnrl_modif', 'appr_modif', 'fold_id', 'root_id', 'doc_id', 'typemetadata_version', 'typemetadata_key', 'typemetadata_changeLog', 'desc', 'sectaps')
    element_type = "TypVtsec"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("manuf", "a:40", "manuf", py_name="manuf"),
        DgsProperty("appr_modby", "a:80", "appr_modby", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iburdinp", "i", "iburdinp", py_name="iburdinp"),
        DgsProperty("appr_status", "i", "appr_status", py_name="appr_status"),
        DgsProperty("Snom", "r", "Snom", py_name="Snom"),
        DgsProperty("Zb", "r", "Zb", py_name="Zb"),
        DgsProperty("cosb", "r", "cosb", py_name="cosb"),
        DgsProperty("Rfsc", "r", "Rfsc", py_name="Rfsc"),
        DgsProperty("Lfsc", "r", "Lfsc", py_name="Lfsc"),
        DgsProperty("Cfsc", "r", "Cfsc", py_name="Cfsc"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "appr_modif", py_name="appr_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("doc_id", "p", "doc_id", py_name="doc_id"),
    ]

    def __init__(self) -> None:
        """Initialize TypVtsec fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.manuf: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.iburdinp: int = 0
        self.appr_status: int = 0
        self.Snom: float = 0.0
        self.Zb: float = 0.0
        self.cosb: float = 0.0
        self.Rfsc: float = 0.0
        self.Lfsc: float = 0.0
        self.Cfsc: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.doc_id: str | None = None
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.desc: str = ""
        self.sectaps: List[float | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypVtsec:
        """Parse characteristic metadata and optional tap values.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed type or characteristic.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypVtsec = super().parse_line(line, header_map)
        typemetadata_version_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        if typemetadata_version_text is not None:
            obj.typemetadata_version = typemetadata_version_text
        else:
            pass
        typemetadata_key_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        if typemetadata_key_text is not None:
            obj.typemetadata_key = typemetadata_key_text
        else:
            pass
        typemetadata_changeLog_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        if typemetadata_changeLog_text is not None:
            obj.typemetadata_changeLog = typemetadata_changeLog_text
        else:
            pass
        desc_text: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc_text is not None:
            obj.desc = desc_text
        else:
            pass
        obj.sectaps = _parse_dgs_bounded_float_vector(parts, header_map, "sectaps", len(header_map))
        return obj

class TypBar(DGSElement):
    """PowerFactory TypBar electrical type or characteristic."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'manuf', 'appr_modby', 'iSchemeStatus', 'appr_status', 'uknom', 'Ithlim', 'Iplim', 'Tkr', 'Ir', 'gnrl_modif', 'appr_modif', 'fold_id', 'root_id', 'doc_id', 'pStoch', 'typemetadata_version', 'typemetadata_key', 'typemetadata_changeLog', 'desc')
    element_type = "TypBar"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("manuf", "a:40", "manuf", py_name="manuf"),
        DgsProperty("appr_modby", "a:80", "appr_modby", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("appr_status", "i", "appr_status", py_name="appr_status"),
        DgsProperty("uknom", "r", "uknom", py_name="uknom"),
        DgsProperty("Ithlim", "r", "Ithlim", py_name="Ithlim"),
        DgsProperty("Iplim", "r", "Iplim", py_name="Iplim"),
        DgsProperty("Tkr", "r", "Tkr", py_name="Tkr"),
        DgsProperty("Ir", "r", "Ir", py_name="Ir"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "appr_modif", py_name="appr_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("doc_id", "p", "doc_id", py_name="doc_id"),
        DgsProperty("pStoch", "p", "pStoch", py_name="pStoch"),
    ]

    def __init__(self) -> None:
        """Initialize TypBar fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.manuf: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.appr_status: int = 0
        self.uknom: float = 0.0
        self.Ithlim: float = 0.0
        self.Iplim: float = 0.0
        self.Tkr: float = 0.0
        self.Ir: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.doc_id: str | None = None
        self.pStoch: str | None = None
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypBar:
        """Parse characteristic metadata and optional tap values.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed type or characteristic.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypBar = super().parse_line(line, header_map)
        typemetadata_version_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_version")
        if typemetadata_version_text is not None:
            obj.typemetadata_version = typemetadata_version_text
        else:
            pass
        typemetadata_key_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_key")
        if typemetadata_key_text is not None:
            obj.typemetadata_key = typemetadata_key_text
        else:
            pass
        typemetadata_changeLog_text: str | None = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog")
        if typemetadata_changeLog_text is not None:
            obj.typemetadata_changeLog = typemetadata_changeLog_text
        else:
            pass
        desc_text: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc_text is not None:
            obj.desc = desc_text
        else:
            pass
        return obj


class DgsSubsetFieldKind(Enum):
    """Identify the serialized value type in a PFD subset row."""

    Int32 = "i"
    Float32 = "r"
    Float64 = "d"
    FixedText = "a"
    ObjectReference = "p"
    StringStorage = "s"


class DgsSubsetField:
    """One named value decoded from a PFD subset row."""

    __slots__ = ("name", "kind", "value")

    def __init__(self, name: str, kind: DgsSubsetFieldKind, value: int | float | str | bytes | None) -> None:
        """Store the field name, source type and decoded value.

        :param name: PowerFactory attribute name.
        :param kind: Serialized field type.
        :param value: Decoded value, reference ID, or opaque string storage.
        :return: None.
        """
        self.name: str = name
        self.kind: DgsSubsetFieldKind = kind
        self.value: int | float | str | bytes | None = value


class DgsSubsetRow:
    """One object's named values within a PFD subset."""

    __slots__ = ("object_id", "class_name", "fields")

    def __init__(self, object_id: str | None, class_name: str, fields: List[DgsSubsetField]) -> None:
        """Store the row's target, declared class and ordered fields.

        :param object_id: Referenced object ID, or None for an empty slot.
        :param class_name: PowerFactory class declared in the subset.
        :param fields: Decoded fields in descriptor order.
        :return: None.
        """
        self.object_id: str | None = object_id
        self.class_name: str = class_name
        self.fields: List[DgsSubsetField] = fields


class IntSubset(DGSElement):
    """PowerFactory subset and its stored object-specific values."""

    __slots__ = ("ID", "loc_name", "fold_id", "root_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "classFilter", "iSchemeStatus", "iExcluded", "iType", "gnrl_modif", "pGrid", "desc",
                 "paraminfo", "pOpd", "pOpd_label", "pOpd_values", "pOpd_links")
    element_type = "IntSubset"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("root_id", "p", "Source object", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "Characteristic name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("classFilter", "a:100", "Class filter", py_name="classFilter"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iExcluded", "i", "Exclusion option", py_name="iExcluded"),
        DgsProperty("iType", "i", "Subset type", py_name="iType"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("pGrid", "p", "Referenced grid", py_name="pGrid"),
    ]

    def __init__(self) -> None:
        """Initialize subset metadata and source value storage.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.classFilter: str = ""
        self.iSchemeStatus: int = 0
        self.iExcluded: int = 0
        self.iType: int = 0
        self.gnrl_modif: int = 0
        self.pGrid: str | None = None
        self.desc: str = ""
        self.paraminfo: str = ""
        self.pOpd: List[str | None] = list()
        self.pOpd_label: str = ""
        self.pOpd_values: List[bytes] = list()
        self.pOpd_links: List[List[str | None]] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntSubset:
        """Parse subset text and object references.

        :param line: DGS record.
        :param header_map: Column names and indices.
        :return: Parsed subset.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntSubset = super().parse_line(line, header_map)
        desc: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        paraminfo: str | None = _parse_dgs_string_vector(parts, header_map, "paraminfo")
        if desc is not None:
            obj.desc = desc
        else:
            pass
        if paraminfo is not None:
            obj.paraminfo = paraminfo
        else:
            pass
        obj.pOpd = _parse_dgs_reference_vector(parts, header_map, "pOpd")
        return obj

    def decode_pfd_row(self, index: int) -> DgsSubsetRow | None:
        """Decode one source row using its class-specific field descriptor.

        Variable string storage remains bytes until its meaning is verified.

        :param index: Zero-based row index.
        :return: Named values, or None for an invalid or unsupported row.
        """
        if index < 0 or index >= len(self.pOpd) or index >= len(self.pOpd_values) or index >= len(self.pOpd_links):
            return None
        else:
            data: bytes = self.pOpd_values[index]
            references: List[str | None] = self.pOpd_links[index]
            descriptors: List[str] = self.pOpd_label.split("\n")
        if len(data) < 2:
            return None
        else:
            descriptor_index: int = struct.unpack_from("<H", data, 0)[0]
        if descriptor_index >= len(descriptors):
            return None
        else:
            descriptor: List[str] = descriptors[descriptor_index].split(";")
            cursor: int = 2
            reference_index: int = 0
            fields: List[DgsSubsetField] = list()
        if not descriptor[0]:
            return None
        else:
            pass
        for specification in descriptor[1:]:
            parts: List[str] = specification.split(",")
            if len(parts) < 2 or not parts[0]:
                return None
            else:
                try:
                    kind: DgsSubsetFieldKind = DgsSubsetFieldKind(parts[1])
                except ValueError:
                    return None
            value: int | float | str | bytes | None
            if kind is DgsSubsetFieldKind.Int32 or kind is DgsSubsetFieldKind.Float32:
                if cursor + 4 > len(data):
                    return None
                else:
                    value = struct.unpack_from("<i" if kind is DgsSubsetFieldKind.Int32 else "<f", data, cursor)[0]
                    cursor += 4
            elif kind is DgsSubsetFieldKind.Float64:
                if cursor + 8 > len(data):
                    return None
                else:
                    value = struct.unpack_from("<d", data, cursor)[0]
                    cursor += 8
            elif kind is DgsSubsetFieldKind.FixedText:
                if len(parts) != 3:
                    return None
                else:
                    try:
                        width: int = int(parts[2]) + 1
                    except ValueError:
                        return None
                if width <= 0 or width > len(data) - cursor:
                    return None
                else:
                    raw_text: bytes = data[cursor:cursor + width].split(b"\x00", 1)[0]
                    cursor += width
                    try:
                        value = raw_text.decode("utf-8")
                    except UnicodeDecodeError:
                        value = raw_text.decode("cp1252", errors="replace")
            elif kind is DgsSubsetFieldKind.ObjectReference:
                if reference_index >= len(references):
                    return None
                else:
                    value = references[reference_index]
                    reference_index += 1
            elif kind is DgsSubsetFieldKind.StringStorage:
                if cursor + 8 > len(data):
                    return None
                else:
                    value = data[cursor:cursor + 8]
                    cursor += 8
            else:
                return None
            fields.append(DgsSubsetField(parts[0], kind, value))
        if cursor != len(data) or reference_index != len(references):
            return None
        else:
            return DgsSubsetRow(self.pOpd[index], descriptor[0], fields)


class IntRunarrange(DGSElement):
    """PowerFactory running arrangement and stored switch states."""

    __slots__ = ("ID", "loc_name", "fold_id", "root_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "appr_modby", "iSchemeStatus", "appr_status", "gnrl_modif", "appr_modif", "iEndTime",
                 "iStartTime", "pSubstat", "desc", "pOpd", "pOpd_on_off", "pOpd_label")
    element_type = "IntRunarrange"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("root_id", "p", "Source object", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "Characteristic name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("appr_modby", "a:80", "Approving user", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("appr_status", "i", "Approval status", py_name="appr_status"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "Approval timestamp", py_name="appr_modif"),
        DgsProperty("iEndTime", "i", "End timestamp", py_name="iEndTime"),
        DgsProperty("iStartTime", "i", "Start timestamp", py_name="iStartTime"),
        DgsProperty("pSubstat", "p", "Substation", py_name="pSubstat"),
    ]

    def __init__(self) -> None:
        """Initialize arrangement metadata and switch rows.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.appr_status: int = 0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.iEndTime: int = 0
        self.iStartTime: int = 0
        self.pSubstat: str | None = None
        self.desc: str = ""
        self.pOpd: List[str | None] = list()
        self.pOpd_on_off: List[int] = list()
        self.pOpd_label: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntRunarrange:
        """Parse the description and stored switch references.

        :param line: DGS record.
        :param header_map: Column names and indices.
        :return: Parsed arrangement.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntRunarrange = super().parse_line(line, header_map)
        desc: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc is not None:
            obj.desc = desc
        else:
            pass
        obj.pOpd = _parse_dgs_reference_vector(parts, header_map, "pOpd")
        return obj


class IntSdel(DGSElement):
    """PowerFactory scheme deletion and the source object it affects."""

    __slots__ = ("ID", "loc_name", "fold_id", "root_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "iSchemeStatus", "gnrl_modif")
    element_type = "IntSdel"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("root_id", "p", "Affected source object", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize scheme deletion fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0


class IntScheme(DGSElement):
    """PowerFactory planning scheme and its validity period."""

    __slots__ = ("ID", "loc_name", "fold_id", "root_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "iSchemeStatus", "icolor", "iValPeriod", "gnrl_modif", "iStartTime", "iEndTime", "desc", "sRepres")
    element_type = "IntScheme"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("root_id", "p", "Source object", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("icolor", "i", "Colour", py_name="icolor"),
        DgsProperty("iValPeriod", "i", "Validity-period option", py_name="iValPeriod"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("iStartTime", "i", "Start timestamp", py_name="iStartTime"),
        DgsProperty("iEndTime", "i", "End timestamp", py_name="iEndTime"),
    ]

    def __init__(self) -> None:
        """Initialize planning scheme fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.icolor: int = 0
        self.iValPeriod: int = 0
        self.gnrl_modif: int = 0
        self.iStartTime: int = 0
        self.iEndTime: int = 0
        self.desc: str = ""
        self.sRepres: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntScheme:
        """Read scheme description and representation text.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed scheme.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntScheme = super().parse_line(line, header_map)
        description: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        representation: str | None = _parse_dgs_string_vector(parts, header_map, "sRepres")
        if description is not None:
            obj.desc = description
        else:
            pass
        if representation is not None:
            obj.sRepres = representation
        else:
            pass
        return obj


class IntSstage(DGSElement):
    """PowerFactory scheme stage, approval data and investment costs."""

    __slots__ = ("ID", "loc_name", "fold_id", "root_id", "chr_name", "for_name", "dat_src", "gnrl_modby",
                 "appr_modby", "iSchemeStatus", "appr_status", "iExclude", "LifeSpan", "InvCosts", "AddCosts",
                 "OrigVal", "ScrVal", "gnrl_modif", "appr_modif", "tAcTime", "doc_id", "desc")
    element_type = "IntSstage"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("root_id", "p", "Source object", py_name="root_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("appr_modby", "a:80", "Approving user", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("appr_status", "i", "Approval status", py_name="appr_status"),
        DgsProperty("iExclude", "i", "Exclusion option", py_name="iExclude"),
        DgsProperty("LifeSpan", "i", "Lifespan", py_name="LifeSpan"),
        DgsProperty("InvCosts", "r", "Investment costs", py_name="InvCosts"),
        DgsProperty("AddCosts", "r", "Additional costs", py_name="AddCosts"),
        DgsProperty("OrigVal", "r", "Original value", py_name="OrigVal"),
        DgsProperty("ScrVal", "r", "Scrap value", py_name="ScrVal"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "Approval timestamp", py_name="appr_modif"),
        DgsProperty("tAcTime", "i", "Activation timestamp", py_name="tAcTime"),
        DgsProperty("doc_id", "p", "Documentation", py_name="doc_id"),
    ]

    def __init__(self) -> None:
        """Initialize planning stage fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.appr_status: int = 0
        self.iExclude: int = 0
        self.LifeSpan: int = 0
        self.InvCosts: float = 0.0
        self.AddCosts: float = 0.0
        self.OrigVal: float = 0.0
        self.ScrVal: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.tAcTime: int = 0
        self.doc_id: str | None = None
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntSstage:
        """Read the stage description without stripping its text.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed scheme stage.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntSstage = super().parse_line(line, header_map)
        description: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if description is not None:
            obj.desc = description
        else:
            pass
        return obj


class IntEvt(DGSElement):
    """PowerFactory event folder and its simulation options."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "calTp", "mod_sim", "mod_shc", "mod_cnt", "iContOrder", "iOrder", "shcEvts", "gnrl_modif", "desc")
    element_type = "IntEvt"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("calTp", "i", "Calculation type", py_name="calTp"),
        DgsProperty("mod_sim", "i", "Simulation mode", py_name="mod_sim"),
        DgsProperty("mod_shc", "i", "Short-circuit mode", py_name="mod_shc"),
        DgsProperty("mod_cnt", "i", "Contingency mode", py_name="mod_cnt"),
        DgsProperty("iContOrder", "i", "Contingency order", py_name="iContOrder"),
        DgsProperty("iOrder", "i", "Event order", py_name="iOrder"),
        DgsProperty("shcEvts", "i", "Short-circuit events", py_name="shcEvts"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize event-folder fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.calTp: int = 0
        self.mod_sim: int = 0
        self.mod_shc: int = 0
        self.mod_cnt: int = 0
        self.iContOrder: int = 0
        self.iOrder: int = 0
        self.shcEvts: int = 0
        self.gnrl_modif: int = 0
        self.desc: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> IntEvt:
        """Read the event folder and its description lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed event folder.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: IntEvt = super().parse_line(line, header_map)
        desc: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc is not None:
            obj.desc = desc
        else:
            pass
        return obj


class SetFormat(DGSElement):
    """PowerFactory drawing format and page margins."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "iSizeX", "iSizeY", "iLeft", "iRight", "iTop", "iBottom", "iLeftP", "iRightP", "iTopP",
                 "iBottomP", "gnrl_modif")
    element_type = "SetFormat"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iSizeX", "i", "Page width", py_name="iSizeX"),
        DgsProperty("iSizeY", "i", "Page height", py_name="iSizeY"),
        DgsProperty("iLeft", "i", "Left margin", py_name="iLeft"),
        DgsProperty("iRight", "i", "Right margin", py_name="iRight"),
        DgsProperty("iTop", "i", "Top margin", py_name="iTop"),
        DgsProperty("iBottom", "i", "Bottom margin", py_name="iBottom"),
        DgsProperty("iLeftP", "i", "Printed left margin", py_name="iLeftP"),
        DgsProperty("iRightP", "i", "Printed right margin", py_name="iRightP"),
        DgsProperty("iTopP", "i", "Printed top margin", py_name="iTopP"),
        DgsProperty("iBottomP", "i", "Printed bottom margin", py_name="iBottomP"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize drawing-format fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.iSizeX: int = 0
        self.iSizeY: int = 0
        self.iLeft: int = 0
        self.iRight: int = 0
        self.iTop: int = 0
        self.iBottom: int = 0
        self.iLeftP: int = 0
        self.iRightP: int = 0
        self.iTopP: int = 0
        self.iBottomP: int = 0
        self.gnrl_modif: int = 0


class SetGrfpage(DGSElement):
    """PowerFactory diagram page and drawing-frame settings."""

    __slots__ = ("root_id", "ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "aDrwFrm",
                 "iSchemeStatus", "iDrwFrm", "gnrl_modif", "pDrwFrm")
    element_type = "SetGrfpage"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("aDrwFrm", "a:80", "Drawing frame name", py_name="aDrwFrm"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("iDrwFrm", "i", "Drawing frame option", py_name="iDrwFrm"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("pDrwFrm", "p", "Drawing frame", py_name="pDrwFrm"),
    ]

    def __init__(self) -> None:
        """Initialize the diagram page fields.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aDrwFrm: str = ""
        self.iSchemeStatus: int = 0
        self.iDrwFrm: int = 0
        self.gnrl_modif: int = 0
        self.pDrwFrm: str = ""


class SetVitxt(DGSElement):
    """PowerFactory diagram text and formatting reference."""

    __slots__ = ("root_id", "ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "ifont", "anr", "vlpos", "sh_frame", "do_rot", "iKeepPos", "iRot1_4", "chars", "iLines",
                 "zlvl", "glvl", "iOrient", "iHorAlignPar", "iVerAlignPar", "iBoxRefPt", "iSmBox", "iLinSt",
                 "iCol", "iParRefPt", "iArrowVis", "center_x", "center_y", "rotate", "rLinWd", "rX1", "rY1",
                 "rX2", "rY2", "gnrl_modif", "format_ref")
    element_type = "SetVitxt"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("ifont", "i", "Font", py_name="ifont"),
        DgsProperty("anr", "i", "Attribute number", py_name="anr"),
        DgsProperty("vlpos", "i", "Value position", py_name="vlpos"),
        DgsProperty("sh_frame", "i", "Frame option", py_name="sh_frame"),
        DgsProperty("do_rot", "i", "Rotation option", py_name="do_rot"),
        DgsProperty("iKeepPos", "i", "Keep position", py_name="iKeepPos"),
        DgsProperty("iRot1_4", "i", "Quarter-turn option", py_name="iRot1_4"),
        DgsProperty("chars", "i", "Character count", py_name="chars"),
        DgsProperty("iLines", "i", "Line count", py_name="iLines"),
        DgsProperty("zlvl", "i", "Z level", py_name="zlvl"),
        DgsProperty("glvl", "i", "Graphic level", py_name="glvl"),
        DgsProperty("iOrient", "i", "Orientation", py_name="iOrient"),
        DgsProperty("iHorAlignPar", "i", "Horizontal alignment", py_name="iHorAlignPar"),
        DgsProperty("iVerAlignPar", "i", "Vertical alignment", py_name="iVerAlignPar"),
        DgsProperty("iBoxRefPt", "i", "Box reference point", py_name="iBoxRefPt"),
        DgsProperty("iSmBox", "i", "Small box option", py_name="iSmBox"),
        DgsProperty("iLinSt", "i", "Line style", py_name="iLinSt"),
        DgsProperty("iCol", "i", "Colour", py_name="iCol"),
        DgsProperty("iParRefPt", "i", "Parent reference point", py_name="iParRefPt"),
        DgsProperty("iArrowVis", "i", "Arrow visibility", py_name="iArrowVis"),
        DgsProperty("center_x", "r", "Horizontal centre", py_name="center_x"),
        DgsProperty("center_y", "r", "Vertical centre", py_name="center_y"),
        DgsProperty("rotate", "r", "Rotation", py_name="rotate"),
        DgsProperty("rLinWd", "r", "Line width", py_name="rLinWd"),
        DgsProperty("rX1", "r", "First horizontal coordinate", py_name="rX1"),
        DgsProperty("rY1", "r", "First vertical coordinate", py_name="rY1"),
        DgsProperty("rX2", "r", "Second horizontal coordinate", py_name="rX2"),
        DgsProperty("rY2", "r", "Second vertical coordinate", py_name="rY2"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("format", "p", "Text format reference", py_name="format_ref"),
    ]

    def __init__(self) -> None:
        """Initialize the diagram text fields.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.ifont: int = 0
        self.anr: int = 0
        self.vlpos: int = 0
        self.sh_frame: int = 0
        self.do_rot: int = 0
        self.iKeepPos: int = 0
        self.iRot1_4: int = 0
        self.chars: int = 0
        self.iLines: int = 0
        self.zlvl: int = 0
        self.glvl: int = 0
        self.iOrient: int = 0
        self.iHorAlignPar: int = 0
        self.iVerAlignPar: int = 0
        self.iBoxRefPt: int = 0
        self.iSmBox: int = 0
        self.iLinSt: int = 0
        self.iCol: int = 0
        self.iParRefPt: int = 0
        self.iArrowVis: int = 0
        self.center_x: float = 0.0
        self.center_y: float = 0.0
        self.rotate: float = 0.0
        self.rLinWd: float = 0.0
        self.rX1: float = 0.0
        self.rY1: float = 0.0
        self.rX2: float = 0.0
        self.rY2: float = 0.0
        self.gnrl_modif: int = 0
        self.format_ref: str = ""


class RelUlim(DGSElement):
    """PowerFactory voltage-limit protection element."""

    __slots__ = ("root_id", "ID", "loc_name", "fold_id", "chr_name", "for_name", "outserv", "typ_id",
                 "usedLoop", "Uset", "Usetr", "Uang", "Tdel")
    element_type = "RelUlim"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
        DgsProperty("usedLoop", "i", "Measurement loop", py_name="usedLoop"),
        DgsProperty("Uset", "r", "Voltage setting", py_name="Uset"),
        DgsProperty("Usetr", "r", "Voltage reset setting", py_name="Usetr"),
        DgsProperty("Uang", "r", "Voltage angle setting", py_name="Uang"),
        DgsProperty("Tdel", "r", "Time delay", py_name="Tdel"),
    ]

    def __init__(self) -> None:
        """Initialize the voltage-limit settings.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.outserv: int = 0
        self.typ_id: str = ""
        self.usedLoop: int = 0
        self.Uset: float = 0.0
        self.Usetr: float = 0.0
        self.Uang: float = 0.0
        self.Tdel: float = 0.0


class TypUlim(DGSElement):
    """PowerFactory voltage-limit protection type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "sfiec", "sfansi", "rUset", "rUang",
                 "rTdel", "ifunc", "itype", "puBaseV", "iunitu", "iunitt", "Tres", "Ts", "Kr")
    element_type = "TypUlim"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("sfiec", "a:20", "IEC designation", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "ANSI designation", py_name="sfansi"),
        DgsProperty("rUset", "a:80", "Voltage setting expression", py_name="rUset"),
        DgsProperty("rUang", "a:80", "Angle setting expression", py_name="rUang"),
        DgsProperty("rTdel", "a:80", "Time delay expression", py_name="rTdel"),
        DgsProperty("ifunc", "i", "Function", py_name="ifunc"),
        DgsProperty("itype", "i", "Protection type", py_name="itype"),
        DgsProperty("puBaseV", "i", "Per-unit voltage base option", py_name="puBaseV"),
        DgsProperty("iunitu", "i", "Voltage unit option", py_name="iunitu"),
        DgsProperty("iunitt", "i", "Time unit option", py_name="iunitt"),
        DgsProperty("Tres", "r", "Reset time", py_name="Tres"),
        DgsProperty("Ts", "r", "Time setting", py_name="Ts"),
        DgsProperty("Kr", "r", "Reset setting", py_name="Kr"),
    ]

    def __init__(self) -> None:
        """Initialize the voltage-limit type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rUset: str = ""
        self.rUang: str = ""
        self.rTdel: str = ""
        self.ifunc: int = 0
        self.itype: int = 0
        self.puBaseV: int = 0
        self.iunitu: int = 0
        self.iunitt: int = 0
        self.Tres: float = 0.0
        self.Ts: float = 0.0
        self.Kr: float = 0.0


class RelChar(DGSElement):
    """Characteristic protection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "resetdis",
        "idir",
        "ModFrame",
        "calcuse",
        "Ipset",
        "Ipsetr",
        "Tpset",
        "ResetT",
        "Tshift",
        "Tadder",
        "minresptime",
        "udeftmin",
        "udeftmax",
        "gnrl_modif",
        "typ_id",
        "pcharac",
    )
    element_type = "RelChar"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("resetdis", "i", "resetdis", py_name="resetdis"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("ModFrame", "i", "ModFrame", py_name="ModFrame"),
        DgsProperty("calcuse", "i", "calcuse", py_name="calcuse"),
        DgsProperty("Ipset", "r", "Ipset", py_name="Ipset"),
        DgsProperty("Ipsetr", "r", "Ipsetr", py_name="Ipsetr"),
        DgsProperty("Tpset", "r", "Tpset", py_name="Tpset"),
        DgsProperty("ResetT", "r", "ResetT", py_name="ResetT"),
        DgsProperty("Tshift", "r", "Tshift", py_name="Tshift"),
        DgsProperty("Tadder", "r", "Tadder", py_name="Tadder"),
        DgsProperty("minresptime", "r", "minresptime", py_name="minresptime"),
        DgsProperty("udeftmin", "r", "udeftmin", py_name="udeftmin"),
        DgsProperty("udeftmax", "r", "udeftmax", py_name="udeftmax"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
        DgsProperty("pcharac", "p", "pcharac", py_name="pcharac"),
    ]

    def __init__(self) -> None:
        """Initialize the characteristic protection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.resetdis: int = 0
        self.idir: int = 0
        self.ModFrame: int = 0
        self.calcuse: int = 0
        self.Ipset: float = 0.0
        self.Ipsetr: float = 0.0
        self.Tpset: float = 0.0
        self.ResetT: float = 0.0
        self.Tshift: float = 0.0
        self.Tadder: float = 0.0
        self.minresptime: float = 0.0
        self.udeftmin: float = 0.0
        self.udeftmax: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None
        self.pcharac: str | None = None


class RelCtadapt(DGSElement):
    """Current transformer adaptation element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "icontype",
        "trasfgroup",
        "iremoveI0",
        "LLVolt",
        "CTratio",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelCtadapt"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("icontype", "i", "icontype", py_name="icontype"),
        DgsProperty("trasfgroup", "i", "trasfgroup", py_name="trasfgroup"),
        DgsProperty("iremoveI0", "i", "iremoveI0", py_name="iremoveI0"),
        DgsProperty("LLVolt", "r", "LLVolt", py_name="LLVolt"),
        DgsProperty("CTratio", "r", "CTratio", py_name="CTratio"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the current transformer adaptation element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.icontype: int = 0
        self.trasfgroup: int = 0
        self.iremoveI0: int = 0
        self.LLVolt: float = 0.0
        self.CTratio: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelDisbl(DGSElement):
    """Distance blocking element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "X",
        "R",
        "B",
        "G",
        "phi",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDisbl"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("X", "r", "X", py_name="X"),
        DgsProperty("R", "r", "R", py_name="R"),
        DgsProperty("B", "r", "B", py_name="B"),
        DgsProperty("G", "r", "G", py_name="G"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the distance blocking element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.X: float = 0.0
        self.R: float = 0.0
        self.B: float = 0.0
        self.G: float = 0.0
        self.phi: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelDisloadenc(DGSElement):
    """Distance load encroachment element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "ZLF",
        "ZLR",
        "PLAF",
        "NLAF",
        "PLAR",
        "NLAR",
        "Rloadphph",
        "Rloadphe",
        "philoadphph",
        "philoadphe",
        "BFR",
        "BFL",
        "BRR",
        "BRL",
        "BFLang",
        "BRLang",
        "BND",
        "BNDang",
        "kR",
        "dR",
        "kRFw",
        "kRRv",
        "Rloadfw",
        "Rloadrev",
        "phiload",
        "Reach",
        "Angle",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDisloadenc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("ZLF", "r", "ZLF", py_name="ZLF"),
        DgsProperty("ZLR", "r", "ZLR", py_name="ZLR"),
        DgsProperty("PLAF", "r", "PLAF", py_name="PLAF"),
        DgsProperty("NLAF", "r", "NLAF", py_name="NLAF"),
        DgsProperty("PLAR", "r", "PLAR", py_name="PLAR"),
        DgsProperty("NLAR", "r", "NLAR", py_name="NLAR"),
        DgsProperty("Rloadphph", "r", "Rloadphph", py_name="Rloadphph"),
        DgsProperty("Rloadphe", "r", "Rloadphe", py_name="Rloadphe"),
        DgsProperty("philoadphph", "r", "philoadphph", py_name="philoadphph"),
        DgsProperty("philoadphe", "r", "philoadphe", py_name="philoadphe"),
        DgsProperty("BFR", "r", "BFR", py_name="BFR"),
        DgsProperty("BFL", "r", "BFL", py_name="BFL"),
        DgsProperty("BRR", "r", "BRR", py_name="BRR"),
        DgsProperty("BRL", "r", "BRL", py_name="BRL"),
        DgsProperty("BFLang", "r", "BFLang", py_name="BFLang"),
        DgsProperty("BRLang", "r", "BRLang", py_name="BRLang"),
        DgsProperty("BND", "r", "BND", py_name="BND"),
        DgsProperty("BNDang", "r", "BNDang", py_name="BNDang"),
        DgsProperty("kR", "r", "kR", py_name="kR"),
        DgsProperty("dR", "r", "dR", py_name="dR"),
        DgsProperty("kRFw", "r", "kRFw", py_name="kRFw"),
        DgsProperty("kRRv", "r", "kRRv", py_name="kRRv"),
        DgsProperty("Rloadfw", "r", "Rloadfw", py_name="Rloadfw"),
        DgsProperty("Rloadrev", "r", "Rloadrev", py_name="Rloadrev"),
        DgsProperty("phiload", "r", "phiload", py_name="phiload"),
        DgsProperty("Reach", "r", "Reach", py_name="Reach"),
        DgsProperty("Angle", "r", "Angle", py_name="Angle"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the distance load encroachment element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.ZLF: float = 0.0
        self.ZLR: float = 0.0
        self.PLAF: float = 0.0
        self.NLAF: float = 0.0
        self.PLAR: float = 0.0
        self.NLAR: float = 0.0
        self.Rloadphph: float = 0.0
        self.Rloadphe: float = 0.0
        self.philoadphph: float = 0.0
        self.philoadphe: float = 0.0
        self.BFR: float = 0.0
        self.BFL: float = 0.0
        self.BRR: float = 0.0
        self.BRL: float = 0.0
        self.BFLang: float = 0.0
        self.BRLang: float = 0.0
        self.BND: float = 0.0
        self.BNDang: float = 0.0
        self.kR: float = 0.0
        self.dR: float = 0.0
        self.kRFw: float = 0.0
        self.kRRv: float = 0.0
        self.Rloadfw: float = 0.0
        self.Rloadrev: float = 0.0
        self.phiload: float = 0.0
        self.Reach: float = 0.0
        self.Angle: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class TypChar(DGSElement):
    """Characteristic protection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "sfiec",
        "sfansi",
        "rIpset",
        "rTadder",
        "rminresptime",
        "rTshift",
        "atype",
        "iSchemeStatus",
        "itaddunit",
        "imrtunit",
        "puBaseV",
        "cpslayout",
        "iunit",
        "irecltarget",
        "idirpos",
        "iincTs",
        "iresetconf",
        "ienabled",
        "tmcunit",
        "imcunit",
        "iinclbreakt",
        "inegout",
        "Ts",
        "Kr",
        "Tr",
        "tshifter",
        "ishifter",
        "tmultiplier",
        "imultiplier",
        "gnrl_modif",
        "pref",
        "pcharac",
        "prcharac",
    )
    element_type = "TypChar"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("rIpset", "a:80", "rIpset", py_name="rIpset"),
        DgsProperty("rTadder", "a:80", "rTadder", py_name="rTadder"),
        DgsProperty("rminresptime", "a:80", "rminresptime", py_name="rminresptime"),
        DgsProperty("rTshift", "a:80", "rTshift", py_name="rTshift"),
        DgsProperty("atype", "a:9", "atype", py_name="atype"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("itaddunit", "i", "itaddunit", py_name="itaddunit"),
        DgsProperty("imrtunit", "i", "imrtunit", py_name="imrtunit"),
        DgsProperty("puBaseV", "i", "puBaseV", py_name="puBaseV"),
        DgsProperty("cpslayout", "i", "cpslayout", py_name="cpslayout"),
        DgsProperty("iunit", "i", "iunit", py_name="iunit"),
        DgsProperty("irecltarget", "i", "irecltarget", py_name="irecltarget"),
        DgsProperty("idirpos", "i", "idirpos", py_name="idirpos"),
        DgsProperty("iincTs", "i", "iincTs", py_name="iincTs"),
        DgsProperty("iresetconf", "i", "iresetconf", py_name="iresetconf"),
        DgsProperty("ienabled", "i", "ienabled", py_name="ienabled"),
        DgsProperty("tmcunit", "i", "tmcunit", py_name="tmcunit"),
        DgsProperty("imcunit", "i", "imcunit", py_name="imcunit"),
        DgsProperty("iinclbreakt", "i", "iinclbreakt", py_name="iinclbreakt"),
        DgsProperty("inegout", "i", "inegout", py_name="inegout"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("tshifter", "r", "tshifter", py_name="tshifter"),
        DgsProperty("ishifter", "r", "ishifter", py_name="ishifter"),
        DgsProperty("tmultiplier", "r", "tmultiplier", py_name="tmultiplier"),
        DgsProperty("imultiplier", "r", "imultiplier", py_name="imultiplier"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("pref", "p", "pref", py_name="pref"),
    ]

    def __init__(self) -> None:
        """Initialize the characteristic protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rIpset: str = ""
        self.rTadder: str = ""
        self.rminresptime: str = ""
        self.rTshift: str = ""
        self.atype: str = ""
        self.iSchemeStatus: int = 0
        self.itaddunit: int = 0
        self.imrtunit: int = 0
        self.puBaseV: int = 0
        self.cpslayout: int = 0
        self.iunit: int = 0
        self.irecltarget: int = 0
        self.idirpos: int = 0
        self.iincTs: int = 0
        self.iresetconf: int = 0
        self.ienabled: int = 0
        self.tmcunit: int = 0
        self.imcunit: int = 0
        self.iinclbreakt: int = 0
        self.inegout: int = 0
        self.Ts: float = 0.0
        self.Kr: float = 0.0
        self.Tr: float = 0.0
        self.tshifter: float = 0.0
        self.ishifter: float = 0.0
        self.tmultiplier: float = 0.0
        self.imultiplier: float = 0.0
        self.gnrl_modif: int = 0
        self.pref: str | None = None
        self.pcharac: List[str | None] = list()
        self.prcharac: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypChar:
        """Read ordered characteristic references and retain empty slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed characteristic protection type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypChar = super().parse_line(line, header_map)
        obj.pcharac = _parse_dgs_reference_vector(parts, header_map, "pcharac")
        obj.prcharac = _parse_dgs_reference_vector(parts, header_map, "prcharac")
        return obj


class TypCtadapt(DGSElement):
    """Current transformer adaptation type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "atype",
        "rLLVolt",
        "rCTratio",
        "iSchemeStatus",
        "iremoveI0conf",
        "gnrl_modif",
        "prefblock",
    )
    element_type = "TypCtadapt"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("atype", "a:4", "atype", py_name="atype"),
        DgsProperty("rLLVolt", "a:80", "rLLVolt", py_name="rLLVolt"),
        DgsProperty("rCTratio", "a:80", "rCTratio", py_name="rCTratio"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iremoveI0conf", "i", "iremoveI0conf", py_name="iremoveI0conf"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("prefblock", "p", "prefblock", py_name="prefblock"),
    ]

    def __init__(self) -> None:
        """Initialize the current transformer adaptation type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.atype: str = ""
        self.rLLVolt: str = ""
        self.rCTratio: str = ""
        self.iSchemeStatus: int = 0
        self.iremoveI0conf: int = 0
        self.gnrl_modif: int = 0
        self.prefblock: str | None = None


class TypDisbl(DGSElement):
    """Distance blocking type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aunit",
        "sfiec",
        "sfansi",
        "rX",
        "rR",
        "rB",
        "rG",
        "rphi",
        "iSchemeStatus",
        "iphases",
        "izone",
        "ichatp",
        "iphip90",
        "imethod",
        "idigital",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
    )
    element_type = "TypDisbl"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aunit", "a:5", "aunit", py_name="aunit"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("rX", "a:80", "rX", py_name="rX"),
        DgsProperty("rR", "a:80", "rR", py_name="rR"),
        DgsProperty("rB", "a:80", "rB", py_name="rB"),
        DgsProperty("rG", "a:80", "rG", py_name="rG"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("izone", "i", "izone", py_name="izone"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("iphip90", "i", "iphip90", py_name="iphip90"),
        DgsProperty("imethod", "i", "imethod", py_name="imethod"),
        DgsProperty("idigital", "i", "idigital", py_name="idigital"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the distance blocking type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aunit: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rX: str = ""
        self.rR: str = ""
        self.rB: str = ""
        self.rG: str = ""
        self.rphi: str = ""
        self.iSchemeStatus: int = 0
        self.iphases: int = 0
        self.izone: int = 0
        self.ichatp: int = 0
        self.iphip90: int = 0
        self.imethod: int = 0
        self.idigital: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0


class TypDisloadenc(DGSElement):
    """Distance load encroachment type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aunit",
        "rdR",
        "rkR",
        "rkRFw",
        "rkRRv",
        "rZLF",
        "rZLR",
        "rPLAF",
        "rNLAF",
        "rPLAR",
        "rNLAR",
        "rRloadphph",
        "rRloadphe",
        "rphiloadphph",
        "rphiloadphe",
        "rRloadfw",
        "rRloadrev",
        "rphiload",
        "rReach",
        "rAngle",
        "rBFR",
        "rBFL",
        "rBRR",
        "rBRL",
        "rBFLang",
        "rBRLang",
        "rBND",
        "rBNDang",
        "iSchemeStatus",
        "iphases",
        "ichatp",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
        "prefblock",
    )
    element_type = "TypDisloadenc"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aunit", "a:5", "aunit", py_name="aunit"),
        DgsProperty("rdR", "a:80", "rdR", py_name="rdR"),
        DgsProperty("rkR", "a:80", "rkR", py_name="rkR"),
        DgsProperty("rkRFw", "a:80", "rkRFw", py_name="rkRFw"),
        DgsProperty("rkRRv", "a:80", "rkRRv", py_name="rkRRv"),
        DgsProperty("rZLF", "a:80", "rZLF", py_name="rZLF"),
        DgsProperty("rZLR", "a:80", "rZLR", py_name="rZLR"),
        DgsProperty("rPLAF", "a:80", "rPLAF", py_name="rPLAF"),
        DgsProperty("rNLAF", "a:80", "rNLAF", py_name="rNLAF"),
        DgsProperty("rPLAR", "a:80", "rPLAR", py_name="rPLAR"),
        DgsProperty("rNLAR", "a:80", "rNLAR", py_name="rNLAR"),
        DgsProperty("rRloadphph", "a:80", "rRloadphph", py_name="rRloadphph"),
        DgsProperty("rRloadphe", "a:80", "rRloadphe", py_name="rRloadphe"),
        DgsProperty("rphiloadphph", "a:80", "rphiloadphph", py_name="rphiloadphph"),
        DgsProperty("rphiloadphe", "a:80", "rphiloadphe", py_name="rphiloadphe"),
        DgsProperty("rRloadfw", "a:80", "rRloadfw", py_name="rRloadfw"),
        DgsProperty("rRloadrev", "a:80", "rRloadrev", py_name="rRloadrev"),
        DgsProperty("rphiload", "a:80", "rphiload", py_name="rphiload"),
        DgsProperty("rReach", "a:80", "rReach", py_name="rReach"),
        DgsProperty("rAngle", "a:80", "rAngle", py_name="rAngle"),
        DgsProperty("rBFR", "a:80", "rBFR", py_name="rBFR"),
        DgsProperty("rBFL", "a:80", "rBFL", py_name="rBFL"),
        DgsProperty("rBRR", "a:80", "rBRR", py_name="rBRR"),
        DgsProperty("rBRL", "a:80", "rBRL", py_name="rBRL"),
        DgsProperty("rBFLang", "a:80", "rBFLang", py_name="rBFLang"),
        DgsProperty("rBRLang", "a:80", "rBRLang", py_name="rBRLang"),
        DgsProperty("rBND", "a:80", "rBND", py_name="rBND"),
        DgsProperty("rBNDang", "a:80", "rBNDang", py_name="rBNDang"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("prefblock", "p", "prefblock", py_name="prefblock"),
    ]

    def __init__(self) -> None:
        """Initialize the distance load encroachment type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aunit: str = ""
        self.rdR: str = ""
        self.rkR: str = ""
        self.rkRFw: str = ""
        self.rkRRv: str = ""
        self.rZLF: str = ""
        self.rZLR: str = ""
        self.rPLAF: str = ""
        self.rNLAF: str = ""
        self.rPLAR: str = ""
        self.rNLAR: str = ""
        self.rRloadphph: str = ""
        self.rRloadphe: str = ""
        self.rphiloadphph: str = ""
        self.rphiloadphe: str = ""
        self.rRloadfw: str = ""
        self.rRloadrev: str = ""
        self.rphiload: str = ""
        self.rReach: str = ""
        self.rAngle: str = ""
        self.rBFR: str = ""
        self.rBFL: str = ""
        self.rBRR: str = ""
        self.rBRL: str = ""
        self.rBFLang: str = ""
        self.rBRLang: str = ""
        self.rBND: str = ""
        self.rBNDang: str = ""
        self.iSchemeStatus: int = 0
        self.iphases: int = 0
        self.ichatp: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0
        self.prefblock: str | None = None


class RelDir(DGSElement):
    """Directional protection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "idir",
        "imeasure",
        "idpol",
        "mtau",
        "mtac",
        "phisec",
        "phimax",
        "phimin",
        "phimaxrev",
        "phiminrev",
        "curopu",
        "curopur",
        "upolu",
        "upolur",
        "produ",
        "produr",
        "curopc",
        "curopcr",
        "cpolc",
        "cpolcr",
        "memuse",
        "memsync",
        "Tmem",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDir"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("imeasure", "i", "imeasure", py_name="imeasure"),
        DgsProperty("idpol", "i", "idpol", py_name="idpol"),
        DgsProperty("mtau", "r", "mtau", py_name="mtau"),
        DgsProperty("mtac", "r", "mtac", py_name="mtac"),
        DgsProperty("phisec", "r", "phisec", py_name="phisec"),
        DgsProperty("phimax", "r", "phimax", py_name="phimax"),
        DgsProperty("phimin", "r", "phimin", py_name="phimin"),
        DgsProperty("phimaxrev", "r", "phimaxrev", py_name="phimaxrev"),
        DgsProperty("phiminrev", "r", "phiminrev", py_name="phiminrev"),
        DgsProperty("curopu", "r", "curopu", py_name="curopu"),
        DgsProperty("curopur", "r", "curopur", py_name="curopur"),
        DgsProperty("upolu", "r", "upolu", py_name="upolu"),
        DgsProperty("upolur", "r", "upolur", py_name="upolur"),
        DgsProperty("produ", "r", "produ", py_name="produ"),
        DgsProperty("produr", "r", "produr", py_name="produr"),
        DgsProperty("curopc", "r", "curopc", py_name="curopc"),
        DgsProperty("curopcr", "r", "curopcr", py_name="curopcr"),
        DgsProperty("cpolc", "r", "cpolc", py_name="cpolc"),
        DgsProperty("cpolcr", "r", "cpolcr", py_name="cpolcr"),
        DgsProperty("memuse", "r", "memuse", py_name="memuse"),
        DgsProperty("memsync", "r", "memsync", py_name="memsync"),
        DgsProperty("Tmem", "r", "Tmem", py_name="Tmem"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the directional protection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.imeasure: int = 0
        self.idpol: int = 0
        self.mtau: float = 0.0
        self.mtac: float = 0.0
        self.phisec: float = 0.0
        self.phimax: float = 0.0
        self.phimin: float = 0.0
        self.phimaxrev: float = 0.0
        self.phiminrev: float = 0.0
        self.curopu: float = 0.0
        self.curopur: float = 0.0
        self.upolu: float = 0.0
        self.upolur: float = 0.0
        self.produ: float = 0.0
        self.produr: float = 0.0
        self.curopc: float = 0.0
        self.curopcr: float = 0.0
        self.cpolc: float = 0.0
        self.cpolcr: float = 0.0
        self.memuse: float = 0.0
        self.memsync: float = 0.0
        self.Tmem: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelDisdir(DGSElement):
    """Directional distance protection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "idir",
        "phi",
        "alpha",
        "phisec",
        "imin",
        "umin",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDisdir"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("alpha", "r", "alpha", py_name="alpha"),
        DgsProperty("phisec", "r", "phisec", py_name="phisec"),
        DgsProperty("imin", "r", "imin", py_name="imin"),
        DgsProperty("umin", "r", "umin", py_name="umin"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the directional distance protection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.phi: float = 0.0
        self.alpha: float = 0.0
        self.phisec: float = 0.0
        self.imin: float = 0.0
        self.umin: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelZpol(DGSElement):
    """Impedance polarization element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "complexrepr",
        "complexreprm",
        "iSCompenLine",
        "IFsub",
        "k0",
        "phik0",
        "ReRl",
        "XeXl",
        "k0m",
        "phik0m",
        "RmRl",
        "XmXl",
        "PcompRatio",
        "lineangle",
        "memuse",
        "memreset",
        "Tmem",
        "pol2k",
        "pol2k_me",
        "adaptCross",
        "adaptSelf",
        "CompAngle0",
        "CompAngle2",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelZpol"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("complexrepr", "i", "complexrepr", py_name="complexrepr"),
        DgsProperty("complexreprm", "i", "complexreprm", py_name="complexreprm"),
        DgsProperty("iSCompenLine", "i", "iSCompenLine", py_name="iSCompenLine"),
        DgsProperty("IFsub", "i", "IFsub", py_name="IFsub"),
        DgsProperty("k0", "r", "k0", py_name="k0"),
        DgsProperty("phik0", "r", "phik0", py_name="phik0"),
        DgsProperty("ReRl", "r", "ReRl", py_name="ReRl"),
        DgsProperty("XeXl", "r", "XeXl", py_name="XeXl"),
        DgsProperty("k0m", "r", "k0m", py_name="k0m"),
        DgsProperty("phik0m", "r", "phik0m", py_name="phik0m"),
        DgsProperty("RmRl", "r", "RmRl", py_name="RmRl"),
        DgsProperty("XmXl", "r", "XmXl", py_name="XmXl"),
        DgsProperty("PcompRatio", "r", "PcompRatio", py_name="PcompRatio"),
        DgsProperty("lineangle", "r", "lineangle", py_name="lineangle"),
        DgsProperty("memuse", "r", "memuse", py_name="memuse"),
        DgsProperty("memreset", "r", "memreset", py_name="memreset"),
        DgsProperty("Tmem", "r", "Tmem", py_name="Tmem"),
        DgsProperty("pol2k", "r", "pol2k", py_name="pol2k"),
        DgsProperty("pol2k_me", "r", "pol2k_me", py_name="pol2k_me"),
        DgsProperty("adaptCross", "r", "adaptCross", py_name="adaptCross"),
        DgsProperty("adaptSelf", "r", "adaptSelf", py_name="adaptSelf"),
        DgsProperty("CompAngle0", "r", "CompAngle0", py_name="CompAngle0"),
        DgsProperty("CompAngle2", "r", "CompAngle2", py_name="CompAngle2"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the impedance polarization element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.complexrepr: int = 0
        self.complexreprm: int = 0
        self.iSCompenLine: int = 0
        self.IFsub: int = 0
        self.k0: float = 0.0
        self.phik0: float = 0.0
        self.ReRl: float = 0.0
        self.XeXl: float = 0.0
        self.k0m: float = 0.0
        self.phik0m: float = 0.0
        self.RmRl: float = 0.0
        self.XmXl: float = 0.0
        self.PcompRatio: float = 0.0
        self.lineangle: float = 0.0
        self.memuse: float = 0.0
        self.memreset: float = 0.0
        self.Tmem: float = 0.0
        self.pol2k: float = 0.0
        self.pol2k_me: float = 0.0
        self.adaptCross: float = 0.0
        self.adaptSelf: float = 0.0
        self.CompAngle0: float = 0.0
        self.CompAngle2: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class TypDir(DGSElement):
    """Directional protection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "sfiec",
        "sfansi",
        "atype",
        "apol",
        "ameastp",
        "rmtau",
        "rmtac",
        "rphisec",
        "rphimax",
        "rphimin",
        "rphimaxrev",
        "rphiminrev",
        "rcuropu",
        "rupolu",
        "rprodu",
        "rcuropc",
        "rcpolc",
        "rmemuse",
        "rmemsync",
        "rTmem",
        "awattcon",
        "iSchemeStatus",
        "conSignal",
        "imtadir",
        "ichatp",
        "dpolex",
        "iunitc",
        "iunitu",
        "iunitpu",
        "ikeep",
        "idirfixpos",
        "imem",
        "iTmemDef",
        "tmem",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
    )
    element_type = "TypDir"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("atype", "a:4", "atype", py_name="atype"),
        DgsProperty("apol", "a:4", "apol", py_name="apol"),
        DgsProperty("ameastp", "a:4", "ameastp", py_name="ameastp"),
        DgsProperty("rmtau", "a:80", "rmtau", py_name="rmtau"),
        DgsProperty("rmtac", "a:80", "rmtac", py_name="rmtac"),
        DgsProperty("rphisec", "a:80", "rphisec", py_name="rphisec"),
        DgsProperty("rphimax", "a:80", "rphimax", py_name="rphimax"),
        DgsProperty("rphimin", "a:80", "rphimin", py_name="rphimin"),
        DgsProperty("rphimaxrev", "a:80", "rphimaxrev", py_name="rphimaxrev"),
        DgsProperty("rphiminrev", "a:80", "rphiminrev", py_name="rphiminrev"),
        DgsProperty("rcuropu", "a:80", "rcuropu", py_name="rcuropu"),
        DgsProperty("rupolu", "a:80", "rupolu", py_name="rupolu"),
        DgsProperty("rprodu", "a:80", "rprodu", py_name="rprodu"),
        DgsProperty("rcuropc", "a:80", "rcuropc", py_name="rcuropc"),
        DgsProperty("rcpolc", "a:80", "rcpolc", py_name="rcpolc"),
        DgsProperty("rmemuse", "a:80", "rmemuse", py_name="rmemuse"),
        DgsProperty("rmemsync", "a:80", "rmemsync", py_name="rmemsync"),
        DgsProperty("rTmem", "a:80", "rTmem", py_name="rTmem"),
        DgsProperty("awattcon", "a:4", "awattcon", py_name="awattcon"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("conSignal", "i", "conSignal", py_name="conSignal"),
        DgsProperty("imtadir", "i", "imtadir", py_name="imtadir"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("dpolex", "i", "dpolex", py_name="dpolex"),
        DgsProperty("iunitc", "i", "iunitc", py_name="iunitc"),
        DgsProperty("iunitu", "i", "iunitu", py_name="iunitu"),
        DgsProperty("iunitpu", "i", "iunitpu", py_name="iunitpu"),
        DgsProperty("ikeep", "i", "ikeep", py_name="ikeep"),
        DgsProperty("idirfixpos", "i", "idirfixpos", py_name="idirfixpos"),
        DgsProperty("imem", "i", "imem", py_name="imem"),
        DgsProperty("iTmemDef", "i", "iTmemDef", py_name="iTmemDef"),
        DgsProperty("tmem", "i", "tmem", py_name="tmem"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the directional protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.atype: str = ""
        self.apol: str = ""
        self.ameastp: str = ""
        self.rmtau: str = ""
        self.rmtac: str = ""
        self.rphisec: str = ""
        self.rphimax: str = ""
        self.rphimin: str = ""
        self.rphimaxrev: str = ""
        self.rphiminrev: str = ""
        self.rcuropu: str = ""
        self.rupolu: str = ""
        self.rprodu: str = ""
        self.rcuropc: str = ""
        self.rcpolc: str = ""
        self.rmemuse: str = ""
        self.rmemsync: str = ""
        self.rTmem: str = ""
        self.awattcon: str = ""
        self.iSchemeStatus: int = 0
        self.conSignal: int = 0
        self.imtadir: int = 0
        self.ichatp: int = 0
        self.dpolex: int = 0
        self.iunitc: int = 0
        self.iunitu: int = 0
        self.iunitpu: int = 0
        self.ikeep: int = 0
        self.idirfixpos: int = 0
        self.imem: int = 0
        self.iTmemDef: int = 0
        self.tmem: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0


class TypDisdir(DGSElement):
    """Directional distance protection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aunit",
        "rphi",
        "ralpha",
        "rphisec",
        "rimin",
        "rumin",
        "iSchemeStatus",
        "iphases",
        "idirtp",
        "ichatp",
        "ioffset",
        "idirpos",
        "ifallback",
        "idirfixpos",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
    )
    element_type = "TypDisdir"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aunit", "a:5", "aunit", py_name="aunit"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("ralpha", "a:80", "ralpha", py_name="ralpha"),
        DgsProperty("rphisec", "a:80", "rphisec", py_name="rphisec"),
        DgsProperty("rimin", "a:80", "rimin", py_name="rimin"),
        DgsProperty("rumin", "a:80", "rumin", py_name="rumin"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("idirtp", "i", "idirtp", py_name="idirtp"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("ioffset", "i", "ioffset", py_name="ioffset"),
        DgsProperty("idirpos", "i", "idirpos", py_name="idirpos"),
        DgsProperty("ifallback", "i", "ifallback", py_name="ifallback"),
        DgsProperty("idirfixpos", "i", "idirfixpos", py_name="idirfixpos"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the directional distance protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aunit: str = ""
        self.rphi: str = ""
        self.ralpha: str = ""
        self.rphisec: str = ""
        self.rimin: str = ""
        self.rumin: str = ""
        self.iSchemeStatus: int = 0
        self.iphases: int = 0
        self.idirtp: int = 0
        self.ichatp: int = 0
        self.ioffset: int = 0
        self.idirpos: int = 0
        self.ifallback: int = 0
        self.idirfixpos: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0


class TypZpol(DGSElement):
    """Impedance polarization type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "rk0",
        "rphik0",
        "rReRl",
        "rXeXl",
        "rk0m",
        "rphik0m",
        "rRmRl",
        "rXmXl",
        "rPcompRatio",
        "rlineangle",
        "rpol2k",
        "rmemuse",
        "rmemreset",
        "rTmem",
        "radaptCross",
        "radaptSelf",
        "rpol2k_me",
        "rCompAngle0",
        "rCompAngle2",
        "iSchemeStatus",
        "itype",
        "izone",
        "iImpUnit",
        "iEFactRep",
        "iEFactInp",
        "iEFactRepm",
        "iPcompDef",
        "ipol",
        "ipol2",
        "imemtype",
        "iTmemDef",
        "iremfloop",
        "iSCLineConf",
        "ipol_me",
        "ipol2_me",
        "iRXsigs",
        "iRXCMethod",
        "imem",
        "tmem",
        "gnrl_modif",
    )
    element_type = "TypZpol"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("rk0", "a:80", "rk0", py_name="rk0"),
        DgsProperty("rphik0", "a:80", "rphik0", py_name="rphik0"),
        DgsProperty("rReRl", "a:80", "rReRl", py_name="rReRl"),
        DgsProperty("rXeXl", "a:80", "rXeXl", py_name="rXeXl"),
        DgsProperty("rk0m", "a:80", "rk0m", py_name="rk0m"),
        DgsProperty("rphik0m", "a:80", "rphik0m", py_name="rphik0m"),
        DgsProperty("rRmRl", "a:80", "rRmRl", py_name="rRmRl"),
        DgsProperty("rXmXl", "a:80", "rXmXl", py_name="rXmXl"),
        DgsProperty("rPcompRatio", "a:80", "rPcompRatio", py_name="rPcompRatio"),
        DgsProperty("rlineangle", "a:80", "rlineangle", py_name="rlineangle"),
        DgsProperty("rpol2k", "a:80", "rpol2k", py_name="rpol2k"),
        DgsProperty("rmemuse", "a:80", "rmemuse", py_name="rmemuse"),
        DgsProperty("rmemreset", "a:80", "rmemreset", py_name="rmemreset"),
        DgsProperty("rTmem", "a:80", "rTmem", py_name="rTmem"),
        DgsProperty("radaptCross", "a:80", "radaptCross", py_name="radaptCross"),
        DgsProperty("radaptSelf", "a:80", "radaptSelf", py_name="radaptSelf"),
        DgsProperty("rpol2k_me", "a:80", "rpol2k_me", py_name="rpol2k_me"),
        DgsProperty("rCompAngle0", "a:80", "rCompAngle0", py_name="rCompAngle0"),
        DgsProperty("rCompAngle2", "a:80", "rCompAngle2", py_name="rCompAngle2"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("itype", "i", "itype", py_name="itype"),
        DgsProperty("izone", "i", "izone", py_name="izone"),
        DgsProperty("iImpUnit", "i", "iImpUnit", py_name="iImpUnit"),
        DgsProperty("iEFactRep", "i", "iEFactRep", py_name="iEFactRep"),
        DgsProperty("iEFactInp", "i", "iEFactInp", py_name="iEFactInp"),
        DgsProperty("iEFactRepm", "i", "iEFactRepm", py_name="iEFactRepm"),
        DgsProperty("iPcompDef", "i", "iPcompDef", py_name="iPcompDef"),
        DgsProperty("ipol", "i", "ipol", py_name="ipol"),
        DgsProperty("ipol2", "i", "ipol2", py_name="ipol2"),
        DgsProperty("imemtype", "i", "imemtype", py_name="imemtype"),
        DgsProperty("iTmemDef", "i", "iTmemDef", py_name="iTmemDef"),
        DgsProperty("iremfloop", "i", "iremfloop", py_name="iremfloop"),
        DgsProperty("iSCLineConf", "i", "iSCLineConf", py_name="iSCLineConf"),
        DgsProperty("ipol_me", "i", "ipol_me", py_name="ipol_me"),
        DgsProperty("ipol2_me", "i", "ipol2_me", py_name="ipol2_me"),
        DgsProperty("iRXsigs", "i", "iRXsigs", py_name="iRXsigs"),
        DgsProperty("iRXCMethod", "i", "iRXCMethod", py_name="iRXCMethod"),
        DgsProperty("imem", "i", "imem", py_name="imem"),
        DgsProperty("tmem", "i", "tmem", py_name="tmem"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the impedance polarization type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.rk0: str = ""
        self.rphik0: str = ""
        self.rReRl: str = ""
        self.rXeXl: str = ""
        self.rk0m: str = ""
        self.rphik0m: str = ""
        self.rRmRl: str = ""
        self.rXmXl: str = ""
        self.rPcompRatio: str = ""
        self.rlineangle: str = ""
        self.rpol2k: str = ""
        self.rmemuse: str = ""
        self.rmemreset: str = ""
        self.rTmem: str = ""
        self.radaptCross: str = ""
        self.radaptSelf: str = ""
        self.rpol2k_me: str = ""
        self.rCompAngle0: str = ""
        self.rCompAngle2: str = ""
        self.iSchemeStatus: int = 0
        self.itype: int = 0
        self.izone: int = 0
        self.iImpUnit: int = 0
        self.iEFactRep: int = 0
        self.iEFactInp: int = 0
        self.iEFactRepm: int = 0
        self.iPcompDef: int = 0
        self.ipol: int = 0
        self.ipol2: int = 0
        self.imemtype: int = 0
        self.iTmemDef: int = 0
        self.iremfloop: int = 0
        self.iSCLineConf: int = 0
        self.ipol_me: int = 0
        self.ipol2_me: int = 0
        self.iRXsigs: int = 0
        self.iRXCMethod: int = 0
        self.imem: int = 0
        self.tmem: int = 0
        self.gnrl_modif: int = 0


class RelDismho(DGSElement):
    """Mho distance protection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "idir",
        "arcen",
        "Zm",
        "Xm",
        "Rm",
        "Zres",
        "Restraint",
        "phi",
        "alpha",
        "Zoff",
        "koff",
        "offang",
        "xpos",
        "xneg",
        "arcalpha",
        "arck",
        "kZ",
        "dZ",
        "sqwvthresh",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDismho"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("arcen", "i", "arcen", py_name="arcen"),
        DgsProperty("Zm", "r", "Zm", py_name="Zm"),
        DgsProperty("Xm", "r", "Xm", py_name="Xm"),
        DgsProperty("Rm", "r", "Rm", py_name="Rm"),
        DgsProperty("Zres", "r", "Zres", py_name="Zres"),
        DgsProperty("Restraint", "r", "Restraint", py_name="Restraint"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("alpha", "r", "alpha", py_name="alpha"),
        DgsProperty("Zoff", "r", "Zoff", py_name="Zoff"),
        DgsProperty("koff", "r", "koff", py_name="koff"),
        DgsProperty("offang", "r", "offang", py_name="offang"),
        DgsProperty("xpos", "r", "xpos", py_name="xpos"),
        DgsProperty("xneg", "r", "xneg", py_name="xneg"),
        DgsProperty("arcalpha", "r", "arcalpha", py_name="arcalpha"),
        DgsProperty("arck", "r", "arck", py_name="arck"),
        DgsProperty("kZ", "r", "kZ", py_name="kZ"),
        DgsProperty("dZ", "r", "dZ", py_name="dZ"),
        DgsProperty("sqwvthresh", "r", "sqwvthresh", py_name="sqwvthresh"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the mho distance protection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.arcen: int = 0
        self.Zm: float = 0.0
        self.Xm: float = 0.0
        self.Rm: float = 0.0
        self.Zres: float = 0.0
        self.Restraint: float = 0.0
        self.phi: float = 0.0
        self.alpha: float = 0.0
        self.Zoff: float = 0.0
        self.koff: float = 0.0
        self.offang: float = 0.0
        self.xpos: float = 0.0
        self.xneg: float = 0.0
        self.arcalpha: float = 0.0
        self.arck: float = 0.0
        self.kZ: float = 0.0
        self.dZ: float = 0.0
        self.sqwvthresh: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelDispoly(DGSElement):
    """Polygonal distance protection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "idir",
        "hsalg",
        "Xmax",
        "X1PP",
        "X1RvPP",
        "X1PE",
        "X1RvPE",
        "Zmax",
        "Xmin",
        "kxmin",
        "Rmax",
        "R1PP",
        "R1PE",
        "X0RvPE",
        "krmax",
        "REmax",
        "RFPP",
        "RFRvPP",
        "RFPE",
        "RFRvPE",
        "Rmin",
        "krmin",
        "phi",
        "alpha",
        "beta",
        "X0PE",
        "R0PE",
        "Rtilt",
        "krtilt",
        "k0",
        "phik0",
        "dR",
        "dX",
        "kR",
        "kX",
        "dZ",
        "Zmaxrev",
        "krzmaxrev",
        "phi2",
        "nonhomogang",
        "gamma",
        "gamma2",
        "R1z",
        "kR1",
        "R2z",
        "kR2",
        "R3z",
        "kR3",
        "R4z",
        "kR4",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelDispoly"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("hsalg", "i", "hsalg", py_name="hsalg"),
        DgsProperty("Xmax", "r", "Xmax", py_name="Xmax"),
        DgsProperty("X1PP", "r", "X1PP", py_name="X1PP"),
        DgsProperty("X1RvPP", "r", "X1RvPP", py_name="X1RvPP"),
        DgsProperty("X1PE", "r", "X1PE", py_name="X1PE"),
        DgsProperty("X1RvPE", "r", "X1RvPE", py_name="X1RvPE"),
        DgsProperty("Zmax", "r", "Zmax", py_name="Zmax"),
        DgsProperty("Xmin", "r", "Xmin", py_name="Xmin"),
        DgsProperty("kxmin", "r", "kxmin", py_name="kxmin"),
        DgsProperty("Rmax", "r", "Rmax", py_name="Rmax"),
        DgsProperty("R1PP", "r", "R1PP", py_name="R1PP"),
        DgsProperty("R1PE", "r", "R1PE", py_name="R1PE"),
        DgsProperty("X0RvPE", "r", "X0RvPE", py_name="X0RvPE"),
        DgsProperty("krmax", "r", "krmax", py_name="krmax"),
        DgsProperty("REmax", "r", "REmax", py_name="REmax"),
        DgsProperty("RFPP", "r", "RFPP", py_name="RFPP"),
        DgsProperty("RFRvPP", "r", "RFRvPP", py_name="RFRvPP"),
        DgsProperty("RFPE", "r", "RFPE", py_name="RFPE"),
        DgsProperty("RFRvPE", "r", "RFRvPE", py_name="RFRvPE"),
        DgsProperty("Rmin", "r", "Rmin", py_name="Rmin"),
        DgsProperty("krmin", "r", "krmin", py_name="krmin"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("alpha", "r", "alpha", py_name="alpha"),
        DgsProperty("beta", "r", "beta", py_name="beta"),
        DgsProperty("X0PE", "r", "X0PE", py_name="X0PE"),
        DgsProperty("R0PE", "r", "R0PE", py_name="R0PE"),
        DgsProperty("Rtilt", "r", "Rtilt", py_name="Rtilt"),
        DgsProperty("krtilt", "r", "krtilt", py_name="krtilt"),
        DgsProperty("k0", "r", "k0", py_name="k0"),
        DgsProperty("phik0", "r", "phik0", py_name="phik0"),
        DgsProperty("dR", "r", "dR", py_name="dR"),
        DgsProperty("dX", "r", "dX", py_name="dX"),
        DgsProperty("kR", "r", "kR", py_name="kR"),
        DgsProperty("kX", "r", "kX", py_name="kX"),
        DgsProperty("dZ", "r", "dZ", py_name="dZ"),
        DgsProperty("Zmaxrev", "r", "Zmaxrev", py_name="Zmaxrev"),
        DgsProperty("krzmaxrev", "r", "krzmaxrev", py_name="krzmaxrev"),
        DgsProperty("phi2", "r", "phi2", py_name="phi2"),
        DgsProperty("nonhomogang", "r", "nonhomogang", py_name="nonhomogang"),
        DgsProperty("gamma", "r", "gamma", py_name="gamma"),
        DgsProperty("gamma2", "r", "gamma2", py_name="gamma2"),
        DgsProperty("R1z", "r", "R1z", py_name="R1z"),
        DgsProperty("kR1", "r", "kR1", py_name="kR1"),
        DgsProperty("R2z", "r", "R2z", py_name="R2z"),
        DgsProperty("kR2", "r", "kR2", py_name="kR2"),
        DgsProperty("R3z", "r", "R3z", py_name="R3z"),
        DgsProperty("kR3", "r", "kR3", py_name="kR3"),
        DgsProperty("R4z", "r", "R4z", py_name="R4z"),
        DgsProperty("kR4", "r", "kR4", py_name="kR4"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the polygonal distance protection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.hsalg: int = 0
        self.Xmax: float = 0.0
        self.X1PP: float = 0.0
        self.X1RvPP: float = 0.0
        self.X1PE: float = 0.0
        self.X1RvPE: float = 0.0
        self.Zmax: float = 0.0
        self.Xmin: float = 0.0
        self.kxmin: float = 0.0
        self.Rmax: float = 0.0
        self.R1PP: float = 0.0
        self.R1PE: float = 0.0
        self.X0RvPE: float = 0.0
        self.krmax: float = 0.0
        self.REmax: float = 0.0
        self.RFPP: float = 0.0
        self.RFRvPP: float = 0.0
        self.RFPE: float = 0.0
        self.RFRvPE: float = 0.0
        self.Rmin: float = 0.0
        self.krmin: float = 0.0
        self.phi: float = 0.0
        self.alpha: float = 0.0
        self.beta: float = 0.0
        self.X0PE: float = 0.0
        self.R0PE: float = 0.0
        self.Rtilt: float = 0.0
        self.krtilt: float = 0.0
        self.k0: float = 0.0
        self.phik0: float = 0.0
        self.dR: float = 0.0
        self.dX: float = 0.0
        self.kR: float = 0.0
        self.kX: float = 0.0
        self.dZ: float = 0.0
        self.Zmaxrev: float = 0.0
        self.krzmaxrev: float = 0.0
        self.phi2: float = 0.0
        self.nonhomogang: float = 0.0
        self.gamma: float = 0.0
        self.gamma2: float = 0.0
        self.R1z: float = 0.0
        self.kR1: float = 0.0
        self.R2z: float = 0.0
        self.kR2: float = 0.0
        self.R3z: float = 0.0
        self.kR3: float = 0.0
        self.R4z: float = 0.0
        self.kR4: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class RelFdetect(DGSElement):
    """Protection fault-detection element."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "iSchemeStatus",
        "outserv",
        "itype",
        "Ip2",
        "ip2",
        "Ie",
        "ie",
        "Ip1",
        "ip1",
        "U",
        "u",
        "Up2",
        "up2",
        "Z",
        "Uz",
        "uz",
        "Theta",
        "gnrl_modif",
        "typ_id",
    )
    element_type = "RelFdetect"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("itype", "i", "itype", py_name="itype"),
        DgsProperty("Ip2", "r", "Ip2", py_name="Ip2"),
        DgsProperty("ip2", "r", "ip2", py_name="ip2"),
        DgsProperty("Ie", "r", "Ie", py_name="Ie"),
        DgsProperty("ie", "r", "ie", py_name="ie"),
        DgsProperty("Ip1", "r", "Ip1", py_name="Ip1"),
        DgsProperty("ip1", "r", "ip1", py_name="ip1"),
        DgsProperty("U", "r", "U", py_name="U"),
        DgsProperty("u", "r", "u", py_name="u"),
        DgsProperty("Up2", "r", "Up2", py_name="Up2"),
        DgsProperty("up2", "r", "up2", py_name="up2"),
        DgsProperty("Z", "r", "Z", py_name="Z"),
        DgsProperty("Uz", "r", "Uz", py_name="Uz"),
        DgsProperty("uz", "r", "uz", py_name="uz"),
        DgsProperty("Theta", "r", "Theta", py_name="Theta"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the protection fault-detection element fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.itype: int = 0
        self.Ip2: float = 0.0
        self.ip2: float = 0.0
        self.Ie: float = 0.0
        self.ie: float = 0.0
        self.Ip1: float = 0.0
        self.ip1: float = 0.0
        self.U: float = 0.0
        self.u: float = 0.0
        self.Up2: float = 0.0
        self.up2: float = 0.0
        self.Z: float = 0.0
        self.Uz: float = 0.0
        self.uz: float = 0.0
        self.Theta: float = 0.0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None


class TypDismho(DGSElement):
    """Mho distance protection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aunit",
        "achatp",
        "sfiec",
        "sfansi",
        "rZm",
        "rXm",
        "rRm",
        "rZres",
        "rphi",
        "ralpha",
        "rZoff",
        "rkoff",
        "roffang",
        "rxpos",
        "rxneg",
        "rarcalpha",
        "rarck",
        "rkZ",
        "rdZ",
        "rsqwvthresh",
        "iSchemeStatus",
        "iusage",
        "iphases",
        "izone",
        "impInput",
        "iZoff",
        "iReachRes",
        "imethod",
        "iarcconf",
        "iarctyp",
        "idirpos",
        "isupplalpha",
        "sqwvthreshun",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
        "prefblock",
    )
    element_type = "TypDismho"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aunit", "a:5", "aunit", py_name="aunit"),
        DgsProperty("achatp", "a:5", "achatp", py_name="achatp"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("rZm", "a:80", "rZm", py_name="rZm"),
        DgsProperty("rXm", "a:80", "rXm", py_name="rXm"),
        DgsProperty("rRm", "a:80", "rRm", py_name="rRm"),
        DgsProperty("rZres", "a:80", "rZres", py_name="rZres"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("ralpha", "a:80", "ralpha", py_name="ralpha"),
        DgsProperty("rZoff", "a:80", "rZoff", py_name="rZoff"),
        DgsProperty("rkoff", "a:80", "rkoff", py_name="rkoff"),
        DgsProperty("roffang", "a:80", "roffang", py_name="roffang"),
        DgsProperty("rxpos", "a:80", "rxpos", py_name="rxpos"),
        DgsProperty("rxneg", "a:80", "rxneg", py_name="rxneg"),
        DgsProperty("rarcalpha", "a:80", "rarcalpha", py_name="rarcalpha"),
        DgsProperty("rarck", "a:80", "rarck", py_name="rarck"),
        DgsProperty("rkZ", "a:80", "rkZ", py_name="rkZ"),
        DgsProperty("rdZ", "a:80", "rdZ", py_name="rdZ"),
        DgsProperty("rsqwvthresh", "a:80", "rsqwvthresh", py_name="rsqwvthresh"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iusage", "i", "iusage", py_name="iusage"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("izone", "i", "izone", py_name="izone"),
        DgsProperty("impInput", "i", "impInput", py_name="impInput"),
        DgsProperty("iZoff", "i", "iZoff", py_name="iZoff"),
        DgsProperty("iReachRes", "i", "iReachRes", py_name="iReachRes"),
        DgsProperty("imethod", "i", "imethod", py_name="imethod"),
        DgsProperty("iarcconf", "i", "iarcconf", py_name="iarcconf"),
        DgsProperty("iarctyp", "i", "iarctyp", py_name="iarctyp"),
        DgsProperty("idirpos", "i", "idirpos", py_name="idirpos"),
        DgsProperty("isupplalpha", "i", "isupplalpha", py_name="isupplalpha"),
        DgsProperty("sqwvthreshun", "i", "sqwvthreshun", py_name="sqwvthreshun"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("prefblock", "p", "prefblock", py_name="prefblock"),
    ]

    def __init__(self) -> None:
        """Initialize the mho distance protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aunit: str = ""
        self.achatp: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rZm: str = ""
        self.rXm: str = ""
        self.rRm: str = ""
        self.rZres: str = ""
        self.rphi: str = ""
        self.ralpha: str = ""
        self.rZoff: str = ""
        self.rkoff: str = ""
        self.roffang: str = ""
        self.rxpos: str = ""
        self.rxneg: str = ""
        self.rarcalpha: str = ""
        self.rarck: str = ""
        self.rkZ: str = ""
        self.rdZ: str = ""
        self.rsqwvthresh: str = ""
        self.iSchemeStatus: int = 0
        self.iusage: int = 0
        self.iphases: int = 0
        self.izone: int = 0
        self.impInput: int = 0
        self.iZoff: int = 0
        self.iReachRes: int = 0
        self.imethod: int = 0
        self.iarcconf: int = 0
        self.iarctyp: int = 0
        self.idirpos: int = 0
        self.isupplalpha: int = 0
        self.sqwvthreshun: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0
        self.prefblock: str | None = None


class TypDispoly(DGSElement):
    """Polygonal distance protection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "aunit",
        "sfiec",
        "sfansi",
        "rXmax",
        "rX1PP",
        "rX1RvPP",
        "rX1PE",
        "rX1RvPE",
        "rZmax",
        "rXmin",
        "rkxmin",
        "rRmax",
        "rR1PP",
        "rR1PE",
        "rX0RvPE",
        "rREmax",
        "rRFPP",
        "rRFRvPP",
        "rRFPE",
        "rRFRvPE",
        "rkrmax",
        "rRmin",
        "rkrmin",
        "rphi",
        "ralpha",
        "rbeta",
        "rkrzmaxrev",
        "rX0PE",
        "rR0PE",
        "rRtilt",
        "rkrtilt",
        "rk0",
        "rphik0",
        "rdR",
        "rdX",
        "rkR",
        "rkX",
        "rdZ",
        "rZmaxrev",
        "rphi2",
        "rgamma",
        "rgamma2",
        "rnonhomogang",
        "rR1z",
        "rR2z",
        "rR3z",
        "rR4z",
        "iSchemeStatus",
        "iusage",
        "iphases",
        "izone",
        "ichatp",
        "iextdir",
        "idirpos",
        "isiemrx",
        "iRmax",
        "iXmin",
        "iRmin",
        "iRtilt",
        "iZmaxrev",
        "hsalgconf",
        "iz1loadcomp",
        "iR1",
        "iR2",
        "iR3",
        "iR4",
        "Ts",
        "Tr",
        "Kr",
        "gnrl_modif",
        "prefblock",
    )
    element_type = "TypDispoly"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aunit", "a:5", "aunit", py_name="aunit"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("rXmax", "a:80", "rXmax", py_name="rXmax"),
        DgsProperty("rX1PP", "a:80", "rX1PP", py_name="rX1PP"),
        DgsProperty("rX1RvPP", "a:80", "rX1RvPP", py_name="rX1RvPP"),
        DgsProperty("rX1PE", "a:80", "rX1PE", py_name="rX1PE"),
        DgsProperty("rX1RvPE", "a:80", "rX1RvPE", py_name="rX1RvPE"),
        DgsProperty("rZmax", "a:80", "rZmax", py_name="rZmax"),
        DgsProperty("rXmin", "a:80", "rXmin", py_name="rXmin"),
        DgsProperty("rkxmin", "a:80", "rkxmin", py_name="rkxmin"),
        DgsProperty("rRmax", "a:80", "rRmax", py_name="rRmax"),
        DgsProperty("rR1PP", "a:80", "rR1PP", py_name="rR1PP"),
        DgsProperty("rR1PE", "a:80", "rR1PE", py_name="rR1PE"),
        DgsProperty("rX0RvPE", "a:80", "rX0RvPE", py_name="rX0RvPE"),
        DgsProperty("rREmax", "a:80", "rREmax", py_name="rREmax"),
        DgsProperty("rRFPP", "a:80", "rRFPP", py_name="rRFPP"),
        DgsProperty("rRFRvPP", "a:80", "rRFRvPP", py_name="rRFRvPP"),
        DgsProperty("rRFPE", "a:80", "rRFPE", py_name="rRFPE"),
        DgsProperty("rRFRvPE", "a:80", "rRFRvPE", py_name="rRFRvPE"),
        DgsProperty("rkrmax", "a:80", "rkrmax", py_name="rkrmax"),
        DgsProperty("rRmin", "a:80", "rRmin", py_name="rRmin"),
        DgsProperty("rkrmin", "a:80", "rkrmin", py_name="rkrmin"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("ralpha", "a:80", "ralpha", py_name="ralpha"),
        DgsProperty("rbeta", "a:80", "rbeta", py_name="rbeta"),
        DgsProperty("rkrzmaxrev", "a:80", "rkrzmaxrev", py_name="rkrzmaxrev"),
        DgsProperty("rX0PE", "a:80", "rX0PE", py_name="rX0PE"),
        DgsProperty("rR0PE", "a:80", "rR0PE", py_name="rR0PE"),
        DgsProperty("rRtilt", "a:80", "rRtilt", py_name="rRtilt"),
        DgsProperty("rkrtilt", "a:80", "rkrtilt", py_name="rkrtilt"),
        DgsProperty("rk0", "a:80", "rk0", py_name="rk0"),
        DgsProperty("rphik0", "a:80", "rphik0", py_name="rphik0"),
        DgsProperty("rdR", "a:80", "rdR", py_name="rdR"),
        DgsProperty("rdX", "a:80", "rdX", py_name="rdX"),
        DgsProperty("rkR", "a:80", "rkR", py_name="rkR"),
        DgsProperty("rkX", "a:80", "rkX", py_name="rkX"),
        DgsProperty("rdZ", "a:80", "rdZ", py_name="rdZ"),
        DgsProperty("rZmaxrev", "a:80", "rZmaxrev", py_name="rZmaxrev"),
        DgsProperty("rphi2", "a:80", "rphi2", py_name="rphi2"),
        DgsProperty("rgamma", "a:80", "rgamma", py_name="rgamma"),
        DgsProperty("rgamma2", "a:80", "rgamma2", py_name="rgamma2"),
        DgsProperty("rnonhomogang", "a:80", "rnonhomogang", py_name="rnonhomogang"),
        DgsProperty("rR1z", "a:80", "rR1z", py_name="rR1z"),
        DgsProperty("rR2z", "a:80", "rR2z", py_name="rR2z"),
        DgsProperty("rR3z", "a:80", "rR3z", py_name="rR3z"),
        DgsProperty("rR4z", "a:80", "rR4z", py_name="rR4z"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iusage", "i", "iusage", py_name="iusage"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("izone", "i", "izone", py_name="izone"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("iextdir", "i", "iextdir", py_name="iextdir"),
        DgsProperty("idirpos", "i", "idirpos", py_name="idirpos"),
        DgsProperty("isiemrx", "i", "isiemrx", py_name="isiemrx"),
        DgsProperty("iRmax", "i", "iRmax", py_name="iRmax"),
        DgsProperty("iXmin", "i", "iXmin", py_name="iXmin"),
        DgsProperty("iRmin", "i", "iRmin", py_name="iRmin"),
        DgsProperty("iRtilt", "i", "iRtilt", py_name="iRtilt"),
        DgsProperty("iZmaxrev", "i", "iZmaxrev", py_name="iZmaxrev"),
        DgsProperty("hsalgconf", "i", "hsalgconf", py_name="hsalgconf"),
        DgsProperty("iz1loadcomp", "i", "iz1loadcomp", py_name="iz1loadcomp"),
        DgsProperty("iR1", "i", "iR1", py_name="iR1"),
        DgsProperty("iR2", "i", "iR2", py_name="iR2"),
        DgsProperty("iR3", "i", "iR3", py_name="iR3"),
        DgsProperty("iR4", "i", "iR4", py_name="iR4"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("prefblock", "p", "prefblock", py_name="prefblock"),
    ]

    def __init__(self) -> None:
        """Initialize the polygonal distance protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aunit: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rXmax: str = ""
        self.rX1PP: str = ""
        self.rX1RvPP: str = ""
        self.rX1PE: str = ""
        self.rX1RvPE: str = ""
        self.rZmax: str = ""
        self.rXmin: str = ""
        self.rkxmin: str = ""
        self.rRmax: str = ""
        self.rR1PP: str = ""
        self.rR1PE: str = ""
        self.rX0RvPE: str = ""
        self.rREmax: str = ""
        self.rRFPP: str = ""
        self.rRFRvPP: str = ""
        self.rRFPE: str = ""
        self.rRFRvPE: str = ""
        self.rkrmax: str = ""
        self.rRmin: str = ""
        self.rkrmin: str = ""
        self.rphi: str = ""
        self.ralpha: str = ""
        self.rbeta: str = ""
        self.rkrzmaxrev: str = ""
        self.rX0PE: str = ""
        self.rR0PE: str = ""
        self.rRtilt: str = ""
        self.rkrtilt: str = ""
        self.rk0: str = ""
        self.rphik0: str = ""
        self.rdR: str = ""
        self.rdX: str = ""
        self.rkR: str = ""
        self.rkX: str = ""
        self.rdZ: str = ""
        self.rZmaxrev: str = ""
        self.rphi2: str = ""
        self.rgamma: str = ""
        self.rgamma2: str = ""
        self.rnonhomogang: str = ""
        self.rR1z: str = ""
        self.rR2z: str = ""
        self.rR3z: str = ""
        self.rR4z: str = ""
        self.iSchemeStatus: int = 0
        self.iusage: int = 0
        self.iphases: int = 0
        self.izone: int = 0
        self.ichatp: int = 0
        self.iextdir: int = 0
        self.idirpos: int = 0
        self.isiemrx: int = 0
        self.iRmax: int = 0
        self.iXmin: int = 0
        self.iRmin: int = 0
        self.iRtilt: int = 0
        self.iZmaxrev: int = 0
        self.hsalgconf: int = 0
        self.iz1loadcomp: int = 0
        self.iR1: int = 0
        self.iR2: int = 0
        self.iR3: int = 0
        self.iR4: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0
        self.prefblock: str | None = None


class TypFdetect(DGSElement):
    """Protection fault-detection type."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "atype",
        "rIp2",
        "rIe",
        "rIp1",
        "rU",
        "rZ",
        "rUp2",
        "rUz",
        "rTheta",
        "iSchemeStatus",
        "ioverc",
        "iundimp",
        "uitype",
        "iunit",
        "uunit",
        "iextern",
        "iaccel",
        "Tsr",
        "Kr",
        "gnrl_modif",
    )
    element_type = "TypFdetect"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("atype", "a:5", "atype", py_name="atype"),
        DgsProperty("rIp2", "a:80", "rIp2", py_name="rIp2"),
        DgsProperty("rIe", "a:80", "rIe", py_name="rIe"),
        DgsProperty("rIp1", "a:80", "rIp1", py_name="rIp1"),
        DgsProperty("rU", "a:80", "rU", py_name="rU"),
        DgsProperty("rZ", "a:80", "rZ", py_name="rZ"),
        DgsProperty("rUp2", "a:80", "rUp2", py_name="rUp2"),
        DgsProperty("rUz", "a:80", "rUz", py_name="rUz"),
        DgsProperty("rTheta", "a:80", "rTheta", py_name="rTheta"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("ioverc", "i", "ioverc", py_name="ioverc"),
        DgsProperty("iundimp", "i", "iundimp", py_name="iundimp"),
        DgsProperty("uitype", "i", "uitype", py_name="uitype"),
        DgsProperty("iunit", "i", "iunit", py_name="iunit"),
        DgsProperty("uunit", "i", "uunit", py_name="uunit"),
        DgsProperty("iextern", "i", "iextern", py_name="iextern"),
        DgsProperty("iaccel", "i", "iaccel", py_name="iaccel"),
        DgsProperty("Tsr", "r", "Tsr", py_name="Tsr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
    ]

    def __init__(self) -> None:
        """Initialize the protection fault-detection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.atype: str = ""
        self.rIp2: str = ""
        self.rIe: str = ""
        self.rIp1: str = ""
        self.rU: str = ""
        self.rZ: str = ""
        self.rUp2: str = ""
        self.rUz: str = ""
        self.rTheta: str = ""
        self.iSchemeStatus: int = 0
        self.ioverc: int = 0
        self.iundimp: int = 0
        self.uitype: int = 0
        self.iunit: int = 0
        self.uunit: int = 0
        self.iextern: int = 0
        self.iaccel: int = 0
        self.Tsr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0


class RelMeasure(DGSElement):
    """Protection measurement element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "gnrl_modif", "outserv", "icalI0", "icalU0", "iphase", "Inom", "Is", "Unom", "typ_id")
    element_type = "RelMeasure"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("icalI0", "i", "Zero-sequence current option", py_name="icalI0"),
        DgsProperty("icalU0", "i", "Zero-sequence voltage option", py_name="icalU0"),
        DgsProperty("iphase", "i", "Phase option", py_name="iphase"),
        DgsProperty("Inom", "r", "Nominal current", py_name="Inom"),
        DgsProperty("Is", "r", "Secondary current", py_name="Is"),
        DgsProperty("Unom", "r", "Nominal voltage", py_name="Unom"),
        DgsProperty("typ_id", "p", "Measurement type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the protection measurement element fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.outserv: int = 0
        self.icalI0: int = 0
        self.icalU0: int = 0
        self.iphase: int = 0
        self.Inom: float = 0.0
        self.Is: float = 0.0
        self.Unom: float = 0.0
        self.typ_id: str = ""


class TypMeasure(DGSElement):
    """Protection measurement type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "gnrl_modif", "rInom", "rIs", "rUnom", "atype", "iphases", "measureCurrent", "icalI0",
                 "usedLoopCurrent", "measureVoltage", "icalU0", "usedLoopVoltage", "ienablerms", "idftenabled",
                 "meassamples", "cyclesamples", "dftharmonic", "fftlastharm", "avgsamples", "dcmethod",
                 "fftfirstharm", "iintegrtype", "Trms", "Tf")
    element_type = "TypMeasure"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("rInom", "a:80", "Nominal current expression", py_name="rInom"),
        DgsProperty("rIs", "a:80", "Secondary current expression", py_name="rIs"),
        DgsProperty("rUnom", "a:80", "Nominal voltage expression", py_name="rUnom"),
        DgsProperty("atype", "a:4", "Measurement type", py_name="atype"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("measureCurrent", "i", "measureCurrent", py_name="measureCurrent"),
        DgsProperty("icalI0", "i", "icalI0", py_name="icalI0"),
        DgsProperty("usedLoopCurrent", "i", "usedLoopCurrent", py_name="usedLoopCurrent"),
        DgsProperty("measureVoltage", "i", "measureVoltage", py_name="measureVoltage"),
        DgsProperty("icalU0", "i", "icalU0", py_name="icalU0"),
        DgsProperty("usedLoopVoltage", "i", "usedLoopVoltage", py_name="usedLoopVoltage"),
        DgsProperty("ienablerms", "i", "ienablerms", py_name="ienablerms"),
        DgsProperty("idftenabled", "i", "idftenabled", py_name="idftenabled"),
        DgsProperty("meassamples", "i", "meassamples", py_name="meassamples"),
        DgsProperty("cyclesamples", "i", "cyclesamples", py_name="cyclesamples"),
        DgsProperty("dftharmonic", "i", "dftharmonic", py_name="dftharmonic"),
        DgsProperty("fftlastharm", "i", "fftlastharm", py_name="fftlastharm"),
        DgsProperty("avgsamples", "i", "avgsamples", py_name="avgsamples"),
        DgsProperty("dcmethod", "i", "dcmethod", py_name="dcmethod"),
        DgsProperty("fftfirstharm", "i", "fftfirstharm", py_name="fftfirstharm"),
        DgsProperty("iintegrtype", "i", "iintegrtype", py_name="iintegrtype"),
        DgsProperty("Trms", "i", "Trms", py_name="Trms"),
        DgsProperty("Tf", "r", "Filter time", py_name="Tf"),
    ]

    def __init__(self) -> None:
        """Initialize the protection measurement type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.rInom: str = ""
        self.rIs: str = ""
        self.rUnom: str = ""
        self.atype: str = ""
        self.iphases: int = 0
        self.measureCurrent: int = 0
        self.icalI0: int = 0
        self.usedLoopCurrent: int = 0
        self.measureVoltage: int = 0
        self.icalU0: int = 0
        self.usedLoopVoltage: int = 0
        self.ienablerms: int = 0
        self.idftenabled: int = 0
        self.meassamples: int = 0
        self.cyclesamples: int = 0
        self.dftharmonic: int = 0
        self.fftlastharm: int = 0
        self.avgsamples: int = 0
        self.dcmethod: int = 0
        self.fftfirstharm: int = 0
        self.iintegrtype: int = 0
        self.Trms: int = 0
        self.Tf: float = 0.0


class RelTimer(DGSElement):
    """Protection timer element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "gnrl_modif", "outserv", "Tdelay", "Tcdelay", "typ_id")
    element_type = "RelTimer"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("Tdelay", "r", "Delay", py_name="Tdelay"),
        DgsProperty("Tcdelay", "r", "Reset delay", py_name="Tcdelay"),
        DgsProperty("typ_id", "p", "Timer type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the protection timer element fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.outserv: int = 0
        self.Tdelay: float = 0.0
        self.Tcdelay: float = 0.0
        self.typ_id: str = ""


class TypTimer(DGSElement):
    """Protection timer type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "iSchemeStatus",
                 "gnrl_modif", "rTdelay", "nphase", "iunit", "iresetdel")
    element_type = "TypTimer"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("rTdelay", "a:80", "Delay expression", py_name="rTdelay"),
        DgsProperty("nphase", "i", "Number of phases", py_name="nphase"),
        DgsProperty("iunit", "i", "Time unit", py_name="iunit"),
        DgsProperty("iresetdel", "i", "Reset delay option", py_name="iresetdel"),
    ]

    def __init__(self) -> None:
        """Initialize the protection timer type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.gnrl_modif: int = 0
        self.rTdelay: str = ""
        self.nphase: int = 0
        self.iunit: int = 0
        self.iresetdel: int = 0



class RelFmeas(DGSElement):
    """PowerFactory frequency measurement element."""

    __slots__ = ("root_id", "ID", "loc_name", "fold_id", "chr_name", "for_name", "outserv", "typ_id",
                 "imeasv", "Unom", "Tfe", "Fnom")
    element_type = "RelFmeas"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("typ_id", "p", "Measurement type", py_name="typ_id"),
        DgsProperty("imeasv", "i", "Voltage measurement option", py_name="imeasv"),
        DgsProperty("Unom", "r", "Nominal voltage", py_name="Unom"),
        DgsProperty("Tfe", "r", "Frequency measurement time", py_name="Tfe"),
        DgsProperty("Fnom", "r", "Nominal frequency", py_name="Fnom"),
    ]

    def __init__(self) -> None:
        """Initialize frequency measurement fields.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.outserv: int = 0
        self.typ_id: str = ""
        self.imeasv: int = 0
        self.Unom: float = 0.0
        self.Tfe: float = 0.0
        self.Fnom: float = 0.0


class TypFmeas(DGSElement):
    """PowerFactory frequency measurement type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "rUnom", "rTfe", "rFnom", "idigital", "umin")
    element_type = "TypFmeas"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("rUnom", "a:80", "Nominal voltage expression", py_name="rUnom"),
        DgsProperty("rTfe", "a:80", "Measurement time expression", py_name="rTfe"),
        DgsProperty("rFnom", "a:80", "Nominal frequency expression", py_name="rFnom"),
        DgsProperty("idigital", "i", "Digital measurement option", py_name="idigital"),
        DgsProperty("umin", "r", "Minimum voltage", py_name="umin"),
    ]

    def __init__(self) -> None:
        """Initialize frequency measurement type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.rUnom: str = ""
        self.rTfe: str = ""
        self.rFnom: str = ""
        self.idigital: int = 0
        self.umin: float = 0.0


class RelLogdip(DGSElement):
    """PowerFactory DIP-switch logic element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "aDipset",
                 "iSchemeStatus", "outserv", "gnrl_modif", "typ_id", "iout", "pSwitch", "sTripsig", "sLogic")
    element_type = "RelLogdip"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("aDipset", "a:64", "DIP-switch setting", py_name="aDipset"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("typ_id", "p", "Logic type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the logic settings and ordered outputs.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aDipset: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.gnrl_modif: int = 0
        self.typ_id: str | None = None
        self.iout: List[float | None] = list()
        self.pSwitch: List[str | None] = list()
        self.sTripsig: str = ""
        self.sLogic: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> RelLogdip:
        """Read logic text and output vectors without losing empty slots.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed logic element.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: RelLogdip = super().parse_line(line, header_map)
        trips: str | None = _parse_dgs_string_vector(parts, header_map, "sTripsig")
        logic: str | None = _parse_dgs_string_vector(parts, header_map, "sLogic")
        if trips is not None:
            obj.sTripsig = trips
        else:
            pass
        if logic is not None:
            obj.sLogic = logic
        else:
            pass
        for name in ("iout", "pSwitch"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                if name == "iout":
                    obj.iout = _parse_dgs_float_vector(parts, header_map, name)
                else:
                    for index in range(size):
                        reference: str | None = _dgs_get(parts, header_map, f"pSwitch:{index}")
                        obj.pSwitch.append(reference.strip() if reference is not None and
                                           reference.strip() not in {"", "*"} else None)
            else:
                pass
        return obj


class TypLogdip(DGSElement):
    """PowerFactory DIP-switch logic definition."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "dat_src", "gnrl_modby", "aDefDip",
                 "aUsage", "aType", "iSchemeStatus", "itrip", "iusedef", "gnrl_modif", "prefblock1",
                 "prefblock2", "sInput", "sOutput", "sOutTrip", "sDefLogic")
    element_type = "TypLogdip"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "Data source", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "Last modifying user", py_name="gnrl_modby"),
        DgsProperty("aDefDip", "a:64", "Default DIP-switch setting", py_name="aDefDip"),
        DgsProperty("aUsage", "a:3", "Usage", py_name="aUsage"),
        DgsProperty("aType", "a:3", "Type", py_name="aType"),
        DgsProperty("iSchemeStatus", "i", "Scheme status", py_name="iSchemeStatus"),
        DgsProperty("itrip", "i", "Trip option", py_name="itrip"),
        DgsProperty("iusedef", "i", "Default logic option", py_name="iusedef"),
        DgsProperty("gnrl_modif", "i", "Modification timestamp", py_name="gnrl_modif"),
        DgsProperty("prefblock1", "p", "First reference block", py_name="prefblock1"),
        DgsProperty("prefblock2", "p", "Second reference block", py_name="prefblock2"),
    ]

    def __init__(self) -> None:
        """Initialize logic type settings and expressions.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str | None = None
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aDefDip: str = ""
        self.aUsage: str = ""
        self.aType: str = ""
        self.iSchemeStatus: int = 0
        self.itrip: int = 0
        self.iusedef: int = 0
        self.gnrl_modif: int = 0
        self.prefblock1: str | None = None
        self.prefblock2: str | None = None
        self.sInput: str = ""
        self.sOutput: str = ""
        self.sOutTrip: str = ""
        self.sDefLogic: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypLogdip:
        """Read input/output names and logic expression lines.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed logic type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypLogdip = super().parse_line(line, header_map)
        input_text: str | None = _parse_dgs_string_vector(parts, header_map, "sInput")
        output_text: str | None = _parse_dgs_string_vector(parts, header_map, "sOutput")
        trip_text: str | None = _parse_dgs_string_vector(parts, header_map, "sOutTrip")
        logic_text: str | None = _parse_dgs_string_vector(parts, header_map, "sDefLogic")
        if input_text is not None:
            obj.sInput = input_text
        else:
            pass
        if output_text is not None:
            obj.sOutput = output_text
        else:
            pass
        if trip_text is not None:
            obj.sOutTrip = trip_text
        else:
            pass
        if logic_text is not None:
            obj.sDefLogic = logic_text
        else:
            pass
        return obj


class RelLogic(DGSElement):
    """PowerFactory protection logic element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "outserv", "typ_id", "iout", "pSwitch")
    element_type = "RelLogic"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("typ_id", "p", "Logic type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the logic output and switch references.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.outserv: int = 0
        self.typ_id: str = ""
        self.iout: List[float | None] = list()
        self.pSwitch: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> RelLogic:
        """Parse logic outputs and retain empty switch-reference slots.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed protection logic element.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: RelLogic = super().parse_line(line, header_map)
        for name in ("iout", "pSwitch"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                if name == "iout":
                    obj.iout = _parse_dgs_float_vector(parts, header_map, name)
                else:
                    for index in range(size):
                        raw_ref: str | None = _dgs_get(parts, header_map, f"pSwitch:{index}")
                        if raw_ref is not None and raw_ref.strip() not in {"", "*"}:
                            obj.pSwitch.append(raw_ref.strip())
                        else:
                            obj.pSwitch.append(None)
            else:
                pass
        return obj


class RelLslogic(DGSElement):
    """PowerFactory load-shedding logic element."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "outserv", "iStage", "typ_id",
                 "shed", "Tbreak", "iout", "pLoad")
    element_type = "RelLslogic"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("iStage", "i", "Stage option", py_name="iStage"),
        DgsProperty("typ_id", "p", "Logic type", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize load-shedding settings and referenced loads.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.outserv: int = 0
        self.iStage: int = 0
        self.typ_id: str = ""
        self.shed: List[float | None] = list()
        self.Tbreak: List[float | None] = list()
        self.iout: List[float | None] = list()
        self.pLoad: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> RelLslogic:
        """Parse settings and keep empty load-reference slots.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed load-shedding element.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: RelLslogic = super().parse_line(line, header_map)
        # Bound declared vector lengths by the available columns.
        for name in ("shed", "Tbreak", "iout", "pLoad"):
            raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
            if raw_size is None or raw_size.strip() in {"", "*"}:
                size: int = _infer_dgs_vector_size(header_map, name)
            else:
                size = _parse_dgs_size(raw_size)
            if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
                if name == "shed":
                    obj.shed = _parse_dgs_float_vector(parts, header_map, name)
                elif name == "Tbreak":
                    obj.Tbreak = _parse_dgs_float_vector(parts, header_map, name)
                elif name == "iout":
                    obj.iout = _parse_dgs_float_vector(parts, header_map, name)
                else:
                    for index in range(size):
                        raw_ref: str | None = _dgs_get(parts, header_map, f"pLoad:{index}")
                        if raw_ref is not None and raw_ref.strip() not in {"", "*"}:
                            obj.pLoad.append(raw_ref.strip())
                        else:
                            obj.pLoad.append(None)
            else:
                pass
        return obj


class TypLogic(DGSElement):
    """PowerFactory protection logic type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "inputs", "iblkf", "itrip", "imat")
    element_type = "TypLogic"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("inputs", "i", "Number of inputs", py_name="inputs"),
        DgsProperty("iblkf", "i", "Blocking option", py_name="iblkf"),
        DgsProperty("itrip", "i", "Trip option", py_name="itrip"),
    ]

    def __init__(self) -> None:
        """Initialize the logic type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.inputs: int = 0
        self.iblkf: int = 0
        self.itrip: int = 0
        self.imat: List[List[float | None]] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypLogic:
        """Parse the logic matrix alongside the scalar fields.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed logic type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypLogic = super().parse_line(line, header_map)
        rows: int = _parse_dgs_size(_dgs_get(parts, header_map, "imat:SIZEROW"))
        columns: int = _parse_dgs_size(_dgs_get(parts, header_map, "imat:SIZECOL"))
        if rows <= len(header_map) and columns <= len(header_map):
            obj.imat = _parse_dgs_real_matrix(parts, header_map, "imat")
        else:
            pass
        return obj


class RelBiasidiff(DGSElement):
    """PowerFactory RelBiasidiff protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'outserv', 'harmblockdisable', 'h2interblock', 'h4interblock', 'h5interblock', 'i2intblockconfig', 'i4intblockconfig', 'i5intblockconfig', 'i2intblocktrigger', 'i4intblocktrigger', 'i5intblocktrigger', 'Tset', 'Itap', 'Itapr', 'Idiff', 'Idiffr', 'Idiffr2', 'Ipset1', 'Ipset1r', 'Ipset1r2', 'Ipset1r3', 'IM', 'IMr', 'Ipset2', 'Ipset2r', 'Ipset2r2', 'Ipset2r3', 'Idiffunrest', 'Idiffunrestr', 'Idiffunrestr2', 'Idiffunrestr3', 'DIFI1', 'DIFI2', 'DIFGI', 'Irestrpercent1', 'RestrRadius', 'Irestrpercent2', 'RestrAngle', 'tap1', 'tap2', 'tap3', 'tap4', 'tap5', 'tap6', 'maxpower', 'H2threshold', 'H4threshold', 'H5threshold', 'hblckdisthr', 'hblckdisthrr', 'hblckdisthrr2', 'hblckdisthrr3', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "RelBiasidiff"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("harmblockdisable", "i", "harmblockdisable", py_name="harmblockdisable"),
        DgsProperty("h2interblock", "i", "h2interblock", py_name="h2interblock"),
        DgsProperty("h4interblock", "i", "h4interblock", py_name="h4interblock"),
        DgsProperty("h5interblock", "i", "h5interblock", py_name="h5interblock"),
        DgsProperty("i2intblockconfig", "i", "i2intblockconfig", py_name="i2intblockconfig"),
        DgsProperty("i4intblockconfig", "i", "i4intblockconfig", py_name="i4intblockconfig"),
        DgsProperty("i5intblockconfig", "i", "i5intblockconfig", py_name="i5intblockconfig"),
        DgsProperty("i2intblocktrigger", "i", "i2intblocktrigger", py_name="i2intblocktrigger"),
        DgsProperty("i4intblocktrigger", "i", "i4intblocktrigger", py_name="i4intblocktrigger"),
        DgsProperty("i5intblocktrigger", "i", "i5intblocktrigger", py_name="i5intblocktrigger"),
        DgsProperty("Tset", "r", "Tset", py_name="Tset"),
        DgsProperty("Itap", "r", "Itap", py_name="Itap"),
        DgsProperty("Itapr", "r", "Itapr", py_name="Itapr"),
        DgsProperty("Idiff", "r", "Idiff", py_name="Idiff"),
        DgsProperty("Idiffr", "r", "Idiffr", py_name="Idiffr"),
        DgsProperty("Idiffr2", "r", "Idiffr2", py_name="Idiffr2"),
        DgsProperty("Ipset1", "r", "Ipset1", py_name="Ipset1"),
        DgsProperty("Ipset1r", "r", "Ipset1r", py_name="Ipset1r"),
        DgsProperty("Ipset1r2", "r", "Ipset1r2", py_name="Ipset1r2"),
        DgsProperty("Ipset1r3", "r", "Ipset1r3", py_name="Ipset1r3"),
        DgsProperty("IM", "r", "IM", py_name="IM"),
        DgsProperty("IMr", "r", "IMr", py_name="IMr"),
        DgsProperty("Ipset2", "r", "Ipset2", py_name="Ipset2"),
        DgsProperty("Ipset2r", "r", "Ipset2r", py_name="Ipset2r"),
        DgsProperty("Ipset2r2", "r", "Ipset2r2", py_name="Ipset2r2"),
        DgsProperty("Ipset2r3", "r", "Ipset2r3", py_name="Ipset2r3"),
        DgsProperty("Idiffunrest", "r", "Idiffunrest", py_name="Idiffunrest"),
        DgsProperty("Idiffunrestr", "r", "Idiffunrestr", py_name="Idiffunrestr"),
        DgsProperty("Idiffunrestr2", "r", "Idiffunrestr2", py_name="Idiffunrestr2"),
        DgsProperty("Idiffunrestr3", "r", "Idiffunrestr3", py_name="Idiffunrestr3"),
        DgsProperty("DIFI1", "r", "DIFI1", py_name="DIFI1"),
        DgsProperty("DIFI2", "r", "DIFI2", py_name="DIFI2"),
        DgsProperty("DIFGI", "r", "DIFGI", py_name="DIFGI"),
        DgsProperty("Irestrpercent1", "r", "Irestrpercent1", py_name="Irestrpercent1"),
        DgsProperty("RestrRadius", "r", "RestrRadius", py_name="RestrRadius"),
        DgsProperty("Irestrpercent2", "r", "Irestrpercent2", py_name="Irestrpercent2"),
        DgsProperty("RestrAngle", "r", "RestrAngle", py_name="RestrAngle"),
        DgsProperty("tap1", "r", "tap1", py_name="tap1"),
        DgsProperty("tap2", "r", "tap2", py_name="tap2"),
        DgsProperty("tap3", "r", "tap3", py_name="tap3"),
        DgsProperty("tap4", "r", "tap4", py_name="tap4"),
        DgsProperty("tap5", "r", "tap5", py_name="tap5"),
        DgsProperty("tap6", "r", "tap6", py_name="tap6"),
        DgsProperty("maxpower", "r", "maxpower", py_name="maxpower"),
        DgsProperty("H2threshold", "r", "H2threshold", py_name="H2threshold"),
        DgsProperty("H4threshold", "r", "H4threshold", py_name="H4threshold"),
        DgsProperty("H5threshold", "r", "H5threshold", py_name="H5threshold"),
        DgsProperty("hblckdisthr", "r", "hblckdisthr", py_name="hblckdisthr"),
        DgsProperty("hblckdisthrr", "r", "hblckdisthrr", py_name="hblckdisthrr"),
        DgsProperty("hblckdisthrr2", "r", "hblckdisthrr2", py_name="hblckdisthrr2"),
        DgsProperty("hblckdisthrr3", "r", "hblckdisthrr3", py_name="hblckdisthrr3"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize RelBiasidiff fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.harmblockdisable: int = 0
        self.h2interblock: int = 0
        self.h4interblock: int = 0
        self.h5interblock: int = 0
        self.i2intblockconfig: int = 0
        self.i4intblockconfig: int = 0
        self.i5intblockconfig: int = 0
        self.i2intblocktrigger: int = 0
        self.i4intblocktrigger: int = 0
        self.i5intblocktrigger: int = 0
        self.Tset: float = 0.0
        self.Itap: float = 0.0
        self.Itapr: float = 0.0
        self.Idiff: float = 0.0
        self.Idiffr: float = 0.0
        self.Idiffr2: float = 0.0
        self.Ipset1: float = 0.0
        self.Ipset1r: float = 0.0
        self.Ipset1r2: float = 0.0
        self.Ipset1r3: float = 0.0
        self.IM: float = 0.0
        self.IMr: float = 0.0
        self.Ipset2: float = 0.0
        self.Ipset2r: float = 0.0
        self.Ipset2r2: float = 0.0
        self.Ipset2r3: float = 0.0
        self.Idiffunrest: float = 0.0
        self.Idiffunrestr: float = 0.0
        self.Idiffunrestr2: float = 0.0
        self.Idiffunrestr3: float = 0.0
        self.DIFI1: float = 0.0
        self.DIFI2: float = 0.0
        self.DIFGI: float = 0.0
        self.Irestrpercent1: float = 0.0
        self.RestrRadius: float = 0.0
        self.Irestrpercent2: float = 0.0
        self.RestrAngle: float = 0.0
        self.tap1: float = 0.0
        self.tap2: float = 0.0
        self.tap3: float = 0.0
        self.tap4: float = 0.0
        self.tap5: float = 0.0
        self.tap6: float = 0.0
        self.maxpower: float = 0.0
        self.H2threshold: float = 0.0
        self.H4threshold: float = 0.0
        self.H5threshold: float = 0.0
        self.hblckdisthr: float = 0.0
        self.hblckdisthrr: float = 0.0
        self.hblckdisthrr2: float = 0.0
        self.hblckdisthrr3: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None

class TypBiasidiff(DGSElement):
    """PowerFactory TypBiasidiff protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'sfiec', 'sfansi', 'rItap', 'rIdiff', 'rIpset1', 'rRestrAngle', 'rIpset2', 'rRestrRadius', 'rIrestrpercent1', 'rIM', 'rIrestrpercent2', 'rIdiffunrest', 'rDIFI1', 'rDIFI2', 'rDIFGI', 'atype', 'rH2threshold', 'rH4threshold', 'rH5threshold', 'rhblckdisthr', 'rtap1', 'rtap2', 'rtap3', 'rtap4', 'rtap5', 'rtap6', 'rmaxpower', 'rTset', 'iSchemeStatus', 'iunititap', 'iunitidiff', 'iunit1', 'iunit2', 'iunitidifunrest', 'ihblckdisav', 'ih2intblockconf', 'ih4intblockconf', 'ih5intblockconf', 'iunithblckdisthr', 'iincTs', 'itunit', 'imethod', 'islopetype', 'ih2intblocktrig', 'ih4intblocktrig', 'ih5intblocktrig', 'ih2blockcalcmethod', 'ih4blockcalcmethod', 'ih5blockcalcmethod', 'Ts', 'Tlt', 'Kr', 'Tr', 'gnrl_modif', 'fold_id', 'root_id', 'pIref', 'ptref')
    element_type = "TypBiasidiff"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("sfiec", "a:20", "sfiec", py_name="sfiec"),
        DgsProperty("sfansi", "a:20", "sfansi", py_name="sfansi"),
        DgsProperty("rItap", "a:80", "rItap", py_name="rItap"),
        DgsProperty("rIdiff", "a:80", "rIdiff", py_name="rIdiff"),
        DgsProperty("rIpset1", "a:80", "rIpset1", py_name="rIpset1"),
        DgsProperty("rRestrAngle", "a:80", "rRestrAngle", py_name="rRestrAngle"),
        DgsProperty("rIpset2", "a:80", "rIpset2", py_name="rIpset2"),
        DgsProperty("rRestrRadius", "a:80", "rRestrRadius", py_name="rRestrRadius"),
        DgsProperty("rIrestrpercent1", "a:80", "rIrestrpercent1", py_name="rIrestrpercent1"),
        DgsProperty("rIM", "a:80", "rIM", py_name="rIM"),
        DgsProperty("rIrestrpercent2", "a:80", "rIrestrpercent2", py_name="rIrestrpercent2"),
        DgsProperty("rIdiffunrest", "a:80", "rIdiffunrest", py_name="rIdiffunrest"),
        DgsProperty("rDIFI1", "a:80", "rDIFI1", py_name="rDIFI1"),
        DgsProperty("rDIFI2", "a:80", "rDIFI2", py_name="rDIFI2"),
        DgsProperty("rDIFGI", "a:80", "rDIFGI", py_name="rDIFGI"),
        DgsProperty("atype", "a:7", "atype", py_name="atype"),
        DgsProperty("rH2threshold", "a:80", "rH2threshold", py_name="rH2threshold"),
        DgsProperty("rH4threshold", "a:80", "rH4threshold", py_name="rH4threshold"),
        DgsProperty("rH5threshold", "a:80", "rH5threshold", py_name="rH5threshold"),
        DgsProperty("rhblckdisthr", "a:80", "rhblckdisthr", py_name="rhblckdisthr"),
        DgsProperty("rtap1", "a:80", "rtap1", py_name="rtap1"),
        DgsProperty("rtap2", "a:80", "rtap2", py_name="rtap2"),
        DgsProperty("rtap3", "a:80", "rtap3", py_name="rtap3"),
        DgsProperty("rtap4", "a:80", "rtap4", py_name="rtap4"),
        DgsProperty("rtap5", "a:80", "rtap5", py_name="rtap5"),
        DgsProperty("rtap6", "a:80", "rtap6", py_name="rtap6"),
        DgsProperty("rmaxpower", "a:80", "rmaxpower", py_name="rmaxpower"),
        DgsProperty("rTset", "a:80", "rTset", py_name="rTset"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iunititap", "i", "iunititap", py_name="iunititap"),
        DgsProperty("iunitidiff", "i", "iunitidiff", py_name="iunitidiff"),
        DgsProperty("iunit1", "i", "iunit1", py_name="iunit1"),
        DgsProperty("iunit2", "i", "iunit2", py_name="iunit2"),
        DgsProperty("iunitidifunrest", "i", "iunitidifunrest", py_name="iunitidifunrest"),
        DgsProperty("ihblckdisav", "i", "ihblckdisav", py_name="ihblckdisav"),
        DgsProperty("ih2intblockconf", "i", "ih2intblockconf", py_name="ih2intblockconf"),
        DgsProperty("ih4intblockconf", "i", "ih4intblockconf", py_name="ih4intblockconf"),
        DgsProperty("ih5intblockconf", "i", "ih5intblockconf", py_name="ih5intblockconf"),
        DgsProperty("iunithblckdisthr", "i", "iunithblckdisthr", py_name="iunithblckdisthr"),
        DgsProperty("iincTs", "i", "iincTs", py_name="iincTs"),
        DgsProperty("itunit", "i", "itunit", py_name="itunit"),
        DgsProperty("imethod", "i", "imethod", py_name="imethod"),
        DgsProperty("islopetype", "i", "islopetype", py_name="islopetype"),
        DgsProperty("ih2intblocktrig", "i", "ih2intblocktrig", py_name="ih2intblocktrig"),
        DgsProperty("ih4intblocktrig", "i", "ih4intblocktrig", py_name="ih4intblocktrig"),
        DgsProperty("ih5intblocktrig", "i", "ih5intblocktrig", py_name="ih5intblocktrig"),
        DgsProperty("ih2blockcalcmethod", "i", "ih2blockcalcmethod", py_name="ih2blockcalcmethod"),
        DgsProperty("ih4blockcalcmethod", "i", "ih4blockcalcmethod", py_name="ih4blockcalcmethod"),
        DgsProperty("ih5blockcalcmethod", "i", "ih5blockcalcmethod", py_name="ih5blockcalcmethod"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tlt", "r", "Tlt", py_name="Tlt"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("pIref", "p", "pIref", py_name="pIref"),
        DgsProperty("ptref", "p", "ptref", py_name="ptref"),
    ]

    def __init__(self) -> None:
        """Initialize TypBiasidiff fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.sfiec: str = ""
        self.sfansi: str = ""
        self.rItap: str = ""
        self.rIdiff: str = ""
        self.rIpset1: str = ""
        self.rRestrAngle: str = ""
        self.rIpset2: str = ""
        self.rRestrRadius: str = ""
        self.rIrestrpercent1: str = ""
        self.rIM: str = ""
        self.rIrestrpercent2: str = ""
        self.rIdiffunrest: str = ""
        self.rDIFI1: str = ""
        self.rDIFI2: str = ""
        self.rDIFGI: str = ""
        self.atype: str = ""
        self.rH2threshold: str = ""
        self.rH4threshold: str = ""
        self.rH5threshold: str = ""
        self.rhblckdisthr: str = ""
        self.rtap1: str = ""
        self.rtap2: str = ""
        self.rtap3: str = ""
        self.rtap4: str = ""
        self.rtap5: str = ""
        self.rtap6: str = ""
        self.rmaxpower: str = ""
        self.rTset: str = ""
        self.iSchemeStatus: int = 0
        self.iunititap: int = 0
        self.iunitidiff: int = 0
        self.iunit1: int = 0
        self.iunit2: int = 0
        self.iunitidifunrest: int = 0
        self.ihblckdisav: int = 0
        self.ih2intblockconf: int = 0
        self.ih4intblockconf: int = 0
        self.ih5intblockconf: int = 0
        self.iunithblckdisthr: int = 0
        self.iincTs: int = 0
        self.itunit: int = 0
        self.imethod: int = 0
        self.islopetype: int = 0
        self.ih2intblocktrig: int = 0
        self.ih4intblocktrig: int = 0
        self.ih5intblocktrig: int = 0
        self.ih2blockcalcmethod: int = 0
        self.ih4blockcalcmethod: int = 0
        self.ih5blockcalcmethod: int = 0
        self.Ts: float = 0.0
        self.Tlt: float = 0.0
        self.Kr: float = 0.0
        self.Tr: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.pIref: str | None = None
        self.ptref: str | None = None

class RelFdetsie(DGSElement):
    """PowerFactory RelFdetsie protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'atype', 'iSchemeStatus', 'outserv', 'isysstar', 'iProgUI', 'iProgZA', 'iEarthdet', 'iPhPhE', 'i3PhDet', 'i1PhFLT', 'iPHPRE', 'effectphi', 'Ieg', 'Ue', 'Ueiso', 'Iegg', 'Estabfac', 'Iphgg', 'Iphg', 'UpheIg', 'UpheIgg', 'UphphIg', 'UphphIgg', 'Iphmin', 'Iphggd', 'XpA', 'XmA', 'RA1', 'RA2', 'RA1E', 'RA2E', 'PHIA', 'PHIAE', 'Iphig', 'UpheIgphi', 'UphphIgphi', 'phig', 'phis', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "RelFdetsie"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("atype", "a:3", "atype", py_name="atype"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("isysstar", "i", "isysstar", py_name="isysstar"),
        DgsProperty("iProgUI", "i", "iProgUI", py_name="iProgUI"),
        DgsProperty("iProgZA", "i", "iProgZA", py_name="iProgZA"),
        DgsProperty("iEarthdet", "i", "iEarthdet", py_name="iEarthdet"),
        DgsProperty("iPhPhE", "i", "iPhPhE", py_name="iPhPhE"),
        DgsProperty("i3PhDet", "i", "i3PhDet", py_name="i3PhDet"),
        DgsProperty("i1PhFLT", "i", "i1PhFLT", py_name="i1PhFLT"),
        DgsProperty("iPHPRE", "i", "iPHPRE", py_name="iPHPRE"),
        DgsProperty("effectphi", "i", "effectphi", py_name="effectphi"),
        DgsProperty("Ieg", "r", "Ieg", py_name="Ieg"),
        DgsProperty("Ue", "r", "Ue", py_name="Ue"),
        DgsProperty("Ueiso", "r", "Ueiso", py_name="Ueiso"),
        DgsProperty("Iegg", "r", "Iegg", py_name="Iegg"),
        DgsProperty("Estabfac", "r", "Estabfac", py_name="Estabfac"),
        DgsProperty("Iphgg", "r", "Iphgg", py_name="Iphgg"),
        DgsProperty("Iphg", "r", "Iphg", py_name="Iphg"),
        DgsProperty("UpheIg", "r", "UpheIg", py_name="UpheIg"),
        DgsProperty("UpheIgg", "r", "UpheIgg", py_name="UpheIgg"),
        DgsProperty("UphphIg", "r", "UphphIg", py_name="UphphIg"),
        DgsProperty("UphphIgg", "r", "UphphIgg", py_name="UphphIgg"),
        DgsProperty("Iphmin", "r", "Iphmin", py_name="Iphmin"),
        DgsProperty("Iphggd", "r", "Iphggd", py_name="Iphggd"),
        DgsProperty("XpA", "r", "XpA", py_name="XpA"),
        DgsProperty("XmA", "r", "XmA", py_name="XmA"),
        DgsProperty("RA1", "r", "RA1", py_name="RA1"),
        DgsProperty("RA2", "r", "RA2", py_name="RA2"),
        DgsProperty("RA1E", "r", "RA1E", py_name="RA1E"),
        DgsProperty("RA2E", "r", "RA2E", py_name="RA2E"),
        DgsProperty("PHIA", "r", "PHIA", py_name="PHIA"),
        DgsProperty("PHIAE", "r", "PHIAE", py_name="PHIAE"),
        DgsProperty("Iphig", "r", "Iphig", py_name="Iphig"),
        DgsProperty("UpheIgphi", "r", "UpheIgphi", py_name="UpheIgphi"),
        DgsProperty("UphphIgphi", "r", "UphphIgphi", py_name="UphphIgphi"),
        DgsProperty("phig", "r", "phig", py_name="phig"),
        DgsProperty("phis", "r", "phis", py_name="phis"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize RelFdetsie fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.atype: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.isysstar: int = 0
        self.iProgUI: int = 0
        self.iProgZA: int = 0
        self.iEarthdet: int = 0
        self.iPhPhE: int = 0
        self.i3PhDet: int = 0
        self.i1PhFLT: int = 0
        self.iPHPRE: int = 0
        self.effectphi: int = 0
        self.Ieg: float = 0.0
        self.Ue: float = 0.0
        self.Ueiso: float = 0.0
        self.Iegg: float = 0.0
        self.Estabfac: float = 0.0
        self.Iphgg: float = 0.0
        self.Iphg: float = 0.0
        self.UpheIg: float = 0.0
        self.UpheIgg: float = 0.0
        self.UphphIg: float = 0.0
        self.UphphIgg: float = 0.0
        self.Iphmin: float = 0.0
        self.Iphggd: float = 0.0
        self.XpA: float = 0.0
        self.XmA: float = 0.0
        self.RA1: float = 0.0
        self.RA2: float = 0.0
        self.RA1E: float = 0.0
        self.RA2E: float = 0.0
        self.PHIA: float = 0.0
        self.PHIAE: float = 0.0
        self.Iphig: float = 0.0
        self.UpheIgphi: float = 0.0
        self.UphphIgphi: float = 0.0
        self.phig: float = 0.0
        self.phis: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None

class TypFdetsie(DGSElement):
    """PowerFactory TypFdetsie protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'rIeg', 'rUe', 'rUeiso', 'rEstabfac', 'rIegg', 'rIphgg', 'rIphg', 'rUpheIg', 'rUpheIgg', 'rUphphIg', 'rUphphIgg', 'rIphig', 'rUpheIgphi', 'rUphphIgphi', 'rphig', 'rphis', 'rIphmin', 'rXpA', 'rXmA', 'rRA1', 'rRA2', 'rRA1E', 'rRA2E', 'rPHIA', 'rPHIAE', 'rIphggd', 'iSchemeStatus', 'iprodno', 'model', 'ioverc', 'iundimp', 'iimped', 'iundimpphi', 'NegSeqThr', 'Ts', 'Tr', 'KrI', 'KrRX', 'KrU', 'Kre', 'KLD', 'Adt', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "TypFdetsie"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("rIeg", "a:80", "rIeg", py_name="rIeg"),
        DgsProperty("rUe", "a:80", "rUe", py_name="rUe"),
        DgsProperty("rUeiso", "a:80", "rUeiso", py_name="rUeiso"),
        DgsProperty("rEstabfac", "a:80", "rEstabfac", py_name="rEstabfac"),
        DgsProperty("rIegg", "a:80", "rIegg", py_name="rIegg"),
        DgsProperty("rIphgg", "a:80", "rIphgg", py_name="rIphgg"),
        DgsProperty("rIphg", "a:80", "rIphg", py_name="rIphg"),
        DgsProperty("rUpheIg", "a:80", "rUpheIg", py_name="rUpheIg"),
        DgsProperty("rUpheIgg", "a:80", "rUpheIgg", py_name="rUpheIgg"),
        DgsProperty("rUphphIg", "a:80", "rUphphIg", py_name="rUphphIg"),
        DgsProperty("rUphphIgg", "a:80", "rUphphIgg", py_name="rUphphIgg"),
        DgsProperty("rIphig", "a:80", "rIphig", py_name="rIphig"),
        DgsProperty("rUpheIgphi", "a:80", "rUpheIgphi", py_name="rUpheIgphi"),
        DgsProperty("rUphphIgphi", "a:80", "rUphphIgphi", py_name="rUphphIgphi"),
        DgsProperty("rphig", "a:80", "rphig", py_name="rphig"),
        DgsProperty("rphis", "a:80", "rphis", py_name="rphis"),
        DgsProperty("rIphmin", "a:80", "rIphmin", py_name="rIphmin"),
        DgsProperty("rXpA", "a:80", "rXpA", py_name="rXpA"),
        DgsProperty("rXmA", "a:80", "rXmA", py_name="rXmA"),
        DgsProperty("rRA1", "a:80", "rRA1", py_name="rRA1"),
        DgsProperty("rRA2", "a:80", "rRA2", py_name="rRA2"),
        DgsProperty("rRA1E", "a:80", "rRA1E", py_name="rRA1E"),
        DgsProperty("rRA2E", "a:80", "rRA2E", py_name="rRA2E"),
        DgsProperty("rPHIA", "a:80", "rPHIA", py_name="rPHIA"),
        DgsProperty("rPHIAE", "a:80", "rPHIAE", py_name="rPHIAE"),
        DgsProperty("rIphggd", "a:80", "rIphggd", py_name="rIphggd"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iprodno", "i", "iprodno", py_name="iprodno"),
        DgsProperty("model", "i", "model", py_name="model"),
        DgsProperty("ioverc", "i", "ioverc", py_name="ioverc"),
        DgsProperty("iundimp", "i", "iundimp", py_name="iundimp"),
        DgsProperty("iimped", "i", "iimped", py_name="iimped"),
        DgsProperty("iundimpphi", "i", "iundimpphi", py_name="iundimpphi"),
        DgsProperty("NegSeqThr", "r", "NegSeqThr", py_name="NegSeqThr"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("KrI", "r", "KrI", py_name="KrI"),
        DgsProperty("KrRX", "r", "KrRX", py_name="KrRX"),
        DgsProperty("KrU", "r", "KrU", py_name="KrU"),
        DgsProperty("Kre", "r", "Kre", py_name="Kre"),
        DgsProperty("KLD", "r", "KLD", py_name="KLD"),
        DgsProperty("Adt", "r", "Adt", py_name="Adt"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize TypFdetsie fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.rIeg: str = ""
        self.rUe: str = ""
        self.rUeiso: str = ""
        self.rEstabfac: str = ""
        self.rIegg: str = ""
        self.rIphgg: str = ""
        self.rIphg: str = ""
        self.rUpheIg: str = ""
        self.rUpheIgg: str = ""
        self.rUphphIg: str = ""
        self.rUphphIgg: str = ""
        self.rIphig: str = ""
        self.rUpheIgphi: str = ""
        self.rUphphIgphi: str = ""
        self.rphig: str = ""
        self.rphis: str = ""
        self.rIphmin: str = ""
        self.rXpA: str = ""
        self.rXmA: str = ""
        self.rRA1: str = ""
        self.rRA2: str = ""
        self.rRA1E: str = ""
        self.rRA2E: str = ""
        self.rPHIA: str = ""
        self.rPHIAE: str = ""
        self.rIphggd: str = ""
        self.iSchemeStatus: int = 0
        self.iprodno: int = 0
        self.model: int = 0
        self.ioverc: int = 0
        self.iundimp: int = 0
        self.iimped: int = 0
        self.iundimpphi: int = 0
        self.NegSeqThr: float = 0.0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.KrI: float = 0.0
        self.KrRX: float = 0.0
        self.KrU: float = 0.0
        self.Kre: float = 0.0
        self.KLD: float = 0.0
        self.Adt: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None


class PltDataseries(DGSElement):
    """PowerFactory PltDataseries plot configuration."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'resultTypeFilter', 'iSchemeStatus', 'autoSearchResultFile', 'useIndividualResults', 'enableCurveShapes', 'dataTransformationMode', 'curveStackingMode', 'drawDirectionArrows', 'showHarmonicFundFrequency', 'showTotalHarmonicDistortion', 'specifyTimeRange', 'specifyByDate', 'harmonicLimitsFillColor', 'harmonicLimitsFillStyle', 'normalisationUnit', 'labelFontColor', 'labelFontID', 'numFormatMode', 'numFormatDigits', 'numFormatDecimals', 'numExponentCase', 'numFormatShowPlus', 'autoPositionCurveArea', 'drawBorder', 'fillBackground', 'borderColor', 'borderStyle', 'borderWidth', 'fillColor', 'timeRangeMin', 'timeRangeMax', 'curveAreaLeft', 'curveAreaBottom', 'curveAreaRight', 'curveAreaTop', 'gnrl_modif', 'fold_id', 'root_id', 'userSelectedResultFile', 'discreteBarAxisPath', 'colourPalette', 'curveTableVisible', 'curveTableNormalise', 'curveTableNormValue', 'curveTableAxisIndexY', 'curveTableNormaliseX', 'curveTableNormValueX', 'curveTableAxisIndexX', 'curveTableColor', 'curveTableLineStyle', 'curveTableLineWidth', 'curveTableSampleMarker', 'curveTableShape', 'curveTableFillStyle', 'harmonicStandard', 'harmonicLimits', 'curveVariableStore', 'curveAngleStore', 'curveVariableStoreX', 'curveTableLabel', 'curveTableResultFile', 'curveTableElement', 'curveFunctionStore', 'curveTableElementX', 'discreteBarAxisElements')
    element_type = "PltDataseries"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("resultTypeFilter", "a:6", "resultTypeFilter", py_name="resultTypeFilter"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("autoSearchResultFile", "i", "autoSearchResultFile", py_name="autoSearchResultFile"),
        DgsProperty("useIndividualResults", "i", "useIndividualResults", py_name="useIndividualResults"),
        DgsProperty("enableCurveShapes", "i", "enableCurveShapes", py_name="enableCurveShapes"),
        DgsProperty("dataTransformationMode", "i", "dataTransformationMode", py_name="dataTransformationMode"),
        DgsProperty("curveStackingMode", "i", "curveStackingMode", py_name="curveStackingMode"),
        DgsProperty("drawDirectionArrows", "i", "drawDirectionArrows", py_name="drawDirectionArrows"),
        DgsProperty("showHarmonicFundFrequency", "i", "showHarmonicFundFrequency", py_name="showHarmonicFundFrequency"),
        DgsProperty("showTotalHarmonicDistortion", "i", "showTotalHarmonicDistortion", py_name="showTotalHarmonicDistortion"),
        DgsProperty("specifyTimeRange", "i", "specifyTimeRange", py_name="specifyTimeRange"),
        DgsProperty("specifyByDate", "i", "specifyByDate", py_name="specifyByDate"),
        DgsProperty("harmonicLimitsFillColor", "i", "harmonicLimitsFillColor", py_name="harmonicLimitsFillColor"),
        DgsProperty("harmonicLimitsFillStyle", "i", "harmonicLimitsFillStyle", py_name="harmonicLimitsFillStyle"),
        DgsProperty("normalisationUnit", "i", "normalisationUnit", py_name="normalisationUnit"),
        DgsProperty("labelFontColor", "i", "labelFontColor", py_name="labelFontColor"),
        DgsProperty("labelFontID", "i", "labelFontID", py_name="labelFontID"),
        DgsProperty("numFormatMode", "i", "numFormatMode", py_name="numFormatMode"),
        DgsProperty("numFormatDigits", "i", "numFormatDigits", py_name="numFormatDigits"),
        DgsProperty("numFormatDecimals", "i", "numFormatDecimals", py_name="numFormatDecimals"),
        DgsProperty("numExponentCase", "i", "numExponentCase", py_name="numExponentCase"),
        DgsProperty("numFormatShowPlus", "i", "numFormatShowPlus", py_name="numFormatShowPlus"),
        DgsProperty("autoPositionCurveArea", "i", "autoPositionCurveArea", py_name="autoPositionCurveArea"),
        DgsProperty("drawBorder", "i", "drawBorder", py_name="drawBorder"),
        DgsProperty("fillBackground", "i", "fillBackground", py_name="fillBackground"),
        DgsProperty("borderColor", "i", "borderColor", py_name="borderColor"),
        DgsProperty("borderStyle", "i", "borderStyle", py_name="borderStyle"),
        DgsProperty("borderWidth", "i", "borderWidth", py_name="borderWidth"),
        DgsProperty("fillColor", "i", "fillColor", py_name="fillColor"),
        DgsProperty("timeRangeMin", "r", "timeRangeMin", py_name="timeRangeMin"),
        DgsProperty("timeRangeMax", "r", "timeRangeMax", py_name="timeRangeMax"),
        DgsProperty("curveAreaLeft", "r", "curveAreaLeft", py_name="curveAreaLeft"),
        DgsProperty("curveAreaBottom", "r", "curveAreaBottom", py_name="curveAreaBottom"),
        DgsProperty("curveAreaRight", "r", "curveAreaRight", py_name="curveAreaRight"),
        DgsProperty("curveAreaTop", "r", "curveAreaTop", py_name="curveAreaTop"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("userSelectedResultFile", "p", "userSelectedResultFile", py_name="userSelectedResultFile"),
        DgsProperty("discreteBarAxisPath", "p", "discreteBarAxisPath", py_name="discreteBarAxisPath"),
        DgsProperty("colourPalette", "p", "colourPalette", py_name="colourPalette"),
    ]

    def __init__(self) -> None:
        """Initialize PltDataseries fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.resultTypeFilter: str = ""
        self.iSchemeStatus: int = 0
        self.autoSearchResultFile: int = 0
        self.useIndividualResults: int = 0
        self.enableCurveShapes: int = 0
        self.dataTransformationMode: int = 0
        self.curveStackingMode: int = 0
        self.drawDirectionArrows: int = 0
        self.showHarmonicFundFrequency: int = 0
        self.showTotalHarmonicDistortion: int = 0
        self.specifyTimeRange: int = 0
        self.specifyByDate: int = 0
        self.harmonicLimitsFillColor: int = 0
        self.harmonicLimitsFillStyle: int = 0
        self.normalisationUnit: int = 0
        self.labelFontColor: int = 0
        self.labelFontID: int = 0
        self.numFormatMode: int = 0
        self.numFormatDigits: int = 0
        self.numFormatDecimals: int = 0
        self.numExponentCase: int = 0
        self.numFormatShowPlus: int = 0
        self.autoPositionCurveArea: int = 0
        self.drawBorder: int = 0
        self.fillBackground: int = 0
        self.borderColor: int = 0
        self.borderStyle: int = 0
        self.borderWidth: int = 0
        self.fillColor: int = 0
        self.timeRangeMin: float = 0.0
        self.timeRangeMax: float = 0.0
        self.curveAreaLeft: float = 0.0
        self.curveAreaBottom: float = 0.0
        self.curveAreaRight: float = 0.0
        self.curveAreaTop: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.userSelectedResultFile: str | None = None
        self.discreteBarAxisPath: str | None = None
        self.colourPalette: str | None = None
        self.curveTableVisible: List[float | None] = list()
        self.curveTableNormalise: List[float | None] = list()
        self.curveTableNormValue: List[float | None] = list()
        self.curveTableAxisIndexY: List[float | None] = list()
        self.curveTableNormaliseX: List[float | None] = list()
        self.curveTableNormValueX: List[float | None] = list()
        self.curveTableAxisIndexX: List[float | None] = list()
        self.curveTableColor: List[float | None] = list()
        self.curveTableLineStyle: List[float | None] = list()
        self.curveTableLineWidth: List[float | None] = list()
        self.curveTableSampleMarker: List[float | None] = list()
        self.curveTableShape: List[float | None] = list()
        self.curveTableFillStyle: List[float | None] = list()
        self.harmonicStandard: str = ""
        self.harmonicLimits: str = ""
        self.curveVariableStore: List[str] = list()
        self.curveAngleStore: List[str] = list()
        self.curveVariableStoreX: List[str] = list()
        self.curveTableLabel: List[str] = list()
        self.curveTableResultFile: List[str | None] = list()
        self.curveTableElement: List[str | None] = list()
        self.curveFunctionStore: List[str | None] = list()
        self.curveTableElementX: List[str | None] = list()
        self.discreteBarAxisElements: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> PltDataseries:
        """Parse plot text and curve vectors.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed plot configuration.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: PltDataseries = super().parse_line(line, header_map)
        obj.curveTableVisible = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableVisible", len(header_map))
        obj.curveTableNormalise = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableNormalise", len(header_map))
        obj.curveTableNormValue = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableNormValue", len(header_map))
        obj.curveTableAxisIndexY = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableAxisIndexY", len(header_map))
        obj.curveTableNormaliseX = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableNormaliseX", len(header_map))
        obj.curveTableNormValueX = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableNormValueX", len(header_map))
        obj.curveTableAxisIndexX = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableAxisIndexX", len(header_map))
        obj.curveTableColor = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableColor", len(header_map))
        obj.curveTableLineStyle = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableLineStyle", len(header_map))
        obj.curveTableLineWidth = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableLineWidth", len(header_map))
        obj.curveTableSampleMarker = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableSampleMarker", len(header_map))
        obj.curveTableShape = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableShape", len(header_map))
        obj.curveTableFillStyle = _parse_dgs_bounded_float_vector(parts, header_map, "curveTableFillStyle", len(header_map))
        harmonicStandard_text: str | None = _parse_dgs_string_vector(parts, header_map, "harmonicStandard")
        if harmonicStandard_text is not None:
            obj.harmonicStandard = harmonicStandard_text
        else:
            pass
        harmonicLimits_text: str | None = _parse_dgs_string_vector(parts, header_map, "harmonicLimits")
        if harmonicLimits_text is not None:
            obj.harmonicLimits = harmonicLimits_text
        else:
            pass
        obj.curveVariableStore = _parse_dgs_text_array(parts, header_map, "curveVariableStore")
        obj.curveAngleStore = _parse_dgs_text_array(parts, header_map, "curveAngleStore")
        obj.curveVariableStoreX = _parse_dgs_text_array(parts, header_map, "curveVariableStoreX")
        obj.curveTableLabel = _parse_dgs_text_array(parts, header_map, "curveTableLabel")
        obj.curveTableResultFile = _parse_dgs_reference_vector(parts, header_map, "curveTableResultFile")
        obj.curveTableElement = _parse_dgs_reference_vector(parts, header_map, "curveTableElement")
        obj.curveFunctionStore = _parse_dgs_reference_vector(parts, header_map, "curveFunctionStore")
        obj.curveTableElementX = _parse_dgs_reference_vector(parts, header_map, "curveTableElementX")
        obj.discreteBarAxisElements = _parse_dgs_reference_vector(parts, header_map, "discreteBarAxisElements")
        return obj

class PltLinebarplot(DGSElement):
    """PowerFactory PltLinebarplot plot configuration."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'xAxisSharing', 'yAxisSharing', 'xAxis2Sharing', 'yAxis2Sharing', 'drawBorder', 'fillBackground', 'borderColor', 'borderStyle', 'borderWidth', 'fillColor', 'axisVisibilityX', 'axisVisibilityX2', 'axisVisibilityY', 'axisVisibilityY2', 'pageOrderIndex', 'plotAreaLeft', 'plotAreaBottom', 'plotAreaRight', 'plotAreaTop', 'elementPaddingLeft', 'elementPaddingBottom', 'elementPaddingRight', 'elementPaddingTop', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "PltLinebarplot"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("xAxisSharing", "i", "xAxisSharing", py_name="xAxisSharing"),
        DgsProperty("yAxisSharing", "i", "yAxisSharing", py_name="yAxisSharing"),
        DgsProperty("xAxis2Sharing", "i", "xAxis2Sharing", py_name="xAxis2Sharing"),
        DgsProperty("yAxis2Sharing", "i", "yAxis2Sharing", py_name="yAxis2Sharing"),
        DgsProperty("drawBorder", "i", "drawBorder", py_name="drawBorder"),
        DgsProperty("fillBackground", "i", "fillBackground", py_name="fillBackground"),
        DgsProperty("borderColor", "i", "borderColor", py_name="borderColor"),
        DgsProperty("borderStyle", "i", "borderStyle", py_name="borderStyle"),
        DgsProperty("borderWidth", "i", "borderWidth", py_name="borderWidth"),
        DgsProperty("fillColor", "i", "fillColor", py_name="fillColor"),
        DgsProperty("axisVisibilityX", "i", "axisVisibilityX", py_name="axisVisibilityX"),
        DgsProperty("axisVisibilityX2", "i", "axisVisibilityX2", py_name="axisVisibilityX2"),
        DgsProperty("axisVisibilityY", "i", "axisVisibilityY", py_name="axisVisibilityY"),
        DgsProperty("axisVisibilityY2", "i", "axisVisibilityY2", py_name="axisVisibilityY2"),
        DgsProperty("pageOrderIndex", "i", "pageOrderIndex", py_name="pageOrderIndex"),
        DgsProperty("plotAreaLeft", "r", "plotAreaLeft", py_name="plotAreaLeft"),
        DgsProperty("plotAreaBottom", "r", "plotAreaBottom", py_name="plotAreaBottom"),
        DgsProperty("plotAreaRight", "r", "plotAreaRight", py_name="plotAreaRight"),
        DgsProperty("plotAreaTop", "r", "plotAreaTop", py_name="plotAreaTop"),
        DgsProperty("elementPaddingLeft", "r", "elementPaddingLeft", py_name="elementPaddingLeft"),
        DgsProperty("elementPaddingBottom", "r", "elementPaddingBottom", py_name="elementPaddingBottom"),
        DgsProperty("elementPaddingRight", "r", "elementPaddingRight", py_name="elementPaddingRight"),
        DgsProperty("elementPaddingTop", "r", "elementPaddingTop", py_name="elementPaddingTop"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize PltLinebarplot fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.xAxisSharing: int = 0
        self.yAxisSharing: int = 0
        self.xAxis2Sharing: int = 0
        self.yAxis2Sharing: int = 0
        self.drawBorder: int = 0
        self.fillBackground: int = 0
        self.borderColor: int = 0
        self.borderStyle: int = 0
        self.borderWidth: int = 0
        self.fillColor: int = 0
        self.axisVisibilityX: int = 0
        self.axisVisibilityX2: int = 0
        self.axisVisibilityY: int = 0
        self.axisVisibilityY2: int = 0
        self.pageOrderIndex: int = 0
        self.plotAreaLeft: float = 0.0
        self.plotAreaBottom: float = 0.0
        self.plotAreaRight: float = 0.0
        self.plotAreaTop: float = 0.0
        self.elementPaddingLeft: float = 0.0
        self.elementPaddingBottom: float = 0.0
        self.elementPaddingRight: float = 0.0
        self.elementPaddingTop: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None

class PltTitle(DGSElement):
    """PowerFactory PltTitle plot configuration."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'showTitle', 'position', 'fontColor', 'fontID', 'drawBorder', 'fillBackground', 'borderColor', 'fillColor', 'margin', 'padding', 'floatingPosLeft', 'floatingPosTop', 'gnrl_modif', 'fold_id', 'root_id', 'titleString')
    element_type = "PltTitle"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("showTitle", "i", "showTitle", py_name="showTitle"),
        DgsProperty("position", "i", "position", py_name="position"),
        DgsProperty("fontColor", "i", "fontColor", py_name="fontColor"),
        DgsProperty("fontID", "i", "fontID", py_name="fontID"),
        DgsProperty("drawBorder", "i", "drawBorder", py_name="drawBorder"),
        DgsProperty("fillBackground", "i", "fillBackground", py_name="fillBackground"),
        DgsProperty("borderColor", "i", "borderColor", py_name="borderColor"),
        DgsProperty("fillColor", "i", "fillColor", py_name="fillColor"),
        DgsProperty("margin", "r", "margin", py_name="margin"),
        DgsProperty("padding", "r", "padding", py_name="padding"),
        DgsProperty("floatingPosLeft", "r", "floatingPosLeft", py_name="floatingPosLeft"),
        DgsProperty("floatingPosTop", "r", "floatingPosTop", py_name="floatingPosTop"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize PltTitle fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.showTitle: int = 0
        self.position: int = 0
        self.fontColor: int = 0
        self.fontID: int = 0
        self.drawBorder: int = 0
        self.fillBackground: int = 0
        self.borderColor: int = 0
        self.fillColor: int = 0
        self.margin: float = 0.0
        self.padding: float = 0.0
        self.floatingPosLeft: float = 0.0
        self.floatingPosTop: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.titleString: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> PltTitle:
        """Parse plot text and curve vectors.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed plot configuration.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: PltTitle = super().parse_line(line, header_map)
        titleString_text: str | None = _parse_dgs_string_vector(parts, header_map, "titleString")
        if titleString_text is not None:
            obj.titleString = titleString_text
        else:
            pass
        return obj

class PltLegend(DGSElement):
    """PowerFactory PltLegend plot configuration."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'showLegend', 'position', 'layoutMode', 'numColumns', 'includeOnlyDrawnCurves', 'reverseItemOrder', 'fontID', 'fontColor', 'useShortVarDesc', 'alwaysShowUnits', 'drawBorder', 'fillBackground', 'borderColor', 'fillColor', 'margin', 'padding', 'maxRelativeSize', 'lineSpacingFactor', 'floatingPosLeft', 'floatingPosBottom', 'floatingPosRight', 'floatingPosTop', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "PltLegend"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("showLegend", "i", "showLegend", py_name="showLegend"),
        DgsProperty("position", "i", "position", py_name="position"),
        DgsProperty("layoutMode", "i", "layoutMode", py_name="layoutMode"),
        DgsProperty("numColumns", "i", "numColumns", py_name="numColumns"),
        DgsProperty("includeOnlyDrawnCurves", "i", "includeOnlyDrawnCurves", py_name="includeOnlyDrawnCurves"),
        DgsProperty("reverseItemOrder", "i", "reverseItemOrder", py_name="reverseItemOrder"),
        DgsProperty("fontID", "i", "fontID", py_name="fontID"),
        DgsProperty("fontColor", "i", "fontColor", py_name="fontColor"),
        DgsProperty("useShortVarDesc", "i", "useShortVarDesc", py_name="useShortVarDesc"),
        DgsProperty("alwaysShowUnits", "i", "alwaysShowUnits", py_name="alwaysShowUnits"),
        DgsProperty("drawBorder", "i", "drawBorder", py_name="drawBorder"),
        DgsProperty("fillBackground", "i", "fillBackground", py_name="fillBackground"),
        DgsProperty("borderColor", "i", "borderColor", py_name="borderColor"),
        DgsProperty("fillColor", "i", "fillColor", py_name="fillColor"),
        DgsProperty("margin", "r", "margin", py_name="margin"),
        DgsProperty("padding", "r", "padding", py_name="padding"),
        DgsProperty("maxRelativeSize", "r", "maxRelativeSize", py_name="maxRelativeSize"),
        DgsProperty("lineSpacingFactor", "r", "lineSpacingFactor", py_name="lineSpacingFactor"),
        DgsProperty("floatingPosLeft", "r", "floatingPosLeft", py_name="floatingPosLeft"),
        DgsProperty("floatingPosBottom", "r", "floatingPosBottom", py_name="floatingPosBottom"),
        DgsProperty("floatingPosRight", "r", "floatingPosRight", py_name="floatingPosRight"),
        DgsProperty("floatingPosTop", "r", "floatingPosTop", py_name="floatingPosTop"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize PltLegend fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.showLegend: int = 0
        self.position: int = 0
        self.layoutMode: int = 0
        self.numColumns: int = 0
        self.includeOnlyDrawnCurves: int = 0
        self.reverseItemOrder: int = 0
        self.fontID: int = 0
        self.fontColor: int = 0
        self.useShortVarDesc: int = 0
        self.alwaysShowUnits: int = 0
        self.drawBorder: int = 0
        self.fillBackground: int = 0
        self.borderColor: int = 0
        self.fillColor: int = 0
        self.margin: float = 0.0
        self.padding: float = 0.0
        self.maxRelativeSize: float = 0.0
        self.lineSpacingFactor: float = 0.0
        self.floatingPosLeft: float = 0.0
        self.floatingPosBottom: float = 0.0
        self.floatingPosRight: float = 0.0
        self.floatingPosTop: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None


class VisPlot(DGSElement):
    """PowerFactory VisPlot plot and its curve references."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'aleg', 'limits', 'iopt_nom', 'iopt_fund', 'usedfor', 'xgrid_item', 'iSchemeStatus', 'outserv', 'FrmVis', 'Depth', 'iBordFont', 'AutoCol', 'AutoStl', 'AutoWdt', 'x_fit', 'y_fit', 'x_map', 'y_map', 'use_x', 'use_y', 'sh_off', 'iopt_tim', 'auto_xscl', 'auto_yscl', 'is_path', 'isteps', 'shw_arr', 'ishort', 'ileg', 'chart', 'AutoBrs', 'shw_leg', 'isample', 'itRef', 'iopt_view', 'iopt_thds', 'show_x', 'show_y', 'show_title', 'xgrid', 'xgrid_count', 'drawarea', 'summate', 'iopt_rep', 'iopt_results', 'Stack', 'dStep', 'x_min', 'x_max', 'y_min', 'y_max', 'x_trg', 'y_off', 'dDistAScale', 'last', 'drel', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id', 'pObjx', 'vPath', 'commonResults', 'Position', 'Color', 'Style', 'Width', 'Height', 'Brush', 'dIsNom', 'dValNom', 'cIdx', 'Variable', 'Objectx', 'Variablex', 'userdesc', 'descx', 'fullLimits', 'ResFile', 'funObj', 'Elements', 'pObjs')
    element_type = "VisPlot"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aleg", "a:512", "aleg", py_name="aleg"),
        DgsProperty("limits", "a:80", "limits", py_name="limits"),
        DgsProperty("iopt_nom", "a:8", "iopt_nom", py_name="iopt_nom"),
        DgsProperty("iopt_fund", "a:6", "iopt_fund", py_name="iopt_fund"),
        DgsProperty("usedfor", "a:6", "usedfor", py_name="usedfor"),
        DgsProperty("xgrid_item", "a:4", "xgrid_item", py_name="xgrid_item"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("FrmVis", "i", "FrmVis", py_name="FrmVis"),
        DgsProperty("Depth", "i", "Depth", py_name="Depth"),
        DgsProperty("iBordFont", "i", "iBordFont", py_name="iBordFont"),
        DgsProperty("AutoCol", "i", "AutoCol", py_name="AutoCol"),
        DgsProperty("AutoStl", "i", "AutoStl", py_name="AutoStl"),
        DgsProperty("AutoWdt", "i", "AutoWdt", py_name="AutoWdt"),
        DgsProperty("x_fit", "i", "x_fit", py_name="x_fit"),
        DgsProperty("y_fit", "i", "y_fit", py_name="y_fit"),
        DgsProperty("x_map", "i", "x_map", py_name="x_map"),
        DgsProperty("y_map", "i", "y_map", py_name="y_map"),
        DgsProperty("use_x", "i", "use_x", py_name="use_x"),
        DgsProperty("use_y", "i", "use_y", py_name="use_y"),
        DgsProperty("sh_off", "i", "sh_off", py_name="sh_off"),
        DgsProperty("iopt_tim", "i", "iopt_tim", py_name="iopt_tim"),
        DgsProperty("auto_xscl", "i", "auto_xscl", py_name="auto_xscl"),
        DgsProperty("auto_yscl", "i", "auto_yscl", py_name="auto_yscl"),
        DgsProperty("is_path", "i", "is_path", py_name="is_path"),
        DgsProperty("isteps", "i", "isteps", py_name="isteps"),
        DgsProperty("shw_arr", "i", "shw_arr", py_name="shw_arr"),
        DgsProperty("ishort", "i", "ishort", py_name="ishort"),
        DgsProperty("ileg", "i", "ileg", py_name="ileg"),
        DgsProperty("chart", "i", "chart", py_name="chart"),
        DgsProperty("AutoBrs", "i", "AutoBrs", py_name="AutoBrs"),
        DgsProperty("shw_leg", "i", "shw_leg", py_name="shw_leg"),
        DgsProperty("isample", "i", "isample", py_name="isample"),
        DgsProperty("itRef", "i", "itRef", py_name="itRef"),
        DgsProperty("iopt_view", "i", "iopt_view", py_name="iopt_view"),
        DgsProperty("iopt_thds", "i", "iopt_thds", py_name="iopt_thds"),
        DgsProperty("show_x", "i", "show_x", py_name="show_x"),
        DgsProperty("show_y", "i", "show_y", py_name="show_y"),
        DgsProperty("show_title", "i", "show_title", py_name="show_title"),
        DgsProperty("xgrid", "i", "xgrid", py_name="xgrid"),
        DgsProperty("xgrid_count", "i", "xgrid_count", py_name="xgrid_count"),
        DgsProperty("drawarea", "i", "drawarea", py_name="drawarea"),
        DgsProperty("summate", "i", "summate", py_name="summate"),
        DgsProperty("iopt_rep", "i", "iopt_rep", py_name="iopt_rep"),
        DgsProperty("iopt_results", "i", "iopt_results", py_name="iopt_results"),
        DgsProperty("Stack", "r", "Stack", py_name="Stack"),
        DgsProperty("dStep", "r", "dStep", py_name="dStep"),
        DgsProperty("x_min", "r", "x_min", py_name="x_min"),
        DgsProperty("x_max", "r", "x_max", py_name="x_max"),
        DgsProperty("y_min", "r", "y_min", py_name="y_min"),
        DgsProperty("y_max", "r", "y_max", py_name="y_max"),
        DgsProperty("x_trg", "r", "x_trg", py_name="x_trg"),
        DgsProperty("y_off", "r", "y_off", py_name="y_off"),
        DgsProperty("dDistAScale", "r", "dDistAScale", py_name="dDistAScale"),
        DgsProperty("last", "r", "last", py_name="last"),
        DgsProperty("drel", "r", "drel", py_name="drel"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
        DgsProperty("pObjx", "p", "pObjx", py_name="pObjx"),
        DgsProperty("vPath", "p", "vPath", py_name="vPath"),
        DgsProperty("commonResults", "p", "commonResults", py_name="commonResults"),
    ]

    def __init__(self) -> None:
        """Initialize VisPlot settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aleg: str = ""
        self.limits: str = ""
        self.iopt_nom: str = ""
        self.iopt_fund: str = ""
        self.usedfor: str = ""
        self.xgrid_item: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.FrmVis: int = 0
        self.Depth: int = 0
        self.iBordFont: int = 0
        self.AutoCol: int = 0
        self.AutoStl: int = 0
        self.AutoWdt: int = 0
        self.x_fit: int = 0
        self.y_fit: int = 0
        self.x_map: int = 0
        self.y_map: int = 0
        self.use_x: int = 0
        self.use_y: int = 0
        self.sh_off: int = 0
        self.iopt_tim: int = 0
        self.auto_xscl: int = 0
        self.auto_yscl: int = 0
        self.is_path: int = 0
        self.isteps: int = 0
        self.shw_arr: int = 0
        self.ishort: int = 0
        self.ileg: int = 0
        self.chart: int = 0
        self.AutoBrs: int = 0
        self.shw_leg: int = 0
        self.isample: int = 0
        self.itRef: int = 0
        self.iopt_view: int = 0
        self.iopt_thds: int = 0
        self.show_x: int = 0
        self.show_y: int = 0
        self.show_title: int = 0
        self.xgrid: int = 0
        self.xgrid_count: int = 0
        self.drawarea: int = 0
        self.summate: int = 0
        self.iopt_rep: int = 0
        self.iopt_results: int = 0
        self.Stack: float = 0.0
        self.dStep: float = 0.0
        self.x_min: float = 0.0
        self.x_max: float = 0.0
        self.y_min: float = 0.0
        self.y_max: float = 0.0
        self.x_trg: float = 0.0
        self.y_off: float = 0.0
        self.dDistAScale: float = 0.0
        self.last: float = 0.0
        self.drel: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None
        self.pObjx: str | None = None
        self.vPath: str | None = None
        self.commonResults: str | None = None
        self.Position: List[float | None] = list()
        self.Color: List[float | None] = list()
        self.Style: List[float | None] = list()
        self.Width: List[float | None] = list()
        self.Height: List[float | None] = list()
        self.Brush: List[float | None] = list()
        self.dIsNom: List[float | None] = list()
        self.dValNom: List[float | None] = list()
        self.cIdx: List[float | None] = list()
        self.Variable: str = ""
        self.Objectx: str = ""
        self.Variablex: str = ""
        self.userdesc: str = ""
        self.descx: str = ""
        self.fullLimits: str = ""
        self.ResFile: List[str | None] = list()
        self.funObj: List[str | None] = list()
        self.Elements: List[str | None] = list()
        self.pObjs: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> VisPlot:
        """Parse plot vectors, text and references.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed plot.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: VisPlot = super().parse_line(line, header_map)
        obj.Position = _parse_dgs_bounded_float_vector(parts, header_map, "Position", 4)
        obj.Color = _parse_dgs_bounded_float_vector(parts, header_map, "Color", len(header_map))
        obj.Style = _parse_dgs_bounded_float_vector(parts, header_map, "Style", len(header_map))
        obj.Width = _parse_dgs_bounded_float_vector(parts, header_map, "Width", len(header_map))
        obj.Height = _parse_dgs_bounded_float_vector(parts, header_map, "Height", len(header_map))
        obj.Brush = _parse_dgs_bounded_float_vector(parts, header_map, "Brush", len(header_map))
        obj.dIsNom = _parse_dgs_bounded_float_vector(parts, header_map, "dIsNom", len(header_map))
        obj.dValNom = _parse_dgs_bounded_float_vector(parts, header_map, "dValNom", len(header_map))
        obj.cIdx = _parse_dgs_bounded_float_vector(parts, header_map, "cIdx", len(header_map))
        Variable_text: str | None = _parse_dgs_string_vector(parts, header_map, "Variable")
        if Variable_text is not None:
            obj.Variable = Variable_text
        else:
            pass
        Objectx_text: str | None = _parse_dgs_string_vector(parts, header_map, "Objectx")
        if Objectx_text is not None:
            obj.Objectx = Objectx_text
        else:
            pass
        Variablex_text: str | None = _parse_dgs_string_vector(parts, header_map, "Variablex")
        if Variablex_text is not None:
            obj.Variablex = Variablex_text
        else:
            pass
        userdesc_text: str | None = _parse_dgs_string_vector(parts, header_map, "userdesc")
        if userdesc_text is not None:
            obj.userdesc = userdesc_text
        else:
            pass
        descx_text: str | None = _parse_dgs_string_vector(parts, header_map, "descx")
        if descx_text is not None:
            obj.descx = descx_text
        else:
            pass
        fullLimits_text: str | None = _parse_dgs_string_vector(parts, header_map, "fullLimits")
        if fullLimits_text is not None:
            obj.fullLimits = fullLimits_text
        else:
            pass
        obj.ResFile = _parse_dgs_reference_vector(parts, header_map, "ResFile")
        obj.funObj = _parse_dgs_reference_vector(parts, header_map, "funObj")
        obj.Elements = _parse_dgs_reference_vector(parts, header_map, "Elements")
        obj.pObjs = _parse_dgs_reference_vector(parts, header_map, "pObjs")
        return obj

class VisXyplot(DGSElement):
    """PowerFactory VisXyplot plot and its curve references."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'aleg', 'iopt_nom', 'usedfor', 'iSchemeStatus', 'outserv', 'FrmVis', 'Depth', 'iBordFont', 'auto_x', 'auto_y', 'use_loc', 'iVector', 'iArrow', 'iObjx', 'iAll', 'ishort', 'shw_leg', 'shw_arr', 'ileg', 'x_fit', 'y_fit', 'x_map', 'y_map', 'AutoCol', 'AutoStl', 'AutoWdt', 'Stack', 'tmin', 'tmax', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id', 'p_Scale', 'Position', 'x_min', 'x_max', 'y_min', 'y_max', 'vColor', 'vStyle', 'vWidth', 'cIdx', 'x_off', 'y_off', 'dIsNom', 'dValNom', 'dIsNomX', 'dValNomX', 'unit', 'xVar', 'yVar', 'userdy', 'userdx', 'pxObj', 'pyObj', 'ResFile')
    element_type = "VisXyplot"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("aleg", "a:512", "aleg", py_name="aleg"),
        DgsProperty("iopt_nom", "a:8", "iopt_nom", py_name="iopt_nom"),
        DgsProperty("usedfor", "a:6", "usedfor", py_name="usedfor"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("FrmVis", "i", "FrmVis", py_name="FrmVis"),
        DgsProperty("Depth", "i", "Depth", py_name="Depth"),
        DgsProperty("iBordFont", "i", "iBordFont", py_name="iBordFont"),
        DgsProperty("auto_x", "i", "auto_x", py_name="auto_x"),
        DgsProperty("auto_y", "i", "auto_y", py_name="auto_y"),
        DgsProperty("use_loc", "i", "use_loc", py_name="use_loc"),
        DgsProperty("iVector", "i", "iVector", py_name="iVector"),
        DgsProperty("iArrow", "i", "iArrow", py_name="iArrow"),
        DgsProperty("iObjx", "i", "iObjx", py_name="iObjx"),
        DgsProperty("iAll", "i", "iAll", py_name="iAll"),
        DgsProperty("ishort", "i", "ishort", py_name="ishort"),
        DgsProperty("shw_leg", "i", "shw_leg", py_name="shw_leg"),
        DgsProperty("shw_arr", "i", "shw_arr", py_name="shw_arr"),
        DgsProperty("ileg", "i", "ileg", py_name="ileg"),
        DgsProperty("x_fit", "i", "x_fit", py_name="x_fit"),
        DgsProperty("y_fit", "i", "y_fit", py_name="y_fit"),
        DgsProperty("x_map", "i", "x_map", py_name="x_map"),
        DgsProperty("y_map", "i", "y_map", py_name="y_map"),
        DgsProperty("AutoCol", "i", "AutoCol", py_name="AutoCol"),
        DgsProperty("AutoStl", "i", "AutoStl", py_name="AutoStl"),
        DgsProperty("AutoWdt", "i", "AutoWdt", py_name="AutoWdt"),
        DgsProperty("Stack", "r", "Stack", py_name="Stack"),
        DgsProperty("tmin", "r", "tmin", py_name="tmin"),
        DgsProperty("tmax", "r", "tmax", py_name="tmax"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
        DgsProperty("p_Scale", "p", "p_Scale", py_name="p_Scale"),
    ]

    def __init__(self) -> None:
        """Initialize VisXyplot settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.aleg: str = ""
        self.iopt_nom: str = ""
        self.usedfor: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.FrmVis: int = 0
        self.Depth: int = 0
        self.iBordFont: int = 0
        self.auto_x: int = 0
        self.auto_y: int = 0
        self.use_loc: int = 0
        self.iVector: int = 0
        self.iArrow: int = 0
        self.iObjx: int = 0
        self.iAll: int = 0
        self.ishort: int = 0
        self.shw_leg: int = 0
        self.shw_arr: int = 0
        self.ileg: int = 0
        self.x_fit: int = 0
        self.y_fit: int = 0
        self.x_map: int = 0
        self.y_map: int = 0
        self.AutoCol: int = 0
        self.AutoStl: int = 0
        self.AutoWdt: int = 0
        self.Stack: float = 0.0
        self.tmin: float = 0.0
        self.tmax: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None
        self.p_Scale: str | None = None
        self.Position: List[float | None] = list()
        self.x_min: List[float | None] = list()
        self.x_max: List[float | None] = list()
        self.y_min: List[float | None] = list()
        self.y_max: List[float | None] = list()
        self.vColor: List[float | None] = list()
        self.vStyle: List[float | None] = list()
        self.vWidth: List[float | None] = list()
        self.cIdx: List[float | None] = list()
        self.x_off: List[float | None] = list()
        self.y_off: List[float | None] = list()
        self.dIsNom: List[float | None] = list()
        self.dValNom: List[float | None] = list()
        self.dIsNomX: List[float | None] = list()
        self.dValNomX: List[float | None] = list()
        self.unit: str = ""
        self.xVar: str = ""
        self.yVar: str = ""
        self.userdy: str = ""
        self.userdx: str = ""
        self.pxObj: List[str | None] = list()
        self.pyObj: List[str | None] = list()
        self.ResFile: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> VisXyplot:
        """Parse plot vectors, text and references.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed plot.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: VisXyplot = super().parse_line(line, header_map)
        obj.Position = _parse_dgs_bounded_float_vector(parts, header_map, "Position", 4)
        obj.x_min = _parse_dgs_bounded_float_vector(parts, header_map, "x_min", len(header_map))
        obj.x_max = _parse_dgs_bounded_float_vector(parts, header_map, "x_max", len(header_map))
        obj.y_min = _parse_dgs_bounded_float_vector(parts, header_map, "y_min", len(header_map))
        obj.y_max = _parse_dgs_bounded_float_vector(parts, header_map, "y_max", len(header_map))
        obj.vColor = _parse_dgs_bounded_float_vector(parts, header_map, "vColor", len(header_map))
        obj.vStyle = _parse_dgs_bounded_float_vector(parts, header_map, "vStyle", len(header_map))
        obj.vWidth = _parse_dgs_bounded_float_vector(parts, header_map, "vWidth", len(header_map))
        obj.cIdx = _parse_dgs_bounded_float_vector(parts, header_map, "cIdx", len(header_map))
        obj.x_off = _parse_dgs_bounded_float_vector(parts, header_map, "x_off", len(header_map))
        obj.y_off = _parse_dgs_bounded_float_vector(parts, header_map, "y_off", len(header_map))
        obj.dIsNom = _parse_dgs_bounded_float_vector(parts, header_map, "dIsNom", len(header_map))
        obj.dValNom = _parse_dgs_bounded_float_vector(parts, header_map, "dValNom", len(header_map))
        obj.dIsNomX = _parse_dgs_bounded_float_vector(parts, header_map, "dIsNomX", len(header_map))
        obj.dValNomX = _parse_dgs_bounded_float_vector(parts, header_map, "dValNomX", len(header_map))
        unit_text: str | None = _parse_dgs_string_vector(parts, header_map, "unit")
        if unit_text is not None:
            obj.unit = unit_text
        else:
            pass
        xVar_text: str | None = _parse_dgs_string_vector(parts, header_map, "xVar")
        if xVar_text is not None:
            obj.xVar = xVar_text
        else:
            pass
        yVar_text: str | None = _parse_dgs_string_vector(parts, header_map, "yVar")
        if yVar_text is not None:
            obj.yVar = yVar_text
        else:
            pass
        userdy_text: str | None = _parse_dgs_string_vector(parts, header_map, "userdy")
        if userdy_text is not None:
            obj.userdy = userdy_text
        else:
            pass
        userdx_text: str | None = _parse_dgs_string_vector(parts, header_map, "userdx")
        if userdx_text is not None:
            obj.userdx = userdx_text
        else:
            pass
        obj.pxObj = _parse_dgs_reference_vector(parts, header_map, "pxObj")
        obj.pyObj = _parse_dgs_reference_vector(parts, header_map, "pyObj")
        obj.ResFile = _parse_dgs_reference_vector(parts, header_map, "ResFile")
        return obj


class SetVilytaxis(DGSElement):
    """PowerFactory SetVilytaxis plot-layout settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'LineStyle', 'Width', 'Ticks', 'mTicks', 'Font', 'Charac', 'Precision', 'ShowArrow', 'Filled', 'DistText', 'LenArrow', 'WidthArrow', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "SetVilytaxis"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("LineStyle", "i", "LineStyle", py_name="LineStyle"),
        DgsProperty("Width", "i", "Width", py_name="Width"),
        DgsProperty("Ticks", "i", "Ticks", py_name="Ticks"),
        DgsProperty("mTicks", "i", "mTicks", py_name="mTicks"),
        DgsProperty("Font", "i", "Font", py_name="Font"),
        DgsProperty("Charac", "i", "Charac", py_name="Charac"),
        DgsProperty("Precision", "i", "Precision", py_name="Precision"),
        DgsProperty("ShowArrow", "i", "ShowArrow", py_name="ShowArrow"),
        DgsProperty("Filled", "i", "Filled", py_name="Filled"),
        DgsProperty("DistText", "r", "DistText", py_name="DistText"),
        DgsProperty("LenArrow", "r", "LenArrow", py_name="LenArrow"),
        DgsProperty("WidthArrow", "r", "WidthArrow", py_name="WidthArrow"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize SetVilytaxis fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.LineStyle: int = 0
        self.Width: int = 0
        self.Ticks: int = 0
        self.mTicks: int = 0
        self.Font: int = 0
        self.Charac: int = 0
        self.Precision: int = 0
        self.ShowArrow: int = 0
        self.Filled: int = 0
        self.DistText: float = 0.0
        self.LenArrow: float = 0.0
        self.WidthArrow: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None

class SetVilytplot(DGSElement):
    """PowerFactory SetVilytplot plot-layout settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'WidthMain', 'WidthHlp', 'StyleMain', 'StyleHlp', 'FrmVis', 'iFont', 'ColorMain', 'ColorHlp', 'titleFont', 'DistLeft', 'DistRight', 'DistTop', 'DistBot', 'DistLgdLgd', 'DistCrvLgd', 'DistDiag', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "SetVilytplot"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("WidthMain", "i", "WidthMain", py_name="WidthMain"),
        DgsProperty("WidthHlp", "i", "WidthHlp", py_name="WidthHlp"),
        DgsProperty("StyleMain", "i", "StyleMain", py_name="StyleMain"),
        DgsProperty("StyleHlp", "i", "StyleHlp", py_name="StyleHlp"),
        DgsProperty("FrmVis", "i", "FrmVis", py_name="FrmVis"),
        DgsProperty("iFont", "i", "iFont", py_name="iFont"),
        DgsProperty("ColorMain", "i", "ColorMain", py_name="ColorMain"),
        DgsProperty("ColorHlp", "i", "ColorHlp", py_name="ColorHlp"),
        DgsProperty("titleFont", "i", "titleFont", py_name="titleFont"),
        DgsProperty("DistLeft", "r", "DistLeft", py_name="DistLeft"),
        DgsProperty("DistRight", "r", "DistRight", py_name="DistRight"),
        DgsProperty("DistTop", "r", "DistTop", py_name="DistTop"),
        DgsProperty("DistBot", "r", "DistBot", py_name="DistBot"),
        DgsProperty("DistLgdLgd", "r", "DistLgdLgd", py_name="DistLgdLgd"),
        DgsProperty("DistCrvLgd", "r", "DistCrvLgd", py_name="DistCrvLgd"),
        DgsProperty("DistDiag", "r", "DistDiag", py_name="DistDiag"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize SetVilytplot fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.WidthMain: int = 0
        self.WidthHlp: int = 0
        self.StyleMain: int = 0
        self.StyleHlp: int = 0
        self.FrmVis: int = 0
        self.iFont: int = 0
        self.ColorMain: int = 0
        self.ColorHlp: int = 0
        self.titleFont: int = 0
        self.DistLeft: float = 0.0
        self.DistRight: float = 0.0
        self.DistTop: float = 0.0
        self.DistBot: float = 0.0
        self.DistLgdLgd: float = 0.0
        self.DistCrvLgd: float = 0.0
        self.DistDiag: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None

class SetVilytvalue(DGSElement):
    """PowerFactory SetVilytvalue plot-layout settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'Width', 'Font', 'Precision', 'lhook', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "SetVilytvalue"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("Width", "i", "Width", py_name="Width"),
        DgsProperty("Font", "i", "Font", py_name="Font"),
        DgsProperty("Precision", "i", "Precision", py_name="Precision"),
        DgsProperty("lhook", "r", "lhook", py_name="lhook"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize SetVilytvalue fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.Width: int = 0
        self.Font: int = 0
        self.Precision: int = 0
        self.lhook: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None


class ElmRes(DGSElement):
    """PowerFactory result configuration and referenced result objects."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'usedfor', 'FileType', 'iSchemeStatus', 'TpTetris', 'calTp', 'calTpSub', 'calTpTop', 'upd', 'rew', 'keyType', 'cab_meth', 'host_meth', 'df_meth', 'powpark_meth', 'powpark_sub', 'dbCalculationRunId', 'trg_pre', 'trg_post', 'trg_pmax', 'keyDouble', 'keyDouble1', 'monitorStep', 'gnrl_modif', 'cnttime', 'fold_id', 'root_id', 'pResElm', 'pResElm2', 'dbOdbcSettings', 'f_name', 'f_pcl', 'desc', 'cases', 'header', 'pXObjs', 'pObjs', 'pObjects', 'pXObjects', 'pObjects_label', 'pXObjects_label')
    element_type = "ElmRes"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("usedfor", "a:6", "usedfor", py_name="usedfor"),
        DgsProperty("FileType", "a:6", "FileType", py_name="FileType"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("TpTetris", "i", "TpTetris", py_name="TpTetris"),
        DgsProperty("calTp", "i", "calTp", py_name="calTp"),
        DgsProperty("calTpSub", "i", "calTpSub", py_name="calTpSub"),
        DgsProperty("calTpTop", "i", "calTpTop", py_name="calTpTop"),
        DgsProperty("upd", "i", "upd", py_name="upd"),
        DgsProperty("rew", "i", "rew", py_name="rew"),
        DgsProperty("keyType", "i", "keyType", py_name="keyType"),
        DgsProperty("cab_meth", "i", "cab_meth", py_name="cab_meth"),
        DgsProperty("host_meth", "i", "host_meth", py_name="host_meth"),
        DgsProperty("df_meth", "i", "df_meth", py_name="df_meth"),
        DgsProperty("powpark_meth", "i", "powpark_meth", py_name="powpark_meth"),
        DgsProperty("powpark_sub", "i", "powpark_sub", py_name="powpark_sub"),
        DgsProperty("dbCalculationRunId", "i", "dbCalculationRunId", py_name="dbCalculationRunId"),
        DgsProperty("trg_pre", "r", "trg_pre", py_name="trg_pre"),
        DgsProperty("trg_post", "r", "trg_post", py_name="trg_post"),
        DgsProperty("trg_pmax", "r", "trg_pmax", py_name="trg_pmax"),
        DgsProperty("keyDouble", "r", "keyDouble", py_name="keyDouble"),
        DgsProperty("keyDouble1", "r", "keyDouble1", py_name="keyDouble1"),
        DgsProperty("monitorStep", "r", "monitorStep", py_name="monitorStep"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("cnttime", "i", "cnttime", py_name="cnttime"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("pResElm", "p", "pResElm", py_name="pResElm"),
        DgsProperty("pResElm2", "p", "pResElm2", py_name="pResElm2"),
        DgsProperty("dbOdbcSettings", "p", "dbOdbcSettings", py_name="dbOdbcSettings"),
        DgsProperty("f_name", "a", "f_name", py_name="f_name"),
        DgsProperty("f_pcl", "a", "f_pcl", py_name="f_pcl"),
    ]

    def __init__(self) -> None:
        """Initialize result configuration fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.usedfor: str = ""
        self.FileType: str = ""
        self.iSchemeStatus: int = 0
        self.TpTetris: int = 0
        self.calTp: int = 0
        self.calTpSub: int = 0
        self.calTpTop: int = 0
        self.upd: int = 0
        self.rew: int = 0
        self.keyType: int = 0
        self.cab_meth: int = 0
        self.host_meth: int = 0
        self.df_meth: int = 0
        self.powpark_meth: int = 0
        self.powpark_sub: int = 0
        self.dbCalculationRunId: int = 0
        self.trg_pre: float = 0.0
        self.trg_post: float = 0.0
        self.trg_pmax: float = 0.0
        self.keyDouble: float = 0.0
        self.keyDouble1: float = 0.0
        self.monitorStep: float = 0.0
        self.gnrl_modif: int = 0
        self.cnttime: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.pResElm: str | None = None
        self.pResElm2: str | None = None
        self.dbOdbcSettings: str | None = None
        self.f_name: str = ""
        self.f_pcl: str = ""
        self.desc: str = ""
        self.cases: str = ""
        self.header: str = ""
        self.pObjects_label: str = ""
        self.pXObjects_label: str = ""
        self.pXObjs: List[str | None] = list()
        self.pObjs: List[str | None] = list()
        self.pObjects: List[str | None] = list()
        self.pXObjects: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ElmRes:
        """Parse result text and sparse object reference vectors.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed result configuration.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ElmRes = super().parse_line(line, header_map)
        desc: str | None = _parse_dgs_string_vector(parts, header_map, "desc")
        if desc is not None:
            obj.desc = desc
        else:
            pass
        cases: str | None = _parse_dgs_string_vector(parts, header_map, "cases")
        if cases is not None:
            obj.cases = cases
        else:
            pass
        header: str | None = _parse_dgs_string_vector(parts, header_map, "header")
        if header is not None:
            obj.header = header
        else:
            pass
        obj.pXObjs = _parse_dgs_reference_vector(parts, header_map, "pXObjs")
        obj.pObjs = _parse_dgs_reference_vector(parts, header_map, "pObjs")
        obj.pObjects = _parse_dgs_reference_vector(parts, header_map, "pObjects")
        obj.pXObjects = _parse_dgs_reference_vector(parts, header_map, "pXObjects")
        return obj


class ComOutage(DGSElement):
    """PowerFactory ComOutage settings and associated references."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'addoptions', 'restore', 'iopt_evts', 'iSchemeStatus', 'outserv', 'number', 'year', 'cluster', 'iPsensOnly', 'iOneSide', 'idynamic', 'n_k', 'BBFault', 'iNoSupply', 'order', 'gnrl_modif', 'studyTime', 'fold_id', 'root_id', 'pCase', 'IntState', 'Elms', 'Nodes', 'Couplers', 'CouplersClose', 'Faults', 'pSWSC')
    element_type = "ComOutage"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("addoptions", "a:512", "addoptions", py_name="addoptions"),
        DgsProperty("restore", "a:6", "restore", py_name="restore"),
        DgsProperty("iopt_evts", "a:6", "iopt_evts", py_name="iopt_evts"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("number", "i", "number", py_name="number"),
        DgsProperty("year", "i", "year", py_name="year"),
        DgsProperty("cluster", "i", "cluster", py_name="cluster"),
        DgsProperty("iPsensOnly", "i", "iPsensOnly", py_name="iPsensOnly"),
        DgsProperty("iOneSide", "i", "iOneSide", py_name="iOneSide"),
        DgsProperty("idynamic", "i", "idynamic", py_name="idynamic"),
        DgsProperty("n_k", "i", "n_k", py_name="n_k"),
        DgsProperty("BBFault", "i", "BBFault", py_name="BBFault"),
        DgsProperty("iNoSupply", "i", "iNoSupply", py_name="iNoSupply"),
        DgsProperty("order", "r", "order", py_name="order"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("studyTime", "i", "studyTime", py_name="studyTime"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("pCase", "p", "pCase", py_name="pCase"),
    ]

    def __init__(self) -> None:
        """Initialize ComOutage fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.addoptions: str = ""
        self.restore: str = ""
        self.iopt_evts: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.number: int = 0
        self.year: int = 0
        self.cluster: int = 0
        self.iPsensOnly: int = 0
        self.iOneSide: int = 0
        self.idynamic: int = 0
        self.n_k: int = 0
        self.BBFault: int = 0
        self.iNoSupply: int = 0
        self.order: float = 0.0
        self.gnrl_modif: int = 0
        self.studyTime: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.pCase: str | None = None
        self.IntState: List[float | None] = list()
        self.Elms: List[str | None] = list()
        self.Nodes: List[str | None] = list()
        self.Couplers: List[str | None] = list()
        self.CouplersClose: List[str | None] = list()
        self.Faults: List[str | None] = list()
        self.pSWSC: List[str | None] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> ComOutage:
        """Parse outage state and sparse reference vectors.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed outage.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: ComOutage = super().parse_line(line, header_map)
        obj.IntState = _parse_dgs_float_vector(parts, header_map, "IntState")
        obj.Elms = _parse_dgs_reference_vector(parts, header_map, "Elms")
        obj.Nodes = _parse_dgs_reference_vector(parts, header_map, "Nodes")
        obj.Couplers = _parse_dgs_reference_vector(parts, header_map, "Couplers")
        obj.CouplersClose = _parse_dgs_reference_vector(parts, header_map, "CouplersClose")
        obj.Faults = _parse_dgs_reference_vector(parts, header_map, "Faults")
        obj.pSWSC = _parse_dgs_reference_vector(parts, header_map, "pSWSC")
        return obj

class ElmSamp(DGSElement):
    """PowerFactory ElmSamp settings and associated references."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'outserv', 'nphase', 'iInit', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "ElmSamp"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("nphase", "i", "nphase", py_name="nphase"),
        DgsProperty("iInit", "i", "iInit", py_name="iInit"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize ElmSamp fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.nphase: int = 0
        self.iInit: int = 0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None


class RelDispspoly(DGSElement):
    """PowerFactory RelDispspoly protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'outserv', 'idir', 'iblockconf', 'ioos', 'ipoly', 'iooscrossnum', 'ioosintrip', 'nphases', 'Xmax', 'X1IN', 'Zmax', 'Xmin', 'kxmin', 'Rmax', 'R1IN', 'krmax', 'Rmin', 'krmin', 'phi', 'alpha', 'beta', 'Rtilt', 'krtilt', 'tP1', 'tP2', 'tW', 'tH', 'KX', 'KR', 'dR', 'dX', 'dZ', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "RelDispspoly"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("idir", "i", "idir", py_name="idir"),
        DgsProperty("iblockconf", "i", "iblockconf", py_name="iblockconf"),
        DgsProperty("ioos", "i", "ioos", py_name="ioos"),
        DgsProperty("ipoly", "i", "ipoly", py_name="ipoly"),
        DgsProperty("iooscrossnum", "i", "iooscrossnum", py_name="iooscrossnum"),
        DgsProperty("ioosintrip", "i", "ioosintrip", py_name="ioosintrip"),
        DgsProperty("nphases", "i", "nphases", py_name="nphases"),
        DgsProperty("Xmax", "r", "Xmax", py_name="Xmax"),
        DgsProperty("X1IN", "r", "X1IN", py_name="X1IN"),
        DgsProperty("Zmax", "r", "Zmax", py_name="Zmax"),
        DgsProperty("Xmin", "r", "Xmin", py_name="Xmin"),
        DgsProperty("kxmin", "r", "kxmin", py_name="kxmin"),
        DgsProperty("Rmax", "r", "Rmax", py_name="Rmax"),
        DgsProperty("R1IN", "r", "R1IN", py_name="R1IN"),
        DgsProperty("krmax", "r", "krmax", py_name="krmax"),
        DgsProperty("Rmin", "r", "Rmin", py_name="Rmin"),
        DgsProperty("krmin", "r", "krmin", py_name="krmin"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("alpha", "r", "alpha", py_name="alpha"),
        DgsProperty("beta", "r", "beta", py_name="beta"),
        DgsProperty("Rtilt", "r", "Rtilt", py_name="Rtilt"),
        DgsProperty("krtilt", "r", "krtilt", py_name="krtilt"),
        DgsProperty("tP1", "r", "tP1", py_name="tP1"),
        DgsProperty("tP2", "r", "tP2", py_name="tP2"),
        DgsProperty("tW", "r", "tW", py_name="tW"),
        DgsProperty("tH", "r", "tH", py_name="tH"),
        DgsProperty("KX", "r", "KX", py_name="KX"),
        DgsProperty("KR", "r", "KR", py_name="KR"),
        DgsProperty("dR", "r", "dR", py_name="dR"),
        DgsProperty("dX", "r", "dX", py_name="dX"),
        DgsProperty("dZ", "r", "dZ", py_name="dZ"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize RelDispspoly fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.idir: int = 0
        self.iblockconf: int = 0
        self.ioos: int = 0
        self.ipoly: int = 0
        self.iooscrossnum: int = 0
        self.ioosintrip: int = 0
        self.nphases: int = 0
        self.Xmax: float = 0.0
        self.X1IN: float = 0.0
        self.Zmax: float = 0.0
        self.Xmin: float = 0.0
        self.kxmin: float = 0.0
        self.Rmax: float = 0.0
        self.R1IN: float = 0.0
        self.krmax: float = 0.0
        self.Rmin: float = 0.0
        self.krmin: float = 0.0
        self.phi: float = 0.0
        self.alpha: float = 0.0
        self.beta: float = 0.0
        self.Rtilt: float = 0.0
        self.krtilt: float = 0.0
        self.tP1: float = 0.0
        self.tP2: float = 0.0
        self.tW: float = 0.0
        self.tH: float = 0.0
        self.KX: float = 0.0
        self.KR: float = 0.0
        self.dR: float = 0.0
        self.dX: float = 0.0
        self.dZ: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None

class TypDispspoly(DGSElement):
    """PowerFactory TypDispspoly protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'rXmax', 'rX1IN', 'rZmax', 'rXmin', 'rkxmin', 'rRmax', 'rR1IN', 'rkrmax', 'rRmin', 'rkrmin', 'rphi', 'ralpha', 'rbeta', 'rRtilt', 'rkrtilt', 'rtP1', 'rtP2', 'rtW', 'rtH', 'rKX', 'rKR', 'rdR', 'rdX', 'rdZ', 'riooscrossnum', 'rnphases', 'iSchemeStatus', 'iphases', 'ichatp', 'iRmax', 'iXmin', 'iRmin', 'iRtilt', 'izallblockconf', 'iz1blockconf', 'iz2blockconf', 'ihzonesblockconf', 'ioosconf', 'ioosintripconf', 'ipolyconf', 'Ts', 'Tr', 'Kr', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "TypDispspoly"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("rXmax", "a:80", "rXmax", py_name="rXmax"),
        DgsProperty("rX1IN", "a:80", "rX1IN", py_name="rX1IN"),
        DgsProperty("rZmax", "a:80", "rZmax", py_name="rZmax"),
        DgsProperty("rXmin", "a:80", "rXmin", py_name="rXmin"),
        DgsProperty("rkxmin", "a:80", "rkxmin", py_name="rkxmin"),
        DgsProperty("rRmax", "a:80", "rRmax", py_name="rRmax"),
        DgsProperty("rR1IN", "a:80", "rR1IN", py_name="rR1IN"),
        DgsProperty("rkrmax", "a:80", "rkrmax", py_name="rkrmax"),
        DgsProperty("rRmin", "a:80", "rRmin", py_name="rRmin"),
        DgsProperty("rkrmin", "a:80", "rkrmin", py_name="rkrmin"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("ralpha", "a:80", "ralpha", py_name="ralpha"),
        DgsProperty("rbeta", "a:80", "rbeta", py_name="rbeta"),
        DgsProperty("rRtilt", "a:80", "rRtilt", py_name="rRtilt"),
        DgsProperty("rkrtilt", "a:80", "rkrtilt", py_name="rkrtilt"),
        DgsProperty("rtP1", "a:80", "rtP1", py_name="rtP1"),
        DgsProperty("rtP2", "a:80", "rtP2", py_name="rtP2"),
        DgsProperty("rtW", "a:80", "rtW", py_name="rtW"),
        DgsProperty("rtH", "a:80", "rtH", py_name="rtH"),
        DgsProperty("rKX", "a:80", "rKX", py_name="rKX"),
        DgsProperty("rKR", "a:80", "rKR", py_name="rKR"),
        DgsProperty("rdR", "a:80", "rdR", py_name="rdR"),
        DgsProperty("rdX", "a:80", "rdX", py_name="rdX"),
        DgsProperty("rdZ", "a:80", "rdZ", py_name="rdZ"),
        DgsProperty("riooscrossnum", "a:10", "riooscrossnum", py_name="riooscrossnum"),
        DgsProperty("rnphases", "a:10", "rnphases", py_name="rnphases"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iphases", "i", "iphases", py_name="iphases"),
        DgsProperty("ichatp", "i", "ichatp", py_name="ichatp"),
        DgsProperty("iRmax", "i", "iRmax", py_name="iRmax"),
        DgsProperty("iXmin", "i", "iXmin", py_name="iXmin"),
        DgsProperty("iRmin", "i", "iRmin", py_name="iRmin"),
        DgsProperty("iRtilt", "i", "iRtilt", py_name="iRtilt"),
        DgsProperty("izallblockconf", "i", "izallblockconf", py_name="izallblockconf"),
        DgsProperty("iz1blockconf", "i", "iz1blockconf", py_name="iz1blockconf"),
        DgsProperty("iz2blockconf", "i", "iz2blockconf", py_name="iz2blockconf"),
        DgsProperty("ihzonesblockconf", "i", "ihzonesblockconf", py_name="ihzonesblockconf"),
        DgsProperty("ioosconf", "i", "ioosconf", py_name="ioosconf"),
        DgsProperty("ioosintripconf", "i", "ioosintripconf", py_name="ioosintripconf"),
        DgsProperty("ipolyconf", "i", "ipolyconf", py_name="ipolyconf"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("Kr", "r", "Kr", py_name="Kr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize TypDispspoly fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.rXmax: str = ""
        self.rX1IN: str = ""
        self.rZmax: str = ""
        self.rXmin: str = ""
        self.rkxmin: str = ""
        self.rRmax: str = ""
        self.rR1IN: str = ""
        self.rkrmax: str = ""
        self.rRmin: str = ""
        self.rkrmin: str = ""
        self.rphi: str = ""
        self.ralpha: str = ""
        self.rbeta: str = ""
        self.rRtilt: str = ""
        self.rkrtilt: str = ""
        self.rtP1: str = ""
        self.rtP2: str = ""
        self.rtW: str = ""
        self.rtH: str = ""
        self.rKX: str = ""
        self.rKR: str = ""
        self.rdR: str = ""
        self.rdX: str = ""
        self.rdZ: str = ""
        self.riooscrossnum: str = ""
        self.rnphases: str = ""
        self.iSchemeStatus: int = 0
        self.iphases: int = 0
        self.ichatp: int = 0
        self.iRmax: int = 0
        self.iXmin: int = 0
        self.iRmin: int = 0
        self.iRtilt: int = 0
        self.izallblockconf: int = 0
        self.iz1blockconf: int = 0
        self.iz2blockconf: int = 0
        self.ihzonesblockconf: int = 0
        self.ioosconf: int = 0
        self.ioosintripconf: int = 0
        self.ipolyconf: int = 0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.Kr: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None

class RelFdetabb(DGSElement):
    """PowerFactory RelFdetabb protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'PhasePref', 'iSchemeStatus', 'outserv', 'ioverc', 'iimped', 'ivdepoverc', 'shape', 'GndFmode', 'PhSelMode', 'isysstar', 'iPhPhE', 'IPM', 'INM', 'IstartVDep', 'UPEVDep', 'UPPVDep', 'ARGLd', 'RLd', 'X1RvPP', 'X1FwPP', 'X1PP', 'RFPP', 'X1RvPE', 'X1FwPE', 'X0RvPE', 'X0FwPE', 'X0PE', 'RFPE', 'RFRvPP', 'RFRvPE', 'IMinOp', 'IMinOpPP', 'IMinOpPE', 'INReleasePE', 'INBlockPP', 'INmM', 'U0x3M', 'UPNm', 'UPPm', 'INXC', 'tPP', 'tPE', 'X1PE', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "RelFdetabb"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("PhasePref", "a:15", "PhasePref", py_name="PhasePref"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("ioverc", "i", "ioverc", py_name="ioverc"),
        DgsProperty("iimped", "i", "iimped", py_name="iimped"),
        DgsProperty("ivdepoverc", "i", "ivdepoverc", py_name="ivdepoverc"),
        DgsProperty("shape", "i", "shape", py_name="shape"),
        DgsProperty("GndFmode", "i", "GndFmode", py_name="GndFmode"),
        DgsProperty("PhSelMode", "i", "PhSelMode", py_name="PhSelMode"),
        DgsProperty("isysstar", "i", "isysstar", py_name="isysstar"),
        DgsProperty("iPhPhE", "i", "iPhPhE", py_name="iPhPhE"),
        DgsProperty("IPM", "r", "IPM", py_name="IPM"),
        DgsProperty("INM", "r", "INM", py_name="INM"),
        DgsProperty("IstartVDep", "r", "IstartVDep", py_name="IstartVDep"),
        DgsProperty("UPEVDep", "r", "UPEVDep", py_name="UPEVDep"),
        DgsProperty("UPPVDep", "r", "UPPVDep", py_name="UPPVDep"),
        DgsProperty("ARGLd", "r", "ARGLd", py_name="ARGLd"),
        DgsProperty("RLd", "r", "RLd", py_name="RLd"),
        DgsProperty("X1RvPP", "r", "X1RvPP", py_name="X1RvPP"),
        DgsProperty("X1FwPP", "r", "X1FwPP", py_name="X1FwPP"),
        DgsProperty("X1PP", "r", "X1PP", py_name="X1PP"),
        DgsProperty("RFPP", "r", "RFPP", py_name="RFPP"),
        DgsProperty("X1RvPE", "r", "X1RvPE", py_name="X1RvPE"),
        DgsProperty("X1FwPE", "r", "X1FwPE", py_name="X1FwPE"),
        DgsProperty("X0RvPE", "r", "X0RvPE", py_name="X0RvPE"),
        DgsProperty("X0FwPE", "r", "X0FwPE", py_name="X0FwPE"),
        DgsProperty("X0PE", "r", "X0PE", py_name="X0PE"),
        DgsProperty("RFPE", "r", "RFPE", py_name="RFPE"),
        DgsProperty("RFRvPP", "r", "RFRvPP", py_name="RFRvPP"),
        DgsProperty("RFRvPE", "r", "RFRvPE", py_name="RFRvPE"),
        DgsProperty("IMinOp", "r", "IMinOp", py_name="IMinOp"),
        DgsProperty("IMinOpPP", "r", "IMinOpPP", py_name="IMinOpPP"),
        DgsProperty("IMinOpPE", "r", "IMinOpPE", py_name="IMinOpPE"),
        DgsProperty("INReleasePE", "r", "INReleasePE", py_name="INReleasePE"),
        DgsProperty("INBlockPP", "r", "INBlockPP", py_name="INBlockPP"),
        DgsProperty("INmM", "r", "INmM", py_name="INmM"),
        DgsProperty("U0x3M", "r", "U0x3M", py_name="U0x3M"),
        DgsProperty("UPNm", "r", "UPNm", py_name="UPNm"),
        DgsProperty("UPPm", "r", "UPPm", py_name="UPPm"),
        DgsProperty("INXC", "r", "INXC", py_name="INXC"),
        DgsProperty("tPP", "r", "tPP", py_name="tPP"),
        DgsProperty("tPE", "r", "tPE", py_name="tPE"),
        DgsProperty("X1PE", "r", "X1PE", py_name="X1PE"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize RelFdetabb fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.PhasePref: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.ioverc: int = 0
        self.iimped: int = 0
        self.ivdepoverc: int = 0
        self.shape: int = 0
        self.GndFmode: int = 0
        self.PhSelMode: int = 0
        self.isysstar: int = 0
        self.iPhPhE: int = 0
        self.IPM: float = 0.0
        self.INM: float = 0.0
        self.IstartVDep: float = 0.0
        self.UPEVDep: float = 0.0
        self.UPPVDep: float = 0.0
        self.ARGLd: float = 0.0
        self.RLd: float = 0.0
        self.X1RvPP: float = 0.0
        self.X1FwPP: float = 0.0
        self.X1PP: float = 0.0
        self.RFPP: float = 0.0
        self.X1RvPE: float = 0.0
        self.X1FwPE: float = 0.0
        self.X0RvPE: float = 0.0
        self.X0FwPE: float = 0.0
        self.X0PE: float = 0.0
        self.RFPE: float = 0.0
        self.RFRvPP: float = 0.0
        self.RFRvPE: float = 0.0
        self.IMinOp: float = 0.0
        self.IMinOpPP: float = 0.0
        self.IMinOpPE: float = 0.0
        self.INReleasePE: float = 0.0
        self.INBlockPP: float = 0.0
        self.INmM: float = 0.0
        self.U0x3M: float = 0.0
        self.UPNm: float = 0.0
        self.UPPm: float = 0.0
        self.INXC: float = 0.0
        self.tPP: float = 0.0
        self.tPE: float = 0.0
        self.X1PE: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None

class TypFdetabb(DGSElement):
    """PowerFactory TypFdetabb protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'rIPM', 'rINM', 'rIstartVDep', 'rUPEVDep', 'rUPPVDep', 'rARGLd', 'rRLd', 'rX1RvPP', 'rX1FwPP', 'rX1PP', 'rRFPP', 'rX1RvPE', 'rX1FwPE', 'rX0RvPE', 'rX0FwPE', 'rX0PE', 'rRFPE', 'rRFRvPP', 'rRFRvPE', 'rIMinOp', 'rIMinOpPP', 'rIMinOpPE', 'rINReleasePE', 'rINBlockPP', 'rINmM', 'rU0x3M', 'rUPNm', 'rUPPm', 'rINXC', 'rtPP', 'rtPE', 'prodname', 'rX1PE', 'iSchemeStatus', 'model', 'KrI', 'KrIs', 'KrU', 'KrUs', 'KrRX', 'Ts', 'Tr', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "TypFdetabb"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("rIPM", "a:80", "rIPM", py_name="rIPM"),
        DgsProperty("rINM", "a:80", "rINM", py_name="rINM"),
        DgsProperty("rIstartVDep", "a:80", "rIstartVDep", py_name="rIstartVDep"),
        DgsProperty("rUPEVDep", "a:80", "rUPEVDep", py_name="rUPEVDep"),
        DgsProperty("rUPPVDep", "a:80", "rUPPVDep", py_name="rUPPVDep"),
        DgsProperty("rARGLd", "a:80", "rARGLd", py_name="rARGLd"),
        DgsProperty("rRLd", "a:80", "rRLd", py_name="rRLd"),
        DgsProperty("rX1RvPP", "a:80", "rX1RvPP", py_name="rX1RvPP"),
        DgsProperty("rX1FwPP", "a:80", "rX1FwPP", py_name="rX1FwPP"),
        DgsProperty("rX1PP", "a:80", "rX1PP", py_name="rX1PP"),
        DgsProperty("rRFPP", "a:80", "rRFPP", py_name="rRFPP"),
        DgsProperty("rX1RvPE", "a:80", "rX1RvPE", py_name="rX1RvPE"),
        DgsProperty("rX1FwPE", "a:80", "rX1FwPE", py_name="rX1FwPE"),
        DgsProperty("rX0RvPE", "a:80", "rX0RvPE", py_name="rX0RvPE"),
        DgsProperty("rX0FwPE", "a:80", "rX0FwPE", py_name="rX0FwPE"),
        DgsProperty("rX0PE", "a:80", "rX0PE", py_name="rX0PE"),
        DgsProperty("rRFPE", "a:80", "rRFPE", py_name="rRFPE"),
        DgsProperty("rRFRvPP", "a:80", "rRFRvPP", py_name="rRFRvPP"),
        DgsProperty("rRFRvPE", "a:80", "rRFRvPE", py_name="rRFRvPE"),
        DgsProperty("rIMinOp", "a:80", "rIMinOp", py_name="rIMinOp"),
        DgsProperty("rIMinOpPP", "a:80", "rIMinOpPP", py_name="rIMinOpPP"),
        DgsProperty("rIMinOpPE", "a:80", "rIMinOpPE", py_name="rIMinOpPE"),
        DgsProperty("rINReleasePE", "a:80", "rINReleasePE", py_name="rINReleasePE"),
        DgsProperty("rINBlockPP", "a:80", "rINBlockPP", py_name="rINBlockPP"),
        DgsProperty("rINmM", "a:80", "rINmM", py_name="rINmM"),
        DgsProperty("rU0x3M", "a:80", "rU0x3M", py_name="rU0x3M"),
        DgsProperty("rUPNm", "a:80", "rUPNm", py_name="rUPNm"),
        DgsProperty("rUPPm", "a:80", "rUPPm", py_name="rUPPm"),
        DgsProperty("rINXC", "a:80", "rINXC", py_name="rINXC"),
        DgsProperty("rtPP", "a:80", "rtPP", py_name="rtPP"),
        DgsProperty("rtPE", "a:80", "rtPE", py_name="rtPE"),
        DgsProperty("prodname", "a:20", "prodname", py_name="prodname"),
        DgsProperty("rX1PE", "a:80", "rX1PE", py_name="rX1PE"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("model", "i", "model", py_name="model"),
        DgsProperty("KrI", "r", "KrI", py_name="KrI"),
        DgsProperty("KrIs", "r", "KrIs", py_name="KrIs"),
        DgsProperty("KrU", "r", "KrU", py_name="KrU"),
        DgsProperty("KrUs", "r", "KrUs", py_name="KrUs"),
        DgsProperty("KrRX", "r", "KrRX", py_name="KrRX"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("Tr", "r", "Tr", py_name="Tr"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize TypFdetabb fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.rIPM: str = ""
        self.rINM: str = ""
        self.rIstartVDep: str = ""
        self.rUPEVDep: str = ""
        self.rUPPVDep: str = ""
        self.rARGLd: str = ""
        self.rRLd: str = ""
        self.rX1RvPP: str = ""
        self.rX1FwPP: str = ""
        self.rX1PP: str = ""
        self.rRFPP: str = ""
        self.rX1RvPE: str = ""
        self.rX1FwPE: str = ""
        self.rX0RvPE: str = ""
        self.rX0FwPE: str = ""
        self.rX0PE: str = ""
        self.rRFPE: str = ""
        self.rRFRvPP: str = ""
        self.rRFRvPE: str = ""
        self.rIMinOp: str = ""
        self.rIMinOpPP: str = ""
        self.rIMinOpPE: str = ""
        self.rINReleasePE: str = ""
        self.rINBlockPP: str = ""
        self.rINmM: str = ""
        self.rU0x3M: str = ""
        self.rUPNm: str = ""
        self.rUPPm: str = ""
        self.rINXC: str = ""
        self.rtPP: str = ""
        self.rtPE: str = ""
        self.prodname: str = ""
        self.rX1PE: str = ""
        self.iSchemeStatus: int = 0
        self.model: int = 0
        self.KrI: float = 0.0
        self.KrIs: float = 0.0
        self.KrU: float = 0.0
        self.KrUs: float = 0.0
        self.KrRX: float = 0.0
        self.Ts: float = 0.0
        self.Tr: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None

class RelSeldir(DGSElement):
    """PowerFactory RelSeldir protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'ORDER', 'DIR1', 'DIR2', 'DIR3', 'DIR4', 'DIR5', 'ELOP', 's51PTC', 's51NTC', 's51QTC', 'iSchemeStatus', 'outserv', 's3PVOLT', 'E32IV', 's50P32P', 's50GFP', 's50GRP', 'Z0F', 'Z0R', 'Z0', 'phi0', 's50LP', 'a0', 's50QF', 's50QR', 'Z2F', 'Z2R', 'Zm', 'phi', 'a2', 'k2', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id')
    element_type = "RelSeldir"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("ORDER", "a:15", "ORDER", py_name="ORDER"),
        DgsProperty("DIR1", "a:7", "DIR1", py_name="DIR1"),
        DgsProperty("DIR2", "a:7", "DIR2", py_name="DIR2"),
        DgsProperty("DIR3", "a:7", "DIR3", py_name="DIR3"),
        DgsProperty("DIR4", "a:7", "DIR4", py_name="DIR4"),
        DgsProperty("DIR5", "a:7", "DIR5", py_name="DIR5"),
        DgsProperty("ELOP", "a:2", "ELOP", py_name="ELOP"),
        DgsProperty("s51PTC", "a:4", "s51PTC", py_name="s51PTC"),
        DgsProperty("s51NTC", "a:4", "s51NTC", py_name="s51NTC"),
        DgsProperty("s51QTC", "a:4", "s51QTC", py_name="s51QTC"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("s3PVOLT", "i", "s3PVOLT", py_name="s3PVOLT"),
        DgsProperty("E32IV", "i", "E32IV", py_name="E32IV"),
        DgsProperty("s50P32P", "r", "s50P32P", py_name="s50P32P"),
        DgsProperty("s50GFP", "r", "s50GFP", py_name="s50GFP"),
        DgsProperty("s50GRP", "r", "s50GRP", py_name="s50GRP"),
        DgsProperty("Z0F", "r", "Z0F", py_name="Z0F"),
        DgsProperty("Z0R", "r", "Z0R", py_name="Z0R"),
        DgsProperty("Z0", "r", "Z0", py_name="Z0"),
        DgsProperty("phi0", "r", "phi0", py_name="phi0"),
        DgsProperty("s50LP", "r", "s50LP", py_name="s50LP"),
        DgsProperty("a0", "r", "a0", py_name="a0"),
        DgsProperty("s50QF", "r", "s50QF", py_name="s50QF"),
        DgsProperty("s50QR", "r", "s50QR", py_name="s50QR"),
        DgsProperty("Z2F", "r", "Z2F", py_name="Z2F"),
        DgsProperty("Z2R", "r", "Z2R", py_name="Z2R"),
        DgsProperty("Zm", "r", "Zm", py_name="Zm"),
        DgsProperty("phi", "r", "phi", py_name="phi"),
        DgsProperty("a2", "r", "a2", py_name="a2"),
        DgsProperty("k2", "r", "k2", py_name="k2"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize RelSeldir fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.ORDER: str = ""
        self.DIR1: str = ""
        self.DIR2: str = ""
        self.DIR3: str = ""
        self.DIR4: str = ""
        self.DIR5: str = ""
        self.ELOP: str = ""
        self.s51PTC: str = ""
        self.s51NTC: str = ""
        self.s51QTC: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.s3PVOLT: int = 0
        self.E32IV: int = 0
        self.s50P32P: float = 0.0
        self.s50GFP: float = 0.0
        self.s50GRP: float = 0.0
        self.Z0F: float = 0.0
        self.Z0R: float = 0.0
        self.Z0: float = 0.0
        self.phi0: float = 0.0
        self.s50LP: float = 0.0
        self.a0: float = 0.0
        self.s50QF: float = 0.0
        self.s50QR: float = 0.0
        self.Z2F: float = 0.0
        self.Z2R: float = 0.0
        self.Zm: float = 0.0
        self.phi: float = 0.0
        self.a2: float = 0.0
        self.k2: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None

class TypSeldir(DGSElement):
    """PowerFactory TypSeldir protection settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'relaymodel', 'dir1pos', 'dir2pos', 'dir3pos', 'dir4pos', 'dir5pos', 'rs50P32P', 'rs50GFP', 'rs50GRP', 'rZ0F', 'rZ0R', 'rZ0', 'rphi0', 'rs50LP', 'ra0', 'rs50QF', 'rs50QR', 'rZ2F', 'rZ2R', 'rZm', 'rphi', 'ra2', 'rk2', 'iSchemeStatus', 'Ts', 'gnrl_modif', 'fold_id', 'root_id')
    element_type = "TypSeldir"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("relaymodel", "a:20", "relaymodel", py_name="relaymodel"),
        DgsProperty("dir1pos", "a:20", "dir1pos", py_name="dir1pos"),
        DgsProperty("dir2pos", "a:20", "dir2pos", py_name="dir2pos"),
        DgsProperty("dir3pos", "a:20", "dir3pos", py_name="dir3pos"),
        DgsProperty("dir4pos", "a:20", "dir4pos", py_name="dir4pos"),
        DgsProperty("dir5pos", "a:20", "dir5pos", py_name="dir5pos"),
        DgsProperty("rs50P32P", "a:80", "rs50P32P", py_name="rs50P32P"),
        DgsProperty("rs50GFP", "a:80", "rs50GFP", py_name="rs50GFP"),
        DgsProperty("rs50GRP", "a:80", "rs50GRP", py_name="rs50GRP"),
        DgsProperty("rZ0F", "a:80", "rZ0F", py_name="rZ0F"),
        DgsProperty("rZ0R", "a:80", "rZ0R", py_name="rZ0R"),
        DgsProperty("rZ0", "a:80", "rZ0", py_name="rZ0"),
        DgsProperty("rphi0", "a:80", "rphi0", py_name="rphi0"),
        DgsProperty("rs50LP", "a:80", "rs50LP", py_name="rs50LP"),
        DgsProperty("ra0", "a:80", "ra0", py_name="ra0"),
        DgsProperty("rs50QF", "a:80", "rs50QF", py_name="rs50QF"),
        DgsProperty("rs50QR", "a:80", "rs50QR", py_name="rs50QR"),
        DgsProperty("rZ2F", "a:80", "rZ2F", py_name="rZ2F"),
        DgsProperty("rZ2R", "a:80", "rZ2R", py_name="rZ2R"),
        DgsProperty("rZm", "a:80", "rZm", py_name="rZm"),
        DgsProperty("rphi", "a:80", "rphi", py_name="rphi"),
        DgsProperty("ra2", "a:80", "ra2", py_name="ra2"),
        DgsProperty("rk2", "a:80", "rk2", py_name="rk2"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("Ts", "r", "Ts", py_name="Ts"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
    ]

    def __init__(self) -> None:
        """Initialize TypSeldir fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.relaymodel: str = ""
        self.dir1pos: str = ""
        self.dir2pos: str = ""
        self.dir3pos: str = ""
        self.dir4pos: str = ""
        self.dir5pos: str = ""
        self.rs50P32P: str = ""
        self.rs50GFP: str = ""
        self.rs50GRP: str = ""
        self.rZ0F: str = ""
        self.rZ0R: str = ""
        self.rZ0: str = ""
        self.rphi0: str = ""
        self.rs50LP: str = ""
        self.ra0: str = ""
        self.rs50QF: str = ""
        self.rs50QR: str = ""
        self.rZ2F: str = ""
        self.rZ2R: str = ""
        self.rZm: str = ""
        self.rphi: str = ""
        self.ra2: str = ""
        self.rk2: str = ""
        self.iSchemeStatus: int = 0
        self.Ts: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None


class RelRecl(DGSElement):
    """PowerFactory recloser element and its logic settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'iSchemeStatus', 'outserv', 'reclnotactive', 'grtripblock', 'SEFtripblock', 'TCC1op', 'oplockout', 'seqaccessory', 'maxseqcpsno', 'groundtripprec', 'SEFtriptolock', 'fasttripdisabl', 'fasttripdislock', 'hctrip1enable', 'hctrip2enable', 'hctrip3enable', 'hctrip4enable', 'hctrip5enable', 'hcl1active', 'hcl2active', 'hcl3active', 'hcl4active', 'clenable', 'cltripstolockout', 'operationmode', 'starttimeframe', 'resettime', 'recltime1', 'recltime11ph', 'recltime2', 'recltime3', 'recltime4', 'recltime5', 'closingcomtime', 'clactivationt', 'clrecloseinterval', 'gnrl_modif', 'fold_id', 'root_id', 'typ_id', 'ilogic')
    element_type = "RelRecl"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("outserv", "i", "outserv", py_name="outserv"),
        DgsProperty("reclnotactive", "i", "reclnotactive", py_name="reclnotactive"),
        DgsProperty("grtripblock", "i", "grtripblock", py_name="grtripblock"),
        DgsProperty("SEFtripblock", "i", "SEFtripblock", py_name="SEFtripblock"),
        DgsProperty("TCC1op", "i", "TCC1op", py_name="TCC1op"),
        DgsProperty("oplockout", "i", "oplockout", py_name="oplockout"),
        DgsProperty("seqaccessory", "i", "seqaccessory", py_name="seqaccessory"),
        DgsProperty("maxseqcpsno", "i", "maxseqcpsno", py_name="maxseqcpsno"),
        DgsProperty("groundtripprec", "i", "groundtripprec", py_name="groundtripprec"),
        DgsProperty("SEFtriptolock", "i", "SEFtriptolock", py_name="SEFtriptolock"),
        DgsProperty("fasttripdisabl", "i", "fasttripdisabl", py_name="fasttripdisabl"),
        DgsProperty("fasttripdislock", "i", "fasttripdislock", py_name="fasttripdislock"),
        DgsProperty("hctrip1enable", "i", "hctrip1enable", py_name="hctrip1enable"),
        DgsProperty("hctrip2enable", "i", "hctrip2enable", py_name="hctrip2enable"),
        DgsProperty("hctrip3enable", "i", "hctrip3enable", py_name="hctrip3enable"),
        DgsProperty("hctrip4enable", "i", "hctrip4enable", py_name="hctrip4enable"),
        DgsProperty("hctrip5enable", "i", "hctrip5enable", py_name="hctrip5enable"),
        DgsProperty("hcl1active", "i", "hcl1active", py_name="hcl1active"),
        DgsProperty("hcl2active", "i", "hcl2active", py_name="hcl2active"),
        DgsProperty("hcl3active", "i", "hcl3active", py_name="hcl3active"),
        DgsProperty("hcl4active", "i", "hcl4active", py_name="hcl4active"),
        DgsProperty("clenable", "i", "clenable", py_name="clenable"),
        DgsProperty("cltripstolockout", "i", "cltripstolockout", py_name="cltripstolockout"),
        DgsProperty("operationmode", "i", "operationmode", py_name="operationmode"),
        DgsProperty("starttimeframe", "i", "starttimeframe", py_name="starttimeframe"),
        DgsProperty("resettime", "r", "resettime", py_name="resettime"),
        DgsProperty("recltime1", "r", "recltime1", py_name="recltime1"),
        DgsProperty("recltime11ph", "r", "recltime11ph", py_name="recltime11ph"),
        DgsProperty("recltime2", "r", "recltime2", py_name="recltime2"),
        DgsProperty("recltime3", "r", "recltime3", py_name="recltime3"),
        DgsProperty("recltime4", "r", "recltime4", py_name="recltime4"),
        DgsProperty("recltime5", "r", "recltime5", py_name="recltime5"),
        DgsProperty("closingcomtime", "r", "closingcomtime", py_name="closingcomtime"),
        DgsProperty("clactivationt", "r", "clactivationt", py_name="clactivationt"),
        DgsProperty("clrecloseinterval", "r", "clrecloseinterval", py_name="clrecloseinterval"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("typ_id", "p", "typ_id", py_name="typ_id"),
    ]

    def __init__(self) -> None:
        """Initialize the RelRecl settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.iSchemeStatus: int = 0
        self.outserv: int = 0
        self.reclnotactive: int = 0
        self.grtripblock: int = 0
        self.SEFtripblock: int = 0
        self.TCC1op: int = 0
        self.oplockout: int = 0
        self.seqaccessory: int = 0
        self.maxseqcpsno: int = 0
        self.groundtripprec: int = 0
        self.SEFtriptolock: int = 0
        self.fasttripdisabl: int = 0
        self.fasttripdislock: int = 0
        self.hctrip1enable: int = 0
        self.hctrip2enable: int = 0
        self.hctrip3enable: int = 0
        self.hctrip4enable: int = 0
        self.hctrip5enable: int = 0
        self.hcl1active: int = 0
        self.hcl2active: int = 0
        self.hcl3active: int = 0
        self.hcl4active: int = 0
        self.clenable: int = 0
        self.cltripstolockout: int = 0
        self.operationmode: int = 0
        self.starttimeframe: int = 0
        self.resettime: float = 0.0
        self.recltime1: float = 0.0
        self.recltime11ph: float = 0.0
        self.recltime2: float = 0.0
        self.recltime3: float = 0.0
        self.recltime4: float = 0.0
        self.recltime5: float = 0.0
        self.closingcomtime: float = 0.0
        self.clactivationt: float = 0.0
        self.clrecloseinterval: float = 0.0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.typ_id: str | None = None
        self.ilogic: List[List[float | None]] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> RelRecl:
        """Parse the logic matrix and associated text.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed recloser.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: RelRecl = super().parse_line(line, header_map)
        rows: int = _parse_dgs_size(_dgs_get(parts, header_map, "ilogic:SIZEROW"))
        columns: int = _parse_dgs_size(_dgs_get(parts, header_map, "ilogic:SIZECOL"))
        if rows <= len(header_map) and columns <= len(header_map):
            obj.ilogic = _parse_dgs_real_matrix(parts, header_map, "ilogic")
        else:
            pass
        return obj

class TypRecl(DGSElement):
    """PowerFactory recloser type and its logic settings."""

    __slots__ = ('ID', 'loc_name', 'chr_name', 'for_name', 'dat_src', 'gnrl_modby', 'atype', 'rTCC1op', 'roplockout', 'rresettime', 'rrecltime1', 'rrecltime11ph', 'rrecltime2', 'rrecltime3', 'rrecltime4', 'rrecltime5', 'rclosingcomtime', 'rmaxseqcpsno', 'rSEFtriptolock', 'rfasttripdislock', 'rclactivationt', 'rcltripstolockout', 'rclrecloseinterval', 'iSchemeStatus', 'groundlogic', 'rresettimeunit', 'rrecltime1unit', 'rrecltime11phunit', 'rrecltime2unit', 'rrecltime3unit', 'rrecltime4unit', 'rrecltime5unit', 'rclosingcomtimeunit', 'rclactivationtunit', 'rclrecloseintervalunit', 'gnrl_modif', 'fold_id', 'root_id', 'prefblock', 'ilogicpos', 'blockid')
    element_type = "TypRecl"
    properties_list = [
        DgsProperty("ID", "a:40", "ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("atype", "a:20", "atype", py_name="atype"),
        DgsProperty("rTCC1op", "a:15", "rTCC1op", py_name="rTCC1op"),
        DgsProperty("roplockout", "a:15", "roplockout", py_name="roplockout"),
        DgsProperty("rresettime", "a:15", "rresettime", py_name="rresettime"),
        DgsProperty("rrecltime1", "a:15", "rrecltime1", py_name="rrecltime1"),
        DgsProperty("rrecltime11ph", "a:15", "rrecltime11ph", py_name="rrecltime11ph"),
        DgsProperty("rrecltime2", "a:15", "rrecltime2", py_name="rrecltime2"),
        DgsProperty("rrecltime3", "a:15", "rrecltime3", py_name="rrecltime3"),
        DgsProperty("rrecltime4", "a:15", "rrecltime4", py_name="rrecltime4"),
        DgsProperty("rrecltime5", "a:15", "rrecltime5", py_name="rrecltime5"),
        DgsProperty("rclosingcomtime", "a:15", "rclosingcomtime", py_name="rclosingcomtime"),
        DgsProperty("rmaxseqcpsno", "a:15", "rmaxseqcpsno", py_name="rmaxseqcpsno"),
        DgsProperty("rSEFtriptolock", "a:15", "rSEFtriptolock", py_name="rSEFtriptolock"),
        DgsProperty("rfasttripdislock", "a:15", "rfasttripdislock", py_name="rfasttripdislock"),
        DgsProperty("rclactivationt", "a:15", "rclactivationt", py_name="rclactivationt"),
        DgsProperty("rcltripstolockout", "a:15", "rcltripstolockout", py_name="rcltripstolockout"),
        DgsProperty("rclrecloseinterval", "a:15", "rclrecloseinterval", py_name="rclrecloseinterval"),
        DgsProperty("iSchemeStatus", "i", "iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("groundlogic", "i", "groundlogic", py_name="groundlogic"),
        DgsProperty("rresettimeunit", "i", "rresettimeunit", py_name="rresettimeunit"),
        DgsProperty("rrecltime1unit", "i", "rrecltime1unit", py_name="rrecltime1unit"),
        DgsProperty("rrecltime11phunit", "i", "rrecltime11phunit", py_name="rrecltime11phunit"),
        DgsProperty("rrecltime2unit", "i", "rrecltime2unit", py_name="rrecltime2unit"),
        DgsProperty("rrecltime3unit", "i", "rrecltime3unit", py_name="rrecltime3unit"),
        DgsProperty("rrecltime4unit", "i", "rrecltime4unit", py_name="rrecltime4unit"),
        DgsProperty("rrecltime5unit", "i", "rrecltime5unit", py_name="rrecltime5unit"),
        DgsProperty("rclosingcomtimeunit", "i", "rclosingcomtimeunit", py_name="rclosingcomtimeunit"),
        DgsProperty("rclactivationtunit", "i", "rclactivationtunit", py_name="rclactivationtunit"),
        DgsProperty("rclrecloseintervalunit", "i", "rclrecloseintervalunit", py_name="rclrecloseintervalunit"),
        DgsProperty("gnrl_modif", "i", "gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("fold_id", "p", "fold_id", py_name="fold_id"),
        DgsProperty("root_id", "p", "root_id", py_name="root_id"),
        DgsProperty("prefblock", "p", "prefblock", py_name="prefblock"),
    ]

    def __init__(self) -> None:
        """Initialize the TypRecl settings.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.atype: str = ""
        self.rTCC1op: str = ""
        self.roplockout: str = ""
        self.rresettime: str = ""
        self.rrecltime1: str = ""
        self.rrecltime11ph: str = ""
        self.rrecltime2: str = ""
        self.rrecltime3: str = ""
        self.rrecltime4: str = ""
        self.rrecltime5: str = ""
        self.rclosingcomtime: str = ""
        self.rmaxseqcpsno: str = ""
        self.rSEFtriptolock: str = ""
        self.rfasttripdislock: str = ""
        self.rclactivationt: str = ""
        self.rcltripstolockout: str = ""
        self.rclrecloseinterval: str = ""
        self.iSchemeStatus: int = 0
        self.groundlogic: int = 0
        self.rresettimeunit: int = 0
        self.rrecltime1unit: int = 0
        self.rrecltime11phunit: int = 0
        self.rrecltime2unit: int = 0
        self.rrecltime3unit: int = 0
        self.rrecltime4unit: int = 0
        self.rrecltime5unit: int = 0
        self.rclosingcomtimeunit: int = 0
        self.rclactivationtunit: int = 0
        self.rclrecloseintervalunit: int = 0
        self.gnrl_modif: int = 0
        self.fold_id: str | None = None
        self.root_id: str | None = None
        self.prefblock: str | None = None
        self.ilogicpos: List[List[float | None]] = list()
        self.blockid: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypRecl:
        """Parse the logic matrix and associated text.

        :param line: DGS record.
        :param header_map: Column names and their indices.
        :return: Parsed recloser.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypRecl = super().parse_line(line, header_map)
        rows: int = _parse_dgs_size(_dgs_get(parts, header_map, "ilogicpos:SIZEROW"))
        columns: int = _parse_dgs_size(_dgs_get(parts, header_map, "ilogicpos:SIZECOL"))
        if rows <= len(header_map) and columns <= len(header_map):
            obj.ilogicpos = _parse_dgs_real_matrix(parts, header_map, "ilogicpos")
        else:
            pass
        blockid: str | None = _parse_dgs_string_vector(parts, header_map, "blockid")
        if blockid is not None:
            obj.blockid = blockid
        else:
            pass
        return obj


class RelFrq(DGSElement):
    """PowerFactory frequency protection element."""

    __slots__ = ("root_id", "ID", "loc_name", "fold_id", "chr_name", "for_name", "outserv", "typ_id",
                 "Fset", "dFset", "Tdel", "Ksample")
    element_type = "RelFrq"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("outserv", "i", "Out of service", py_name="outserv"),
        DgsProperty("typ_id", "p", "Protection type", py_name="typ_id"),
        DgsProperty("Fset", "r", "Frequency setting", py_name="Fset"),
        DgsProperty("dFset", "r", "Frequency change setting", py_name="dFset"),
        DgsProperty("Tdel", "r", "Time delay", py_name="Tdel"),
        DgsProperty("Ksample", "r", "Sampling setting", py_name="Ksample"),
    ]

    def __init__(self) -> None:
        """Initialize the frequency protection fields.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.outserv: int = 0
        self.typ_id: str = ""
        self.Fset: float = 0.0
        self.dFset: float = 0.0
        self.Tdel: float = 0.0
        self.Ksample: float = 0.0


class TypFrq(DGSElement):
    """PowerFactory frequency protection type."""

    __slots__ = ("ID", "loc_name", "fold_id", "chr_name", "for_name", "rFset", "rdFset", "rKsample",
                 "rTdel", "itype", "triggertype", "ireset", "iunitt", "iunitf", "iunitdf", "iNegatedfdt", "Tres")
    element_type = "TypFrq"
    properties_list = [
        DgsProperty("ID", "a:40", "Object ID", py_name="ID"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Description", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "Foreign name", py_name="for_name"),
        DgsProperty("rFset", "a:80", "Frequency setting expression", py_name="rFset"),
        DgsProperty("rdFset", "a:80", "Frequency change setting expression", py_name="rdFset"),
        DgsProperty("rKsample", "a:80", "Sampling setting expression", py_name="rKsample"),
        DgsProperty("rTdel", "a:80", "Time delay expression", py_name="rTdel"),
        DgsProperty("itype", "i", "Protection type", py_name="itype"),
        DgsProperty("triggertype", "i", "Trigger type", py_name="triggertype"),
        DgsProperty("ireset", "i", "Reset option", py_name="ireset"),
        DgsProperty("iunitt", "i", "Time unit option", py_name="iunitt"),
        DgsProperty("iunitf", "i", "Frequency unit option", py_name="iunitf"),
        DgsProperty("iunitdf", "i", "Frequency change unit option", py_name="iunitdf"),
        DgsProperty("iNegatedfdt", "i", "Frequency derivative option", py_name="iNegatedfdt"),
        DgsProperty("Tres", "r", "Reset time", py_name="Tres"),
    ]

    def __init__(self) -> None:
        """Initialize the frequency protection type fields.

        :return: None.
        """
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.rFset: str = ""
        self.rdFset: str = ""
        self.rKsample: str = ""
        self.rTdel: str = ""
        self.itype: int = 0
        self.triggertype: int = 0
        self.ireset: int = 0
        self.iunitt: int = 0
        self.iunitf: int = 0
        self.iunitdf: int = 0
        self.iNegatedfdt: int = 0
        self.Tres: float = 0.0


class RelFuse(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "typ_id",
        "chr_name",
        "aUsage",
        "nphase",
        "on_off",
        "outserv",
    )
    element_type = 'RelFuse'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('typ_id', 'p', 'DGS field typ_id (p)', py_name='typ_id'),
        DgsProperty('chr_name', 'a', 'DGS field chr_name (a)', py_name='chr_name'),
        DgsProperty('aUsage', 'a', 'DGS field aUsage (a)', py_name='aUsage'),
        DgsProperty('nphase', 'i', 'DGS field nphase (i)', py_name='nphase'),
        DgsProperty('on_off', 'i', 'DGS field on_off (i)', py_name='on_off'),
        DgsProperty('outserv', 'i', 'DGS field outserv (i)', py_name='outserv'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.typ_id: str = ""
        self.chr_name: str = ""
        self.aUsage: str = ""
        self.nphase: int = 3
        self.on_off: int = 0
        self.outserv: int = 0


class StaCubic(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "chr_name",
        "obj_bus",
        "obj_id",
        "for_name",
        "it2p1",
        "it2p2",
        "it2p3",
        "cPhInfo",
    )
    element_type = 'StaCubic'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('obj_bus', 'i', 'Bus Terminal Index within the Connected Device', py_name='obj_bus'),
        DgsProperty('obj_id', 'p', 'Connected PowerFactory Object', py_name='obj_id'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('it2p1', 'i', 'Phase-to-Phase Connection Flag 1', py_name='it2p1'),
        DgsProperty('it2p2', 'i', 'Phase-to-Phase Connection Flag 2', py_name='it2p2'),
        DgsProperty('it2p3', 'i', 'Phase-to-Phase Connection Flag 3', py_name='it2p3'),
        DgsProperty('cPhInfo', 'a', 'Connected phases information', py_name='cPhInfo'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.obj_bus: int = 0
        self.obj_id: str = ""
        self.for_name: str = ""
        self.it2p1: int = 0
        self.it2p2: int = 0
        self.it2p3: int = 0
        self.cPhInfo: str = ""


class StaSwitch(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "on_off",
        "typ_id",
        "iUse",
        "for_name",
        "aUsage",
    )
    element_type = 'StaSwitch'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('on_off', 'i', 'Switch Position: Open:Closed', py_name='on_off'),
        DgsProperty('typ_id', 'p', 'Type in TypSwitch', py_name='typ_id'),
        DgsProperty('iUse', 'i', 'Switch Use Code', py_name='iUse'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('aUsage', 'a', 'Switch Usage String', py_name='aUsage'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.on_off: int = 0
        self.typ_id: str = ""
        self.iUse: int = 0
        self.for_name: str = ""
        self.aUsage: str = ""


class StaCt(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "chr_name",
        "ptapset",
        "stapset",
        "outserv",
        "typ_id",
    )
    element_type = 'StaCt'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the current transformer', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the current transformer', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the current transformer', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Cubicle or parent object containing the current transformer', py_name='fold_id'),
        DgsProperty('chr_name', 'a:40', 'Short display name of the current transformer', py_name='chr_name'),
        DgsProperty('ptapset', 'r', 'Selected primary tap ratio multiplier', py_name='ptapset'),
        DgsProperty('stapset', 'r', 'Selected secondary tap ratio multiplier', py_name='stapset'),
        DgsProperty('outserv', 'i', 'Out-of-service flag of the current transformer', py_name='outserv'),
        DgsProperty('typ_id', 'p', 'Referenced current transformer type', py_name='typ_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.ptapset: float = 0.0
        self.stapset: float = 0.0
        self.outserv: int = 0
        self.typ_id: str = ""


# Dynamic contract: retain only the voltage reference and signal required to
# resolve the PLL; neither value is inferred from the dynamic block.
class StaVmea(DGSElement):
    """Represent one native voltage-measurement object.

    The row remains a signal source owned by its DGS composite. It is not
    materialized as a second network device.
    """

    __slots__ = ("root_id",
        "ID", "OP", "loc_name", "fold_id", "chr_name", "pbusbar",
        "pbusbar2", "outserv", "i_mode", "iOutput", "iUdcOutput",
        "iFreq", "freqOutput", "nominalFreq", "meatech", "nphase",
        "it2p", "it2p2", "samplingFreq", "samplesPerPeriod",
        "samplesPerWindow", "windowLength", "rateLim", "clockPeriod",
    )

    element_type = "StaVmea"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("FID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Owning object", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Short display name", py_name="chr_name"),
        DgsProperty("pbusbar", "p", "Primary measured terminal", py_name="pbusbar"),
        DgsProperty("pbusbar2", "p", "Secondary measured terminal", py_name="pbusbar2"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("i_mode", "i", "Voltage measurement mode", py_name="i_mode"),
        DgsProperty("iOutput", "i", "Voltage output selector", py_name="iOutput"),
        DgsProperty("iUdcOutput", "i", "DC-voltage output selector", py_name="iUdcOutput"),
        DgsProperty("iFreq", "i", "Frequency measurement enable", py_name="iFreq"),
        DgsProperty("freqOutput", "i", "Frequency output selector", py_name="freqOutput"),
        DgsProperty("nominalFreq", "r", "Nominal frequency", py_name="nominalFreq"),
        DgsProperty("meatech", "i", "Measurement technology", py_name="meatech"),
        DgsProperty("nphase", "i", "Number of measured phases", py_name="nphase"),
        DgsProperty("it2p", "i", "First phase selector", py_name="it2p"),
        DgsProperty("it2p2", "i", "Second phase selector", py_name="it2p2"),
        DgsProperty("samplingFreq", "r", "Sampling frequency", py_name="samplingFreq"),
        DgsProperty("samplesPerPeriod", "i", "Samples per period", py_name="samplesPerPeriod"),
        DgsProperty("samplesPerWindow", "i", "Samples per window", py_name="samplesPerWindow"),
        DgsProperty("windowLength", "r", "Window length", py_name="windowLength"),
        DgsProperty("rateLim", "r", "Output rate limit", py_name="rateLim"),
        DgsProperty("clockPeriod", "r", "Measurement clock period", py_name="clockPeriod"),
    ]

    def __init__(self) -> None:
        """Initialize one empty typed voltage-measurement row.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.pbusbar: str = ""
        self.pbusbar2: str = ""
        self.outserv: int = 0
        self.i_mode: int = 0
        self.iOutput: int = 0
        self.iUdcOutput: int = 0
        self.iFreq: int = 0
        self.freqOutput: int = 0
        self.nominalFreq: float = 0.0
        self.meatech: int = 0
        self.nphase: int = 0
        self.it2p: int = 0
        self.it2p2: int = 0
        self.samplingFreq: float = 0.0
        self.samplesPerPeriod: int = 0
        self.samplesPerWindow: int = 0
        self.windowLength: float = 0.0
        self.rateLim: float = 0.0
        self.clockPeriod: float = 0.0


# Dynamic contract: retain only the current reference and signal required to
# bind the measurement; neither value is inferred from the final equipment.
class StaImea(DGSElement):
    """Represent one native current-measurement object."""

    __slots__ = ("root_id",
        "ID", "OP", "loc_name", "fold_id", "chr_name", "pcubic",
        "outserv", "i_mode", "iOutput", "Inom", "nominalFreq",
        "nphase", "it2p", "samplingFreq", "samplesPerPeriod",
        "samplesPerWindow", "windowLength", "rateLim", "clockPeriod",
    )

    element_type = "StaImea"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("FID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Owning object", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Short display name", py_name="chr_name"),
        DgsProperty("pcubic", "p", "Measured cubicle", py_name="pcubic"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("i_mode", "i", "Current measurement mode", py_name="i_mode"),
        DgsProperty("iOutput", "i", "Current output selector", py_name="iOutput"),
        DgsProperty("Inom", "r", "Nominal measured current", py_name="Inom"),
        DgsProperty("nominalFreq", "r", "Nominal frequency", py_name="nominalFreq"),
        DgsProperty("nphase", "i", "Number of measured phases", py_name="nphase"),
        DgsProperty("it2p", "i", "Phase selector", py_name="it2p"),
        DgsProperty("samplingFreq", "r", "Sampling frequency", py_name="samplingFreq"),
        DgsProperty("samplesPerPeriod", "i", "Samples per period", py_name="samplesPerPeriod"),
        DgsProperty("samplesPerWindow", "i", "Samples per window", py_name="samplesPerWindow"),
        DgsProperty("windowLength", "r", "Window length", py_name="windowLength"),
        DgsProperty("rateLim", "r", "Output rate limit", py_name="rateLim"),
        DgsProperty("clockPeriod", "r", "Measurement clock period", py_name="clockPeriod"),
    ]

    def __init__(self) -> None:
        """Initialize one empty typed current-measurement row.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.pcubic: str = ""
        self.outserv: int = 0
        self.i_mode: int = 0
        self.iOutput: int = 0
        self.Inom: float = 0.0
        self.nominalFreq: float = 0.0
        self.nphase: int = 0
        self.it2p: int = 0
        self.samplingFreq: float = 0.0
        self.samplesPerPeriod: int = 0
        self.samplesPerWindow: int = 0
        self.windowLength: float = 0.0
        self.rateLim: float = 0.0
        self.clockPeriod: float = 0.0


# Dynamic contract: retain only the P/Q references and signals required to
# bind the control; they are not inferred from setpoints or solved m:* values.
class StaPqmea(DGSElement):
    """Represent one native active/reactive-power measurement object."""

    __slots__ = ("root_id",
        "ID", "OP", "loc_name", "fold_id", "chr_name", "pcubic",
        "outserv", "i_mode", "i_orient", "Snom", "nominalFreq",
        "nphase", "it2p", "samplingFreq", "samplesPerPeriod",
        "samplesPerWindow", "windowLength", "rateLim", "clockPeriod",
    )

    element_type = "StaPqmea"
    properties_list = [
        DgsProperty("root_id", "p", "Source object", py_name="root_id", optional=True),
        DgsProperty("FID", "a:40", "Unique identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "Name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Owning object", py_name="fold_id"),
        DgsProperty("chr_name", "a:40", "Short display name", py_name="chr_name"),
        DgsProperty("pcubic", "p", "Measured cubicle", py_name="pcubic"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("i_mode", "i", "Power measurement mode", py_name="i_mode"),
        DgsProperty("i_orient", "i", "Measured-power orientation", py_name="i_orient"),
        DgsProperty("Snom", "r", "Nominal apparent power", py_name="Snom"),
        DgsProperty("nominalFreq", "r", "Nominal frequency", py_name="nominalFreq"),
        DgsProperty("nphase", "i", "Number of measured phases", py_name="nphase"),
        DgsProperty("it2p", "i", "Phase selector", py_name="it2p"),
        DgsProperty("samplingFreq", "r", "Sampling frequency", py_name="samplingFreq"),
        DgsProperty("samplesPerPeriod", "i", "Samples per period", py_name="samplesPerPeriod"),
        DgsProperty("samplesPerWindow", "i", "Samples per window", py_name="samplesPerWindow"),
        DgsProperty("windowLength", "r", "Window length", py_name="windowLength"),
        DgsProperty("rateLim", "r", "Output rate limit", py_name="rateLim"),
        DgsProperty("clockPeriod", "r", "Measurement clock period", py_name="clockPeriod"),
    ]

    def __init__(self) -> None:
        """Initialize one empty typed power-measurement row.

        :return: None.
        """
        self.root_id: str | None = None
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.pcubic: str = ""
        self.outserv: int = 0
        self.i_mode: int = 0
        self.i_orient: int = 0
        self.Snom: float = 0.0
        self.nominalFreq: float = 0.0
        self.nphase: int = 0
        self.it2p: int = 0
        self.samplingFreq: float = 0.0
        self.samplesPerPeriod: int = 0
        self.samplesPerWindow: int = 0
        self.windowLength: float = 0.0
        self.rateLim: float = 0.0
        self.clockPeriod: float = 0.0


# Dynamic contract: represent the minimal native PLL row; its FID and
# connections are not inferred from ElmComp or the final VSC.
class ElmPhi(DGSElement):
    """Represent one native PowerFactory phase-locked-loop measurement."""

    __slots__ = (
        "ID", "OP", "loc_name", "fold_id", "pbusbar", "outserv",
        "Kp", "Ki",
    )

    element_type = "ElmPhi"
    properties_list = [
        DgsProperty("FID", "a:40", "Unique PLL identifier", py_name="ID"),
        DgsProperty("OP", "a:1", "DGS operation marker", py_name="OP"),
        DgsProperty("loc_name", "a:80", "PLL name", py_name="loc_name"),
        DgsProperty("fold_id", "p", "Owning composite", py_name="fold_id"),
        DgsProperty("pbusbar", "p", "Measured terminal or cubicle", py_name="pbusbar"),
        DgsProperty("outserv", "i", "Out-of-service flag", py_name="outserv"),
        DgsProperty("Kp", "r", "PLL proportional gain", py_name="Kp"),
        DgsProperty("Ki", "r", "PLL integration gain", py_name="Ki"),
    ]

    def __init__(self) -> None:
        """Initialize one empty typed PLL row.

        :return: None.
        """
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.pbusbar: str = ""
        self.outserv: int = 0
        self.Kp: float = 0.0
        self.Ki: float = 0.0


class StaVt(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "chr_name",
        "ptapset",
        "stapset",
        "typ_id",
        "outserv",
    )
    element_type = 'StaVt'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the voltage transformer', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the voltage transformer', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the voltage transformer', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Cubicle or parent object containing the voltage transformer', py_name='fold_id'),
        DgsProperty('chr_name', 'a:40', 'Short display name of the voltage transformer', py_name='chr_name'),
        DgsProperty('ptapset', 'r', 'Selected primary tap ratio multiplier', py_name='ptapset'),
        DgsProperty('stapset', 'r', 'Selected secondary tap ratio multiplier', py_name='stapset'),
        DgsProperty('typ_id', 'p', 'Referenced voltage transformer type', py_name='typ_id'),
        DgsProperty('outserv', 'i', 'Out-of-service flag of the voltage transformer', py_name='outserv'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.chr_name: str = ""
        self.ptapset: float = 0.0
        self.stapset: float = 0.0
        self.typ_id: str = ""
        self.outserv: int = 0


class TypSwitch(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "Ron",
        "Xon",
        "InomA",
        "InomB",
        "for_name",
    )
    element_type = 'TypSwitch'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the breaker or switch type', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name of the breaker or switch type', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the breaker or switch type', py_name='fold_id'),
        DgsProperty('Ron', 'r', 'Closed-state resistance of the switch', py_name='Ron'),
        DgsProperty('Xon', 'r', 'Closed-state reactance of the switch', py_name='Xon'),
        DgsProperty('InomA', 'r', 'Nominal current at terminal A', py_name='InomA'),
        DgsProperty('InomB', 'r', 'Nominal current at terminal B', py_name='InomB'),
        DgsProperty('for_name', 'a:50', 'Foreign name or external identifier of the switch type', py_name='for_name'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.Ron: float = 0.0
        self.Xon: float = 0.0
        self.InomA: float = 0.0
        self.InomB: float = 0.0
        self.for_name: str = ""

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        """Parse TypSwitch and tolerate several header aliases used by DGS variants."""
        parts = line.rstrip('\n').split(';')
        obj = cls()

        alias_map: Dict[str, List[str]] = dict()
        alias_map['ID'] = ['ID', 'FID']
        alias_map['loc_name'] = ['loc_name']
        alias_map['fold_id'] = ['fold_id']
        alias_map['Ron'] = ['Ron', 'ron', 'r_on']
        alias_map['Xon'] = ['Xon', 'xon', 'x_on']
        alias_map['InomA'] = ['InomA', 'inom_a', 'Inom1', 'inom1', 'InomBus1', 'inom_bus1']
        alias_map['InomB'] = ['InomB', 'inom_b', 'Inom2', 'inom2', 'InomBus2', 'inom_bus2']
        alias_map['for_name'] = ['for_name']

        prop_by_name: Dict[str, DgsProperty] = dict()
        for prop in cls.properties_list:
            prop_by_name[prop.py_name] = prop

        for py_name, aliases in alias_map.items():
            prop = prop_by_name.get(py_name, None)
            if prop is None:
                pass
            else:
                idx: int | None = None
                for alias in aliases:
                    idx = header_map.get(alias, None)
                    if idx is not None:
                        break
                    else:
                        pass

                if idx is not None and -1 < idx < len(parts):
                    raw = parts[idx]
                    value = prop.parse(raw)
                    setattr(obj, py_name, value)
                else:
                    pass

        return obj


class TypAsmo(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "i_mode",
        "aiazn",
        "amazn",
        "amkzn",
        "anend",
        "cosn",
        "effic",
        "frequ",
        "i_cage",
        "nppol",
        "pgn",
        "ugn",
        "xmrtr",
        "xstr",
        "sgn",
        "nslty",
        "rstr",
        "xm",
        "rrtrA",
        "xrtrA",
        "J",
        "i_sat",
        "nphase",
        "i_cdisp",
        "i_trans",
    )
    element_type = 'TypAsmo'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('i_mode', 'i', 'Machine Model Type Code', py_name='i_mode'),
        DgsProperty('aiazn', 'r', 'Starting Current Ratio Ia / In', py_name='aiazn'),
        DgsProperty('amazn', 'r', 'Breakdown Torque Ratio Mk / Mn', py_name='amazn'),
        DgsProperty('amkzn', 'r', 'Locked-Rotor Torque Ratio Ma / Mn', py_name='amkzn'),
        DgsProperty('anend', 'r', 'Nominal Speed in rpm', py_name='anend'),
        DgsProperty('cosn', 'r', 'Rated Power Factor', py_name='cosn'),
        DgsProperty('effic', 'r', 'Efficiency in p.u.', py_name='effic'),
        DgsProperty('frequ', 'r', 'Rated Frequency in Hz', py_name='frequ'),
        DgsProperty('i_cage', 'i', 'Native rotor representation code', py_name='i_cage'),
        DgsProperty('nppol', 'i', 'Number of Pole Pairs', py_name='nppol'),
        DgsProperty('pgn', 'r', 'Rated Mechanical Power in kW', py_name='pgn'),
        DgsProperty('sgn', 'r', 'Rated Apparent Power in kVA', py_name='sgn'),
        DgsProperty('nslty', 'i', 'Neutral Grounding Type Code', py_name='nslty'),
        DgsProperty('rstr', 'r', 'Stator Resistance in p.u.', py_name='rstr'),
        DgsProperty('xm', 'r', 'Magnetizing Reactance in p.u.', py_name='xm'),
        DgsProperty('ugn', 'r', 'Rated Voltage in kV', py_name='ugn'),
        DgsProperty('xmrtr', 'r', 'Rotor Mutual Reactance in p.u.', py_name='xmrtr'),
        DgsProperty('xstr', 'r', 'Stator Reactance in p.u.', py_name='xstr'),
        DgsProperty('rrtrA', 'r', 'Rotor resistance in p.u.', py_name='rrtrA'),
        DgsProperty('xrtrA', 'r', 'Rotor reactance in p.u.', py_name='xrtrA'),
        DgsProperty('J', 'r', 'Machine inertia in kgm2', py_name='J', optional=True),
        DgsProperty('i_sat', 'i', 'Main flux saturation selector', py_name='i_sat', optional=True),
        DgsProperty('nphase', 'i', 'Number of phases', py_name='nphase', optional=True),
        DgsProperty('i_cdisp', 'i', 'Native induction model selector', py_name='i_cdisp', optional=True),
        DgsProperty('i_trans', 'i', 'Native induction model selector', py_name='i_trans', optional=True),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.i_mode: int = 0
        self.aiazn: float = 0.0
        self.amazn: float = 0.0
        self.amkzn: float = 0.0
        self.anend: float = 0.0
        self.cosn: float = 0.0
        self.effic: float = 0.0
        self.frequ: float = 0.0
        self.i_cage: int = 0
        self.nppol: int = 0
        self.pgn: float = 0.0
        self.ugn: float = 0.0
        self.xmrtr: float = 0.0
        self.xstr: float = 0.0
        self.sgn: float = 0.0
        self.nslty: int = 0
        self.rstr: float = 0.0
        self.xm: float = 0.0
        self.rrtrA: float = 0.0
        self.xrtrA: float = 0.0
        self.J: float | None = None
        self.i_sat: int | None = None
        self.nphase: int | None = None
        self.i_cdisp: int | None = None
        self.i_trans: int | None = None


class TypFuse(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "frq",
        "irat",
        "urat",
    )
    element_type = 'TypFuse'
    properties_list = [
        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a', 'DGS field loc_name (a)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('frq', 'r', 'DGS field frq (r)', py_name='frq'),
        DgsProperty('irat', 'r', 'DGS field irat (r)', py_name='irat'),
        DgsProperty('urat', 'r', 'DGS field urat (r)', py_name='urat'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.frq: float = 0.0
        self.irat: float = 0.0
        self.urat: float = 0.0


class TypLne(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "uline",
        "sline",
        "aohl_",
        "aohl_declared",
        "rline",
        "xline",
        "cline",
        "rline0",
        "xline0",
        "cline0",
        "rtemp",
        "Ithr",
        "chr_name",
        "nlnph",
        "nneutral",
        "for_name",
        "InomAir",
        "cohl_",
        "cohl_declared",
        "tmax",
        "systp",
        "frnom",
        "mlei",
        "bline",
        "gline",
        "bline0",
        "gline0",
    )
    element_type = 'TypLne'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('uline', 'r', 'Rated Voltage in kV', py_name='uline', optional=True),
        DgsProperty('sline', 'r', 'Rated Apparent Power in MVA', py_name='sline', optional=True),
        DgsProperty(
            'aohl_',
            'a:3',
            'Installation Type: OHL:CAB',
            py_name='aohl_',
            optional=True,
        ),
        DgsProperty('rline', 'r', 'Positive-Sequence Resistance in Ohm/km', py_name='rline', optional=True),
        DgsProperty('xline', 'r', 'Positive-Sequence Reactance in Ohm/km', py_name='xline', optional=True),
        DgsProperty('cline', 'r', 'Positive-Sequence Capacitance in uF/km', py_name='cline', optional=True),
        DgsProperty('rline0', 'r', 'Zero-Sequence Resistance in Ohm/km', py_name='rline0'),
        DgsProperty('xline0', 'r', 'Zero-Sequence Reactance in Ohm/km', py_name='xline0'),
        DgsProperty('cline0', 'r', 'Zero-Sequence Capacitance in uF/km', py_name='cline0'),
        DgsProperty('rtemp', 'r', 'Reference Temperature in degC', py_name='rtemp'),
        DgsProperty('Ithr', 'r', 'Thermal Current Rating in kA', py_name='Ithr'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('nlnph', 'i', 'Phases:1:2:3', py_name='nlnph'),
        DgsProperty('nneutral', 'i', 'Number of Neutral Conductors', py_name='nneutral'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('InomAir', 'r', 'Continuous Current Rating in Air in kA', py_name='InomAir', optional=True),
        DgsProperty(
            'cohl_',
            'i',
            'Conductor Arrangement Code',
            py_name='cohl_',
            optional=True,
        ),
        DgsProperty('tmax', 'r', 'Maximum Conductor Temperature in degC', py_name='tmax'),
        DgsProperty('systp', 'i', 'System Type Code', py_name='systp'),
        DgsProperty('frnom', 'r', 'Nominal Frequency in Hz', py_name='frnom', optional=True),
        DgsProperty('mlei', 'a:2', 'Line Model Type Code', py_name='mlei'),
        DgsProperty('bline', 'r', 'Positive-Sequence Susceptance in uS/km', py_name='bline', optional=True),
        DgsProperty('gline', 'r', 'Positive-Sequence Conductance in uS/km', py_name='gline', optional=True),
        DgsProperty('bline0', 'r', 'Zero-Sequence Susceptance in uS/km', py_name='bline0'),
        DgsProperty('gline0', 'r', 'Zero-Sequence Conductance in uS/km', py_name='gline0'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.uline: float | None = None
        self.sline: float | None = None
        self.aohl_: str | None = "cab"  # allowed values are "cab" and "ohl"
        self.aohl_declared: bool = False
        self.rline: float | None = None
        self.xline: float | None = None
        self.cline: float | None = None
        self.rline0: float = 0.0
        self.xline0: float = 0.0
        self.cline0: float = 0.0
        self.rtemp: float = 20.0
        self.Ithr: float = 0.0
        self.chr_name: str = ""
        self.nlnph: int = 3
        self.nneutral: int = 0
        self.for_name: str = ""
        self.InomAir: float | None = None
        self.cohl_: int | None = 0
        self.cohl_declared: bool = False
        self.tmax: float = 80.0
        self.systp: int = 0
        self.frnom: float | None = None
        self.mlei: str = ""
        self.bline: float | None = None
        self.gline: float | None = None
        self.bline0: float = 0.0
        self.gline0: float = 0.0

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypLne:
        """Parse a line type and retain which installation fields existed.

        The normal property values keep their historical constructor defaults
        for export compatibility. Separate flags retain import evidence so a
        missing ``aohl_`` or ``cohl_`` column cannot look like an explicit
        cable declaration.

        :param line: Raw DGS line-type record.
        :param header_map: DGS property names mapped to column positions.
        :return: Parsed line type with installation evidence flags.
        """
        obj: TypLne = super().parse_line(line=line, header_map=header_map)
        parts: List[str] = _split_dgs_line(line=line)

        # A header only describes the schema. The row must carry a concrete
        # value before it can count as installation evidence for this type.
        aohl_index: int | None = header_map.get('aohl_', None)
        if aohl_index is not None and -1 < aohl_index < len(parts):
            aohl_text: str = parts[aohl_index].strip()
            obj.aohl_declared = aohl_text != '' and aohl_text != '*'
        else:
            obj.aohl_declared = False

        cohl_index: int | None = header_map.get('cohl_', None)
        if cohl_index is not None and -1 < cohl_index < len(parts):
            cohl_text: str = parts[cohl_index].strip()
            obj.cohl_declared = cohl_text != '' and cohl_text != '*'
        else:
            obj.cohl_declared = False
        return obj


class TypLod(DGSElement):
    __slots__ = (
        "lodst",
        "loddy",
        "i_nln",
        "t1",
        "tpf",
        "tqf",
        "tpu",
        "tqu",
        "kpf",
        "kqf",
        "udmin",
        "udmax",
        "ID",
        "loc_name",
        "fold_id",
        "kpu",
        "kqu",
        "systp",
        "phtech",
        "for_name",
        "aP",
        "bP",
        "kpu0",
        "kpu1",
        "aQ",
        "bQ",
        "kqu0",
        "kqu1",
    )
    element_type = 'TypLod'
    properties_list = [
        DgsProperty('lodst', 'r', 'Native RMS load parameter', py_name='lodst', optional=True),
        DgsProperty('loddy', 'r', 'Native RMS load parameter', py_name='loddy', optional=True),
        DgsProperty('i_nln', 'i', 'Native RMS load parameter', py_name='i_nln', optional=True),
        DgsProperty('t1', 'r', 'Native RMS load parameter', py_name='t1', optional=True),
        DgsProperty('tpf', 'r', 'Native RMS load parameter', py_name='tpf', optional=True),
        DgsProperty('tqf', 'r', 'Native RMS load parameter', py_name='tqf', optional=True),
        DgsProperty('tpu', 'r', 'Native RMS load parameter', py_name='tpu', optional=True),
        DgsProperty('tqu', 'r', 'Native RMS load parameter', py_name='tqu', optional=True),
        DgsProperty('kpf', 'r', 'Native RMS load parameter', py_name='kpf', optional=True),
        DgsProperty('kqf', 'r', 'Native RMS load parameter', py_name='kqf', optional=True),
        DgsProperty('udmin', 'r', 'Native RMS load parameter', py_name='udmin', optional=True),
        DgsProperty('udmax', 'r', 'Native RMS load parameter', py_name='udmax', optional=True),

        DgsProperty('ID', 'a:40', 'DGS field ID (a:40)', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'DGS field loc_name (a:40)', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'DGS field fold_id (p)', py_name='fold_id'),
        DgsProperty('kpu', 'r', 'DGS field kpu (r)', py_name='kpu'),
        DgsProperty('kqu', 'r', 'DGS field kqu (r)', py_name='kqu'),
        DgsProperty('systp', 'i', 'DGS field systp (i)', py_name='systp'),
        DgsProperty('phtech', 'i', 'DGS field phtech (i)', py_name='phtech'),
        DgsProperty('for_name', 'a:50', 'DGS field for_name (a:50)', py_name='for_name'),
        DgsProperty('aP', 'r', 'DGS field aP (r)', py_name='aP'),
        DgsProperty('bP', 'r', 'DGS field bP (r)', py_name='bP'),
        DgsProperty('kpu0', 'r', 'DGS field kpu0 (r)', py_name='kpu0'),
        DgsProperty('kpu1', 'r', 'DGS field kpu1 (r)', py_name='kpu1'),
        DgsProperty('aQ', 'r', 'DGS field aQ (r)', py_name='aQ'),
        DgsProperty('bQ', 'r', 'DGS field bQ (r)', py_name='bQ'),
        DgsProperty('kqu0', 'r', 'DGS field kqu0 (r)', py_name='kqu0'),
        DgsProperty('kqu1', 'r', 'DGS field kqu1 (r)', py_name='kqu1'),
    ]

    def __init__(self) -> None:
        self.lodst: float | None = None
        self.loddy: float | None = None
        self.i_nln: int | None = None
        self.t1: float | None = None
        self.tpf: float | None = None
        self.tqf: float | None = None
        self.tpu: float | None = None
        self.tqu: float | None = None
        self.kpf: float | None = None
        self.kqf: float | None = None
        self.udmin: float | None = None
        self.udmax: float | None = None
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.kpu: float = 0.0
        self.kqu: float = 0.0
        self.systp: int = 0
        self.phtech: int = 0
        self.for_name: str = ""
        self.aP: float = 0.0
        self.bP: float = 0.0
        self.kpu0: float = 0.0
        self.kpu1: float = 0.0
        self.aQ: float = 0.0
        self.bQ: float = 0.0
        self.kqu0: float = 0.0
        self.kqu1: float = 0.0


class TypSym(DGSElement):
    __slots__ = (
        "ID", "loc_name", "fold_id", "sgn", "ugn", "cosn", "xd", "xq", "model_inp",
        "xdsss", "xstr", "rstr", "xdsat", "satur", "sg10", "sg12",
        "sg10q", "sg12q", "isat", "isat_salient", "iusesat",
        "speed_variation_mode", "saturation_smoothing_factor",
        "saturation_voltage_points", "saturation_excitation_points",
        "saturation_q_voltage_points", "saturation_q_excitation_points",
        "Q_min", "Q_max", "q_min", "q_max", "for_name", "nphase",
        "nslty", "x0sy", "r0sy", "x2sy", "r2sy", "iopt_data", "xds",
        "xqs", "xl", "xdss", "xqss", "xrl", "xrlq", "tds", "tqs",
        "tdss", "tqss", "tag", "calculated_tag", "dpu", "dkd", "dpe",
    )
    element_type = 'TypSym'

    # We comment out the dynamic stuff because it will trigger errors at import
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('model_inp', 'a:8', 'Electrical model: cls or det', py_name='model_inp', optional=True),
        DgsProperty('sgn', 'r', 'Rated Apparent Power in MVA', py_name='sgn'),
        DgsProperty('ugn', 'r', 'Rated voltage in kV', py_name='ugn'),
        DgsProperty('cosn', 'r', 'Rated Power Factor', py_name='cosn'),
        DgsProperty('xd', 'r', 'Synchronous d-Axis Reactance in p.u.', py_name='xd'),
        DgsProperty('xq', 'r', 'Synchronous q-Axis Reactance in p.u.', py_name='xq'),
        DgsProperty('xdsss', 'r', 'Subtransient d-Axis Reactance in p.u.', py_name='xdsss'),
        DgsProperty('xstr', 'r', 'PowerFactory short-circuit reactance in p.u.', py_name='xstr', optional=True),
        DgsProperty('rstr', 'r', 'Stator Resistance in p.u.', py_name='rstr'),
        DgsProperty('xdsat', 'r', 'Saturated d-Axis Reactance in p.u.', py_name='xdsat'),
        DgsProperty('satur', 'i', 'Magnetic Saturation Enabled', py_name='satur'),
        DgsProperty('sg10', 'r', 'd-axis saturation at 1.0 p.u. flux', py_name='sg10', optional=True),
        DgsProperty('sg12', 'r', 'd-axis saturation at 1.2 p.u. flux', py_name='sg12', optional=True),
        DgsProperty('sg10q', 'r', 'q-axis saturation at 1.0 p.u. flux', py_name='sg10q', optional=True),
        DgsProperty('sg12q', 'r', 'q-axis saturation at 1.2 p.u. flux', py_name='sg12q', optional=True),
        DgsProperty('isat', 'i', 'RMS main-flux curve: 0 none, 1 quadratic, 2 table, 3 exponential', py_name='isat', optional=True),
        DgsProperty('isatSalient', 'i', 'Salient-pole saturation axis mode', py_name='isat_salient', optional=True),
        DgsProperty('iusesat', 'i', 'Use saturated reactance value selector', py_name='iusesat', optional=True),
        DgsProperty(
            'i_speedVar',
            'i',
            'Rotor-speed treatment in stator-voltage equations',
            py_name='speed_variation_mode',
            optional=True,
        ),
        DgsProperty(
            'smoothFac',
            'r',
            'Main-flux saturation table smoothing factor',
            py_name='saturation_smoothing_factor',
            optional=True,
        ),
        DgsProperty('Q_min', 'r', 'Minimum Reactive Power Capability in MVAr', py_name='Q_min'),
        DgsProperty('Q_max', 'r', 'Maximum Reactive Power Capability in MVAr', py_name='Q_max'),
        DgsProperty('q_min', 'r', 'Minimum Reactive Power Limit in pu on machine nominal MVA', py_name='q_min'),
        DgsProperty('q_max', 'r', 'Maximum Reactive Power Limit in pu on machine nominal MVA', py_name='q_max'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('nphase', 'i', 'Number of Phases', py_name='nphase'),
        DgsProperty('nslty', 'i', 'Connection:D:Y:YN', py_name='nslty', optional=True),
        DgsProperty('x0sy', 'r', 'Zero-Sequence Reactance in p.u.', py_name='x0sy', optional=True),
        DgsProperty('r0sy', 'r', 'Zero-Sequence Resistance in p.u.', py_name='r0sy', optional=True),
        DgsProperty('x2sy', 'r', 'Negative-Sequence Reactance in p.u.', py_name='x2sy', optional=True),
        DgsProperty('r2sy', 'r', 'Negative-Sequence Resistance in p.u.', py_name='r2sy', optional=True),
        DgsProperty('iopt_data', 'i', 'Machine Data Option Code', py_name='iopt_data'),
        DgsProperty('xds', 'r', 'Transient d-Axis Reactance in p.u.', py_name='xds'),
        DgsProperty('xqs', 'r', 'Transient q-Axis Reactance in p.u.', py_name='xqs'),
        DgsProperty('xl', 'r', 'Leakage Reactance in p.u.', py_name='xl'),
        DgsProperty('xdss', 'r', 'Subtransient d-Axis Reactance in p.u.', py_name='xdss'),
        DgsProperty('xqss', 'r', 'Subtransient q-Axis Reactance in p.u.', py_name='xqss'),
        DgsProperty(
            'xrl',
            'r',
            'Coupling reactance between field and d-axis damper windings in p.u.',
            py_name='xrl',
            optional=True,
        ),
        DgsProperty('xrlq', 'r', 'q-Axis Damper Leakage Reactance in p.u.', py_name='xrlq'),
        DgsProperty('tds', 'r', 'Short-circuit transient time constant d-axis in s', py_name='tds'),
        DgsProperty('tqs', 'r', 'Short-circuit transient time constant q-axis in s', py_name='tqs'),
        DgsProperty('tdss', 'r', 'Short-circuit subtransient time constant d-axis in s', py_name='tdss'),
        DgsProperty('tqss', 'r', 'Short-circuit subtransient time constant q-axis in s', py_name='tqss'),
        DgsProperty(
            'tag',
            'r',
            'Acceleration time constant rated to active power in s',
            py_name='tag',
            optional=True,
        ),
        DgsProperty(
            'c:tag',
            'r',
            'Calculated acceleration time constant rated to active power in s',
            py_name='calculated_tag',
            optional=True,
        ),
        DgsProperty(
            'dpu',
            'r',
            'Turbine shaft friction torque coefficient in p.u.',
            py_name='dpu',
            optional=True,
        ),
        DgsProperty(
            'dkd',
            'r',
            'Damping torque coefficient in p.u.',
            py_name='dkd',
            optional=True,
        ),
        DgsProperty(
            'dpe',
            'r',
            'Power-based damping coefficient in p.u.',
            py_name='dpe',
            optional=True,
        ),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.model_inp: str | None = None
        self.sgn: float = 0.1
        self.ugn: float = 0.0
        self.cosn: float = 0.0
        self.xd: float = 0.0
        self.xq: float = 0.0
        self.xdsss: float = 0.0
        # Preserve column presence separately from an explicit zero.  The
        # conservative short-circuit mapping still prefers the documented
        # saturated subtransient reactance ``xdsss``.
        self.xstr: float | None = None
        self.rstr: float = 0.0
        self.xdsat: float = 0.0
        self.satur: int = 0
        self.sg10: float | None = None
        self.sg12: float | None = None
        self.sg10q: float | None = None
        self.sg12q: float | None = None
        self.isat: int | None = None
        self.isat_salient: int | None = None
        self.iusesat: int | None = None
        self.speed_variation_mode: int | None = None
        self.saturation_smoothing_factor: float | None = None
        self.saturation_voltage_points: List[float | None] = list()
        self.saturation_excitation_points: List[float | None] = list()
        self.saturation_q_voltage_points: List[float | None] = list()
        self.saturation_q_excitation_points: List[float | None] = list()
        self.Q_min: float = 0.0
        self.Q_max: float = 0.0
        self.q_min: float = 0.0
        self.q_max: float = 0.0
        self.for_name: str = ""
        self.nphase: int = 3
        self.nslty: int | None = None
        self.x0sy: float | None = None
        self.r0sy: float | None = None
        self.x2sy: float | None = None
        self.r2sy: float | None = None
        self.iopt_data: int = 0
        self.xds: float = 0.0
        self.xqs: float = 0.0
        self.xl: float = 0.0
        self.xdss: float = 0.0
        self.xqss: float = 0.0
        self.xrl: float | None = None
        self.xrlq: float = 0.0
        self.tds: float = 0.0
        self.tqs: float = 0.0
        self.tdss: float = 0.0
        self.tqss: float = 0.0
        self.tag: float | None = None
        self.calculated_tag: float | None = None
        self.dpu: float | None = None
        self.dkd: float | None = None
        self.dpe: float | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "TypSym":
        """Parse scalar machine data and variable-size saturation curves.

        :param line: Raw DGS row.
        :param header_map: DGS field-to-column mapping.
        :return: Parsed synchronous-machine type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypSym = super().parse_line(line, header_map)
        # Retain aligned flux/excitation point pairs.  Empty vector positions
        # are significant because compacting one side corrupts the curve.
        obj.saturation_voltage_points = _parse_dgs_float_vector(parts, header_map, 'satv')
        obj.saturation_excitation_points = _parse_dgs_float_vector(parts, header_map, 'satse')
        obj.saturation_q_voltage_points = _parse_dgs_float_vector(parts, header_map, 'satvq')
        obj.saturation_q_excitation_points = _parse_dgs_float_vector(parts, header_map, 'satseq')
        return obj


class TypTr2(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "strn",
        "frnom",
        "utrn_h",
        "utrn_l",
        "uktr",
        "pcutr",
        "uk0tr",
        "ur0tr",
        "tr2cn_h",
        "tr2cn_l",
        "nt2ag",
        "curmg",
        "pfe",
        "zx0hl_n",
        "tap_side",
        "dutap",
        "phitr",
        "nntap0",
        "ntpmn",
        "ntpmx",
        "manuf",
        "chr_name",
        "for_name",
        "nt2ph",
        "itapch",
        "itapzdep",
        "uktmn",
        "uktmx",
        "pcutmn",
        "pcutmx",
    )
    element_type = 'TypTr2'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a:40', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('strn', 'r', 'Rated Power in MVA', py_name='strn'),
        DgsProperty('frnom', 'r', 'Nominal Frequency in Hz', py_name='frnom'),
        DgsProperty('utrn_h', 'r', 'Rated Voltage: HV-Side in kV', py_name='utrn_h'),
        DgsProperty('utrn_l', 'r', 'Rated Voltage: LV-Side in kV', py_name='utrn_l'),
        DgsProperty('uktr', 'r', 'Positive Sequence Impedance: Short-Circuit Voltage uk in %', py_name='uktr'),
        DgsProperty('pcutr', 'r', 'Positive Sequence Impedance: Copper Losses in kW', py_name='pcutr'),
        DgsProperty('uk0tr', 'r', 'Zero Sequence Impedance: Short-Circuit Voltage uk0 in %', py_name='uk0tr'),
        DgsProperty('ur0tr', 'r', 'Zero Sequence Impedance: SHC-Voltage (Re(uk0)) uk0r in %', py_name='ur0tr'),
        DgsProperty('tr2cn_h', 'a:2', 'Vector Group: HV-Side:Y :YN:Z :ZN:D', py_name='tr2cn_h'),
        DgsProperty('tr2cn_l', 'a:2', 'Vector Group: LV-Side:Y :YN:Z :ZN:D', py_name='tr2cn_l'),
        DgsProperty('nt2ag', 'r', 'Vector Group: Phase Shift in *30deg', py_name='nt2ag'),
        DgsProperty('curmg', 'r', 'Magnetizing Impedance: No Load Current in %', py_name='curmg'),
        DgsProperty('pfe', 'r', 'Magnetizing Impedance: No Load Losses in kW', py_name='pfe'),
        DgsProperty('zx0hl_n', 'r', 'Zero Sequence Magnetizing Impedance: Mag. Impedance/uk0', py_name='zx0hl_n'),
        DgsProperty('tap_side', 'i', 'Tap Changer 1: at Side:HV:LV', py_name='tap_side'),
        DgsProperty('dutap', 'r', 'Additional Voltage per Tap in %', py_name='dutap'),
        DgsProperty('phitr', 'r', 'Phase of du in deg', py_name='phitr'),
        DgsProperty('nntap0', 'i', 'Neutral Position', py_name='nntap0'),
        DgsProperty('ntpmn', 'i', 'Minimum Position', py_name='ntpmn'),
        DgsProperty('ntpmx', 'i', 'Maximum Position', py_name='ntpmx'),
        DgsProperty('manuf', 'a:20', 'Manufacturer', py_name='manuf'),
        DgsProperty('chr_name', 'a:20', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('nt2ph', 'i', 'Number of Phases', py_name='nt2ph'),
        DgsProperty('itapch', 'i', 'Tap Changer Type Code', py_name='itapch'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.strn: float = 0.0
        self.frnom: float = 0.0
        self.utrn_h: float = 0.0
        self.utrn_l: float = 0.0
        self.uktr: float = 0.0
        self.pcutr: float = 0.0
        self.uk0tr: float = 0.0
        self.ur0tr: float = 0.0
        self.tr2cn_h: str = "D"  # Y,YN,Z,ZN,D.
        self.tr2cn_l: str = "Y"
        self.nt2ag: float = 0.0
        self.curmg: float = 0.0
        self.pfe: float = 0.0
        self.zx0hl_n: float = 0.0
        self.tap_side: int = 0
        self.dutap: float = 0.0
        self.phitr: float = 0.0
        self.nntap0: int = 0
        self.ntpmn: int = 0
        self.ntpmx: int = 0
        self.manuf: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.nt2ph: int = 3  # 3-phase
        self.itapch: int = 0
        self.itapzdep: int = 0
        self.uktmn: float = 0.0
        self.uktmx: float = 0.0
        self.pcutmn: float = 0.0
        self.pcutmx: float = 0.0

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> "TypTr2":
        """Read the type, plus its tap-dependent impedance, which is read only and not written back to DGS.

        :param line: Raw DGS line.
        :param header_map: Column index by header name.
        :return: Parsed transformer type.
        """
        obj: TypTr2 = super().parse_line(line, header_map)
        parts: List[str] = _split_dgs_line(line)
        integer: DgsProperty = DgsProperty('itapzdep', 'i', 'Tap dependent impedance', py_name='itapzdep')
        real: DgsProperty = DgsProperty('uktmn', 'r', 'Tap dependent uk or copper losses', py_name='uktmn')
        obj.itapzdep = int(integer.parse(_dgs_get(parts, header_map, 'itapzdep')))
        obj.uktmn = float(real.parse(_dgs_get(parts, header_map, 'uktmn')))
        obj.uktmx = float(real.parse(_dgs_get(parts, header_map, 'uktmx')))
        obj.pcutmn = float(real.parse(_dgs_get(parts, header_map, 'pcutmn')))
        obj.pcutmx = float(real.parse(_dgs_get(parts, header_map, 'pcutmx')))
        return obj


class TypTr3(DGSElement):
    __slots__ = (
        "ID",
        "loc_name",
        "fold_id",
        "curm3",
        "du3tp_h",
        "du3tp_l",
        "du3tp_m",
        "n3tmn_h",
        "n3tmn_l",
        "n3tmn_m",
        "n3tmx_h",
        "n3tmx_l",
        "n3tmx_m",
        "n3tp0_h",
        "n3tp0_l",
        "n3tp0_m",
        "nt3ag_h",
        "nt3ag_l",
        "nt3ag_m",
        "pcut3_h",
        "pcut3_l",
        "pcut3_m",
        "pfe",
        "ph3tr_h",
        "ph3tr_l",
        "ph3tr_m",
        "strn3_h",
        "strn3_l",
        "strn3_m",
        "tr3cn_h",
        "tr3cn_l",
        "tr3cn_m",
        "uk0hl",
        "uk0hm",
        "uk0ml",
        "uktr3_h",
        "uktr3_l",
        "uktr3_m",
        "ur0hl",
        "ur0hm",
        "ur0ml",
        "utrn3_h",
        "utrn3_l",
        "utrn3_m",
        "for_name",
        "itapos",
        "i3loc",
    )
    element_type = 'TypTr3'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('loc_name', 'a', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('curm3', 'r', 'No-Load Current in %', py_name='curm3'),
        DgsProperty('du3tp_h', 'r', 'Additional Voltage per Tap at HV Side in %', py_name='du3tp_h'),
        DgsProperty('du3tp_l', 'r', 'Additional Voltage per Tap at LV Side in %', py_name='du3tp_l'),
        DgsProperty('du3tp_m', 'r', 'Additional Voltage per Tap at MV Side in %', py_name='du3tp_m'),
        DgsProperty('n3tmn_h', 'i', 'Minimum Tap Position at HV Side', py_name='n3tmn_h'),
        DgsProperty('n3tmn_l', 'i', 'Minimum Tap Position at LV Side', py_name='n3tmn_l'),
        DgsProperty('n3tmn_m', 'i', 'Minimum Tap Position at MV Side', py_name='n3tmn_m'),
        DgsProperty('n3tmx_h', 'i', 'Maximum Tap Position at HV Side', py_name='n3tmx_h'),
        DgsProperty('n3tmx_l', 'i', 'Maximum Tap Position at LV Side', py_name='n3tmx_l'),
        DgsProperty('n3tmx_m', 'i', 'Maximum Tap Position at MV Side', py_name='n3tmx_m'),
        DgsProperty('n3tp0_h', 'i', 'Neutral Tap Position at HV Side', py_name='n3tp0_h'),
        DgsProperty('n3tp0_l', 'i', 'Neutral Tap Position at LV Side', py_name='n3tp0_l'),
        DgsProperty('n3tp0_m', 'i', 'Neutral Tap Position at MV Side', py_name='n3tp0_m'),
        DgsProperty('nt3ag_h', 'r', 'Vector Group Phase Shift at HV Side in multiples of 30 deg', py_name='nt3ag_h'),
        DgsProperty('nt3ag_l', 'r', 'Vector Group Phase Shift at LV Side in multiples of 30 deg', py_name='nt3ag_l'),
        DgsProperty('nt3ag_m', 'r', 'Vector Group Phase Shift at MV Side in multiples of 30 deg', py_name='nt3ag_m'),
        DgsProperty('pcut3_h', 'r', 'Copper Losses of HV-MV Branch in kW', py_name='pcut3_h'),
        DgsProperty('pcut3_l', 'r', 'Copper Losses of LV-HV Branch in kW', py_name='pcut3_l'),
        DgsProperty('pcut3_m', 'r', 'Copper Losses of MV-LV Branch in kW', py_name='pcut3_m'),
        DgsProperty('pfe', 'r', 'No-Load Losses in kW', py_name='pfe'),
        DgsProperty('ph3tr_h', 'r', 'Phase of du at HV Side in deg', py_name='ph3tr_h'),
        DgsProperty('ph3tr_l', 'r', 'Phase of du at LV Side in deg', py_name='ph3tr_l'),
        DgsProperty('ph3tr_m', 'r', 'Phase of du at MV Side in deg', py_name='ph3tr_m'),
        DgsProperty('strn3_h', 'r', 'Rated Power of HV Winding in MVA', py_name='strn3_h'),
        DgsProperty('strn3_l', 'r', 'Rated Power of LV Winding in MVA', py_name='strn3_l'),
        DgsProperty('strn3_m', 'r', 'Rated Power of MV Winding in MVA', py_name='strn3_m'),
        DgsProperty('tr3cn_h', 'a', 'Vector Group at HV Side: Y:YN:Z:ZN:D', py_name='tr3cn_h'),
        DgsProperty('tr3cn_l', 'a', 'Vector Group at LV Side: Y:YN:Z:ZN:D', py_name='tr3cn_l'),
        DgsProperty('tr3cn_m', 'a', 'Vector Group at MV Side: Y:YN:Z:ZN:D', py_name='tr3cn_m'),
        DgsProperty('uk0hl', 'r', 'Zero-Sequence Short-Circuit Voltage between HV and LV in %', py_name='uk0hl'),
        DgsProperty('uk0hm', 'r', 'Zero-Sequence Short-Circuit Voltage between HV and MV in %', py_name='uk0hm'),
        DgsProperty('uk0ml', 'r', 'Zero-Sequence Short-Circuit Voltage between MV and LV in %', py_name='uk0ml'),
        DgsProperty('uktr3_h', 'r', 'Positive-Sequence Short-Circuit Voltage of HV-MV Branch in %', py_name='uktr3_h'),
        DgsProperty('uktr3_l', 'r', 'Positive-Sequence Short-Circuit Voltage of LV-HV Branch in %', py_name='uktr3_l'),
        DgsProperty('uktr3_m', 'r', 'Positive-Sequence Short-Circuit Voltage of MV-LV Branch in %', py_name='uktr3_m'),
        DgsProperty('ur0hl', 'r', 'Real Part of uk0 between HV and LV in %', py_name='ur0hl'),
        DgsProperty('ur0hm', 'r', 'Real Part of uk0 between HV and MV in %', py_name='ur0hm'),
        DgsProperty('ur0ml', 'r', 'Real Part of uk0 between MV and LV in %', py_name='ur0ml'),
        DgsProperty('utrn3_h', 'r', 'Rated Voltage at HV Side in kV', py_name='utrn3_h'),
        DgsProperty('utrn3_l', 'r', 'Rated Voltage at LV Side in kV', py_name='utrn3_l'),
        DgsProperty('utrn3_m', 'r', 'Rated Voltage at MV Side in kV', py_name='utrn3_m'),
        DgsProperty('for_name', 'a:50', 'Foreign Key', py_name='for_name'),
        DgsProperty('itapos', 'i', 'Tapped Winding Position Code', py_name='itapos'),
        DgsProperty('i3loc', 'i', 'Transformer Model Layout Code', py_name='i3loc'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""

        # reals (r)
        self.curm3: float = 0.0
        self.du3tp_h: float = 0.0
        self.du3tp_l: float = 0.0
        self.du3tp_m: float = 0.0

        # ints (i)
        self.n3tmn_h: int = 0
        self.n3tmn_l: int = 0
        self.n3tmn_m: int = 0
        self.n3tmx_h: int = 0
        self.n3tmx_l: int = 0
        self.n3tmx_m: int = 0
        self.n3tp0_h: int = 0
        self.n3tp0_l: int = 0
        self.n3tp0_m: int = 0

        # reals (r)
        self.nt3ag_h: float = 0.0
        self.nt3ag_l: float = 0.0
        self.nt3ag_m: float = 0.0
        self.pcut3_h: float = 0.0
        self.pcut3_l: float = 0.0
        self.pcut3_m: float = 0.0
        self.pfe: float = 0.0
        self.ph3tr_h: float = 0.0
        self.ph3tr_l: float = 0.0
        self.ph3tr_m: float = 0.0
        self.strn3_h: float = 0.0
        self.strn3_l: float = 0.0
        self.strn3_m: float = 0.0

        # strings (a)
        self.tr3cn_h: str = ""
        self.tr3cn_l: str = ""
        self.tr3cn_m: str = ""

        # reals (r)
        self.uk0hl: float = 0.0
        self.uk0hm: float = 0.0
        self.uk0ml: float = 0.0
        self.uktr3_h: float = 0.0
        self.uktr3_l: float = 0.0
        self.uktr3_m: float = 0.0
        self.ur0hl: float = 0.0
        self.ur0hm: float = 0.0
        self.ur0ml: float = 0.0
        self.utrn3_h: float = 0.0
        self.utrn3_l: float = 0.0
        self.utrn3_m: float = 0.0

        # strings (a:50)
        self.for_name: str = ""

        # ints (i)
        self.itapos: int = 0
        self.i3loc: int = 0


class TypTr4(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "inputData",
        "pfe",
        "chr_name",
        "for_name",
        "dat_src",
        "trcon_h0",
        "trcon_l1",
        "trcon_l2",
        "trcon_l3",
        "vecgrp",
        "ansiclass",
        "manuf",
        "appr_modby",
        "appr_modif",
        "sn_h0",
        "sn_l1",
        "sn_l2",
        "sn_l3",
        "un_h0",
        "un_l1",
        "un_l2",
        "un_l3",
        "uk_h0l1",
        "uk_h0l2",
        "uk_h0l3",
        "uk_l1l2",
        "uk_l1l3",
        "uk_l2l3",
        "pcu_h0l1",
        "pcu_h0l2",
        "pcu_h0l3",
        "pcu_l1l2",
        "pcu_l1l3",
        "pcu_l2l3",
        "uk_h0",
        "uk_l1",
        "uk_l2",
        "uk_l3",
        "pcu_h0",
        "pcu_l1",
        "pcu_l2",
        "pcu_l3",
        "curmag",
        "cur0mag",
        "ntapmin_h0",
        "ntapmin_l1",
        "ntapmin_l2",
        "ntapmin_l3",
        "ntapmax_h0",
        "ntapmax_l1",
        "ntapmax_l2",
        "ntapmax_l3",
        "ntapneu_h0",
        "ntapneu_l1",
        "ntapneu_l2",
        "ntapneu_l3",
        "dutap_h0",
        "dutap_l1",
        "dutap_l2",
        "dutap_l3",
        "phitr_h0",
        "phitr_l1",
        "phitr_l2",
        "phitr_l3",
        "oltc_h0",
        "oltc_l1",
        "oltc_l2",
        "oltc_l3",
        "uk0_h0l1",
        "uk0_h0l2",
        "uk0_h0l3",
        "uk0_l1l2",
        "uk0_l1l3",
        "uk0_l2l3",
        "ukr0_h0l1",
        "ukr0_h0l2",
        "ukr0_h0l3",
        "ukr0_l1l2",
        "ukr0_l1l3",
        "ukr0_l2l3",
        "ukr_h0l1",
        "ukr_h0l2",
        "ukr_h0l3",
        "ukr_l1l2",
        "ukr_l1l3",
        "ukr_l2l3",
        "xtor_h0l1",
        "xtor_h0l2",
        "xtor_h0l3",
        "xtor_l1l2",
        "xtor_l1l3",
        "xtor_l2l3",
        "r1pu_h0l1",
        "r1pu_h0l2",
        "r1pu_h0l3",
        "r1pu_l1l2",
        "r1pu_l1l3",
        "r1pu_l2l3",
        "x1pu_h0l1",
        "x1pu_h0l2",
        "x1pu_h0l3",
        "x1pu_l1l2",
        "x1pu_l1l3",
        "x1pu_l2l3",
        "r0pu_h0",
        "r0pu_l1",
        "r0pu_l2",
        "r0pu_l3",
        "x0pu_h0",
        "x0pu_l1",
        "x0pu_l2",
        "x0pu_l3",
        "bm1",
        "gm1",
        "desc_0",
        "doc_id",
    )
    element_type = 'TypTr4'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier for DGS file', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation flag', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('inputData', 'i', 'Input data mode for Tr4W, 0 for complete, 1 for simplified',
                    py_name='inputData'),

        DgsProperty('pfe', 'r', 'Iron Losses in kW', py_name='pfe'),
        DgsProperty('chr_name', 'a:40', 'Characteristic Name', py_name='chr_name'),
        DgsProperty('for_name', 'a:100', 'Foreign Key', py_name='for_name'),
        DgsProperty('dat_src', 'a:6', 'Data Source', py_name='dat_src'),

        DgsProperty('trcon_h0', 'a:4', 'Vector Group HV Winding', py_name='trcon_h0'),
        DgsProperty('trcon_l1', 'a:4', 'Vector Group LV1 Winding', py_name='trcon_l1'),
        DgsProperty('trcon_l2', 'a:4', 'Vector Group LV2 Winding', py_name='trcon_l2'),
        DgsProperty('trcon_l3', 'a:4', 'Vector Group LV3 Winding', py_name='trcon_l3'),
        DgsProperty('vecgrp', 'a', 'Vector Group', py_name='vecgrp'),

        DgsProperty('ansiclass', 'a:10', 'ANSI Class', py_name='ansiclass'),
        DgsProperty('manuf', 'a:40', 'Manufacturer', py_name='manuf'),
        DgsProperty('appr_modby', 'a:80', 'Approved / Modified By', py_name='appr_modby'),
        DgsProperty('appr_modif', 'l', 'Approval Modification Timestamp', py_name='appr_modif'),

        DgsProperty('sn_h0', 'r', 'Rated Power HV in MVA', py_name='sn_h0'),
        DgsProperty('sn_l1', 'r', 'Rated Power LV1 in MVA', py_name='sn_l1'),
        DgsProperty('sn_l2', 'r', 'Rated Power LV2 in MVA', py_name='sn_l2'),
        DgsProperty('sn_l3', 'r', 'Rated Power LV3 in MVA', py_name='sn_l3'),

        DgsProperty('un_h0', 'r', 'Rated Voltage HV in kV', py_name='un_h0'),
        DgsProperty('un_l1', 'r', 'Rated Voltage LV1 in kV', py_name='un_l1'),
        DgsProperty('un_l2', 'r', 'Rated Voltage LV2 in kV', py_name='un_l2'),
        DgsProperty('un_l3', 'r', 'Rated Voltage LV3 in kV', py_name='un_l3'),

        DgsProperty('uk_h0l1', 'r', 'Short-Circuit Voltage HV-LV1 in percent', py_name='uk_h0l1'),
        DgsProperty('uk_h0l2', 'r', 'Short-Circuit Voltage HV-LV2 in percent', py_name='uk_h0l2'),
        DgsProperty('uk_h0l3', 'r', 'Short-Circuit Voltage HV-LV3 in percent', py_name='uk_h0l3'),
        DgsProperty('uk_l1l2', 'r', 'Short-Circuit Voltage LV1-LV2 in percent', py_name='uk_l1l2'),
        DgsProperty('uk_l1l3', 'r', 'Short-Circuit Voltage LV1-LV3 in percent', py_name='uk_l1l3'),
        DgsProperty('uk_l2l3', 'r', 'Short-Circuit Voltage LV2-LV3 in percent', py_name='uk_l2l3'),

        DgsProperty('pcu_h0l1', 'r', 'Copper Losses HV-LV1 in kW', py_name='pcu_h0l1'),
        DgsProperty('pcu_h0l2', 'r', 'Copper Losses HV-LV2 in kW', py_name='pcu_h0l2'),
        DgsProperty('pcu_h0l3', 'r', 'Copper Losses HV-LV3 in kW', py_name='pcu_h0l3'),
        DgsProperty('pcu_l1l2', 'r', 'Copper Losses LV1-LV2 in kW', py_name='pcu_l1l2'),
        DgsProperty('pcu_l1l3', 'r', 'Copper Losses LV1-LV3 in kW', py_name='pcu_l1l3'),
        DgsProperty('pcu_l2l3', 'r', 'Copper Losses LV2-LV3 in kW', py_name='pcu_l2l3'),

        DgsProperty('uk_h0', 'r', 'Short-Circuit Voltage HV in percent', py_name='uk_h0'),
        DgsProperty('uk_l1', 'r', 'Short-Circuit Voltage LV1 in percent', py_name='uk_l1'),
        DgsProperty('uk_l2', 'r', 'Short-Circuit Voltage LV2 in percent', py_name='uk_l2'),
        DgsProperty('uk_l3', 'r', 'Short-Circuit Voltage LV3 in percent', py_name='uk_l3'),

        DgsProperty('pcu_h0', 'r', 'Copper Losses HV in kW', py_name='pcu_h0'),
        DgsProperty('pcu_l1', 'r', 'Copper Losses LV1 in kW', py_name='pcu_l1'),
        DgsProperty('pcu_l2', 'r', 'Copper Losses LV2 in kW', py_name='pcu_l2'),
        DgsProperty('pcu_l3', 'r', 'Copper Losses LV3 in kW', py_name='pcu_l3'),

        DgsProperty('curmag', 'r', 'No-Load Current in percent', py_name='curmag'),
        DgsProperty('cur0mag', 'r', 'Zero Sequence No-Load Current in percent', py_name='cur0mag'),

        DgsProperty('ntapmin_h0', 'i', 'Minimum Tap Position HV', py_name='ntapmin_h0'),
        DgsProperty('ntapmin_l1', 'i', 'Minimum Tap Position LV1', py_name='ntapmin_l1'),
        DgsProperty('ntapmin_l2', 'i', 'Minimum Tap Position LV2', py_name='ntapmin_l2'),
        DgsProperty('ntapmin_l3', 'i', 'Minimum Tap Position LV3', py_name='ntapmin_l3'),

        DgsProperty('ntapmax_h0', 'i', 'Maximum Tap Position HV', py_name='ntapmax_h0'),
        DgsProperty('ntapmax_l1', 'i', 'Maximum Tap Position LV1', py_name='ntapmax_l1'),
        DgsProperty('ntapmax_l2', 'i', 'Maximum Tap Position LV2', py_name='ntapmax_l2'),
        DgsProperty('ntapmax_l3', 'i', 'Maximum Tap Position LV3', py_name='ntapmax_l3'),

        DgsProperty('ntapneu_h0', 'i', 'Neutral Tap Position HV', py_name='ntapneu_h0'),
        DgsProperty('ntapneu_l1', 'i', 'Neutral Tap Position LV1', py_name='ntapneu_l1'),
        DgsProperty('ntapneu_l2', 'i', 'Neutral Tap Position LV2', py_name='ntapneu_l2'),
        DgsProperty('ntapneu_l3', 'i', 'Neutral Tap Position LV3', py_name='ntapneu_l3'),

        DgsProperty('dutap_h0', 'r', 'Tap Step HV in percent', py_name='dutap_h0'),
        DgsProperty('dutap_l1', 'r', 'Tap Step LV1 in percent', py_name='dutap_l1'),
        DgsProperty('dutap_l2', 'r', 'Tap Step LV2 in percent', py_name='dutap_l2'),
        DgsProperty('dutap_l3', 'r', 'Tap Step LV3 in percent', py_name='dutap_l3'),

        DgsProperty('phitr_h0', 'r', 'Phase Shift HV in deg', py_name='phitr_h0'),
        DgsProperty('phitr_l1', 'r', 'Phase Shift LV1 in deg', py_name='phitr_l1'),
        DgsProperty('phitr_l2', 'r', 'Phase Shift LV2 in deg', py_name='phitr_l2'),
        DgsProperty('phitr_l3', 'r', 'Phase Shift LV3 in deg', py_name='phitr_l3'),

        DgsProperty('oltc_h0', 'i', 'OLTC Available HV', py_name='oltc_h0'),
        DgsProperty('oltc_l1', 'i', 'OLTC Available LV1', py_name='oltc_l1'),
        DgsProperty('oltc_l2', 'i', 'OLTC Available LV2', py_name='oltc_l2'),
        DgsProperty('oltc_l3', 'i', 'OLTC Available LV3', py_name='oltc_l3'),

        DgsProperty('uk0_h0l1', 'r', 'Zero Sequence Short-Circuit Voltage HV-LV1 in percent', py_name='uk0_h0l1'),
        DgsProperty('uk0_h0l2', 'r', 'Zero Sequence Short-Circuit Voltage HV-LV2 in percent', py_name='uk0_h0l2'),
        DgsProperty('uk0_h0l3', 'r', 'Zero Sequence Short-Circuit Voltage HV-LV3 in percent', py_name='uk0_h0l3'),
        DgsProperty('uk0_l1l2', 'r', 'Zero Sequence Short-Circuit Voltage LV1-LV2 in percent', py_name='uk0_l1l2'),
        DgsProperty('uk0_l1l3', 'r', 'Zero Sequence Short-Circuit Voltage LV1-LV3 in percent', py_name='uk0_l1l3'),
        DgsProperty('uk0_l2l3', 'r', 'Zero Sequence Short-Circuit Voltage LV2-LV3 in percent', py_name='uk0_l2l3'),

        DgsProperty('ukr0_h0l1', 'r', 'Zero Sequence Resistive Short-Circuit Voltage HV-LV1 in percent',
                    py_name='ukr0_h0l1'),
        DgsProperty('ukr0_h0l2', 'r', 'Zero Sequence Resistive Short-Circuit Voltage HV-LV2 in percent',
                    py_name='ukr0_h0l2'),
        DgsProperty('ukr0_h0l3', 'r', 'Zero Sequence Resistive Short-Circuit Voltage HV-LV3 in percent',
                    py_name='ukr0_h0l3'),
        DgsProperty('ukr0_l1l2', 'r', 'Zero Sequence Resistive Short-Circuit Voltage LV1-LV2 in percent',
                    py_name='ukr0_l1l2'),
        DgsProperty('ukr0_l1l3', 'r', 'Zero Sequence Resistive Short-Circuit Voltage LV1-LV3 in percent',
                    py_name='ukr0_l1l3'),
        DgsProperty('ukr0_l2l3', 'r', 'Zero Sequence Resistive Short-Circuit Voltage LV2-LV3 in percent',
                    py_name='ukr0_l2l3'),

        DgsProperty('ukr_h0l1', 'r', 'Resistive Short-Circuit Voltage HV-LV1 in percent', py_name='ukr_h0l1'),
        DgsProperty('ukr_h0l2', 'r', 'Resistive Short-Circuit Voltage HV-LV2 in percent', py_name='ukr_h0l2'),
        DgsProperty('ukr_h0l3', 'r', 'Resistive Short-Circuit Voltage HV-LV3 in percent', py_name='ukr_h0l3'),
        DgsProperty('ukr_l1l2', 'r', 'Resistive Short-Circuit Voltage LV1-LV2 in percent', py_name='ukr_l1l2'),
        DgsProperty('ukr_l1l3', 'r', 'Resistive Short-Circuit Voltage LV1-LV3 in percent', py_name='ukr_l1l3'),
        DgsProperty('ukr_l2l3', 'r', 'Resistive Short-Circuit Voltage LV2-LV3 in percent', py_name='ukr_l2l3'),

        DgsProperty('xtor_h0l1', 'r', 'X/R Ratio HV-LV1', py_name='xtor_h0l1'),
        DgsProperty('xtor_h0l2', 'r', 'X/R Ratio HV-LV2', py_name='xtor_h0l2'),
        DgsProperty('xtor_h0l3', 'r', 'X/R Ratio HV-LV3', py_name='xtor_h0l3'),
        DgsProperty('xtor_l1l2', 'r', 'X/R Ratio LV1-LV2', py_name='xtor_l1l2'),
        DgsProperty('xtor_l1l3', 'r', 'X/R Ratio LV1-LV3', py_name='xtor_l1l3'),
        DgsProperty('xtor_l2l3', 'r', 'X/R Ratio LV2-LV3', py_name='xtor_l2l3'),

        DgsProperty('r1pu_h0l1', 'r', 'Positive Sequence Resistance HV-LV1 in p.u.', py_name='r1pu_h0l1'),
        DgsProperty('r1pu_h0l2', 'r', 'Positive Sequence Resistance HV-LV2 in p.u.', py_name='r1pu_h0l2'),
        DgsProperty('r1pu_h0l3', 'r', 'Positive Sequence Resistance HV-LV3 in p.u.', py_name='r1pu_h0l3'),
        DgsProperty('r1pu_l1l2', 'r', 'Positive Sequence Resistance LV1-LV2 in p.u.', py_name='r1pu_l1l2'),
        DgsProperty('r1pu_l1l3', 'r', 'Positive Sequence Resistance LV1-LV3 in p.u.', py_name='r1pu_l1l3'),
        DgsProperty('r1pu_l2l3', 'r', 'Positive Sequence Resistance LV2-LV3 in p.u.', py_name='r1pu_l2l3'),

        DgsProperty('x1pu_h0l1', 'r', 'Positive Sequence Reactance HV-LV1 in p.u.', py_name='x1pu_h0l1'),
        DgsProperty('x1pu_h0l2', 'r', 'Positive Sequence Reactance HV-LV2 in p.u.', py_name='x1pu_h0l2'),
        DgsProperty('x1pu_h0l3', 'r', 'Positive Sequence Reactance HV-LV3 in p.u.', py_name='x1pu_h0l3'),
        DgsProperty('x1pu_l1l2', 'r', 'Positive Sequence Reactance LV1-LV2 in p.u.', py_name='x1pu_l1l2'),
        DgsProperty('x1pu_l1l3', 'r', 'Positive Sequence Reactance LV1-LV3 in p.u.', py_name='x1pu_l1l3'),
        DgsProperty('x1pu_l2l3', 'r', 'Positive Sequence Reactance LV2-LV3 in p.u.', py_name='x1pu_l2l3'),

        DgsProperty('r0pu_h0', 'r', 'Zero Sequence Resistance HV in p.u.', py_name='r0pu_h0'),
        DgsProperty('r0pu_l1', 'r', 'Zero Sequence Resistance LV1 in p.u.', py_name='r0pu_l1'),
        DgsProperty('r0pu_l2', 'r', 'Zero Sequence Resistance LV2 in p.u.', py_name='r0pu_l2'),
        DgsProperty('r0pu_l3', 'r', 'Zero Sequence Resistance LV3 in p.u.', py_name='r0pu_l3'),

        DgsProperty('x0pu_h0', 'r', 'Zero Sequence Reactance HV in p.u.', py_name='x0pu_h0'),
        DgsProperty('x0pu_l1', 'r', 'Zero Sequence Reactance LV1 in p.u.', py_name='x0pu_l1'),
        DgsProperty('x0pu_l2', 'r', 'Zero Sequence Reactance LV2 in p.u.', py_name='x0pu_l2'),
        DgsProperty('x0pu_l3', 'r', 'Zero Sequence Reactance LV3 in p.u.', py_name='x0pu_l3'),

        DgsProperty('bm1', 'r', 'Positive Sequence Magnetizing Susceptance in p.u.', py_name='bm1'),
        DgsProperty('gm1', 'r', 'Positive Sequence Magnetizing Conductance in p.u.', py_name='gm1'),

        DgsProperty('desc:0', 'a', 'Description Line 0', py_name='desc_0'),
        DgsProperty('doc_id', 'p', 'Document Reference', py_name='doc_id'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.inputData: int = 0

        self.pfe: float = 0.0
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""

        self.trcon_h0: str = ""
        self.trcon_l1: str = ""
        self.trcon_l2: str = ""
        self.trcon_l3: str = ""
        self.vecgrp: str = ""

        self.ansiclass: str = ""
        self.manuf: str = ""
        self.appr_modby: str = ""
        self.appr_modif: int = 0

        self.sn_h0: float = 0.0
        self.sn_l1: float = 0.0
        self.sn_l2: float = 0.0
        self.sn_l3: float = 0.0

        self.un_h0: float = 0.0
        self.un_l1: float = 0.0
        self.un_l2: float = 0.0
        self.un_l3: float = 0.0

        self.uk_h0l1: float = 0.0
        self.uk_h0l2: float = 0.0
        self.uk_h0l3: float = 0.0
        self.uk_l1l2: float = 0.0
        self.uk_l1l3: float = 0.0
        self.uk_l2l3: float = 0.0

        self.pcu_h0l1: float = 0.0
        self.pcu_h0l2: float = 0.0
        self.pcu_h0l3: float = 0.0
        self.pcu_l1l2: float = 0.0
        self.pcu_l1l3: float = 0.0
        self.pcu_l2l3: float = 0.0

        self.uk_h0: float = 0.0
        self.uk_l1: float = 0.0
        self.uk_l2: float = 0.0
        self.uk_l3: float = 0.0

        self.pcu_h0: float = 0.0
        self.pcu_l1: float = 0.0
        self.pcu_l2: float = 0.0
        self.pcu_l3: float = 0.0

        self.curmag: float = 0.0
        self.cur0mag: float = 0.0

        self.ntapmin_h0: int = 0
        self.ntapmin_l1: int = 0
        self.ntapmin_l2: int = 0
        self.ntapmin_l3: int = 0

        self.ntapmax_h0: int = 0
        self.ntapmax_l1: int = 0
        self.ntapmax_l2: int = 0
        self.ntapmax_l3: int = 0

        self.ntapneu_h0: int = 0
        self.ntapneu_l1: int = 0
        self.ntapneu_l2: int = 0
        self.ntapneu_l3: int = 0

        self.dutap_h0: float = 0.0
        self.dutap_l1: float = 0.0
        self.dutap_l2: float = 0.0
        self.dutap_l3: float = 0.0

        self.phitr_h0: float = 0.0
        self.phitr_l1: float = 0.0
        self.phitr_l2: float = 0.0
        self.phitr_l3: float = 0.0

        self.oltc_h0: int = 0
        self.oltc_l1: int = 0
        self.oltc_l2: int = 0
        self.oltc_l3: int = 0

        self.uk0_h0l1: float = 0.0
        self.uk0_h0l2: float = 0.0
        self.uk0_h0l3: float = 0.0
        self.uk0_l1l2: float = 0.0
        self.uk0_l1l3: float = 0.0
        self.uk0_l2l3: float = 0.0

        self.ukr0_h0l1: float = 0.0
        self.ukr0_h0l2: float = 0.0
        self.ukr0_h0l3: float = 0.0
        self.ukr0_l1l2: float = 0.0
        self.ukr0_l1l3: float = 0.0
        self.ukr0_l2l3: float = 0.0

        self.ukr_h0l1: float = 0.0
        self.ukr_h0l2: float = 0.0
        self.ukr_h0l3: float = 0.0
        self.ukr_l1l2: float = 0.0
        self.ukr_l1l3: float = 0.0
        self.ukr_l2l3: float = 0.0

        self.xtor_h0l1: float = 0.0
        self.xtor_h0l2: float = 0.0
        self.xtor_h0l3: float = 0.0
        self.xtor_l1l2: float = 0.0
        self.xtor_l1l3: float = 0.0
        self.xtor_l2l3: float = 0.0

        self.r1pu_h0l1: float = 0.0
        self.r1pu_h0l2: float = 0.0
        self.r1pu_h0l3: float = 0.0
        self.r1pu_l1l2: float = 0.0
        self.r1pu_l1l3: float = 0.0
        self.r1pu_l2l3: float = 0.0

        self.x1pu_h0l1: float = 0.0
        self.x1pu_h0l2: float = 0.0
        self.x1pu_h0l3: float = 0.0
        self.x1pu_l1l2: float = 0.0
        self.x1pu_l1l3: float = 0.0
        self.x1pu_l2l3: float = 0.0

        self.r0pu_h0: float = 0.0
        self.r0pu_l1: float = 0.0
        self.r0pu_l2: float = 0.0
        self.r0pu_l3: float = 0.0

        self.x0pu_h0: float = 0.0
        self.x0pu_l1: float = 0.0
        self.x0pu_l2: float = 0.0
        self.x0pu_l3: float = 0.0

        self.bm1: float = 0.0
        self.gm1: float = 0.0

        self.desc_0: str = ""
        self.doc_id: str = ""


# ----------------------------------------------------------------------------------------------------------------------
# Overhead line modelling (PowerFactory: conductor / tower / line coupling)
# ----------------------------------------------------------------------------------------------------------------------


def _parse_dgs_size(raw: str | None) -> int:
    """Read one exported container size, treating a malformed value as empty.

    :param raw: Raw DGS text.
    :return: Non-negative size, or 0 when the cell is empty or not a finite integer.
    """
    value: float | str | None = _parse_elm_dsl_param_value(raw)
    if isinstance(value, float) and math.isfinite(value) and value >= 0.0 and value == int(value):
        return int(value)
    else:
        return 0


def _parse_dgs_text_array(parts: List[str], header_map: Dict[str, int], name: str) -> List[str]:
    """Read an ordered string array, preserving empty slots and cell contents.

    :param parts: Split DGS row.
    :param header_map: Column names and indices.
    :param name: Attribute name.
    :return: Strings in source order, or an empty list for an invalid size.
    """
    raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
    if raw_size is None or raw_size.strip() in {"", "*"}:
        size: int = _infer_dgs_vector_size(header_map, name)
    else:
        size = _parse_dgs_size(raw_size)
    values: List[str] = list()
    if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
        for index in range(size):
            raw: str | None = _dgs_get(parts, header_map, f"{name}:{index}")
            values.append(raw if raw is not None else "")
    else:
        pass
    return values


def _parse_dgs_reference_vector(parts: List[str], header_map: Dict[str, int], name: str) -> List[str | None]:
    """Read an ordered reference vector while retaining empty slots.

    :param parts: Split DGS row.
    :param header_map: Column names and indices.
    :param name: Attribute name.
    :return: References in source order, or an empty list for an invalid size.
    """
    raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
    if raw_size is None or raw_size.strip() in {"", "*"}:
        size: int = _infer_dgs_vector_size(header_map, name)
    else:
        size = _parse_dgs_size(raw_size)
    values: List[str | None] = list()
    if size <= len(header_map) and _infer_dgs_vector_size(header_map, name) <= len(header_map):
        for index in range(size):
            raw: str | None = _dgs_get(parts, header_map, f"{name}:{index}")
            values.append(raw.strip() if raw is not None and raw.strip() not in {"", "*"} else None)
    else:
        pass
    return values


def _parse_dgs_string_vector(parts: List[str], header_map: Dict[str, int], name: str) -> str | None:
    """Read a scalar or row-vector string while preserving each line's whitespace.

    :param parts: Split DGS row.
    :param header_map: Column names and indices.
    :param name: Attribute name.
    :return: Joined text, or None when no column is present or its size is invalid.
    """
    scalar: str | None = _dgs_get(parts, header_map, name)
    if scalar is not None:
        return scalar
    else:
        raw_size: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
    if raw_size is None:
        return None
    else:
        count: int = _parse_dgs_size(raw_size)
    if count > len(header_map):
        return None
    else:
        lines: List[str] = list()
        for index in range(count):
            value: str | None = _dgs_get(parts, header_map, f"{name}:{index}")
            lines.append(value if value is not None else "")
        return "\n".join(lines)


def _parse_dgs_real_matrix(
        parts: List[str],
        header_map: Dict[str, int],
        field_name: str,
) -> List[List[float | None]]:
    """Read one exported ``name:SIZEROW``/``name:SIZECOL`` real matrix.

    :param parts: Split DGS row.
    :param header_map: Column index by exported header key.
    :param field_name: Matrix attribute name, e.g. ``matrix`` or ``M``.
    :return: Rows of values; an empty or malformed cell is ``None``.
    """
    n_rows: int = _parse_dgs_size(_dgs_get(parts, header_map, f'{field_name}:SIZEROW'))
    n_cols: int = _parse_dgs_size(_dgs_get(parts, header_map, f'{field_name}:SIZECOL'))
    rows: List[List[float | None]] = list()
    if n_rows > len(header_map) or n_cols > len(header_map) or n_rows * n_cols > len(header_map):
        # Sizes beyond the exported cells are malformed and read as empty
        return rows
    else:
        pass
    for i in range(n_rows):
        row: List[float | None] = list()
        for j in range(n_cols):
            # A malformed cell is unknown: the characteristic using it is then
            # left out and only its root fails closed.
            value: float | str | None = _parse_elm_dsl_param_value(
                _dgs_get(parts, header_map, f'{field_name}:{i}:{j}')
            )
            if isinstance(value, float):
                row.append(value)
            else:
                row.append(None)
        rows.append(row)
    return rows


def _dgs_get(parts: List[str], header_map: Dict[str, int], key: str) -> str | None:
    """Get the raw column value for a given DGS key."""
    idx = header_map.get(key)
    if idx is None:
        return None
    if 0 <= idx < len(parts):
        return parts[idx]
    return None


def _dgs_symbol_text(parts: List[str], header_map: Dict[str, int], name: str) -> str | None:
    """Read symbol lists exported either as a scalar or a string vector.

    PF export definitions can encode the same symbol list in ``cInput`` or
    ``cInput:0`` (and further rows). Prefer the nonempty scalar when both are
    present. Honor a declared row count so padding cannot introduce symbols.
    """
    scalar = _dgs_get(parts, header_map, name)
    if scalar is not None and scalar.strip() not in {'', '*'}:
        return scalar
    raw_size = _dgs_get(parts, header_map, name + ':SIZEROW')
    try:
        size = max(0, int(float(raw_size))) if raw_size is not None else None
    except (ValueError, OverflowError):
        size = None
    if size is None:
        size = _infer_dgs_vector_size(header_map, name)
    values = []
    for index in range(size):
        value = _dgs_get(parts, header_map, f'{name}:{index}')
        if value is not None and value.strip() not in {'', '*'}:
            values.append(value)
    return ','.join(values) if values else None


def _infer_dgs_vector_size(header_map: Dict[str, int], vector_name: str) -> int:
    """Infer positional vector width from numbered DGS header columns."""
    maximum_index: int = -1
    prefix: str = f"{vector_name}:"
    header_key: str
    for header_key in header_map:
        if header_key.startswith(prefix):
            raw_index: str = header_key[len(prefix):]
            if raw_index.isdigit():
                maximum_index = max(maximum_index, int(raw_index))
            else:
                pass
        else:
            pass
    return maximum_index + 1


def _parse_dgs_bounded_float_vector(parts: List[str], header_map: Dict[str, int], name: str,
                                    limit: int) -> List[float | None]:
    """Read a numeric vector only when its declared and inferred sizes are bounded.

    :param parts: Split DGS record.
    :param header_map: Column names and their indices.
    :param name: Vector field name.
    :param limit: Maximum accepted vector length.
    :return: Parsed values, or an empty list for an invalid size.
    """
    raw: str | None = _dgs_get(parts, header_map, f"{name}:SIZEROW")
    inferred: int = _infer_dgs_vector_size(header_map, name)
    if raw is None or raw.strip() in {"", "*"}:
        size: int = inferred
    else:
        value: float | str | None = _parse_elm_dsl_param_value(raw)
        if not isinstance(value, float) or not math.isfinite(value) or value < 0 or value != int(value):
            return list()
        else:
            size = int(value)
    if size > limit or inferred > limit:
        return list()
    else:
        return _parse_dgs_float_vector(parts, header_map, name)


def _parse_dgs_float_vector(
        parts: List[str],
        header_map: Dict[str, int],
        vector_name: str,
) -> List[float | None]:
    """Parse one positional numeric vector while retaining empty slots."""
    raw_size: str | None = _dgs_get(
        parts,
        header_map,
        f"{vector_name}:SIZEROW",
    )
    if raw_size is None or raw_size.strip() in {"", "*"}:
        vector_size: int = _infer_dgs_vector_size(header_map, vector_name)
    else:
        try:
            vector_size = max(0, int(float(raw_size.replace(",", "."))))
        except (OverflowError, ValueError):
            vector_size = _infer_dgs_vector_size(header_map, vector_name)
    values: List[float | None] = [None] * vector_size
    vector_index: int
    for vector_index in range(vector_size):
        raw_value: str | None = _dgs_get(
            parts,
            header_map,
            f"{vector_name}:{vector_index}",
        )
        if raw_value is None or raw_value.strip() in {"", "*"}:
            pass
        else:
            try:
                parsed_value: float = float(raw_value.replace(",", "."))
                if math.isfinite(parsed_value):
                    values[vector_index] = parsed_value
                else:
                    pass
            except ValueError:
                pass
    return values


class TypCon(DGSElement):
    """PowerFactory conductor type (TypCon) mapped to VeraGrid Wire."""
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "uline",
        "sline",
        "ncsub",
        "dsubc",
        "rpha",
        "diaco",
        "diatub",
        "mlei",
        "iModel",
    )

    element_type = 'TypCon'

    properties_list = [
        DgsProperty(name='ID', dgs_type='a:40', description='Unique identifier for DGS file', py_name='ID'),
        DgsProperty(name='OP', dgs_type='a:1', description='Operation', py_name='OP'),
        DgsProperty(name='loc_name', dgs_type='a:80', description='Name', py_name='loc_name'),
        DgsProperty(name='fold_id', dgs_type='p', description='In Folder', py_name='fold_id'),
        DgsProperty(name='uline', dgs_type='r', description='Rated Voltage in kV', py_name='uline'),
        DgsProperty(name='sline', dgs_type='r', description='Rated Current in kA', py_name='sline'),
        DgsProperty(name='ncsub', dgs_type='i', description='Number of Subconductors', py_name='ncsub'),
        DgsProperty(name='dsubc', dgs_type='r', description='Bundle Spacing in m', py_name='dsubc'),
        DgsProperty(name='rpha', dgs_type='r', description='DC-Resistance (20C) in Ohm/km', py_name='rpha'),
        DgsProperty(name='diaco', dgs_type='r', description='Outer Diameter in mm', py_name='diaco'),
        DgsProperty(name='diatub', dgs_type='r', description='Inner Diameter in mm', py_name='diatub'),
        DgsProperty(name='mlei', dgs_type='a:20', description='Conductor Material', py_name='mlei'),
        DgsProperty(name='iModel', dgs_type='i', description='Solid or Tubular conductor', py_name='iModel'),
    ]

    def __init__(self):
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str | None = None
        self.uline: float = 0.0
        self.sline: float = 0.0
        self.ncsub: int = 1
        self.dsubc: float = 0.0
        self.rpha: float = 0.0
        self.diaco: float = 0.0
        self.diatub: float = 0.0
        self.mlei: str = ''
        self.iModel: int = 1


class TypCabmult(DGSElement):
    """PowerFactory multicore cable type and its stored construction data."""

    __slots__ = (
        "ID",
        "fold_id",
        "loc_name",
        "chr_name",
        "for_name",
        "dat_src",
        "gnrl_modby",
        "typCon",
        "iopt_cores",
        "manuf",
        "appr_modby",
        "iSchemeStatus",
        "iopt_neutral",
        "iopt_type",
        "nphase",
        "has_ins2",
        "has_ins3",
        "has_arm",
        "has_sht",
        "has_shtcor",
        "has_scco",
        "has_scio",
        "adv_scco",
        "adv_scio",
        "has_ins2_c",
        "has_ins3_c",
        "has_arm_c",
        "has_sht_c",
        "has_scco_c",
        "has_scio_c",
        "appr_status",
        "iopt_armtyp",
        "fr_pipetype",
        "iopt_treated",
        "iopt_filler",
        "iopt_belted",
        "iopt_screen",
        "frmintercl",
        "frmOilDct",
        "cndRhoUsr",
        "numaw",
        "numat",
        "frmShtCorrug",
        "numew",
        "insRhoUsr",
        "frmArmourTyp",
        "iShtScreen",
        "frmScreenTyp",
        "diaTube",
        "diam_mltc",
        "shtd_eff",
        "diaCon",
        "thSht",
        "thArm",
        "thSht_c",
        "thArm_c",
        "uline",
        "Ithr",
        "rad_pipe",
        "th_pipe",
        "my_pipe",
        "epsr_fil",
        "rho_pipe",
        "th_ins",
        "epsr_ins",
        "pipeThermRes",
        "tmax",
        "tmax_screen",
        "rtemp",
        "eps_emiss",
        "vgauge",
        "tcrit",
        "thk_belt",
        "tshc",
        "ks",
        "kp",
        "As",
        "layf",
        "thkOilDct",
        "llaycc",
        "cndOutRho",
        "diaaw",
        "thkaw",
        "thkat",
        "wdthat",
        "gapat",
        "llayaw",
        "llayat",
        "betaArm",
        "gammaArm",
        "wvHt",
        "wvLt",
        "diaew",
        "thkew",
        "llayew",
        "insOutRho",
        "gnrl_modif",
        "appr_modif",
        "root_id",
        "FreqChar",
        "doc_id",
        "raw_pfd_payload",
        "thIns",
        "rho",
        "my",
        "rho_c",
        "my_c",
        "epsr",
        "tand",
        "thIns_c",
        "epsr_c",
        "tand_c",
        "rhoT",
        "rhoT_c",
        "Cf",
        "ralpha",
        "Cf_c",
        "ralpha_c",
        "rhoSc",
        "mySc",
        "epsrSc",
        "thSc",
        "rhoSc_c",
        "mySc_c",
        "epsrSc_c",
        "thSc_c",
        "materialCond",
        "materialCond_c",
        "materialIns",
        "materialIns_c",
        "Polar_c",
        "typemetadata_version",
        "typemetadata_key",
        "typemetadata_changeLog",
        "desc",
    )
    element_type = "TypCabmult"
    vector_names: tuple[str, ...] = (
        'thIns',
        'rho',
        'my',
        'rho_c',
        'my_c',
        'epsr',
        'tand',
        'thIns_c',
        'epsr_c',
        'tand_c',
        'rhoT',
        'rhoT_c',
        'Cf',
        'ralpha',
        'Cf_c',
        'ralpha_c',
        'rhoSc',
        'mySc',
        'epsrSc',
        'thSc',
        'rhoSc_c',
        'mySc_c',
        'epsrSc_c',
        'thSc_c',
        'materialCond',
        'materialCond_c',
        'materialIns',
        'materialIns_c',
    )
    matrix_names: tuple[str, ...] = ('Polar_c',)
    text_names: tuple[str, ...] = ('typemetadata_version', 'typemetadata_key', 'typemetadata_changeLog', 'desc')
    properties_list = [
        DgsProperty("ID", "a:40", "Object identifier", py_name="ID"),
        DgsProperty("fold_id", "p", "Parent", py_name="fold_id"),
        DgsProperty("loc_name", "a:80", "PowerFactory field loc_name", py_name="loc_name"),
        DgsProperty("chr_name", "a:40", "PowerFactory field chr_name", py_name="chr_name"),
        DgsProperty("for_name", "a:100", "PowerFactory field for_name", py_name="for_name"),
        DgsProperty("dat_src", "a:6", "PowerFactory field dat_src", py_name="dat_src"),
        DgsProperty("gnrl_modby", "a:80", "PowerFactory field gnrl_modby", py_name="gnrl_modby"),
        DgsProperty("typCon", "a:8", "PowerFactory field typCon", py_name="typCon"),
        DgsProperty("iopt_cores", "a:8", "PowerFactory field iopt_cores", py_name="iopt_cores"),
        DgsProperty("manuf", "a:40", "PowerFactory field manuf", py_name="manuf"),
        DgsProperty("appr_modby", "a:80", "PowerFactory field appr_modby", py_name="appr_modby"),
        DgsProperty("iSchemeStatus", "i", "PowerFactory field iSchemeStatus", py_name="iSchemeStatus"),
        DgsProperty("iopt_neutral", "i", "PowerFactory field iopt_neutral", py_name="iopt_neutral"),
        DgsProperty("iopt_type", "i", "PowerFactory field iopt_type", py_name="iopt_type"),
        DgsProperty("nphase", "i", "PowerFactory field nphase", py_name="nphase"),
        DgsProperty("has_ins2", "i", "PowerFactory field has_ins2", py_name="has_ins2"),
        DgsProperty("has_ins3", "i", "PowerFactory field has_ins3", py_name="has_ins3"),
        DgsProperty("has_arm", "i", "PowerFactory field has_arm", py_name="has_arm"),
        DgsProperty("has_sht", "i", "PowerFactory field has_sht", py_name="has_sht"),
        DgsProperty("has_shtcor", "i", "PowerFactory field has_shtcor", py_name="has_shtcor"),
        DgsProperty("has_scco", "i", "PowerFactory field has_scco", py_name="has_scco"),
        DgsProperty("has_scio", "i", "PowerFactory field has_scio", py_name="has_scio"),
        DgsProperty("adv_scco", "i", "PowerFactory field adv_scco", py_name="adv_scco"),
        DgsProperty("adv_scio", "i", "PowerFactory field adv_scio", py_name="adv_scio"),
        DgsProperty("has_ins2_c", "i", "PowerFactory field has_ins2_c", py_name="has_ins2_c"),
        DgsProperty("has_ins3_c", "i", "PowerFactory field has_ins3_c", py_name="has_ins3_c"),
        DgsProperty("has_arm_c", "i", "PowerFactory field has_arm_c", py_name="has_arm_c"),
        DgsProperty("has_sht_c", "i", "PowerFactory field has_sht_c", py_name="has_sht_c"),
        DgsProperty("has_scco_c", "i", "PowerFactory field has_scco_c", py_name="has_scco_c"),
        DgsProperty("has_scio_c", "i", "PowerFactory field has_scio_c", py_name="has_scio_c"),
        DgsProperty("appr_status", "i", "PowerFactory field appr_status", py_name="appr_status"),
        DgsProperty("iopt_armtyp", "i", "PowerFactory field iopt_armtyp", py_name="iopt_armtyp"),
        DgsProperty("fr_pipetype", "i", "PowerFactory field fr_pipetype", py_name="fr_pipetype"),
        DgsProperty("iopt_treated", "i", "PowerFactory field iopt_treated", py_name="iopt_treated"),
        DgsProperty("iopt_filler", "i", "PowerFactory field iopt_filler", py_name="iopt_filler"),
        DgsProperty("iopt_belted", "i", "PowerFactory field iopt_belted", py_name="iopt_belted"),
        DgsProperty("iopt_screen", "i", "PowerFactory field iopt_screen", py_name="iopt_screen"),
        DgsProperty("frmintercl", "i", "PowerFactory field frmintercl", py_name="frmintercl"),
        DgsProperty("frmOilDct", "i", "PowerFactory field frmOilDct", py_name="frmOilDct"),
        DgsProperty("cndRhoUsr", "i", "PowerFactory field cndRhoUsr", py_name="cndRhoUsr"),
        DgsProperty("numaw", "i", "PowerFactory field numaw", py_name="numaw"),
        DgsProperty("numat", "i", "PowerFactory field numat", py_name="numat"),
        DgsProperty("frmShtCorrug", "i", "PowerFactory field frmShtCorrug", py_name="frmShtCorrug"),
        DgsProperty("numew", "i", "PowerFactory field numew", py_name="numew"),
        DgsProperty("insRhoUsr", "i", "PowerFactory field insRhoUsr", py_name="insRhoUsr"),
        DgsProperty("frmArmourTyp", "i", "PowerFactory field frmArmourTyp", py_name="frmArmourTyp"),
        DgsProperty("iShtScreen", "i", "PowerFactory field iShtScreen", py_name="iShtScreen"),
        DgsProperty("frmScreenTyp", "i", "PowerFactory field frmScreenTyp", py_name="frmScreenTyp"),
        DgsProperty("diaTube", "r", "PowerFactory field diaTube", py_name="diaTube"),
        DgsProperty("diam_mltc", "r", "PowerFactory field diam_mltc", py_name="diam_mltc"),
        DgsProperty("shtd_eff", "r", "PowerFactory field shtd_eff", py_name="shtd_eff"),
        DgsProperty("diaCon", "r", "PowerFactory field diaCon", py_name="diaCon"),
        DgsProperty("thSht", "r", "PowerFactory field thSht", py_name="thSht"),
        DgsProperty("thArm", "r", "PowerFactory field thArm", py_name="thArm"),
        DgsProperty("thSht_c", "r", "PowerFactory field thSht_c", py_name="thSht_c"),
        DgsProperty("thArm_c", "r", "PowerFactory field thArm_c", py_name="thArm_c"),
        DgsProperty("uline", "r", "PowerFactory field uline", py_name="uline"),
        DgsProperty("Ithr", "r", "PowerFactory field Ithr", py_name="Ithr"),
        DgsProperty("rad_pipe", "r", "PowerFactory field rad_pipe", py_name="rad_pipe"),
        DgsProperty("th_pipe", "r", "PowerFactory field th_pipe", py_name="th_pipe"),
        DgsProperty("my_pipe", "r", "PowerFactory field my_pipe", py_name="my_pipe"),
        DgsProperty("epsr_fil", "r", "PowerFactory field epsr_fil", py_name="epsr_fil"),
        DgsProperty("rho_pipe", "r", "PowerFactory field rho_pipe", py_name="rho_pipe"),
        DgsProperty("th_ins", "r", "PowerFactory field th_ins", py_name="th_ins"),
        DgsProperty("epsr_ins", "r", "PowerFactory field epsr_ins", py_name="epsr_ins"),
        DgsProperty("pipeThermRes", "r", "PowerFactory field pipeThermRes", py_name="pipeThermRes"),
        DgsProperty("tmax", "r", "PowerFactory field tmax", py_name="tmax"),
        DgsProperty("tmax_screen", "r", "PowerFactory field tmax_screen", py_name="tmax_screen"),
        DgsProperty("rtemp", "r", "PowerFactory field rtemp", py_name="rtemp"),
        DgsProperty("eps_emiss", "r", "PowerFactory field eps_emiss", py_name="eps_emiss"),
        DgsProperty("vgauge", "r", "PowerFactory field vgauge", py_name="vgauge"),
        DgsProperty("tcrit", "r", "PowerFactory field tcrit", py_name="tcrit"),
        DgsProperty("thk_belt", "r", "PowerFactory field thk_belt", py_name="thk_belt"),
        DgsProperty("tshc", "r", "PowerFactory field tshc", py_name="tshc"),
        DgsProperty("ks", "r", "PowerFactory field ks", py_name="ks"),
        DgsProperty("kp", "r", "PowerFactory field kp", py_name="kp"),
        DgsProperty("As", "r", "PowerFactory field As", py_name="As"),
        DgsProperty("layf", "r", "PowerFactory field layf", py_name="layf"),
        DgsProperty("thkOilDct", "r", "PowerFactory field thkOilDct", py_name="thkOilDct"),
        DgsProperty("llaycc", "r", "PowerFactory field llaycc", py_name="llaycc"),
        DgsProperty("cndOutRho", "r", "PowerFactory field cndOutRho", py_name="cndOutRho"),
        DgsProperty("diaaw", "r", "PowerFactory field diaaw", py_name="diaaw"),
        DgsProperty("thkaw", "r", "PowerFactory field thkaw", py_name="thkaw"),
        DgsProperty("thkat", "r", "PowerFactory field thkat", py_name="thkat"),
        DgsProperty("wdthat", "r", "PowerFactory field wdthat", py_name="wdthat"),
        DgsProperty("gapat", "r", "PowerFactory field gapat", py_name="gapat"),
        DgsProperty("llayaw", "r", "PowerFactory field llayaw", py_name="llayaw"),
        DgsProperty("llayat", "r", "PowerFactory field llayat", py_name="llayat"),
        DgsProperty("betaArm", "r", "PowerFactory field betaArm", py_name="betaArm"),
        DgsProperty("gammaArm", "r", "PowerFactory field gammaArm", py_name="gammaArm"),
        DgsProperty("wvHt", "r", "PowerFactory field wvHt", py_name="wvHt"),
        DgsProperty("wvLt", "r", "PowerFactory field wvLt", py_name="wvLt"),
        DgsProperty("diaew", "r", "PowerFactory field diaew", py_name="diaew"),
        DgsProperty("thkew", "r", "PowerFactory field thkew", py_name="thkew"),
        DgsProperty("llayew", "r", "PowerFactory field llayew", py_name="llayew"),
        DgsProperty("insOutRho", "r", "PowerFactory field insOutRho", py_name="insOutRho"),
        DgsProperty("gnrl_modif", "i", "PowerFactory field gnrl_modif", py_name="gnrl_modif"),
        DgsProperty("appr_modif", "i", "PowerFactory field appr_modif", py_name="appr_modif"),
        DgsProperty("root_id", "p", "PowerFactory reference root_id", py_name="root_id"),
        DgsProperty("FreqChar", "p", "PowerFactory reference FreqChar", py_name="FreqChar"),
        DgsProperty("doc_id", "p", "PowerFactory reference doc_id", py_name="doc_id"),
    ]

    def __init__(self) -> None:
        """Initialize the multicore cable fields.

        :return: None.
        """
        self.ID: str = ""
        self.fold_id: str | None = None
        self.loc_name: str = ""
        self.chr_name: str = ""
        self.for_name: str = ""
        self.dat_src: str = ""
        self.gnrl_modby: str = ""
        self.typCon: str = ""
        self.iopt_cores: str = ""
        self.manuf: str = ""
        self.appr_modby: str = ""
        self.iSchemeStatus: int = 0
        self.iopt_neutral: int = 0
        self.iopt_type: int = 0
        self.nphase: int = 0
        self.has_ins2: int = 0
        self.has_ins3: int = 0
        self.has_arm: int = 0
        self.has_sht: int = 0
        self.has_shtcor: int = 0
        self.has_scco: int = 0
        self.has_scio: int = 0
        self.adv_scco: int = 0
        self.adv_scio: int = 0
        self.has_ins2_c: int = 0
        self.has_ins3_c: int = 0
        self.has_arm_c: int = 0
        self.has_sht_c: int = 0
        self.has_scco_c: int = 0
        self.has_scio_c: int = 0
        self.appr_status: int = 0
        self.iopt_armtyp: int = 0
        self.fr_pipetype: int = 0
        self.iopt_treated: int = 0
        self.iopt_filler: int = 0
        self.iopt_belted: int = 0
        self.iopt_screen: int = 0
        self.frmintercl: int = 0
        self.frmOilDct: int = 0
        self.cndRhoUsr: int = 0
        self.numaw: int = 0
        self.numat: int = 0
        self.frmShtCorrug: int = 0
        self.numew: int = 0
        self.insRhoUsr: int = 0
        self.frmArmourTyp: int = 0
        self.iShtScreen: int = 0
        self.frmScreenTyp: int = 0
        self.diaTube: float = 0.0
        self.diam_mltc: float = 0.0
        self.shtd_eff: float = 0.0
        self.diaCon: float = 0.0
        self.thSht: float = 0.0
        self.thArm: float = 0.0
        self.thSht_c: float = 0.0
        self.thArm_c: float = 0.0
        self.uline: float = 0.0
        self.Ithr: float = 0.0
        self.rad_pipe: float = 0.0
        self.th_pipe: float = 0.0
        self.my_pipe: float = 0.0
        self.epsr_fil: float = 0.0
        self.rho_pipe: float = 0.0
        self.th_ins: float = 0.0
        self.epsr_ins: float = 0.0
        self.pipeThermRes: float = 0.0
        self.tmax: float = 0.0
        self.tmax_screen: float = 0.0
        self.rtemp: float = 0.0
        self.eps_emiss: float = 0.0
        self.vgauge: float = 0.0
        self.tcrit: float = 0.0
        self.thk_belt: float = 0.0
        self.tshc: float = 0.0
        self.ks: float = 0.0
        self.kp: float = 0.0
        self.As: float = 0.0
        self.layf: float = 0.0
        self.thkOilDct: float = 0.0
        self.llaycc: float = 0.0
        self.cndOutRho: float = 0.0
        self.diaaw: float = 0.0
        self.thkaw: float = 0.0
        self.thkat: float = 0.0
        self.wdthat: float = 0.0
        self.gapat: float = 0.0
        self.llayaw: float = 0.0
        self.llayat: float = 0.0
        self.betaArm: float = 0.0
        self.gammaArm: float = 0.0
        self.wvHt: float = 0.0
        self.wvLt: float = 0.0
        self.diaew: float = 0.0
        self.thkew: float = 0.0
        self.llayew: float = 0.0
        self.insOutRho: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.root_id: str | None = None
        self.FreqChar: str | None = None
        self.doc_id: str | None = None
        self.raw_pfd_payload: bytes | None = None
        self.thIns: List[float | None] = list()
        self.rho: List[float | None] = list()
        self.my: List[float | None] = list()
        self.rho_c: List[float | None] = list()
        self.my_c: List[float | None] = list()
        self.epsr: List[float | None] = list()
        self.tand: List[float | None] = list()
        self.thIns_c: List[float | None] = list()
        self.epsr_c: List[float | None] = list()
        self.tand_c: List[float | None] = list()
        self.rhoT: List[float | None] = list()
        self.rhoT_c: List[float | None] = list()
        self.Cf: List[float | None] = list()
        self.ralpha: List[float | None] = list()
        self.Cf_c: List[float | None] = list()
        self.ralpha_c: List[float | None] = list()
        self.rhoSc: List[float | None] = list()
        self.mySc: List[float | None] = list()
        self.epsrSc: List[float | None] = list()
        self.thSc: List[float | None] = list()
        self.rhoSc_c: List[float | None] = list()
        self.mySc_c: List[float | None] = list()
        self.epsrSc_c: List[float | None] = list()
        self.thSc_c: List[float | None] = list()
        self.materialCond: List[float | None] = list()
        self.materialCond_c: List[float | None] = list()
        self.materialIns: List[float | None] = list()
        self.materialIns_c: List[float | None] = list()
        self.Polar_c: List[List[float | None]] = list()
        self.typemetadata_version: str = ""
        self.typemetadata_key: str = ""
        self.typemetadata_changeLog: str = ""
        self.desc: str = ""

    def vectors(self) -> tuple[List[float | None], ...]:
        """Return source vectors in DGS order.

        :return: Numeric vectors.
        """
        return (
            self.thIns,
            self.rho,
            self.my,
            self.rho_c,
            self.my_c,
            self.epsr,
            self.tand,
            self.thIns_c,
            self.epsr_c,
            self.tand_c,
            self.rhoT,
            self.rhoT_c,
            self.Cf,
            self.ralpha,
            self.Cf_c,
            self.ralpha_c,
            self.rhoSc,
            self.mySc,
            self.epsrSc,
            self.thSc,
            self.rhoSc_c,
            self.mySc_c,
            self.epsrSc_c,
            self.thSc_c,
            self.materialCond,
            self.materialCond_c,
            self.materialIns,
            self.materialIns_c,
        )

    def texts(self) -> tuple[str, ...]:
        """Return source descriptions in DGS order.

        :return: Text fields.
        """
        return (self.typemetadata_version, self.typemetadata_key, self.typemetadata_changeLog, self.desc)

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypCabmult:
        """Read multicore cable vectors, geometry and metadata.

        :param line: Complete DGS record.
        :param header_map: Column names and indices.
        :return: Parsed multicore cable type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypCabmult = super().parse_line(line, header_map)
        obj.thIns = _parse_dgs_float_vector(parts, header_map, "thIns")
        obj.rho = _parse_dgs_float_vector(parts, header_map, "rho")
        obj.my = _parse_dgs_float_vector(parts, header_map, "my")
        obj.rho_c = _parse_dgs_float_vector(parts, header_map, "rho_c")
        obj.my_c = _parse_dgs_float_vector(parts, header_map, "my_c")
        obj.epsr = _parse_dgs_float_vector(parts, header_map, "epsr")
        obj.tand = _parse_dgs_float_vector(parts, header_map, "tand")
        obj.thIns_c = _parse_dgs_float_vector(parts, header_map, "thIns_c")
        obj.epsr_c = _parse_dgs_float_vector(parts, header_map, "epsr_c")
        obj.tand_c = _parse_dgs_float_vector(parts, header_map, "tand_c")
        obj.rhoT = _parse_dgs_float_vector(parts, header_map, "rhoT")
        obj.rhoT_c = _parse_dgs_float_vector(parts, header_map, "rhoT_c")
        obj.Cf = _parse_dgs_float_vector(parts, header_map, "Cf")
        obj.ralpha = _parse_dgs_float_vector(parts, header_map, "ralpha")
        obj.Cf_c = _parse_dgs_float_vector(parts, header_map, "Cf_c")
        obj.ralpha_c = _parse_dgs_float_vector(parts, header_map, "ralpha_c")
        obj.rhoSc = _parse_dgs_float_vector(parts, header_map, "rhoSc")
        obj.mySc = _parse_dgs_float_vector(parts, header_map, "mySc")
        obj.epsrSc = _parse_dgs_float_vector(parts, header_map, "epsrSc")
        obj.thSc = _parse_dgs_float_vector(parts, header_map, "thSc")
        obj.rhoSc_c = _parse_dgs_float_vector(parts, header_map, "rhoSc_c")
        obj.mySc_c = _parse_dgs_float_vector(parts, header_map, "mySc_c")
        obj.epsrSc_c = _parse_dgs_float_vector(parts, header_map, "epsrSc_c")
        obj.thSc_c = _parse_dgs_float_vector(parts, header_map, "thSc_c")
        obj.materialCond = _parse_dgs_float_vector(parts, header_map, "materialCond")
        obj.materialCond_c = _parse_dgs_float_vector(parts, header_map, "materialCond_c")
        obj.materialIns = _parse_dgs_float_vector(parts, header_map, "materialIns")
        obj.materialIns_c = _parse_dgs_float_vector(parts, header_map, "materialIns_c")
        obj.Polar_c = _parse_dgs_real_matrix(parts, header_map, "Polar_c")
        obj.typemetadata_version = _parse_dgs_string_vector(parts, header_map, "typemetadata_version") or ""
        obj.typemetadata_key = _parse_dgs_string_vector(parts, header_map, "typemetadata_key") or ""
        obj.typemetadata_changeLog = _parse_dgs_string_vector(parts, header_map, "typemetadata_changeLog") or ""
        obj.desc = _parse_dgs_string_vector(parts, header_map, "desc") or ""
        return obj


class TypCab(DGSElement):
    """PowerFactory geometrical single-core cable type."""
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "uline",
        "rpha",
        "diaCon",
        "diaTube",
        "diaCab",
        "thSht",
        "has_arm",
        "cHasEl_2",
        "thIns_SIZEROW",
        "thIns_0",
        "thIns_1",
        "thIns_2",
        "thIns",
        "crho_SIZEROW",
        "crho_0",
        "crho_1",
        "crho_2",
        "crho",
        "Cf_SIZEROW",
        "Cf_0",
        "Cf_1",
        "Cf_2",
        "Cf",
        "cepsr_SIZEROW",
        "cepsr_0",
        "cepsr_1",
        "cepsr_2",
        "cepsr",
        "ctand_SIZEROW",
        "ctand_0",
        "ctand_1",
        "ctand_2",
        "ctand",
        "my_SIZEROW",
        "my_0",
        "my_1",
        "my_2",
        "my",
        "ks",
        "kp",
        "root_id", "FreqChar", "doc_id", "materialCond", "materialIns", "pfd_rho", "pfd_epsr",
        "pfd_tand", "pfd_rhoT", "pfd_ralpha", "pfd_rhoSc", "pfd_mySc", "pfd_epsrSc", "pfd_thSc",
        "pfd_desc", "pfd_source_attributes", "raw_pfd_payload",
    )

    element_type = 'TypCab'
    properties_list = list((
        DgsProperty('FID', 'a:40', 'Unique DGS identifier', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('uline', 'r', 'Rated voltage in kV', py_name='uline'),
        DgsProperty('rpha', 'r', 'Core DC resistance at 20 C in Ohm/km', py_name='rpha', optional=True),
        DgsProperty('diaCon', 'r', 'Core outer diameter in mm', py_name='diaCon'),
        DgsProperty('diaTube', 'r', 'Core inner diameter in mm', py_name='diaTube'),
        DgsProperty('diaCab', 'r', 'Overall cable diameter in mm', py_name='diaCab', optional=True),
        DgsProperty('thSht', 'r', 'Metallic sheath thickness in mm', py_name='thSht'),
        DgsProperty('has_arm', 'i', 'Armour enabled', py_name='has_arm', optional=True),
        DgsProperty('cHasEl:2', 'i', 'Third conducting layer enabled', py_name='cHasEl_2', optional=True),
        DgsProperty('thIns:SIZEROW', 'i', 'Insulation vector size', py_name='thIns_SIZEROW'),
        DgsProperty('thIns:0', 'r', 'Insulation thickness 0', py_name='thIns_0'),
        DgsProperty('thIns:1', 'r', 'Insulation thickness 1', py_name='thIns_1'),
        DgsProperty('thIns:2', 'r', 'Insulation thickness 2', py_name='thIns_2'),
        DgsProperty('crho:SIZEROW', 'i', 'Resistivity vector size', py_name='crho_SIZEROW'),
        DgsProperty('crho:0', 'r', 'Conducting resistivity 0', py_name='crho_0', optional=True),
        DgsProperty('crho:1', 'r', 'Conducting resistivity 1', py_name='crho_1', optional=True),
        DgsProperty('crho:2', 'r', 'Conducting resistivity 2', py_name='crho_2', optional=True),
        DgsProperty('Cf:SIZEROW', 'i', 'Filling-factor vector size', py_name='Cf_SIZEROW'),
        DgsProperty('Cf:0', 'r', 'Filling factor 0', py_name='Cf_0'),
        DgsProperty('Cf:1', 'r', 'Filling factor 1', py_name='Cf_1'),
        DgsProperty('Cf:2', 'r', 'Filling factor 2', py_name='Cf_2'),
        DgsProperty('cepsr:SIZEROW', 'i', 'Permittivity vector size', py_name='cepsr_SIZEROW'),
        DgsProperty('cepsr:0', 'r', 'Relative permittivity 0', py_name='cepsr_0', optional=True),
        DgsProperty('cepsr:1', 'r', 'Relative permittivity 1', py_name='cepsr_1', optional=True),
        DgsProperty('cepsr:2', 'r', 'Relative permittivity 2', py_name='cepsr_2', optional=True),
        DgsProperty('ctand:SIZEROW', 'i', 'Loss-factor vector size', py_name='ctand_SIZEROW'),
        DgsProperty('ctand:0', 'r', 'Dielectric loss factor 0', py_name='ctand_0', optional=True),
        DgsProperty('ctand:1', 'r', 'Dielectric loss factor 1', py_name='ctand_1', optional=True),
        DgsProperty('ctand:2', 'r', 'Dielectric loss factor 2', py_name='ctand_2', optional=True),
        DgsProperty('my:SIZEROW', 'i', 'Permeability vector size', py_name='my_SIZEROW'),
        DgsProperty('my:0', 'r', 'Relative permeability 0', py_name='my_0'),
        DgsProperty('my:1', 'r', 'Relative permeability 1', py_name='my_1'),
        DgsProperty('my:2', 'r', 'Relative permeability 2', py_name='my_2'),
        DgsProperty('ks', 'r', 'Core skin-effect factor', py_name='ks'),
        DgsProperty('kp', 'r', 'Core proximity-effect factor', py_name='kp'),
        DgsProperty('root_id', 'p', 'Source root', py_name='root_id'),
        DgsProperty('FreqChar', 'p', 'Frequency characteristic', py_name='FreqChar'),
        DgsProperty('doc_id', 'p', 'Documentation', py_name='doc_id'),
    ))

    def __init__(self) -> None:
        """Create an empty typed cable row.

        :return: None.
        """
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str | None = None
        self.uline: float = 0.0
        self.rpha: float | None = None
        self.diaCon: float = 0.0
        self.diaTube: float = 0.0
        self.diaCab: float | None = None
        self.thSht: float = 0.0
        self.has_arm: int | None = None
        self.cHasEl_2: int | None = None
        self.thIns_SIZEROW: int = 0
        self.thIns_0: float = 0.0
        self.thIns_1: float = 0.0
        self.thIns_2: float = 0.0
        self.thIns: List[float] = list()
        self.crho_SIZEROW: int = 0
        self.crho_0: float | None = None
        self.crho_1: float | None = None
        self.crho_2: float | None = None
        self.crho: List[float | None] = list()
        self.Cf_SIZEROW: int = 0
        self.Cf_0: float = 0.0
        self.Cf_1: float = 0.0
        self.Cf_2: float = 0.0
        self.Cf: List[float] = list()
        self.cepsr_SIZEROW: int = 0
        self.cepsr_0: float | None = None
        self.cepsr_1: float | None = None
        self.cepsr_2: float | None = None
        self.cepsr: List[float | None] = list()
        self.ctand_SIZEROW: int = 0
        self.ctand_0: float | None = None
        self.ctand_1: float | None = None
        self.ctand_2: float | None = None
        self.ctand: List[float | None] = list()
        self.my_SIZEROW: int = 0
        self.my_0: float = 0.0
        self.my_1: float = 0.0
        self.my_2: float = 0.0
        self.my: List[float] = list()
        self.ks: float = 1.0
        self.kp: float = 1.0
        self.root_id: str | None = None
        self.FreqChar: str | None = None
        self.doc_id: str | None = None
        self.materialCond: List[float] = list()
        self.materialIns: List[float] = list()
        self.pfd_rho: List[float] = list()
        self.pfd_epsr: List[float] = list()
        self.pfd_tand: List[float] = list()
        self.pfd_rhoT: List[float] = list()
        self.pfd_ralpha: List[float] = list()
        self.pfd_rhoSc: List[float] = list()
        self.pfd_mySc: List[float] = list()
        self.pfd_epsrSc: List[float] = list()
        self.pfd_thSc: List[float] = list()
        self.pfd_desc: str = ''
        self.pfd_source_attributes: Dict[str, Any] = dict()
        self.raw_pfd_payload: bytes | None = None

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypCab:
        """Parse scalar and three-layer cable fields.

        :param line: Raw DGS row.
        :param header_map: DGS column map.
        :return: Parsed cable type.
        """
        parts: List[str] = _split_dgs_line(line)
        obj: TypCab = super().parse_line(line=line, header_map=header_map)
        obj.thIns = list((obj.thIns_0, obj.thIns_1, obj.thIns_2))
        obj.crho = list((obj.crho_0, obj.crho_1, obj.crho_2))
        obj.Cf = list((obj.Cf_0, obj.Cf_1, obj.Cf_2))
        obj.cepsr = list((obj.cepsr_0, obj.cepsr_1, obj.cepsr_2))
        obj.ctand = list((obj.ctand_0, obj.ctand_1, obj.ctand_2))
        obj.my = list((obj.my_0, obj.my_1, obj.my_2))
        obj.materialCond = _parse_dgs_float_vector(parts, header_map, 'materialCond')
        obj.materialIns = _parse_dgs_float_vector(parts, header_map, 'materialIns')
        obj.pfd_desc = _parse_dgs_string_vector(parts, header_map, 'desc') or ''
        return obj


class TypCabsys(DGSElement):
    """PowerFactory geometrical cable-system type."""
    vector_names: tuple[str, ...] = ("nphas", "dInom", "systpCct", "red", "bond", "cPtX", "cPtY",
                                     "cFormat", "cPhsDist")
    matrix_names: tuple[str, ...] = ("xy_c", "Polar_c")
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "systp",
        "frnom",
        "iopt_bur",
        "nlcir",
        "cnphas",
        "pcab_c_SIZEROW",
        "pcab_c_0",
        "pcab_c",
        "nphas_SIZEROW",
        "nphas_0",
        "nphas",
        "xy_c_SIZEROW",
        "xy_c_SIZECOL",
        "xy_c_0_0",
        "xy_c_0_1",
        "xy_c_0_2",
        "xy_c_0_3",
        "xy_c_0_4",
        "xy_c_0_5",
        "xy_c",
        "cGearth",
        "rhoEarth",
        "dInom_SIZEROW",
        "dInom_0",
        "dInom",
        "chr_name", "for_name", "dat_src", "gnrl_modby", "manuf", "appr_modby", "iSchemeStatus",
        "appr_status", "ins_pipe", "circPosInput", "fr_pipetype", "itranspo", "iequalod", "iopt_calc",
        "numFBFns", "frnomdc", "rad_pipe", "th_pipe", "my_pipe", "epsr_fil", "rho_pipe", "th_ins",
        "epsr_ins", "dep_pipe", "pipeThermRes", "alphae", "cyclenhrs", "gnrl_modif", "appr_modif",
        "root_id", "doc_id", "desc", "raw_pfd_payload", "systpCct", "red", "bond", "cPtX", "cPtY",
        "cFormat", "cPhsDist", "Polar_c",
    )

    element_type = 'TypCabsys'
    properties_list = list((
        DgsProperty('FID', 'a:40', 'Unique DGS identifier', py_name='ID'),
        DgsProperty('OP', 'a:1', 'Operation', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'In Folder', py_name='fold_id'),
        DgsProperty('systp', 'i', 'System type', py_name='systp'),
        DgsProperty('frnom', 'r', 'Nominal frequency in Hz', py_name='frnom'),
        DgsProperty('iopt_bur', 'a:6', 'Laying type', py_name='iopt_bur'),
        DgsProperty('nlcir', 'i', 'Number of circuits', py_name='nlcir'),
        DgsProperty('cnphas', 'i', 'System phase count', py_name='cnphas'),
        DgsProperty('pcab_c:SIZEROW', 'i', 'Cable pointer vector size', py_name='pcab_c_SIZEROW'),
        DgsProperty('pcab_c:0', 'p', 'Cable pointer 0', py_name='pcab_c_0'),
        DgsProperty('nphas:SIZEROW', 'i', 'Phase-count vector size', py_name='nphas_SIZEROW'),
        DgsProperty('nphas:0', 'r', 'Circuit phase count 0', py_name='nphas_0'),
        DgsProperty('xy_c:SIZEROW', 'i', 'Coordinate matrix rows', py_name='xy_c_SIZEROW'),
        DgsProperty('xy_c:SIZECOL', 'i', 'Coordinate matrix columns', py_name='xy_c_SIZECOL'),
        DgsProperty('xy_c:0:0', 'r', 'Circuit coordinate 0', py_name='xy_c_0_0'),
        DgsProperty('xy_c:0:1', 'r', 'Circuit coordinate 1', py_name='xy_c_0_1'),
        DgsProperty('xy_c:0:2', 'r', 'Circuit coordinate 2', py_name='xy_c_0_2'),
        DgsProperty('xy_c:0:3', 'r', 'Circuit coordinate 3', py_name='xy_c_0_3'),
        DgsProperty('xy_c:0:4', 'r', 'Circuit coordinate 4', py_name='xy_c_0_4'),
        DgsProperty('xy_c:0:5', 'r', 'Circuit coordinate 5', py_name='xy_c_0_5'),
        DgsProperty('cGearth', 'r', 'Earth conductivity in uS/cm', py_name='cGearth'),
        DgsProperty('rhoEarth', 'r', 'Earth resistivity in Ohm*m', py_name='rhoEarth'),
        DgsProperty('dInom:SIZEROW', 'i', 'Rated-current vector size', py_name='dInom_SIZEROW'),
        DgsProperty('dInom:0', 'r', 'Rated current 0 in kA', py_name='dInom_0'),
        DgsProperty('chr_name', 'a:40', 'Description', py_name='chr_name'),
        DgsProperty('for_name', 'a:100', 'Foreign name', py_name='for_name'),
        DgsProperty('dat_src', 'a:6', 'Data source', py_name='dat_src'),
        DgsProperty('gnrl_modby', 'a:80', 'Last modifying user', py_name='gnrl_modby'),
        DgsProperty('manuf', 'a:40', 'Manufacturer', py_name='manuf'),
        DgsProperty('appr_modby', 'a:80', 'Approval modifying user', py_name='appr_modby'),
        DgsProperty('iSchemeStatus', 'i', 'Scheme status', py_name='iSchemeStatus'),
        DgsProperty('appr_status', 'i', 'Approval status', py_name='appr_status'),
        DgsProperty('ins_pipe', 'i', 'Pipe insulation option', py_name='ins_pipe'),
        DgsProperty('circPosInput', 'i', 'Circuit position option', py_name='circPosInput'),
        DgsProperty('fr_pipetype', 'i', 'Pipe type', py_name='fr_pipetype'),
        DgsProperty('itranspo', 'i', 'Transposition option', py_name='itranspo'),
        DgsProperty('iequalod', 'i', 'Equal outside diameter option', py_name='iequalod'),
        DgsProperty('iopt_calc', 'i', 'Calculation option', py_name='iopt_calc'),
        DgsProperty('numFBFns', 'i', 'Number of fitting basis functions', py_name='numFBFns'),
        DgsProperty('frnomdc', 'r', 'DC nominal frequency', py_name='frnomdc'),
        DgsProperty('rad_pipe', 'r', 'Pipe radius', py_name='rad_pipe'),
        DgsProperty('th_pipe', 'r', 'Pipe thickness', py_name='th_pipe'),
        DgsProperty('my_pipe', 'r', 'Pipe permeability', py_name='my_pipe'),
        DgsProperty('epsr_fil', 'r', 'Filler permittivity', py_name='epsr_fil'),
        DgsProperty('rho_pipe', 'r', 'Pipe resistivity', py_name='rho_pipe'),
        DgsProperty('th_ins', 'r', 'Insulation thickness', py_name='th_ins'),
        DgsProperty('epsr_ins', 'r', 'Insulation permittivity', py_name='epsr_ins'),
        DgsProperty('dep_pipe', 'r', 'Pipe depth', py_name='dep_pipe'),
        DgsProperty('pipeThermRes', 'r', 'Pipe thermal resistance', py_name='pipeThermRes'),
        DgsProperty('alphae', 'r', 'Earth temperature coefficient', py_name='alphae'),
        DgsProperty('cyclenhrs', 'r', 'Cycle duration', py_name='cyclenhrs'),
        DgsProperty('gnrl_modif', 'i', 'Modification timestamp', py_name='gnrl_modif'),
        DgsProperty('appr_modif', 'i', 'Approval timestamp', py_name='appr_modif'),
        DgsProperty('root_id', 'p', 'Source root', py_name='root_id'),
        DgsProperty('doc_id', 'p', 'Documentation', py_name='doc_id'),
    ))

    def __init__(self) -> None:
        """Create an empty typed cable-system row.

        :return: None.
        """
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str | None = None
        self.systp: int = 0
        self.frnom: float = 50.0
        self.iopt_bur: str = ''
        self.nlcir: int = 1
        self.cnphas: int = 3
        self.pcab_c_SIZEROW: int = 0
        self.pcab_c_0: str | None = None
        self.pcab_c: List[str | None] = list()
        self.nphas_SIZEROW: int = 0
        self.nphas_0: float = 0.0
        self.nphas: List[float] = list()
        self.xy_c_SIZEROW: int = 0
        self.xy_c_SIZECOL: int = 0
        self.xy_c_0_0: float = 0.0
        self.xy_c_0_1: float = 0.0
        self.xy_c_0_2: float = 0.0
        self.xy_c_0_3: float = 0.0
        self.xy_c_0_4: float = 0.0
        self.xy_c_0_5: float = 0.0
        self.xy_c: List[List[float]] = list()
        self.cGearth: float = 0.0
        self.rhoEarth: float = 100.0
        self.dInom_SIZEROW: int = 0
        self.dInom_0: float = 0.0
        self.dInom: List[float] = list()
        self.chr_name: str = ''
        self.for_name: str = ''
        self.dat_src: str = ''
        self.gnrl_modby: str = ''
        self.manuf: str = ''
        self.appr_modby: str = ''
        self.iSchemeStatus: int = 0
        self.appr_status: int = 0
        self.ins_pipe: int = 0
        self.circPosInput: int = 0
        self.fr_pipetype: int = 0
        self.itranspo: int = 0
        self.iequalod: int = 0
        self.iopt_calc: int = 0
        self.numFBFns: int = 0
        self.frnomdc: float = 0.0
        self.rad_pipe: float = 0.0
        self.th_pipe: float = 0.0
        self.my_pipe: float = 0.0
        self.epsr_fil: float = 0.0
        self.rho_pipe: float = 0.0
        self.th_ins: float = 0.0
        self.epsr_ins: float = 0.0
        self.dep_pipe: float = 0.0
        self.pipeThermRes: float = 0.0
        self.alphae: float = 0.0
        self.cyclenhrs: float = 0.0
        self.gnrl_modif: int = 0
        self.appr_modif: int = 0
        self.root_id: str | None = None
        self.doc_id: str | None = None
        self.desc: str = ''
        self.raw_pfd_payload: bytes | None = None
        self.systpCct: List[float | None] = list()
        self.red: List[float | None] = list()
        self.bond: List[float | None] = list()
        self.cPtX: List[float | None] = list()
        self.cPtY: List[float | None] = list()
        self.cFormat: List[float | None] = list()
        self.cPhsDist: List[float | None] = list()
        self.Polar_c: List[List[float | None]] = list()

    def vectors(self) -> tuple[List[float | None], ...]:
        """Return native real vectors in schema order.

        :return: Phase, rating and circuit vectors.
        """
        if not self.nphas and self.nphas_SIZEROW == 1:
            phases: List[float | None] = [self.nphas_0]
        else:
            phases = self.nphas
        if not self.dInom and self.dInom_SIZEROW == 1:
            currents: List[float | None] = [self.dInom_0]
        else:
            currents = self.dInom
        return (phases, currents, self.systpCct, self.red, self.bond, self.cPtX, self.cPtY,
                self.cFormat, self.cPhsDist)

    def cable_references(self) -> List[str | None]:
        """Return cable pointers, including the legacy single-value fields.

        :return: Cable type references.
        """
        if not self.pcab_c and self.pcab_c_SIZEROW == 1:
            return [self.pcab_c_0]
        else:
            return self.pcab_c

    def coordinates(self) -> List[List[float | None]]:
        """Return geometry, including a legacy single-row representation.

        :return: Cable coordinate matrix.
        """
        if not self.xy_c and self.xy_c_SIZEROW == 1 and 0 < self.xy_c_SIZECOL <= 6:
            row: List[float | None] = [self.xy_c_0_0, self.xy_c_0_1, self.xy_c_0_2,
                                       self.xy_c_0_3, self.xy_c_0_4, self.xy_c_0_5]
            return [row[:self.xy_c_SIZECOL]]
        else:
            return self.xy_c

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]) -> TypCabsys:
        """Parse variable-size cable references, phase counts and coordinates.

        :param line: Raw DGS row.
        :param header_map: DGS column map.
        :return: Parsed cable-system type.
        """
        parts: List[str] = _split_dgs_line(line=line)
        obj: TypCabsys = super().parse_line(line=line, header_map=header_map)

        obj.pcab_c = list()
        cable_index: int
        for cable_index in range(obj.pcab_c_SIZEROW):
            raw_pointer: str | None = _dgs_get(parts=parts, header_map=header_map, key=f'pcab_c:{cable_index}')
            if raw_pointer is not None and raw_pointer.strip() not in ('', '*'):
                obj.pcab_c.append(raw_pointer.strip())
            else:
                obj.pcab_c.append(None)

        obj.nphas = list()
        circuit_index: int
        for circuit_index in range(obj.nphas_SIZEROW):
            raw_phase_count: str | None = _dgs_get(
                parts=parts,
                header_map=header_map,
                key=f'nphas:{circuit_index}',
            )
            phase_count: float = float(raw_phase_count.replace(',', '.')) if raw_phase_count else 0.0
            obj.nphas.append(phase_count)

        obj.xy_c = list()
        row_index: int
        column_index: int
        for row_index in range(obj.xy_c_SIZEROW):
            coordinate_row: List[float] = list()
            for column_index in range(obj.xy_c_SIZECOL):
                raw_coordinate: str | None = _dgs_get(
                    parts=parts,
                    header_map=header_map,
                    key=f'xy_c:{row_index}:{column_index}',
                )
                coordinate: float = float(raw_coordinate.replace(',', '.')) if raw_coordinate else 0.0
                coordinate_row.append(coordinate)
            obj.xy_c.append(coordinate_row)

        obj.dInom = list()
        for circuit_index in range(obj.dInom_SIZEROW):
            raw_current: str | None = _dgs_get(
                parts=parts,
                header_map=header_map,
                key=f'dInom:{circuit_index}',
            )
            rated_current: float = float(raw_current.replace(',', '.')) if raw_current else 0.0
            obj.dInom.append(rated_current)
        obj.systpCct = _parse_dgs_float_vector(parts, header_map, 'systpCct')
        obj.red = _parse_dgs_float_vector(parts, header_map, 'red')
        obj.bond = _parse_dgs_float_vector(parts, header_map, 'bond')
        obj.cPtX = _parse_dgs_float_vector(parts, header_map, 'cPtX')
        obj.cPtY = _parse_dgs_float_vector(parts, header_map, 'cPtY')
        obj.cFormat = _parse_dgs_float_vector(parts, header_map, 'cFormat')
        obj.cPhsDist = _parse_dgs_float_vector(parts, header_map, 'cPhsDist')
        obj.Polar_c = _parse_dgs_real_matrix(parts, header_map, 'Polar_c')
        obj.desc = _parse_dgs_string_vector(parts, header_map, 'desc') or ''
        return obj


class TypCt(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "primtaps_SIZEROW",
        "primtaps_0",
        "sectaps_SIZEROW",
        "sectaps_0",
        "primtaps",
        "sectaps",
    )
    element_type = 'TypCt'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the current transformer type', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the current transformer type', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the current transformer type', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the current transformer type', py_name='fold_id'),
        DgsProperty('primtaps:SIZEROW', 'i', 'Number of available primary tap values', py_name='primtaps_SIZEROW'),
        DgsProperty('primtaps:0', 'r', 'First primary tap value', py_name='primtaps_0'),
        DgsProperty('sectaps:SIZEROW', 'i', 'Number of available secondary tap values', py_name='sectaps_SIZEROW'),
        DgsProperty('sectaps:0', 'r', 'First secondary tap value', py_name='sectaps_0'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.primtaps_SIZEROW: int = 0
        self.primtaps_0: float = 0.0
        self.sectaps_SIZEROW: int = 0
        self.sectaps_0: float = 0.0
        self.primtaps: List[float] = list()
        self.sectaps: List[float] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = line.rstrip('\n').split(';')
        obj = cls()

        obj.ID = str(cls.properties['ID'].parse(_dgs_get(parts, header_map, 'ID') or ""))
        obj.OP = str(cls.properties['OP'].parse(_dgs_get(parts, header_map, 'OP') or ""))
        obj.loc_name = str(cls.properties['loc_name'].parse(_dgs_get(parts, header_map, 'loc_name') or ""))
        fold_raw = _dgs_get(parts, header_map, 'fold_id')
        obj.fold_id = str(cls.properties['fold_id'].parse(fold_raw or "")) if fold_raw is not None else ""
        obj.primtaps_SIZEROW = int(
            cls.properties['primtaps:SIZEROW'].parse(_dgs_get(parts, header_map, 'primtaps:SIZEROW') or "0") or 0)
        obj.primtaps_0 = float(
            cls.properties['primtaps:0'].parse(_dgs_get(parts, header_map, 'primtaps:0') or "0") or 0.0)
        obj.sectaps_SIZEROW = int(
            cls.properties['sectaps:SIZEROW'].parse(_dgs_get(parts, header_map, 'sectaps:SIZEROW') or "0") or 0)
        obj.sectaps_0 = float(cls.properties['sectaps:0'].parse(_dgs_get(parts, header_map, 'sectaps:0') or "0") or 0.0)

        obj.primtaps.append(obj.primtaps_0)
        obj.sectaps.append(obj.sectaps_0)

        return obj


class TypGeo(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "nlear",
        "nlcir",
        "xy_e_SIZEROW",
        "xy_e_SIZECOL",
        "xy_c_SIZEROW",
        "xy_c_SIZECOL",
        "xy_c_0_0",
        "xy_c_0_1",
        "xy_c_0_2",
        "xy_c_0_3",
        "xy_c_0_4",
        "xy_c_0_5",
        "xy_c_0_6",
        "xy_c_row_0",
    )
    element_type = 'TypGeo'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the tower geometry type', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the tower geometry type', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the tower geometry type', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the tower geometry type', py_name='fold_id'),
        DgsProperty('nlear', 'i', 'Number of earth wires in the tower geometry', py_name='nlear'),
        DgsProperty('nlcir', 'i', 'Number of line circuits represented by the tower geometry', py_name='nlcir'),
        DgsProperty('xy_e:SIZEROW', 'i', 'Number of earth-wire coordinate rows', py_name='xy_e_SIZEROW'),
        DgsProperty('xy_e:SIZECOL', 'i', 'Number of earth-wire coordinate columns', py_name='xy_e_SIZECOL'),
        DgsProperty('xy_c:SIZEROW', 'i', 'Number of conductor coordinate rows', py_name='xy_c_SIZEROW'),
        DgsProperty('xy_c:SIZECOL', 'i', 'Number of conductor coordinate columns', py_name='xy_c_SIZECOL'),
        DgsProperty('xy_c:0:0', 'r', 'Conductor geometry matrix entry row 0 column 0', py_name='xy_c_0_0'),
        DgsProperty('xy_c:0:1', 'r', 'Conductor geometry matrix entry row 0 column 1', py_name='xy_c_0_1'),
        DgsProperty('xy_c:0:2', 'r', 'Conductor geometry matrix entry row 0 column 2', py_name='xy_c_0_2'),
        DgsProperty('xy_c:0:3', 'r', 'Conductor geometry matrix entry row 0 column 3', py_name='xy_c_0_3'),
        DgsProperty('xy_c:0:4', 'r', 'Conductor geometry matrix entry row 0 column 4', py_name='xy_c_0_4'),
        DgsProperty('xy_c:0:5', 'r', 'Conductor geometry matrix entry row 0 column 5', py_name='xy_c_0_5'),
        DgsProperty('xy_c:0:6', 'r', 'Conductor geometry matrix entry row 0 column 6', py_name='xy_c_0_6'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.nlear: int = 0
        self.nlcir: int = 0
        self.xy_e_SIZEROW: int = 0
        self.xy_e_SIZECOL: int = 0
        self.xy_c_SIZEROW: int = 0
        self.xy_c_SIZECOL: int = 0
        self.xy_c_0_0: float = 0.0
        self.xy_c_0_1: float = 0.0
        self.xy_c_0_2: float = 0.0
        self.xy_c_0_3: float = 0.0
        self.xy_c_0_4: float = 0.0
        self.xy_c_0_5: float = 0.0
        self.xy_c_0_6: float = 0.0
        self.xy_c_row_0: List[float] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = line.rstrip('\n').split(';')
        obj = cls()

        obj.ID = str(cls.properties['ID'].parse(_dgs_get(parts, header_map, 'ID') or ""))
        obj.OP = str(cls.properties['OP'].parse(_dgs_get(parts, header_map, 'OP') or ""))
        obj.loc_name = str(cls.properties['loc_name'].parse(_dgs_get(parts, header_map, 'loc_name') or ""))
        fold_raw = _dgs_get(parts, header_map, 'fold_id')
        obj.fold_id = str(cls.properties['fold_id'].parse(fold_raw or "")) if fold_raw is not None else ""
        obj.nlear = int(cls.properties['nlear'].parse(_dgs_get(parts, header_map, 'nlear') or "0") or 0)
        obj.nlcir = int(cls.properties['nlcir'].parse(_dgs_get(parts, header_map, 'nlcir') or "0") or 0)
        obj.xy_e_SIZEROW = int(
            cls.properties['xy_e:SIZEROW'].parse(_dgs_get(parts, header_map, 'xy_e:SIZEROW') or "0") or 0)
        obj.xy_e_SIZECOL = int(
            cls.properties['xy_e:SIZECOL'].parse(_dgs_get(parts, header_map, 'xy_e:SIZECOL') or "0") or 0)
        obj.xy_c_SIZEROW = int(
            cls.properties['xy_c:SIZEROW'].parse(_dgs_get(parts, header_map, 'xy_c:SIZEROW') or "0") or 0)
        obj.xy_c_SIZECOL = int(
            cls.properties['xy_c:SIZECOL'].parse(_dgs_get(parts, header_map, 'xy_c:SIZECOL') or "0") or 0)

        row_values: List[float] = list()
        for idx in range(7):
            key = f'xy_c:0:{idx}'
            value = float(cls.properties[key].parse(_dgs_get(parts, header_map, key) or "0") or 0.0)
            row_values.append(value)

        obj.xy_c_0_0 = row_values[0]
        obj.xy_c_0_1 = row_values[1]
        obj.xy_c_0_2 = row_values[2]
        obj.xy_c_0_3 = row_values[3]
        obj.xy_c_0_4 = row_values[4]
        obj.xy_c_0_5 = row_values[5]
        obj.xy_c_0_6 = row_values[6]
        obj.xy_c_row_0 = row_values

        return obj


class TypVt(DGSElement):
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "primtaps_SIZEROW",
        "primtaps",
    )
    element_type = 'TypVt'
    properties_list = [
        DgsProperty('ID', 'a:40', 'Unique identifier of the voltage transformer type', py_name='ID'),
        DgsProperty('OP', 'a:1', 'DGS operation marker for the voltage transformer type', py_name='OP'),
        DgsProperty('loc_name', 'a:80', 'Name of the voltage transformer type', py_name='loc_name'),
        DgsProperty('fold_id', 'p', 'Folder containing the voltage transformer type', py_name='fold_id'),
        DgsProperty('primtaps:SIZEROW', 'i', 'Number of available primary tap values', py_name='primtaps_SIZEROW'),
        DgsProperty('primtaps:0', 'r', 'Primary tap value 0', py_name='primtaps_0'),
        DgsProperty('primtaps:1', 'r', 'Primary tap value 1', py_name='primtaps_1'),
        DgsProperty('primtaps:2', 'r', 'Primary tap value 2', py_name='primtaps_2'),
        DgsProperty('primtaps:3', 'r', 'Primary tap value 3', py_name='primtaps_3'),
        DgsProperty('primtaps:4', 'r', 'Primary tap value 4', py_name='primtaps_4'),
        DgsProperty('primtaps:5', 'r', 'Primary tap value 5', py_name='primtaps_5'),
        DgsProperty('primtaps:6', 'r', 'Primary tap value 6', py_name='primtaps_6'),
        DgsProperty('primtaps:7', 'r', 'Primary tap value 7', py_name='primtaps_7'),
        DgsProperty('primtaps:8', 'r', 'Primary tap value 8', py_name='primtaps_8'),
        DgsProperty('primtaps:9', 'r', 'Primary tap value 9', py_name='primtaps_9'),
        DgsProperty('primtaps:10', 'r', 'Primary tap value 10', py_name='primtaps_10'),
        DgsProperty('primtaps:11', 'r', 'Primary tap value 11', py_name='primtaps_11'),
        DgsProperty('primtaps:12', 'r', 'Primary tap value 12', py_name='primtaps_12'),
        DgsProperty('primtaps:13', 'r', 'Primary tap value 13', py_name='primtaps_13'),
        DgsProperty('primtaps:14', 'r', 'Primary tap value 14', py_name='primtaps_14'),
        DgsProperty('primtaps:15', 'r', 'Primary tap value 15', py_name='primtaps_15'),
        DgsProperty('primtaps:16', 'r', 'Primary tap value 16', py_name='primtaps_16'),
        DgsProperty('primtaps:17', 'r', 'Primary tap value 17', py_name='primtaps_17'),
        DgsProperty('primtaps:18', 'r', 'Primary tap value 18', py_name='primtaps_18'),
        DgsProperty('primtaps:19', 'r', 'Primary tap value 19', py_name='primtaps_19'),
        DgsProperty('primtaps:20', 'r', 'Primary tap value 20', py_name='primtaps_20'),
        DgsProperty('primtaps:21', 'r', 'Primary tap value 21', py_name='primtaps_21'),
        DgsProperty('primtaps:22', 'r', 'Primary tap value 22', py_name='primtaps_22'),
        DgsProperty('primtaps:23', 'r', 'Primary tap value 23', py_name='primtaps_23'),
        DgsProperty('primtaps:24', 'r', 'Primary tap value 24', py_name='primtaps_24'),
        DgsProperty('primtaps:25', 'r', 'Primary tap value 25', py_name='primtaps_25'),
        DgsProperty('primtaps:26', 'r', 'Primary tap value 26', py_name='primtaps_26'),
        DgsProperty('primtaps:27', 'r', 'Primary tap value 27', py_name='primtaps_27'),
        DgsProperty('primtaps:28', 'r', 'Primary tap value 28', py_name='primtaps_28'),
        DgsProperty('primtaps:29', 'r', 'Primary tap value 29', py_name='primtaps_29'),
        DgsProperty('primtaps:30', 'r', 'Primary tap value 30', py_name='primtaps_30'),
        DgsProperty('primtaps:31', 'r', 'Primary tap value 31', py_name='primtaps_31'),
        DgsProperty('primtaps:32', 'r', 'Primary tap value 32', py_name='primtaps_32'),
        DgsProperty('primtaps:33', 'r', 'Primary tap value 33', py_name='primtaps_33'),
        DgsProperty('primtaps:34', 'r', 'Primary tap value 34', py_name='primtaps_34'),
        DgsProperty('primtaps:35', 'r', 'Primary tap value 35', py_name='primtaps_35'),
        DgsProperty('primtaps:36', 'r', 'Primary tap value 36', py_name='primtaps_36'),
        DgsProperty('primtaps:37', 'r', 'Primary tap value 37', py_name='primtaps_37'),
        DgsProperty('primtaps:38', 'r', 'Primary tap value 38', py_name='primtaps_38'),
    ]

    def __init__(self) -> None:
        self.ID: str = ""
        self.OP: str = ""
        self.loc_name: str = ""
        self.fold_id: str = ""
        self.primtaps_SIZEROW: int = 0
        self.primtaps: List[float] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        parts = line.rstrip('\n').split(';')
        obj = cls()

        obj.ID = str(cls.properties['ID'].parse(_dgs_get(parts, header_map, 'ID') or ""))
        obj.OP = str(cls.properties['OP'].parse(_dgs_get(parts, header_map, 'OP') or ""))
        obj.loc_name = str(cls.properties['loc_name'].parse(_dgs_get(parts, header_map, 'loc_name') or ""))
        fold_raw = _dgs_get(parts, header_map, 'fold_id')
        obj.fold_id = str(cls.properties['fold_id'].parse(fold_raw or "")) if fold_raw is not None else ""
        obj.primtaps_SIZEROW = int(
            cls.properties['primtaps:SIZEROW'].parse(_dgs_get(parts, header_map, 'primtaps:SIZEROW') or "0") or 0)

        for idx in range(39):
            key = f'primtaps:{idx}'
            raw = _dgs_get(parts, header_map, key)
            value = float(cls.properties[key].parse(raw or "0") or 0.0)
            obj.primtaps.append(value)

        return obj

    def to_dgs_line(self) -> str:
        values: List[str] = list()
        values.append(self.properties['ID'].format(self.ID))
        values.append(self.properties['OP'].format(self.OP))
        values.append(self.properties['loc_name'].format(self.loc_name))
        values.append(self.properties['fold_id'].format(self.fold_id))
        values.append(self.properties['primtaps:SIZEROW'].format(self.primtaps_SIZEROW))
        for idx in range(39):
            if idx < len(self.primtaps):
                values.append(self.properties[f'primtaps:{idx}'].format(self.primtaps[idx]))
            else:
                values.append(self.properties[f'primtaps:{idx}'].format(0.0))
        output: io.StringIO = io.StringIO(newline="")
        quoting: int = csv.QUOTE_ALL if any(value and value != value.strip() for value in values) else csv.QUOTE_MINIMAL
        csv.writer(output, delimiter=";", lineterminator="\n", quoting=quoting).writerow(values)
        return output.getvalue()[:-1]


class TypTow(DGSElement):
    """PowerFactory tower type (TypTow) mapped to VeraGrid OverheadLineType."""
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "frnom",
        "nlear",
        "nlcir",
        "gearth",
        "i_mode",
        "iTransMode",
        "pcond_e_SIZEROW",
        "pcond_e",
        "nphas_SIZEROW",
        "pcond_c",
        "pcond_c_SIZEROW",
        "nphas",
        "ktrto_SIZEROW",
        "ktrto",
        "xy_e_SIZEROW",
        "xy_e_SIZECOL",
        "xy_e",
        "xy_c_SIZEROW",
        "xy_c_SIZECOL",
        "xy_c",
        "R_c0_SIZEROW",
        "R_c0_SIZECOL",
        "R_c0",
        "X_c0_SIZEROW",
        "X_c0_SIZECOL",
        "X_c0",
        "R_c1_SIZEROW",
        "R_c1_SIZECOL",
        "R_c1",
        "X_c1_SIZEROW",
        "X_c1_SIZECOL",
        "X_c1",
        "B_c0_SIZEROW",
        "B_c0_SIZECOL",
        "B_c0",
        "B_c1_SIZEROW",
        "B_c1_SIZECOL",
        "B_c1",
        "G_c0_SIZEROW",
        "G_c0_SIZECOL",
        "G_c0",
        "G_c1_SIZEROW",
        "G_c1_SIZECOL",
        "G_c1",
    )

    element_type = 'TypTow'

    properties_list = [
        DgsProperty(name='FID', dgs_type='a:40', description='Unique identifier for DGS file', py_name='ID'),
        DgsProperty(name='OP', dgs_type='a:1', description='Operation', py_name='OP'),
        DgsProperty(name='loc_name', dgs_type='a:80', description='Name', py_name='loc_name'),
        DgsProperty(name='fold_id', dgs_type='p', description='In Folder', py_name='fold_id'),
        DgsProperty(name='frnom', dgs_type='r', description='Nominal Frequency in Hz', py_name='frnom'),
        DgsProperty(name='nlear', dgs_type='i', description='Number of Earth Wires', py_name='nlear'),
        DgsProperty(name='nlcir', dgs_type='i', description='Number of Line Circuits', py_name='nlcir'),
        DgsProperty(name='gearth', dgs_type='r', description='Earth conductivity in uS/cm', py_name='gearth'),
        DgsProperty(name='i_mode', dgs_type='i', description='Tower model mode code', py_name='i_mode'),
        DgsProperty(name='iTransMode', dgs_type='i', description='Transposition: 0 none, 1 circuit-wise, 2 symmetrical, 3 perfect', py_name='iTransMode'),
        DgsProperty(name='pcond_e:SIZEROW', dgs_type='i', description='Earth conductor vector size',
                    py_name='pcond_e_SIZEROW'),
        DgsProperty(name='pcond_e:0', dgs_type='p', description='Earth conductor pointer 0', py_name='pcond_e_0'),
        DgsProperty(name='pcond_e:1', dgs_type='p', description='Earth conductor pointer 1', py_name='pcond_e_1'),
        DgsProperty(name='nphas:SIZEROW', dgs_type='i', description='Phase-count vector size', py_name='nphas_SIZEROW'),
        DgsProperty(name='nphas:0', dgs_type='r', description='Phase count value 0', py_name='nphas_0'),
        DgsProperty(name='nphas:1', dgs_type='r', description='Phase count value 1', py_name='nphas_1'),
        DgsProperty(name='ktrto:SIZEROW', dgs_type='i', description='Transposition vector size',
                    py_name='ktrto_SIZEROW'),
        DgsProperty(name='ktrto:0', dgs_type='r', description='Transposition value 0', py_name='ktrto_0'),
        DgsProperty(name='ktrto:1', dgs_type='r', description='Transposition value 1', py_name='ktrto_1'),
        DgsProperty(name='pcond_c:SIZEROW', dgs_type='i', description='Circuit conductor vector size',
                    py_name='pcond_c_SIZEROW'),
        DgsProperty(name='pcond_c:0', dgs_type='p', description='Circuit conductor pointer 0', py_name='pcond_c_0'),
        DgsProperty(name='pcond_c:1', dgs_type='p', description='Circuit conductor pointer 1', py_name='pcond_c_1'),
        DgsProperty(name='xy_e:SIZEROW', dgs_type='i', description='Earth coordinate matrix rows',
                    py_name='xy_e_SIZEROW'),
        DgsProperty(name='xy_e:SIZECOL', dgs_type='i', description='Earth coordinate matrix columns',
                    py_name='xy_e_SIZECOL'),
        DgsProperty(name='xy_e:0:0', dgs_type='r', description='Earth coordinate [0,0]', py_name='xy_e_0_0'),
        DgsProperty(name='xy_e:0:1', dgs_type='r', description='Earth coordinate [0,1]', py_name='xy_e_0_1'),
        DgsProperty(name='xy_e:1:0', dgs_type='r', description='Earth coordinate [1,0]', py_name='xy_e_1_0'),
        DgsProperty(name='xy_e:1:1', dgs_type='r', description='Earth coordinate [1,1]', py_name='xy_e_1_1'),
        DgsProperty(name='xy_c:SIZEROW', dgs_type='i', description='Circuit coordinate matrix rows',
                    py_name='xy_c_SIZEROW'),
        DgsProperty(name='xy_c:SIZECOL', dgs_type='i', description='Circuit coordinate matrix columns',
                    py_name='xy_c_SIZECOL'),
        DgsProperty(name='xy_c:0:0', dgs_type='r', description='Circuit coordinate [0,0]', py_name='xy_c_0_0'),
        DgsProperty(name='xy_c:0:1', dgs_type='r', description='Circuit coordinate [0,1]', py_name='xy_c_0_1'),
        DgsProperty(name='xy_c:0:2', dgs_type='r', description='Circuit coordinate [0,2]', py_name='xy_c_0_2'),
        DgsProperty(name='xy_c:0:3', dgs_type='r', description='Circuit coordinate [0,3]', py_name='xy_c_0_3'),
        DgsProperty(name='xy_c:0:4', dgs_type='r', description='Circuit coordinate [0,4]', py_name='xy_c_0_4'),
        DgsProperty(name='xy_c:0:5', dgs_type='r', description='Circuit coordinate [0,5]', py_name='xy_c_0_5'),
        DgsProperty(name='xy_c:1:0', dgs_type='r', description='Circuit coordinate [1,0]', py_name='xy_c_1_0'),
        DgsProperty(name='xy_c:1:1', dgs_type='r', description='Circuit coordinate [1,1]', py_name='xy_c_1_1'),
        DgsProperty(name='xy_c:1:2', dgs_type='r', description='Circuit coordinate [1,2]', py_name='xy_c_1_2'),
        DgsProperty(name='xy_c:1:3', dgs_type='r', description='Circuit coordinate [1,3]', py_name='xy_c_1_3'),
        DgsProperty(name='xy_c:1:4', dgs_type='r', description='Circuit coordinate [1,4]', py_name='xy_c_1_4'),
        DgsProperty(name='xy_c:1:5', dgs_type='r', description='Circuit coordinate [1,5]', py_name='xy_c_1_5'),
        DgsProperty(name='R_c0:SIZEROW', dgs_type='i', description='R_c0 matrix rows', py_name='R_c0_SIZEROW'),
        DgsProperty(name='R_c0:SIZECOL', dgs_type='i', description='R_c0 matrix cols', py_name='R_c0_SIZECOL'),
        DgsProperty(name='R_c0:0:0', dgs_type='r', description='R_c0 [0,0]', py_name='R_c0_0_0'),
        DgsProperty(name='R_c0:0:1', dgs_type='r', description='R_c0 [0,1]', py_name='R_c0_0_1'),
        DgsProperty(name='R_c0:1:0', dgs_type='r', description='R_c0 [1,0]', py_name='R_c0_1_0'),
        DgsProperty(name='R_c0:1:1', dgs_type='r', description='R_c0 [1,1]', py_name='R_c0_1_1'),
        DgsProperty(name='X_c0:SIZEROW', dgs_type='i', description='X_c0 matrix rows', py_name='X_c0_SIZEROW'),
        DgsProperty(name='X_c0:SIZECOL', dgs_type='i', description='X_c0 matrix cols', py_name='X_c0_SIZECOL'),
        DgsProperty(name='X_c0:0:0', dgs_type='r', description='X_c0 [0,0]', py_name='X_c0_0_0'),
        DgsProperty(name='X_c0:0:1', dgs_type='r', description='X_c0 [0,1]', py_name='X_c0_0_1'),
        DgsProperty(name='X_c0:1:0', dgs_type='r', description='X_c0 [1,0]', py_name='X_c0_1_0'),
        DgsProperty(name='X_c0:1:1', dgs_type='r', description='X_c0 [1,1]', py_name='X_c0_1_1'),
        DgsProperty(name='R_c1:SIZEROW', dgs_type='i', description='R_c1 matrix rows', py_name='R_c1_SIZEROW'),
        DgsProperty(name='R_c1:SIZECOL', dgs_type='i', description='R_c1 matrix cols', py_name='R_c1_SIZECOL'),
        DgsProperty(name='R_c1:0:0', dgs_type='r', description='R_c1 [0,0]', py_name='R_c1_0_0'),
        DgsProperty(name='R_c1:0:1', dgs_type='r', description='R_c1 [0,1]', py_name='R_c1_0_1'),
        DgsProperty(name='R_c1:1:0', dgs_type='r', description='R_c1 [1,0]', py_name='R_c1_1_0'),
        DgsProperty(name='R_c1:1:1', dgs_type='r', description='R_c1 [1,1]', py_name='R_c1_1_1'),
        DgsProperty(name='X_c1:SIZEROW', dgs_type='i', description='X_c1 matrix rows', py_name='X_c1_SIZEROW'),
        DgsProperty(name='X_c1:SIZECOL', dgs_type='i', description='X_c1 matrix cols', py_name='X_c1_SIZECOL'),
        DgsProperty(name='X_c1:0:0', dgs_type='r', description='X_c1 [0,0]', py_name='X_c1_0_0'),
        DgsProperty(name='X_c1:0:1', dgs_type='r', description='X_c1 [0,1]', py_name='X_c1_0_1'),
        DgsProperty(name='X_c1:1:0', dgs_type='r', description='X_c1 [1,0]', py_name='X_c1_1_0'),
        DgsProperty(name='X_c1:1:1', dgs_type='r', description='X_c1 [1,1]', py_name='X_c1_1_1'),
        DgsProperty(name='B_c0:SIZEROW', dgs_type='i', description='B_c0 matrix rows', py_name='B_c0_SIZEROW'),
        DgsProperty(name='B_c0:SIZECOL', dgs_type='i', description='B_c0 matrix cols', py_name='B_c0_SIZECOL'),
        DgsProperty(name='B_c0:0:0', dgs_type='r', description='B_c0 [0,0]', py_name='B_c0_0_0'),
        DgsProperty(name='B_c0:0:1', dgs_type='r', description='B_c0 [0,1]', py_name='B_c0_0_1'),
        DgsProperty(name='B_c0:1:0', dgs_type='r', description='B_c0 [1,0]', py_name='B_c0_1_0'),
        DgsProperty(name='B_c0:1:1', dgs_type='r', description='B_c0 [1,1]', py_name='B_c0_1_1'),
        DgsProperty(name='B_c1:SIZEROW', dgs_type='i', description='B_c1 matrix rows', py_name='B_c1_SIZEROW'),
        DgsProperty(name='B_c1:SIZECOL', dgs_type='i', description='B_c1 matrix cols', py_name='B_c1_SIZECOL'),
        DgsProperty(name='B_c1:0:0', dgs_type='r', description='B_c1 [0,0]', py_name='B_c1_0_0'),
        DgsProperty(name='B_c1:0:1', dgs_type='r', description='B_c1 [0,1]', py_name='B_c1_0_1'),
        DgsProperty(name='B_c1:1:0', dgs_type='r', description='B_c1 [1,0]', py_name='B_c1_1_0'),
        DgsProperty(name='B_c1:1:1', dgs_type='r', description='B_c1 [1,1]', py_name='B_c1_1_1'),
        DgsProperty(name='G_c0:SIZEROW', dgs_type='i', description='G_c0 matrix rows', py_name='G_c0_SIZEROW'),
        DgsProperty(name='G_c0:SIZECOL', dgs_type='i', description='G_c0 matrix cols', py_name='G_c0_SIZECOL'),
        DgsProperty(name='G_c0:0:0', dgs_type='r', description='G_c0 [0,0]', py_name='G_c0_0_0'),
        DgsProperty(name='G_c0:0:1', dgs_type='r', description='G_c0 [0,1]', py_name='G_c0_0_1'),
        DgsProperty(name='G_c0:1:0', dgs_type='r', description='G_c0 [1,0]', py_name='G_c0_1_0'),
        DgsProperty(name='G_c0:1:1', dgs_type='r', description='G_c0 [1,1]', py_name='G_c0_1_1'),
        DgsProperty(name='G_c1:SIZEROW', dgs_type='i', description='G_c1 matrix rows', py_name='G_c1_SIZEROW'),
        DgsProperty(name='G_c1:SIZECOL', dgs_type='i', description='G_c1 matrix cols', py_name='G_c1_SIZECOL'),
        DgsProperty(name='G_c1:0:0', dgs_type='r', description='G_c1 [0,0]', py_name='G_c1_0_0'),
        DgsProperty(name='G_c1:0:1', dgs_type='r', description='G_c1 [0,1]', py_name='G_c1_0_1'),
        DgsProperty(name='G_c1:1:0', dgs_type='r', description='G_c1 [1,0]', py_name='G_c1_1_0'),
        DgsProperty(name='G_c1:1:1', dgs_type='r', description='G_c1 [1,1]', py_name='G_c1_1_1'),
    ]

    def __init__(self):
        # Base scalar fields
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str | None = None
        self.frnom: float = 50.0
        self.nlear: int = 0
        self.nlcir: int = 1
        self.gearth: float = 0.0
        self.i_mode: int = 0
        self.iTransMode: int = 0

        # Dynamic fields (variable-size vectors/matrices)
        self.pcond_e_SIZEROW: int = 0
        self.pcond_e: List[str | None] = list()
        self.nphas_SIZEROW: int = 0
        self.pcond_c: List[str | None] = list()
        self.pcond_c_SIZEROW: int = 0
        self.nphas: List[float] = list()
        self.ktrto_SIZEROW: int = 0
        self.ktrto: List[float] = list()
        self.xy_e_SIZEROW: int = 0
        self.xy_e_SIZECOL: int = 0
        self.xy_e: List[List[float]] = list()  # Each row: [x, y]
        self.xy_c_SIZEROW: int = 0
        self.xy_c_SIZECOL: int = 0
        self.xy_c: List[List[float]] = list()  # Each row: [xA, xB, xC, yA, yB, yC]
        self.R_c0_SIZEROW: int = 0
        self.R_c0_SIZECOL: int = 0
        self.R_c0: List[List[float]] = list()
        self.X_c0_SIZEROW: int = 0
        self.X_c0_SIZECOL: int = 0
        self.X_c0: List[List[float]] = list()
        self.R_c1_SIZEROW: int = 0
        self.R_c1_SIZECOL: int = 0
        self.R_c1: List[List[float]] = list()
        self.X_c1_SIZEROW: int = 0
        self.X_c1_SIZECOL: int = 0
        self.X_c1: List[List[float]] = list()
        self.B_c0_SIZEROW: int = 0
        self.B_c0_SIZECOL: int = 0
        self.B_c0: List[List[float]] = list()
        self.B_c1_SIZEROW: int = 0
        self.B_c1_SIZECOL: int = 0
        self.B_c1: List[List[float]] = list()
        self.G_c0_SIZEROW: int = 0
        self.G_c0_SIZECOL: int = 0
        self.G_c0: List[List[float]] = list()
        self.G_c1_SIZEROW: int = 0
        self.G_c1_SIZECOL: int = 0
        self.G_c1: List[List[float]] = list()

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        """Parse TypTow data line including variable-sized arrays/matrices."""
        parts = line.rstrip('\n').split(';')
        obj = cls()

        # Parse the scalar fields via the base schema
        for prop in cls.properties_list:
            idx = header_map.get(prop.name)
            if idx is None and prop.name == 'FID':
                idx = header_map.get('ID')

            # Indexed vector and matrix members are reconstructed below into
            # their aggregate slotted fields, so they are not standalone attrs.
            is_dynamic_member: bool = any(part.isdigit() for part in prop.name.split(':'))
            if idx is not None and 0 <= idx < len(parts):
                if is_dynamic_member:
                    pass
                else:
                    raw = parts[idx]
                    val = prop.parse(raw)
                    setattr(obj, prop.py_name, val)

        # Variable-size vectors
        # Conductor types for earth wires
        raw_n = _dgs_get(parts, header_map, 'pcond_e:SIZEROW')
        n = int(float(raw_n.replace(',', '.'))) if raw_n is not None and raw_n.strip() != '' else 0
        obj.pcond_e_SIZEROW = n
        obj.pcond_e = list()
        for i in range(n):
            raw_ptr = _dgs_get(parts, header_map, f'pcond_e:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pcond_e.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        # Num. of phases per circuit (often 3)
        raw_nphas = _dgs_get(parts, header_map, 'nphas:SIZEROW')
        nphas_n = int(float(raw_nphas.replace(',', '.'))) if raw_nphas is not None and raw_nphas.strip() != '' else 0
        obj.nphas_SIZEROW = nphas_n
        obj.nphas = list()
        for i in range(nphas_n):
            raw_v = _dgs_get(parts, header_map, f'nphas:{i}')
            raw_v = raw_v.strip() if raw_v is not None else ''
            obj.nphas.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)

        # Transposition flags per circuit
        raw_ktrto = _dgs_get(parts, header_map, 'ktrto:SIZEROW')
        ktrto_n = int(float(raw_ktrto.replace(',', '.'))) if raw_ktrto is not None and raw_ktrto.strip() != '' else 0
        obj.ktrto_SIZEROW = ktrto_n
        obj.ktrto = list()
        for i in range(ktrto_n):
            raw_v = _dgs_get(parts, header_map, f'ktrto:{i}')
            raw_v = raw_v.strip() if raw_v is not None else ''
            obj.ktrto.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)

        # Conductor types for line circuits
        raw_pc = _dgs_get(parts, header_map, 'pcond_c:SIZEROW')
        pc_n = int(float(raw_pc.replace(',', '.'))) if raw_pc is not None and raw_pc.strip() != '' else 0
        obj.pcond_c_SIZEROW = pc_n
        obj.pcond_c = list()
        for i in range(pc_n):
            raw_ptr = _dgs_get(parts, header_map, f'pcond_c:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pcond_c.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        # Earth wire coordinates: xy_e is a matrix with 2 columns (x, y) in meters
        raw_xy_e_rows = _dgs_get(parts, header_map, 'xy_e:SIZEROW')
        xy_e_rows = int(
            float(raw_xy_e_rows.replace(',', '.'))) if raw_xy_e_rows is not None and raw_xy_e_rows.strip() != '' else 0
        raw_xy_e_cols = _dgs_get(parts, header_map, 'xy_e:SIZECOL')
        xy_e_cols = int(
            float(raw_xy_e_cols.replace(',', '.'))) if raw_xy_e_cols is not None and raw_xy_e_cols.strip() != '' else 0
        obj.xy_e_SIZEROW = xy_e_rows
        obj.xy_e_SIZECOL = xy_e_cols

        obj.xy_e = list()
        for r in range(xy_e_rows):
            row: List[float] = list()
            for c in range(xy_e_cols):
                raw_v = _dgs_get(parts, header_map, f'xy_e:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.xy_e.append(row)

        # Circuit coordinates: xy_c is a matrix; in this dataset it uses 6 columns:
        # [xA, xB, xC, yA, yB, yC] in meters.
        raw_xy_c_rows = _dgs_get(parts, header_map, 'xy_c:SIZEROW')
        xy_c_rows = int(
            float(raw_xy_c_rows.replace(',', '.'))) if raw_xy_c_rows is not None and raw_xy_c_rows.strip() != '' else 0
        raw_xy_c_cols = _dgs_get(parts, header_map, 'xy_c:SIZECOL')
        xy_c_cols = int(
            float(raw_xy_c_cols.replace(',', '.'))) if raw_xy_c_cols is not None and raw_xy_c_cols.strip() != '' else 0
        obj.xy_c_SIZEROW = xy_c_rows
        obj.xy_c_SIZECOL = xy_c_cols

        obj.xy_c = list()
        for r in range(xy_c_rows):
            row: List[float] = list()
            for c in range(xy_c_cols):
                raw_v = _dgs_get(parts, header_map, f'xy_c:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.xy_c.append(row)

        raw_R_c0_rows = _dgs_get(parts, header_map, 'R_c0:SIZEROW')
        R_c0_rows = int(
            float(raw_R_c0_rows.replace(',', '.'))) if raw_R_c0_rows is not None and raw_R_c0_rows.strip() != '' else 0
        raw_R_c0_cols = _dgs_get(parts, header_map, 'R_c0:SIZECOL')
        R_c0_cols = int(
            float(raw_R_c0_cols.replace(',', '.'))) if raw_R_c0_cols is not None and raw_R_c0_cols.strip() != '' else 0
        obj.R_c0_SIZEROW = R_c0_rows
        obj.R_c0_SIZECOL = R_c0_cols
        obj.R_c0 = list()
        for r in range(R_c0_rows):
            row = list()
            for c in range(R_c0_cols):
                raw_v = _dgs_get(parts, header_map, f'R_c0:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.R_c0.append(row)

        raw_X_c0_rows = _dgs_get(parts, header_map, 'X_c0:SIZEROW')
        X_c0_rows = int(
            float(raw_X_c0_rows.replace(',', '.'))) if raw_X_c0_rows is not None and raw_X_c0_rows.strip() != '' else 0
        raw_X_c0_cols = _dgs_get(parts, header_map, 'X_c0:SIZECOL')
        X_c0_cols = int(
            float(raw_X_c0_cols.replace(',', '.'))) if raw_X_c0_cols is not None and raw_X_c0_cols.strip() != '' else 0
        obj.X_c0_SIZEROW = X_c0_rows
        obj.X_c0_SIZECOL = X_c0_cols
        obj.X_c0 = list()
        for r in range(X_c0_rows):
            row = list()
            for c in range(X_c0_cols):
                raw_v = _dgs_get(parts, header_map, f'X_c0:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.X_c0.append(row)

        raw_R_c1_rows = _dgs_get(parts, header_map, 'R_c1:SIZEROW')
        R_c1_rows = int(
            float(raw_R_c1_rows.replace(',', '.'))) if raw_R_c1_rows is not None and raw_R_c1_rows.strip() != '' else 0
        raw_R_c1_cols = _dgs_get(parts, header_map, 'R_c1:SIZECOL')
        R_c1_cols = int(
            float(raw_R_c1_cols.replace(',', '.'))) if raw_R_c1_cols is not None and raw_R_c1_cols.strip() != '' else 0
        obj.R_c1_SIZEROW = R_c1_rows
        obj.R_c1_SIZECOL = R_c1_cols
        obj.R_c1 = list()
        for r in range(R_c1_rows):
            row = list()
            for c in range(R_c1_cols):
                raw_v = _dgs_get(parts, header_map, f'R_c1:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.R_c1.append(row)

        raw_X_c1_rows = _dgs_get(parts, header_map, 'X_c1:SIZEROW')
        X_c1_rows = int(
            float(raw_X_c1_rows.replace(',', '.'))) if raw_X_c1_rows is not None and raw_X_c1_rows.strip() != '' else 0
        raw_X_c1_cols = _dgs_get(parts, header_map, 'X_c1:SIZECOL')
        X_c1_cols = int(
            float(raw_X_c1_cols.replace(',', '.'))) if raw_X_c1_cols is not None and raw_X_c1_cols.strip() != '' else 0
        obj.X_c1_SIZEROW = X_c1_rows
        obj.X_c1_SIZECOL = X_c1_cols
        obj.X_c1 = list()
        for r in range(X_c1_rows):
            row = list()
            for c in range(X_c1_cols):
                raw_v = _dgs_get(parts, header_map, f'X_c1:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.X_c1.append(row)

        raw_B_c0_rows = _dgs_get(parts, header_map, 'B_c0:SIZEROW')
        B_c0_rows = int(
            float(raw_B_c0_rows.replace(',', '.'))) if raw_B_c0_rows is not None and raw_B_c0_rows.strip() != '' else 0
        raw_B_c0_cols = _dgs_get(parts, header_map, 'B_c0:SIZECOL')
        B_c0_cols = int(
            float(raw_B_c0_cols.replace(',', '.'))) if raw_B_c0_cols is not None and raw_B_c0_cols.strip() != '' else 0
        obj.B_c0_SIZEROW = B_c0_rows
        obj.B_c0_SIZECOL = B_c0_cols
        obj.B_c0 = list()
        for r in range(B_c0_rows):
            row = list()
            for c in range(B_c0_cols):
                raw_v = _dgs_get(parts, header_map, f'B_c0:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.B_c0.append(row)

        raw_B_c1_rows = _dgs_get(parts, header_map, 'B_c1:SIZEROW')
        B_c1_rows = int(
            float(raw_B_c1_rows.replace(',', '.'))) if raw_B_c1_rows is not None and raw_B_c1_rows.strip() != '' else 0
        raw_B_c1_cols = _dgs_get(parts, header_map, 'B_c1:SIZECOL')
        B_c1_cols = int(
            float(raw_B_c1_cols.replace(',', '.'))) if raw_B_c1_cols is not None and raw_B_c1_cols.strip() != '' else 0
        obj.B_c1_SIZEROW = B_c1_rows
        obj.B_c1_SIZECOL = B_c1_cols
        obj.B_c1 = list()
        for r in range(B_c1_rows):
            row = list()
            for c in range(B_c1_cols):
                raw_v = _dgs_get(parts, header_map, f'B_c1:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.B_c1.append(row)

        raw_G_c0_rows = _dgs_get(parts, header_map, 'G_c0:SIZEROW')
        G_c0_rows = int(
            float(raw_G_c0_rows.replace(',', '.'))) if raw_G_c0_rows is not None and raw_G_c0_rows.strip() != '' else 0
        raw_G_c0_cols = _dgs_get(parts, header_map, 'G_c0:SIZECOL')
        G_c0_cols = int(
            float(raw_G_c0_cols.replace(',', '.'))) if raw_G_c0_cols is not None and raw_G_c0_cols.strip() != '' else 0
        obj.G_c0_SIZEROW = G_c0_rows
        obj.G_c0_SIZECOL = G_c0_cols
        obj.G_c0 = list()
        for r in range(G_c0_rows):
            row = list()
            for c in range(G_c0_cols):
                raw_v = _dgs_get(parts, header_map, f'G_c0:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.G_c0.append(row)

        raw_G_c1_rows = _dgs_get(parts, header_map, 'G_c1:SIZEROW')
        G_c1_rows = int(
            float(raw_G_c1_rows.replace(',', '.'))) if raw_G_c1_rows is not None and raw_G_c1_rows.strip() != '' else 0
        raw_G_c1_cols = _dgs_get(parts, header_map, 'G_c1:SIZECOL')
        G_c1_cols = int(
            float(raw_G_c1_cols.replace(',', '.'))) if raw_G_c1_cols is not None and raw_G_c1_cols.strip() != '' else 0
        obj.G_c1_SIZEROW = G_c1_rows
        obj.G_c1_SIZECOL = G_c1_cols
        obj.G_c1 = list()
        for r in range(G_c1_rows):
            row = list()
            for c in range(G_c1_cols):
                raw_v = _dgs_get(parts, header_map, f'G_c1:{r}:{c}')
                raw_v = raw_v.strip() if raw_v is not None else ''
                row.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)
            obj.G_c1.append(row)

        return obj


class ElmTow(DGSElement):
    """PowerFactory line coupling (ElmTow) that binds ElmLne circuits to a tower geometry."""
    __slots__ = (
        "ID",
        "OP",
        "loc_name",
        "fold_id",
        "outserv",
        "i_dist",
        "ngeo",
        "pGeo",
        "plines",
        "dpolar",
        "dphasing",
        "ctransp",
    )

    element_type = 'ElmTow'

    properties_list = [
        DgsProperty(name='ID', dgs_type='a:40', description='Unique identifier for DGS file', py_name='ID'),
        DgsProperty(name='OP', dgs_type='a:1', description='Operation', py_name='OP'),
        DgsProperty(name='loc_name', dgs_type='a:80', description='Name', py_name='loc_name'),
        DgsProperty(name='fold_id', dgs_type='p', description='In Folder', py_name='fold_id'),
        DgsProperty(name='outserv', dgs_type='i', description='Out of Service', py_name='outserv'),
        DgsProperty(name='i_dist', dgs_type='i', description='Line Model', py_name='i_dist'),
        DgsProperty(name='ngeo', dgs_type='i', description='Number of overhead line systems', py_name='ngeo'),
    ]

    def __init__(self):
        self.ID: str = ''
        self.OP: str = ''
        self.loc_name: str = ''
        self.fold_id: str | None = None
        self.outserv: int = 0
        self.i_dist: int = 0
        self.ngeo: int = 0

        # Dynamic vectors
        self.pGeo: List[str | None] = list()  # Pointers to TypTow/TypGeo
        self.plines: List[str | None] = list()  # Pointers to ElmLne / ElmLneRoute
        self.dpolar: List[float] = list()  # Polarity flags
        self.dphasing: List[int] = list()  # Physical phase arrangement per circuit
        self.ctransp: List[float] = list()  # Transposition per circuit

    @classmethod
    def parse_line(cls, line: str, header_map: dict[str, int]):
        """Parse ElmTow data line including variable-sized vectors."""
        parts = line.rstrip('\n').split(';')
        obj = cls()

        # Parse scalars
        for prop in cls.properties_list:
            idx = header_map.get(prop.name)
            if idx is None and prop.name == 'ID':
                idx = header_map.get('FID')

            if idx is not None and 0 <= idx < len(parts):
                raw = parts[idx]
                val = prop.parse(raw)
                setattr(obj, prop.py_name, val)

        # Geometry pointers
        raw_ng = _dgs_get(parts, header_map, 'pGeo:SIZEROW')
        ng = int(float(raw_ng.replace(',', '.'))) if raw_ng is not None and raw_ng.strip() != '' else 0
        obj.pGeo = list()
        for i in range(ng):
            raw_ptr = _dgs_get(parts, header_map, f'pGeo:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.pGeo.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        # Circuit pointers (ElmLne)
        raw_nl = _dgs_get(parts, header_map, 'plines:SIZEROW')
        nl = int(float(raw_nl.replace(',', '.'))) if raw_nl is not None and raw_nl.strip() != '' else 0
        obj.plines = list()
        for i in range(nl):
            raw_ptr = _dgs_get(parts, header_map, f'plines:{i}')
            raw_ptr = raw_ptr.strip() if raw_ptr is not None else ''
            obj.plines.append(raw_ptr if raw_ptr != '' and raw_ptr != '*' else None)

        # Polarity flags (optional)
        raw_np = _dgs_get(parts, header_map, 'dpolar:SIZEROW')
        np = int(float(raw_np.replace(',', '.'))) if raw_np is not None and raw_np.strip() != '' else 0
        obj.dpolar = list()
        for i in range(np):
            raw_v = _dgs_get(parts, header_map, f'dpolar:{i}')
            raw_v = raw_v.strip() if raw_v is not None else ''
            obj.dpolar.append(float(raw_v.replace(',', '.')) if raw_v != '' and raw_v != '*' else 0.0)

        raw_count: str | None = _dgs_get(parts, header_map, 'dphasing:SIZEROW')
        count: int = int(float(raw_count.replace(',', '.'))) if raw_count is not None and raw_count.strip() else 0
        for i in range(count):
            raw_value: str | None = _dgs_get(parts, header_map, f'dphasing:{i}')
            obj.dphasing.append(int(float(raw_value.replace(',', '.')))
                                if raw_value is not None and raw_value.strip() not in ('', '*') else 0)
        raw_count = _dgs_get(parts, header_map, 'ctransp:SIZEROW')
        count = int(float(raw_count.replace(',', '.'))) if raw_count is not None and raw_count.strip() else 0
        for i in range(count):
            raw_value = _dgs_get(parts, header_map, f'ctransp:{i}')
            obj.ctransp.append(float(raw_value.replace(',', '.'))
                               if raw_value is not None and raw_value.strip() not in ('', '*') else 0.0)

        return obj

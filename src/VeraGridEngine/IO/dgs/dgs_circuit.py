# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
# SPDX-License-Identifier: MPL-2.0
from __future__ import annotations

import math
import csv
import io
from itertools import chain
from pathlib import Path
from VeraGridEngine.IO.dgs.dgs_events import (
    DgsEventDeclaration, DgsEventKind, DgsEventOrigin, get_dgs_event_kind,
)
from typing import Any, Dict, Iterator, List, Type, Optional, Tuple
from VeraGridEngine.IO.dgs.dgs_objects import (
    BlkDef,
    BlkDiv,
    BlkFrom,
    BlkGoto,
    BlkMul,
    BlkRef,
    BlkSig,
    BlkSlot,
    BlkSum,
    BlkSwt,
    ChaRef,
    ChaVec,
    ComLdf,
    DgsProperty,
    DGSElement,
    ElmArea,
    ElmBoundary,
    ElmRelay,
    ElmOwner,
    ElmNec,
    ElmAsm,
    ElmBranch,
    ElmComp,
    ElmCoup,
    ElmCabsys,
    ElmClock,
    ElmDcibi,
    ElmBattery,
    ElmDsl,
    ElmFeeder,
    ElmGenstat,
    ElmGndswt,
    ElmPvsys,
    # Alex review required: VSC equipment rows converted into the final MultiCircuit.
    ElmVsc,
    ElmVscmono,
    ElmLne,
    ElmLnesec,
    ElmLod,
    ElmLodlv,
    ElmLodlvp,
    ElmNet,
    ElmPhi,
    ElmScap,
    ElmShnt,
    ElmSind,
    ElmSite,
    ElmStactrl,
    ElmSubstat,
    ElmSvs,
    ElmSym,
    ElmTerm,
    ElmTow,
    ElmTr2,
    IntQlim,
    IntQpcurve,
    IntThrating,
    ElmTr3,
    ElmTr4,
    ElmVac,
    ElmValve,
    ElmXnet,
    ElmZone,
    ElmZpu,
    General,
    IntFolder,
    IntSym,
    IntPrjfolder,
    IntGrf,
    IntMat,
    IntGrfcon,
    IntGrfgroup,
    IntGrfnet,
    IntRef,
    IntTemplate,
    Matrix,
    RelFuse,
    RelFrq,
    RelLslogic,
    RelLogic,
    RelIoc,
    RelToc,
    TypIoc,
    TypToc,
    RelChar,
    RelCtadapt,
    RelDisbl,
    RelDisloadenc,
    TypChar,
    TypCtadapt,
    TypDisbl,
    TypDisloadenc,
    RelDir,
    RelDisdir,
    RelZpol,
    TypDir,
    TypDisdir,
    TypZpol,
    RelDismho,
    RelDispoly,
    RelFdetect,
    TypDismho,
    TypDispoly,
    TypFdetect,
    RelLogdip,
    TypLogdip,
    RelMeasure,
    TypMeasure,
    RelTimer,
    TypTimer,
    ChaMat,
    TriDisc,
    TypRelay,
    TypChatoc,
    IntWdt,
    SetLevelvis,
    IntSdel,
    IntRunarrange,
    IntSubset,
    ChaPol,
    TypVtsec,
    TypBar,
    IntScheme,
    IntSstage,
    IntEvt,
    IntGrflayer,
    VisTitle,
    VisButton,
    SetTitm,
    PltAxis,
    SetFormat,
    SetGrfpage,
    SetVitxt,
    ComDpl,
    ComPython,
    IntFormsel,
    IntForm,
    IntMon,
    IntMonsel,
    SetSelect,
    SetFilt,
    RelUlim,
    RelRecl,
    TypRecl,
    RelBiasidiff,
    TypBiasidiff,
    RelFdetsie,
    TypFdetsie,
    RelDispspoly,
    TypDispspoly,
    RelFdetabb,
    TypFdetabb,
    RelSeldir,
    TypSeldir,
    ComOutage,
    ElmSamp,
    ElmRes,
    SetVilytaxis,
    SetVilytplot,
    SetVilytvalue,
    VisPlot,
    VisXyplot,
    PltDataseries,
    PltLinebarplot,
    PltTitle,
    PltLegend,
    TypUlim,
    RelFmeas,
    TypFmeas,
    TypLogic,
    TypFrq,
    StaCt,
    StaCubic,
    StaSwitch,
    StaImea,
    StaPqmea,
    StaVmea,
    StaVt,
    TypAsmo,
    TypCab,
    TypCabmult,
    TypCabsys,
    TypCon,
    TypCt,
    TypFuse,
    TypGeo,
    TypLne,
    TypLod,
    TypSind,
    TypSwitch,
    TypSym,
    TypTow,
    TypTr2,
    TypTr3,
    TypTr4,
    TypVt,
    _split_dgs_line,
)
from VeraGridEngine.basic_structures import Logger
from VeraGridEngine.IO.dgs.dgs_dynamic_connections import (
    DgsDynamicConnectionMap, build_dynamic_connection_map,
)

def parse_header(line: str) -> Tuple[str, Dict[str, int]]:
    """
    Parse $$ header line and return property -> index map.
    """
    element_type = line[2:].split(";", 1)[0]
    parts = line.strip().split(';')[1:]  # skip $$ElementType
    header_map: Dict[str, int] = {}

    for i, name_stub in enumerate(parts):
        name_stub = parts[i]
        stubs = name_stub.split("(")
        prop_name = stubs[0] if len(stubs) > 0 else name_stub
        header_map[prop_name] = i

        # PowerFactory exports commonly use 'FID' as the unique identifier column.
        # The schema in dgs_objects.py uses the python attribute name 'ID'. Map both.
        if prop_name == 'FID':
            header_map['ID'] = i

    return element_type, header_map


def event_field_type(name: str) -> str:
    """Select a DGS column type for a programmatically created event field.

    :param name: Event field name.
    :return: DGS column type.
    """
    if name in ("fold_id", "p_target", "p_from", "p_switch"):
        return "p"
    elif name in ("time", "dP", "dQ", "newP", "newQ", "t_ramp", "addmt", "v_lim", "R_f", "X_f", "L_f", "shcLocation",
                  "d_2ndph", "d_3rdph", "d_nph"):
        return "r"
    elif name in ("outserv", "mtime", "hrtime", "opt_evt", "powerChange", "iopt_src", "iopt_type", "iopt_load",
                  "iStage", "i_sysmat", "eventHandling", "i_switch", "i_allph", "i_a", "i_b", "i_c",
                  "i_n", "i_inst", "i_phase", "i_open", "i_scheme", "ctrl_type", "i_halfw", "i_larlow",
                  "i_what", "i_value", "ioutlnkcomp", "i_shc", "i_p2psc", "i_pspgf", "i_p2pgf", "iApplyShc",
                  "ZfaultInp", "lneshcbus", "i_clearShc",
                  "iSchemeStatus", "gnrl_modif", "tDateTime"):
        return "i"
    else:
        return "a"


def _elm_sind_initial_resistance_envelope_is_declared(
        elements: List[ElmSind],
) -> bool:
    """Validate and select the ``ElmSind.s:Rin`` output envelope.

    A DGS table owns one header for every row. Consequently, a legacy table
    cannot be mixed with enriched rows without changing the meaning of its
    missing resistance evidence. Validation occurs before the output file is
    opened so a rejected table cannot leave a truncated artifact.

    :param elements: Series-impedance rows scheduled for serialization.
    :return: Whether the output table must declare ``s:Rin``.
    :raises ValueError: If enriched and legacy rows are mixed or an enriched
        resistance is invalid.
    """
    declared_count: int = 0
    element: ElmSind
    for element in elements:
        if element.initial_resistance_column_declared:
            declared_count += 1
        else:
            pass

    if declared_count == 0:
        return False
    else:
        if declared_count == len(elements):
            for element in elements:
                if (
                        element.Rin is not None
                        and math.isfinite(element.Rin)
                        and element.Rin > 0.0
                ):
                    pass
                else:
                    raise ValueError(
                        "Cannot write an enriched ElmSind table with an invalid s:Rin value"
                    )
            return True
        else:
            raise ValueError(
                "Cannot write one ElmSind table with mixed legacy and enriched s:Rin evidence"
            )


class DgsUnmappedObject:
    """Retain extracted source data for a class without a DGS element model."""

    __slots__ = ("ID", "fold_id", "class_name", "attributes", "source_offset")

    def __init__(self, object_id: str, parent_id: str, class_name: str,
                 attributes: Dict[str, Any], source_offset: int) -> None:
        """Store the extracted object without assigning unverified meanings.

        :param object_id: Source object identifier.
        :param parent_id: Source parent identifier, or an empty string.
        :param class_name: PowerFactory class name.
        :param attributes: Extracted source fields, including validated arrays and references.
        :param source_offset: Byte offset in the decoded source payload.
        :return: None.
        """
        self.ID: str = object_id
        self.fold_id: str = parent_id
        self.class_name: str = class_name
        self.attributes: Dict[str, Any] = attributes
        self.source_offset: int = source_offset


class DgsCircuit:
    """Strongly-typed container for a PowerFactory DGS file."""
    __slots__ = (
        "events",
        "unmapped_objects",
        "pfd_external_references",
        "pfd_resolved_external_references",
        "simulation_event_folders",
        "event_folder_parents",
        "_id_counter",
        "generals",
        "blkdefs",
        "blkdivs",
        "blkfroms",
        "blkgotos",
        "blkmuls",
        "blkrefs",
        "blksigs",
        "blkslots",
        "blksums",
        "comldfs",
        "blkswts",
        "elmcomps",
        "elmdsls",
        "elmbranches",
        "charefs",
        "chavecs",
        "elmasms",
        "elmcoups",
        "elmcabsyss",
        "elmclocks",
        "elmdcibis",
        "elmbatteries",
        "elmvalves",
        "elmfeeders",
        "elmgenstats",
        "elmgndswts",
        "elmpvsyss",
        "elmvscs",
        "elmvscmonos",
        "elmlnes",
        "elmtows",
        "elmsinds",
        "elmlnesecs",
        "elmvacs",
        "elmlods",
        "elmlodlvs",
        "elmlodlvps",
        "elmnets",
        "elmphis",
        "elmshnts",
        "elmsvss",
        "elmzpus",
        "elmscaps",
        "elmsites",
        "elmstactrls",
        "elmsubstats",
        "elmsyms",
        "elmterms",
        "elmtr2s",
        "intqlims",
        "intqpcurves",
        "intthratings",
        "elmtr3s",
        "elmtr4s",
        "elmxnets",
        "elmzones",
        "elmareas",
        "elmboundaries",
        "elmrelays",
        "elmowners",
        "elmnecs",
        "intfolders",
        "intsyms",
        "intprjfolders",
        "intrefs",
        "inttemplates",
        "intgrfs",
        "intmats",
        "intgrfcons",
        "intgrfgroups",
        "intgrfnets",
        "matrixes",
        "relfuses",
        "relfrqs",
        "rellslogics",
        "rellogics",
        "reliocs",
        "reltocs",
        "typiocs",
        "typtocs",
        "relchars",
        "relctadapts",
        "reldisbls",
        "reldisloadencs",
        "typchars",
        "typctadapts",
        "typdisbls",
        "typdisloadencs",
        "reldirs",
        "reldisdirs",
        "relzpols",
        "typdirs",
        "typdisdirs",
        "typzpols",
        "reldismhos",
        "reldispolys",
        "relfdetects",
        "typdismhos",
        "typdispolys",
        "typfdetects",
        "rellogdips",
        "typlogdips",
        "relmeasures",
        "typmeasures",
        "reltimers",
        "typtimers",
        "chamats",
        "tridiscs",
        "typrelays",
        "typchatocs",
        "intwdts",
        "setlevelvis_settings",
        "intsdels",
        "intrunarranges",
        "intsubsets",
        "chapols",
        "typvtsecs",
        "typbars",
        "intschemes",
        "intsstages",
        "intevts",
        "intgrflayers",
        "vistitles",
        "visbuttons",
        "settitms",
        "pltaxes",
        "setformats",
        "setgrfpages",
        "setvitxts",
        "comdpls",
        "compythons",
        "intformsels",
        "intforms",
        "intmons",
        "intmonsels",
        "setselects",
        "setfilts",
        "relulims",
        "relrecls",
        "typrecls",
        "relbiasidiffs",
        "typbiasidiffs",
        "relfdetsies",
        "typfdetsies",
        "reldispspolys",
        "typdispspolys",
        "relfdetabbs",
        "typfdetabbs",
        "relseldirs",
        "typseldirs",
        "comoutages",
        "elmsamps",
        "elmresults",
        "setvilytaxes",
        "setvilytplots",
        "setvilytvalues",
        "visplots",
        "visxyplots",
        "pltdataseries",
        "pltlinebarplots",
        "plttitles",
        "pltlegends",
        "typulims",
        "relfmeas",
        "typfmeas",
        "typlogics",
        "typfrqs",
        "stacubics",
        "stacts",
        "staimeas",
        "stapqmeas",
        "staswitchs",
        "stavmeas",
        "stavts",
        "typswitches",
        "typasmos",
        "typcts",
        "typfuses",
        "typcabs",
        "typcabmults",
        "typcabsys",
        "typcons",
        "typgeos",
        "typlnes",
        "typtows",
        "typsinds",
        "typlods",
        "typsyms",
        "typtr2s",
        "typtr3s",
        "typtr4s",
        "typvts",
        "_CLASS_TO_LIST",
        "logger",
    )

    _ELEMENT_CLASSES: List[Type[DGSElement]] = [
        General,
        BlkDef,
        BlkDiv,
        BlkFrom,
        BlkGoto,
        BlkMul,
        BlkRef,
        BlkSig,
        BlkSlot,
        BlkSum,
        BlkSwt,
        ChaRef,
        ChaVec,
        ComLdf,
        ElmComp,
        ElmDsl,
        ElmBranch,
        ElmAsm,
        ElmCoup,
        ElmCabsys,
        ElmClock,
        ElmDcibi,
        ElmBattery,
        ElmValve,
        ElmFeeder,
        ElmGenstat,
        ElmGndswt,
        ElmPvsys,
        # Alex review required: recognize both VSC formats as declarative DGS elements.
        ElmVsc,
        ElmVscmono,
        ElmLne,
        ElmTow,
        ElmZpu,
        ElmScap,
        ElmSind,
        ElmLnesec,
        ElmVac,
        ElmLod,
        ElmLodlv,
        ElmLodlvp,
        ElmNet,
        ElmPhi,
        ElmShnt,
        ElmSvs,
        ElmSite,
        ElmStactrl,
        ElmSubstat,
        ElmSym,
        ElmTerm,
        ElmTr2,
        IntQlim,
        IntQpcurve,
        IntThrating,
        ElmTr3,
        ElmTr4,
        ElmXnet,
        ElmZone,
        ElmArea,
        ElmBoundary,
        ElmRelay,
        ElmOwner,
        ElmNec,
        IntFolder,
        IntSym,
        IntPrjfolder,
        IntRef,
        IntTemplate,
        IntGrf,
        IntMat,
        IntGrfcon,
        IntGrfgroup,
        IntGrfnet,
        Matrix,
        RelFuse,
        RelFrq,
        RelLslogic,
        RelLogic,
        RelIoc,
        RelToc,
        TypIoc,
        TypToc,
        RelChar,
        RelCtadapt,
        RelDisbl,
        RelDisloadenc,
        TypChar,
        TypCtadapt,
        TypDisbl,
        TypDisloadenc,
        RelDir,
        RelDisdir,
        RelZpol,
        TypDir,
        TypDisdir,
        TypZpol,
        RelDismho,
        RelDispoly,
        RelFdetect,
        TypDismho,
        TypDispoly,
        TypFdetect,
        RelLogdip,
        TypLogdip,
        RelMeasure,
        TypMeasure,
        RelTimer,
        TypTimer,
        ChaMat,
        TriDisc,
        TypRelay,
        TypChatoc,
        IntWdt,
        SetLevelvis,
        IntSdel,
        IntRunarrange,
        IntSubset,
        ChaPol,
        TypVtsec,
        TypBar,
        IntScheme,
        IntSstage,
        IntEvt,
        IntGrflayer,
        VisTitle,
        VisButton,
        SetTitm,
        PltAxis,
        SetFormat,
        SetGrfpage,
        SetVitxt,
        ComDpl,
        ComPython,
        IntFormsel,
        IntForm,
        IntMon,
        IntMonsel,
        SetSelect,
        SetFilt,
        RelUlim,
        RelRecl,
        TypRecl,
        RelBiasidiff,
        TypBiasidiff,
        RelFdetsie,
        TypFdetsie,
        RelDispspoly,
        TypDispspoly,
        RelFdetabb,
        TypFdetabb,
        RelSeldir,
        TypSeldir,
        ComOutage,
        ElmSamp,
        ElmRes,
        SetVilytaxis,
        SetVilytplot,
        SetVilytvalue,
        VisPlot,
        VisXyplot,
        PltDataseries,
        PltLinebarplot,
        PltTitle,
        PltLegend,
        TypUlim,
        RelFmeas,
        TypFmeas,
        TypLogic,
        TypFrq,
        StaCubic,
        StaCt,
        StaImea,
        StaPqmea,
        StaSwitch,
        StaVmea,
        StaVt,
        TypSwitch,
        TypAsmo,
        TypCt,
        TypFuse,
        TypCab,
        TypCabmult,
        TypCabsys,
        TypCon,
        TypGeo,
        TypLne,
        TypTow,
        TypSind,
        TypLod,
        TypSym,
        TypTr2,
        TypTr3,
        TypTr4,
        TypVt,
    ]

    ELEMENT_CLASS_BY_KIND: Dict[str, Type[DGSElement]] = {
        cls.element_type: cls for cls in _ELEMENT_CLASSES
    }

    def __init__(self) -> None:
        """Allocate independent source collections.

        :return: None.
        """
        # Keep event ownership separate: a DSL-local event is a definition,
        # whereas an IntEvt child belongs to the scheduled simulation queue.
        self.events: List[DgsEventDeclaration] = list()
        self.unmapped_objects: List[DgsUnmappedObject] = list()
        self.pfd_external_references: Dict[str, str] = dict()
        self.pfd_resolved_external_references: set[str] = set()
        self.simulation_event_folders: set[str] = set()
        self.event_folder_parents: Dict[str, str | None] = dict()
        self._id_counter = 0

        self.generals: List[General] = list()
        self.blkdefs: List[BlkDef] = list()
        self.blkdivs: List[BlkDiv] = list()
        self.blkfroms: List[BlkFrom] = list()
        self.blkgotos: List[BlkGoto] = list()
        self.blkmuls: List[BlkMul] = list()
        self.blkrefs: List[BlkRef] = list()
        self.blksigs: List[BlkSig] = list()
        self.blkslots: List[BlkSlot] = list()
        self.blksums: List[BlkSum] = list()
        self.comldfs: List[ComLdf] = list()
        self.blkswts: List[BlkSwt] = list()
        self.elmcomps: List[ElmComp] = list()
        self.elmdsls: List[ElmDsl] = list()
        self.elmbranches: List[ElmBranch] = list()
        self.charefs: List[ChaRef] = list()
        self.chavecs: List[ChaVec] = list()
        self.elmasms: List[ElmAsm] = list()
        self.elmcoups: List[ElmCoup] = list()
        self.elmcabsyss: List[ElmCabsys] = list()
        self.elmclocks: List[ElmClock] = list()
        self.elmdcibis: List[ElmDcibi] = list()
        self.elmvalves: List[ElmValve] = list()
        self.elmfeeders: List[ElmFeeder] = list()
        self.elmgenstats: List[ElmGenstat] = list()
        self.elmgndswts: List[ElmGndswt] = list()
        self.elmpvsyss: List[ElmPvsys] = list()
        # Alex review required: discard transient collections after creating the final VSC devices.
        self.elmvscs: List[ElmVsc] = list()
        self.elmvscmonos: List[ElmVscmono] = list()
        self.elmlnes: List[ElmLne] = list()
        self.elmtows: List[ElmTow] = list()
        self.elmsinds: List[ElmSind] = list()
        self.elmlnesecs: List[ElmLnesec] = list()
        self.elmbatteries: List[ElmBattery] = list()
        self.elmvacs: List[ElmVac] = list()
        self.elmlods: List[ElmLod] = list()
        self.elmlodlvs: List[ElmLodlv] = list()
        self.elmlodlvps: List[ElmLodlvp] = list()
        self.elmnets: List[ElmNet] = list()
        self.elmphis: List[ElmPhi] = list()
        self.elmshnts: List[ElmShnt] = list()
        self.elmsvss: List[ElmSvs] = list()
        self.elmzpus: List[ElmZpu] = list()
        self.elmscaps: List[ElmScap] = list()
        self.elmsites: List[ElmSite] = list()
        self.elmstactrls: List[ElmStactrl] = list()
        self.elmsubstats: List[ElmSubstat] = list()
        self.elmsyms: List[ElmSym] = list()
        self.elmterms: List[ElmTerm] = list()
        self.elmtr2s: List[ElmTr2] = list()
        self.intqlims: List[IntQlim] = list()
        self.intqpcurves: List[IntQpcurve] = list()
        self.intthratings: List[IntThrating] = list()
        self.elmtr3s: List[ElmTr3] = list()
        self.elmtr4s: List[ElmTr4] = list()
        self.elmxnets: List[ElmXnet] = list()
        self.elmzones: List[ElmZone] = list()
        self.elmareas: List[ElmArea] = list()
        self.elmboundaries: List[ElmBoundary] = list()
        self.elmrelays: List[ElmRelay] = list()
        self.elmowners: List[ElmOwner] = list()
        self.elmnecs: List[ElmNec] = list()
        self.intfolders: List[IntFolder] = list()
        self.intsyms: List[IntSym] = list()
        self.intprjfolders: List[IntPrjfolder] = list()
        self.intrefs: List[IntRef] = list()
        self.inttemplates: List[IntTemplate] = list()
        self.intgrfs: List[IntGrf] = list()
        self.intmats: List[IntMat] = list()
        self.intgrfcons: List[IntGrfcon] = list()
        self.intgrfgroups: List[IntGrfgroup] = list()
        self.intgrfnets: List[IntGrfnet] = list()
        self.matrixes: List[Matrix] = list()
        self.relfuses: List[RelFuse] = list()
        self.relfrqs: List[RelFrq] = list()
        self.rellslogics: List[RelLslogic] = list()
        self.rellogics: List[RelLogic] = list()
        self.reliocs: List[RelIoc] = list()
        self.reltocs: List[RelToc] = list()
        self.typiocs: List[TypIoc] = list()
        self.typtocs: List[TypToc] = list()
        self.relchars: List[RelChar] = list()
        self.relctadapts: List[RelCtadapt] = list()
        self.reldisbls: List[RelDisbl] = list()
        self.reldisloadencs: List[RelDisloadenc] = list()
        self.typchars: List[TypChar] = list()
        self.typctadapts: List[TypCtadapt] = list()
        self.typdisbls: List[TypDisbl] = list()
        self.typdisloadencs: List[TypDisloadenc] = list()
        self.reldirs: List[RelDir] = list()
        self.reldisdirs: List[RelDisdir] = list()
        self.relzpols: List[RelZpol] = list()
        self.typdirs: List[TypDir] = list()
        self.typdisdirs: List[TypDisdir] = list()
        self.typzpols: List[TypZpol] = list()
        self.reldismhos: List[RelDismho] = list()
        self.reldispolys: List[RelDispoly] = list()
        self.relfdetects: List[RelFdetect] = list()
        self.typdismhos: List[TypDismho] = list()
        self.typdispolys: List[TypDispoly] = list()
        self.typfdetects: List[TypFdetect] = list()
        self.rellogdips: List[RelLogdip] = list()
        self.typlogdips: List[TypLogdip] = list()
        self.relmeasures: List[RelMeasure] = list()
        self.typmeasures: List[TypMeasure] = list()
        self.reltimers: List[RelTimer] = list()
        self.typtimers: List[TypTimer] = list()
        self.chamats: List[ChaMat] = list()
        self.tridiscs: List[TriDisc] = list()
        self.typrelays: List[TypRelay] = list()
        self.typchatocs: List[TypChatoc] = list()
        self.intwdts: List[IntWdt] = list()
        self.setlevelvis_settings: List[SetLevelvis] = list()
        self.intsdels: List[IntSdel] = list()
        self.intrunarranges: List[IntRunarrange] = list()
        self.intsubsets: List[IntSubset] = list()
        self.chapols: List[ChaPol] = list()
        self.typvtsecs: List[TypVtsec] = list()
        self.typbars: List[TypBar] = list()
        self.intschemes: List[IntScheme] = list()
        self.intsstages: List[IntSstage] = list()
        self.intevts: List[IntEvt] = list()
        self.intgrflayers: List[IntGrflayer] = list()
        self.vistitles: List[VisTitle] = list()
        self.visbuttons: List[VisButton] = list()
        self.settitms: List[SetTitm] = list()
        self.pltaxes: List[PltAxis] = list()
        self.setformats: List[SetFormat] = list()
        self.setgrfpages: List[SetGrfpage] = list()
        self.setvitxts: List[SetVitxt] = list()
        self.comdpls: List[ComDpl] = list()
        self.compythons: List[ComPython] = list()
        self.intformsels: List[IntFormsel] = list()
        self.intforms: List[IntForm] = list()
        self.intmons: List[IntMon] = list()
        self.intmonsels: List[IntMonsel] = list()
        self.setselects: List[SetSelect] = list()
        self.setfilts: List[SetFilt] = list()
        self.relulims: List[RelUlim] = list()
        self.relrecls: List[RelRecl] = list()
        self.typrecls: List[TypRecl] = list()
        self.relbiasidiffs: List[RelBiasidiff] = list()
        self.typbiasidiffs: List[TypBiasidiff] = list()
        self.relfdetsies: List[RelFdetsie] = list()
        self.typfdetsies: List[TypFdetsie] = list()
        self.reldispspolys: List[RelDispspoly] = list()
        self.typdispspolys: List[TypDispspoly] = list()
        self.relfdetabbs: List[RelFdetabb] = list()
        self.typfdetabbs: List[TypFdetabb] = list()
        self.relseldirs: List[RelSeldir] = list()
        self.typseldirs: List[TypSeldir] = list()
        self.comoutages: List[ComOutage] = list()
        self.elmsamps: List[ElmSamp] = list()
        self.elmresults: List[ElmRes] = list()
        self.setvilytaxes: List[SetVilytaxis] = list()
        self.setvilytplots: List[SetVilytplot] = list()
        self.setvilytvalues: List[SetVilytvalue] = list()
        self.visplots: List[VisPlot] = list()
        self.visxyplots: List[VisXyplot] = list()
        self.pltdataseries: List[PltDataseries] = list()
        self.pltlinebarplots: List[PltLinebarplot] = list()
        self.plttitles: List[PltTitle] = list()
        self.pltlegends: List[PltLegend] = list()
        self.typulims: List[TypUlim] = list()
        self.relfmeas: List[RelFmeas] = list()
        self.typfmeas: List[TypFmeas] = list()
        self.typlogics: List[TypLogic] = list()
        self.typfrqs: List[TypFrq] = list()
        self.stacubics: List[StaCubic] = list()
        self.stacts: List[StaCt] = list()
        self.staimeas: List[StaImea] = list()
        self.stapqmeas: List[StaPqmea] = list()
        self.staswitchs: List[StaSwitch] = list()
        self.stavmeas: List[StaVmea] = list()
        self.stavts: List[StaVt] = list()
        self.typswitches: List[TypSwitch] = list()
        self.typasmos: List[TypAsmo] = list()
        self.typcts: List[TypCt] = list()
        self.typfuses: List[TypFuse] = list()
        self.typcabs: List[TypCab] = list()
        self.typcabmults: List[TypCabmult] = list()
        self.typcabsys: List[TypCabsys] = list()
        self.typcons: List[TypCon] = list()
        self.typgeos: List[TypGeo] = list()
        self.typlnes: List[TypLne] = list()
        self.typtows: List[TypTow] = list()
        self.typsinds: List[TypSind] = list()
        self.typlods: List[TypLod] = list()
        self.typsyms: List[TypSym] = list()
        self.typtr2s: List[TypTr2] = list()
        self.typtr3s: List[TypTr3] = list()
        self.typtr4s: List[TypTr4] = list()
        self.typvts: List[TypVt] = list()

        self._CLASS_TO_LIST: Dict[Type[DGSElement], List[DGSElement]] = {
            General: self.generals,
            BlkDef: self.blkdefs,
            BlkDiv: self.blkdivs,
            BlkFrom: self.blkfroms,
            BlkGoto: self.blkgotos,
            BlkMul: self.blkmuls,
            BlkRef: self.blkrefs,
            BlkSig: self.blksigs,
            BlkSlot: self.blkslots,
            BlkSum: self.blksums,
            BlkSwt: self.blkswts,
            ChaRef: self.charefs,
            ChaVec: self.chavecs,
            ComLdf: self.comldfs,
            ElmComp: self.elmcomps,
            ElmDsl: self.elmdsls,
            ElmBranch: self.elmbranches,
            ElmAsm: self.elmasms,
            ElmCoup: self.elmcoups,
            ElmCabsys: self.elmcabsyss,
            ElmClock: self.elmclocks,
            ElmDcibi: self.elmdcibis,
            ElmValve: self.elmvalves,
            ElmFeeder: self.elmfeeders,
            ElmGenstat: self.elmgenstats,
            ElmGndswt: self.elmgndswts,
            ElmPvsys: self.elmpvsyss,
            # Alex review required: route each VSC table into its typed import collection.
            ElmVsc: self.elmvscs,
            ElmVscmono: self.elmvscmonos,
            ElmLne: self.elmlnes,
            ElmTow: self.elmtows,
            ElmZpu: self.elmzpus,
            ElmScap: self.elmscaps,
            ElmSind: self.elmsinds,
            ElmLnesec: self.elmlnesecs,
            ElmBattery: self.elmbatteries,
            ElmVac: self.elmvacs,
            ElmLod: self.elmlods,
            ElmLodlv: self.elmlodlvs,
            ElmLodlvp: self.elmlodlvps,
            ElmNet: self.elmnets,
            ElmPhi: self.elmphis,
            ElmShnt: self.elmshnts,
            ElmSvs: self.elmsvss,
            ElmSite: self.elmsites,
            ElmStactrl: self.elmstactrls,
            ElmSubstat: self.elmsubstats,
            ElmSym: self.elmsyms,
            ElmTerm: self.elmterms,
            ElmTr2: self.elmtr2s,
            IntQlim: self.intqlims,
            IntQpcurve: self.intqpcurves,
            IntThrating: self.intthratings,
            ElmTr3: self.elmtr3s,
            ElmTr4: self.elmtr4s,
            ElmXnet: self.elmxnets,
            ElmZone: self.elmzones,
            ElmArea: self.elmareas,
            ElmBoundary: self.elmboundaries,
            ElmRelay: self.elmrelays,
            ElmOwner: self.elmowners,
            ElmNec: self.elmnecs,
            IntFolder: self.intfolders,
            IntSym: self.intsyms,
            IntPrjfolder: self.intprjfolders,
            IntRef: self.intrefs,
            IntTemplate: self.inttemplates,
            IntGrf: self.intgrfs,
            IntMat: self.intmats,
            IntGrfcon: self.intgrfcons,
            IntGrfgroup: self.intgrfgroups,
            IntGrfnet: self.intgrfnets,
            Matrix: self.matrixes,
            RelFuse: self.relfuses,
            RelFrq: self.relfrqs,
            RelLslogic: self.rellslogics,
            RelLogic: self.rellogics,
            RelIoc: self.reliocs,
            RelToc: self.reltocs,
            TypIoc: self.typiocs,
            TypToc: self.typtocs,
            RelChar: self.relchars,
            RelCtadapt: self.relctadapts,
            RelDisbl: self.reldisbls,
            RelDisloadenc: self.reldisloadencs,
            TypChar: self.typchars,
            TypCtadapt: self.typctadapts,
            TypDisbl: self.typdisbls,
            TypDisloadenc: self.typdisloadencs,
            RelDir: self.reldirs,
            RelDisdir: self.reldisdirs,
            RelZpol: self.relzpols,
            TypDir: self.typdirs,
            TypDisdir: self.typdisdirs,
            TypZpol: self.typzpols,
            RelDismho: self.reldismhos,
            RelDispoly: self.reldispolys,
            RelFdetect: self.relfdetects,
            TypDismho: self.typdismhos,
            TypDispoly: self.typdispolys,
            TypFdetect: self.typfdetects,
            RelLogdip: self.rellogdips,
            TypLogdip: self.typlogdips,
            RelMeasure: self.relmeasures,
            TypMeasure: self.typmeasures,
            RelTimer: self.reltimers,
            TypTimer: self.typtimers,
            ChaMat: self.chamats,
            TriDisc: self.tridiscs,
            TypRelay: self.typrelays,
            TypChatoc: self.typchatocs,
            IntWdt: self.intwdts,
            SetLevelvis: self.setlevelvis_settings,
            IntSdel: self.intsdels,
            IntRunarrange: self.intrunarranges,
            IntSubset: self.intsubsets,
            ChaPol: self.chapols,
            TypVtsec: self.typvtsecs,
            TypBar: self.typbars,
            IntScheme: self.intschemes,
            IntSstage: self.intsstages,
            IntEvt: self.intevts,
            IntGrflayer: self.intgrflayers,
            VisTitle: self.vistitles,
            VisButton: self.visbuttons,
            SetTitm: self.settitms,
            PltAxis: self.pltaxes,
            SetFormat: self.setformats,
            SetGrfpage: self.setgrfpages,
            SetVitxt: self.setvitxts,
            ComDpl: self.comdpls,
            ComPython: self.compythons,
            IntFormsel: self.intformsels,
            IntForm: self.intforms,
            IntMon: self.intmons,
            IntMonsel: self.intmonsels,
            SetSelect: self.setselects,
            SetFilt: self.setfilts,
            RelUlim: self.relulims,
            RelRecl: self.relrecls,
            TypRecl: self.typrecls,
            RelBiasidiff: self.relbiasidiffs,
            TypBiasidiff: self.typbiasidiffs,
            RelFdetsie: self.relfdetsies,
            TypFdetsie: self.typfdetsies,
            RelDispspoly: self.reldispspolys,
            TypDispspoly: self.typdispspolys,
            RelFdetabb: self.relfdetabbs,
            TypFdetabb: self.typfdetabbs,
            RelSeldir: self.relseldirs,
            TypSeldir: self.typseldirs,
            ComOutage: self.comoutages,
            ElmSamp: self.elmsamps,
            ElmRes: self.elmresults,
            SetVilytaxis: self.setvilytaxes,
            SetVilytplot: self.setvilytplots,
            SetVilytvalue: self.setvilytvalues,
            VisPlot: self.visplots,
            VisXyplot: self.visxyplots,
            PltDataseries: self.pltdataseries,
            PltLinebarplot: self.pltlinebarplots,
            PltTitle: self.plttitles,
            PltLegend: self.pltlegends,
            TypUlim: self.typulims,
            RelFmeas: self.relfmeas,
            TypFmeas: self.typfmeas,
            TypLogic: self.typlogics,
            TypFrq: self.typfrqs,
            StaCubic: self.stacubics,
            StaCt: self.stacts,
            StaImea: self.staimeas,
            StaPqmea: self.stapqmeas,
            StaSwitch: self.staswitchs,
            StaVmea: self.stavmeas,
            StaVt: self.stavts,
            TypSwitch: self.typswitches,
            TypAsmo: self.typasmos,
            TypCt: self.typcts,
            TypFuse: self.typfuses,
            TypCab: self.typcabs,
            TypCabmult: self.typcabmults,
            TypCabsys: self.typcabsys,
            TypCon: self.typcons,
            TypGeo: self.typgeos,
            TypLne: self.typlnes,
            TypTow: self.typtows,
            TypSind: self.typsinds,
            TypLod: self.typlods,
            TypSym: self.typsyms,
            TypTr2: self.typtr2s,
            TypTr3: self.typtr3s,
            TypTr4: self.typtr4s,
            TypVt: self.typvts,
        }

        self.logger = Logger()

    def new_id(self) -> str:
        """

        :return:
        """
        self._id_counter += 1
        return str(self._id_counter)

    def get_all_elements_iter(self) -> Iterator[DGSElement]:
        """Iterate over every parsed DGS element in schema order.

        This public boundary lets import layers build exact FID indexes without
        reaching into the circuit's private class registry.

        :return: Iterator over all parsed DGS elements.
        """
        element_list: List[DGSElement]
        element: DGSElement
        for element_list in self._CLASS_TO_LIST.values():
            for element in element_list:
                yield element

    def add_element_cubicles(self, element_id: str, dgs_buses: List[ElmTerm]):
        """
        Add cubicles + their StaSwitch objects.
        IMPORTANT: Import expects StaSwitch.fold_id == StaCubic.ID.
        """
        for i, b in enumerate(dgs_buses):
            c = StaCubic()
            c.ID = self.new_id()
            c.loc_name = f"StaCubic_{c.ID}"
            c.obj_id = element_id
            c.obj_bus = i
            c.fold_id = b.ID
            c.it2p1 = 0
            c.it2p2 = 1
            c.it2p3 = 2
            self.stacubics.append(c)

            # Create the switch that belongs to this cubicle
            sw = StaSwitch()
            sw.ID = self.new_id()
            sw.loc_name = f"StaSwitch_{sw.ID}"
            sw.fold_id = c.ID  # points to StaCubic.ID
            sw.on_off = 1  # default closed
            sw.typ_id = ""
            sw.iUse = 0
            sw.for_name = ""
            sw.aUsage = "cbk"  # matches typical PF exports
            self.staswitchs.append(sw)

    def parse_dgs(self, path: str) -> None:
        """
        Parse a DGS file and populate the typed lists.
        """
        path2 = Path(path)
        current_cls: Optional[Type[DGSElement]] = None
        header_map: Dict[str, int] | None = None
        value_event_kind: DgsEventKind | None = None
        is_event_folder: bool = False
        event_field_types: Dict[str, str] = dict()

        with path2.open("r", encoding="utf-8", errors="ignore", newline="") as f:
            for raw_line in f:
                line = raw_line.strip()

                if line == "" or line.startswith("*"):
                    # Empty line or comment
                    pass

                elif line.startswith("$$"):
                    # Header line
                    element_type, header_map = parse_header(line)
                    value_event_kind = get_dgs_event_kind(element_type)
                    is_event_folder = element_type == "IntEvt"
                    event_field_types = dict()
                    if value_event_kind is not None:
                        for column in line.split(";")[1:]:
                            field_name, separator, field_type = column.partition("(")
                            if separator and field_type.endswith(")"):
                                event_field_types[field_name] = field_type[:-1]
                                if field_name == "FID":
                                    event_field_types["ID"] = field_type[:-1]
                                else:
                                    pass
                            else:
                                pass
                    else:
                        pass
                    normalized_element_type: str
                    if element_type in ("ElmPhi__pll", "ElmPhi__Pll"):
                        # PowerFactory exposes the implementation suffix on
                        # some native PLL exports. Both names share the exact
                        # declarative ElmPhi row contract.
                        normalized_element_type = "ElmPhi"
                    else:
                        normalized_element_type = element_type
                    current_cls = self.ELEMENT_CLASS_BY_KIND.get(
                        normalized_element_type,
                        None,
                    )

                else:
                    # A quoted DGS field may span physical lines; consume one
                    # complete CSV record before dispatching to element parsers.
                    record_parts: List[str] = next(csv.reader(chain((raw_line,), f), delimiter=";", strict=True))
                    record_buffer: io.StringIO = io.StringIO(newline="")
                    csv.writer(record_buffer, delimiter=";", lineterminator="\n").writerow(record_parts)
                    line = record_buffer.getvalue()[:-1]
                    if (value_event_kind is not None or is_event_folder) and header_map is not None:
                        event_parts: List[str] = _split_dgs_line(line)
                        event_fields: Dict[str, str] = dict()
                        event_key: str
                        event_column: int
                        for event_key, event_column in header_map.items():
                            if event_column < len(event_parts):
                                field_type: str | None = event_field_types.get(event_key, None)
                                if (value_event_kind is not None and field_type is not None
                                        and field_type.startswith("a") and event_key not in ("ID", "FID", "OP")):
                                    event_fields[event_key] = event_parts[event_column]
                                else:
                                    event_fields[event_key] = event_parts[event_column].strip()
                            else:
                                pass
                        if value_event_kind is not None:
                            self.events.append(DgsEventDeclaration(value_event_kind, event_fields,
                                                                   field_types=event_field_types))
                        else:
                            folder_id: str | None = event_fields.get("ID", None)
                            if folder_id is not None:
                                self.simulation_event_folders.add(folder_id)
                                self.event_folder_parents[folder_id] = event_fields.get("fold_id", None)
                                self.intevts.append(IntEvt.parse_line(line, header_map))
                            else:
                                pass
                    elif current_cls is not None:
                        obj = current_cls.parse_line(line=line, header_map=header_map)

                        if obj is not None:
                            if isinstance(obj, ElmSind):
                                if header_map is not None:
                                    # Preserve whether the source declared the
                                    # enriched physical-resistance envelope so
                                    # invalid data cannot masquerade as legacy.
                                    obj.initial_resistance_column_declared = (
                                        "s:Rin" in header_map
                                    )
                                else:
                                    obj.initial_resistance_column_declared = False
                            else:
                                pass
                            objects_lst = self._CLASS_TO_LIST[current_cls]
                            objects_lst.append(obj)

    def write_dgs(self, path: str) -> None:
        """Write the circuit to a declarative DGS file.

        :param path: Destination DGS path.
        :return: None.
        """
        path2 = Path(path)
        elm_sind_resistance_declared: bool = (
            _elm_sind_initial_resistance_envelope_is_declared(
                elements=self.elmsinds,
            )
        )
        opaque_scripts: int = sum(bool(script.encScript or script.encScriptExt or script.dataExtBlob
                                       or script.raw_pfd_payload is not None) for script in self.comdpls)
        if opaque_scripts:
            self.logger.add_warning("Opaque PFD script data cannot be serialized to DGS",
                                    value=opaque_scripts, device_class="ComDpl")
        else:
            pass
        opaque_python: int = sum(bool(script.dataExtBlob or script.raw_pfd_payload is not None)
                                 for script in self.compythons)
        if opaque_python:
            self.logger.add_warning("Opaque PFD Python command data cannot be serialized to DGS",
                                    value=opaque_python, device_class="ComPython")
        else:
            pass
        opaque_ratings: int = sum(rating.raw_pfd_payload is not None for rating in self.intthratings)
        if opaque_ratings:
            self.logger.add_warning("Opaque thermal rating source data cannot be written to DGS",
                                    value=opaque_ratings, device_class="IntThrating")
        else:
            pass
        opaque_curves: int = sum(curve.raw_pfd_payload is not None for curve in self.intqlims)
        opaque_curves += sum(curve.raw_pfd_payload is not None for curve in self.intqpcurves)
        opaque_matrices: int = sum(matrix.raw_pfd_payload is not None for matrix in self.intmats)
        if opaque_curves or opaque_matrices:
            self.logger.add_warning("Opaque PFD capability or matrix data cannot be written to DGS",
                                    value=opaque_curves + opaque_matrices)
        else:
            pass
        opaque_cable_systems: int = sum(cable.raw_pfd_payload is not None for cable in self.elmcabsyss)
        if opaque_cable_systems:
            self.logger.add_warning("Opaque PFD cable-system data cannot be serialized to DGS",
                                    value=opaque_cable_systems, device_class="ElmCabsys")
        else:
            pass
        opaque_symbols: int = sum(symbol.raw_pfd_payload is not None for symbol in self.intsyms)
        if opaque_symbols:
            self.logger.add_warning("Original PFD symbol payloads cannot be serialized to DGS",
                                    value=opaque_symbols, device_class="IntSym")
        else:
            pass
        opaque_multicore_cables: int = sum(cable.raw_pfd_payload is not None for cable in self.typcabmults)
        if opaque_multicore_cables:
            self.logger.add_warning("Original PFD multicore cable payloads cannot be serialized to DGS",
                                    value=opaque_multicore_cables, device_class="TypCabmult")
        else:
            pass
        opaque_physical_cables: int = sum(cable.raw_pfd_payload is not None for cable in self.typcabs)
        if opaque_physical_cables:
            self.logger.add_warning("Some PFD physical cable source data cannot be serialized to DGS",
                                    value=opaque_physical_cables, device_class="TypCab")
        else:
            pass
        opaque_cable_types: int = sum(cable.raw_pfd_payload is not None for cable in self.typcabsys)
        if opaque_cable_types:
            self.logger.add_warning("Opaque PFD cable-system type data cannot be serialized to DGS",
                                    value=opaque_cable_types, device_class="TypCabsys")
        else:
            pass
        opaque_clocks: int = sum(clock.raw_pfd_payload is not None for clock in self.elmclocks)
        if opaque_clocks:
            self.logger.add_warning("Opaque PFD clock data cannot be serialized to DGS",
                                    value=opaque_clocks, device_class="ElmClock")
        else:
            pass
        opaque_buttons: int = sum(button.raw_pfd_payload is not None for button in self.visbuttons)
        if opaque_buttons:
            self.logger.add_warning("Opaque PFD button data cannot be serialized to DGS",
                                    value=opaque_buttons, device_class="VisButton")
        else:
            pass
        opaque_folders: int = sum(folder.raw_pfd_payload is not None for folder in self.intprjfolders)
        if opaque_folders:
            self.logger.add_warning("Opaque PFD project folder data cannot be serialized to DGS",
                                    value=opaque_folders, device_class="IntPrjfolder")
        else:
            pass
        pfd_pv_count: int = sum(pv.raw_pfd_payload is not None for pv in self.elmpvsyss)
        if pfd_pv_count:
            self.logger.add_warning("Some photovoltaic PFD source fields are not written to DGS",
                                    value=pfd_pv_count, device_class="ElmPvsys")
        else:
            pass

        with path2.open("w", encoding="utf-8") as f:

            comment = "*" * 80 + "\n"
            comment += "* Created with VeraGrid\n"
            comment += "*" * 80 + "\n"
            f.write(comment + "\n")

            for cls in self._ELEMENT_CLASSES:
                objects: List[DGSElement] = self._CLASS_TO_LIST[cls]

                if len(objects) > 0:
                    output_properties: List[DgsProperty] = list()
                    extra_headers: List[str] = list()
                    vector_widths: List[int] = list()
                    matrix_rows: int = 0
                    matrix_columns: int = 0
                    rating_matrix_sizes: List[Tuple[int, int]] = list()
                    prop: DgsProperty
                    for prop in cls.properties_list:
                        omit_legacy_resistance: bool = (
                                cls is ElmSind
                                and not elm_sind_resistance_declared
                                and prop.name == "s:Rin"
                        )
                        omit_cable_array: bool = (cls is TypCabsys and prop.name.split(':', 1)[0]
                                                  in ("pcab_c", "nphas", "xy_c", "dInom"))
                        if omit_legacy_resistance or omit_cable_array:
                            pass
                        else:
                            output_properties.append(prop)

                    # Variable-width protection settings share one table header.
                    if cls is RelLslogic:
                        for name in ("shed", "Tbreak", "iout", "pLoad"):
                            width: int = 0
                            for protection in self.rellslogics:
                                if name == "shed":
                                    width = max(width, len(protection.shed))
                                elif name == "Tbreak":
                                    width = max(width, len(protection.Tbreak))
                                elif name == "iout":
                                    width = max(width, len(protection.iout))
                                else:
                                    width = max(width, len(protection.pLoad))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            column_type: str = "p" if name == "pLoad" else "r"
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}({column_type})")
                    elif cls is RelLogic:
                        for name in ("iout", "pSwitch"):
                            width = 0
                            for protection_logic in self.rellogics:
                                if name == "iout":
                                    width = max(width, len(protection_logic.iout))
                                else:
                                    width = max(width, len(protection_logic.pSwitch))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            column_type = "p" if name == "pSwitch" else "r"
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}({column_type})")
                    elif cls is RelLogdip:
                        for name in ("iout", "pSwitch"):
                            width = 0
                            for logic in self.rellogdips:
                                if name == "iout":
                                    width = max(width, len(logic.iout))
                                else:
                                    width = max(width, len(logic.pSwitch))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            column_type = "r" if name == "iout" else "p"
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}({column_type})")
                        for name in ("sTripsig", "sLogic"):
                            width = 0
                            for logic in self.rellogdips:
                                value = logic.sTripsig if name == "sTripsig" else logic.sLogic
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is TypLogdip:
                        for name in ("sInput", "sOutput", "sOutTrip", "sDefLogic"):
                            width = 0
                            for logic_type in self.typlogdips:
                                if name == "sInput":
                                    value = logic_type.sInput
                                elif name == "sOutput":
                                    value = logic_type.sOutput
                                elif name == "sOutTrip":
                                    value = logic_type.sOutTrip
                                else:
                                    value = logic_type.sDefLogic
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is TypChar:
                        for name in ("pcharac", "prcharac"):
                            width = 0
                            for characteristic_type in self.typchars:
                                if name == "pcharac":
                                    width = max(width, len(characteristic_type.pcharac))
                                else:
                                    width = max(width, len(characteristic_type.prcharac))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(p)")
                    elif cls is TypToc:
                        for name in ("pcharac", "prcharac"):
                            width = 0
                            for overcurrent_type in self.typtocs:
                                if name == "pcharac":
                                    width = max(width, len(overcurrent_type.pcharac))
                                else:
                                    width = max(width, len(overcurrent_type.prcharac))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(p)")
                    elif cls is SetLevelvis:
                        for name in ("rPrioCols", "rPrioScals"):
                            width = 0
                            for visibility in self.setlevelvis_settings:
                                if name == "rPrioCols":
                                    width = max(width, len(visibility.rPrioCols))
                                else:
                                    width = max(width, len(visibility.rPrioScals))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                    elif cls is IntGrflayer:
                        for name in ("loadGenPrioColsR", "loadGenPrioScalsR"):
                            width = 0
                            for layer in self.intgrflayers:
                                if name == "loadGenPrioColsR":
                                    width = max(width, len(layer.loadGenPrioColsR))
                                else:
                                    width = max(width, len(layer.loadGenPrioScalsR))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                    elif cls in (VisTitle, VisButton):
                        for index in range(4):
                            extra_headers.append(f"Position:{index}(r)")
                    elif cls is SetTitm:
                        width = max((len(settings.tit_bmp.split("\n")) if settings.tit_bmp else 0
                                     for settings in self.settitms), default=0)
                        vector_widths.append(width)
                        extra_headers.append("tit_bmp:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"tit_bmp:{index}(a)")
                    elif cls is IntScheme:
                        for name in ("desc", "sRepres"):
                            width = 0
                            for scheme in self.intschemes:
                                value = scheme.desc if name == "desc" else scheme.sRepres
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is IntSym:
                        for vector_index, name in enumerate(("rX", "rY")):
                            width = max((len((symbol.rX, symbol.rY)[vector_index]) for symbol in self.intsyms), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                        width = max((len(symbol.sGeos.split("\n")) if symbol.sGeos else 0
                                     for symbol in self.intsyms), default=0)
                        vector_widths.append(width)
                        extra_headers.append("sGeos:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"sGeos:{index}(a)")
                    elif cls is IntPrjfolder:
                        width = max((len(folder.desc.split("\n")) if folder.desc else 0
                                     for folder in self.intprjfolders), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is IntSstage:
                        width = max((len(stage.desc.split("\n")) if stage.desc else 0
                                     for stage in self.intsstages), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is IntEvt:
                        width = max((len(folder.desc.split("\n")) if folder.desc else 0
                                     for folder in self.intevts), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is ComDpl:
                        dpl_text_names: Tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                                            "xDesc", "xScript", "xNotes")
                        dpl_array_names: Tuple[str, ...] = ("obj_name", "obj_desc", "IntType",
                                                             "IntName", "IntExpr", "IntUnit",
                                                             "IntDesc", "IntResType", "IntResName",
                                                             "IntResExpr", "IntResDynModPar", "IntResUnit",
                                                             "IntResDesc")
                        dpl_text_widths: List[int] = [0] * len(dpl_text_names)
                        dpl_array_widths: List[int] = [0] * len(dpl_array_names)
                        dpl_ref_width: int = 0
                        for script in self.comdpls:
                            for index, value in enumerate((script.typemetadata_version, script.typemetadata_key, script.typemetadata_changeLog,
                                                           script.xDesc, script.xScript, script.xNotes)):
                                dpl_text_widths[index] = max(dpl_text_widths[index], len(value.split("\n")) if value else 0)
                            for index, vector in enumerate((script.obj_name, script.obj_desc, script.IntType,
                                                            script.IntName, script.IntExpr, script.IntUnit,
                                                            script.IntDesc, script.IntResType, script.IntResName,
                                                            script.IntResExpr, script.IntResDynModPar, script.IntResUnit,
                                                            script.IntResDesc)):
                                dpl_array_widths[index] = max(dpl_array_widths[index], len(vector))
                            dpl_ref_width = max(dpl_ref_width, len(script.obj_id))
                        for name, width in zip(dpl_text_names, dpl_text_widths):
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        for name, width in zip(dpl_array_names, dpl_array_widths):
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        vector_widths.append(dpl_ref_width)
                        extra_headers.append("obj_id:SIZEROW(i)")
                        for index in range(dpl_ref_width):
                            extra_headers.append(f"obj_id:{index}(p)")
                    elif cls is ComPython:
                        python_text_names: Tuple[str, ...] = ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                                               "xScript", "xDesc", "xNotes")
                        python_array_names: Tuple[str, ...] = ("IntType", "IntName", "IntExpr", "IntUnit", "IntDesc",
                                                                "obj_name", "obj_desc", "IntResType", "IntResName",
                                                                "IntResExpr", "IntResUnit", "IntResDesc")
                        python_widths: List[int] = [0] * 19
                        for script in self.compythons:
                            for index, value in enumerate((script.typemetadata_version, script.typemetadata_key,
                                                           script.typemetadata_changeLog, script.xScript, script.xDesc, script.xNotes)):
                                python_widths[index] = max(python_widths[index], len(value.split("\n")) if value else 0)
                            for index, vector in enumerate((script.IntType, script.IntName, script.IntExpr, script.IntUnit,
                                                            script.IntDesc, script.obj_name, script.obj_desc, script.IntResType,
                                                            script.IntResName, script.IntResExpr, script.IntResUnit, script.IntResDesc), 6):
                                python_widths[index] = max(python_widths[index], len(vector))
                            python_widths[18] = max(python_widths[18], len(script.obj_id))
                        for names, code in ((python_text_names, "a"), (python_array_names, "a"), (("obj_id",), "p")):
                            for name in names:
                                width = python_widths[len(vector_widths)]
                                vector_widths.append(width)
                                extra_headers.append(f"{name}:SIZEROW(i)")
                                for index in range(width):
                                    extra_headers.append(f"{name}:{index}({code})")
                    elif cls is IntFormsel:
                        text_names: Tuple[str, ...] = ("otar_bas_s", "otar_ldf_s", "otar_ldf_r", "otar_shc_s",
                                                       "otar_shc_r", "otar_pro_s", "otar_pro_r", "otar_hrm_s",
                                                       "otar_hrm_r", "otar_rms_s", "otar_rms_r", "otar_emt_r",
                                                       "otar_opf_s", "otar_opf_r", "otar_shcf_s", "otar_shcf_r",
                                                       "otar_rel_s", "otar_sans_s", "otar_sans_r", "otar_s613_s")
                        form_names: Tuple[str, ...] = ("form_bas_s", "form_ldf_s", "form_ldf_r", "form_shc_s",
                                                       "form_shc_r", "form_pro_s", "form_pro_r", "form_hrm_s",
                                                       "form_hrm_r", "form_rms_s", "form_rms_r", "form_emt_r",
                                                       "form_opf_s", "form_opf_r", "form_shcf_s", "form_shcf_r",
                                                       "all_forms", "brc_forms", "nod_forms", "form_this",
                                                       "form_rel_s", "form_sans_s", "form_sans_r", "form_s613_s")
                        text_widths: List[int] = [0] * len(text_names)
                        form_widths: List[int] = [0] * len(form_names)
                        for selection in self.intformsels:
                            for index, value in enumerate((selection.otar_bas_s, selection.otar_ldf_s, selection.otar_ldf_r,
                                                           selection.otar_shc_s, selection.otar_shc_r, selection.otar_pro_s,
                                                           selection.otar_pro_r, selection.otar_hrm_s, selection.otar_hrm_r,
                                                           selection.otar_rms_s, selection.otar_rms_r, selection.otar_emt_r,
                                                           selection.otar_opf_s, selection.otar_opf_r, selection.otar_shcf_s,
                                                           selection.otar_shcf_r, selection.otar_rel_s, selection.otar_sans_s,
                                                           selection.otar_sans_r, selection.otar_s613_s)):
                                text_widths[index] = max(text_widths[index], len(value.split("\n")) if value else 0)
                            for index, vector in enumerate((selection.form_bas_s, selection.form_ldf_s, selection.form_ldf_r,
                                                            selection.form_shc_s, selection.form_shc_r, selection.form_pro_s,
                                                            selection.form_pro_r, selection.form_hrm_s, selection.form_hrm_r,
                                                            selection.form_rms_s, selection.form_rms_r, selection.form_emt_r,
                                                            selection.form_opf_s, selection.form_opf_r, selection.form_shcf_s,
                                                            selection.form_shcf_r, selection.all_forms, selection.brc_forms,
                                                            selection.nod_forms, selection.form_this, selection.form_rel_s,
                                                            selection.form_sans_s, selection.form_sans_r, selection.form_s613_s)):
                                form_widths[index] = max(form_widths[index], len(vector))
                        for name, width in zip(text_names, text_widths):
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        for name, width in zip(form_names, form_widths):
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(p)")
                    elif cls is IntForm:
                        width = max((len(form.lstr.split("\n")) if form.lstr else 0
                                     for form in self.intforms), default=0)
                        vector_widths.append(width)
                        extra_headers.append("lstr:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"lstr:{index}(a)")
                    elif cls is IntMon:
                        width = max((len(monitor.vars) for monitor in self.intmons), default=0)
                        vector_widths.append(width)
                        extra_headers.append("vars:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"vars:{index}(a)")
                    elif cls is TypRelay:
                        for name in ("pblk", "ptyp"):
                            width = 0
                            for relay_type in self.typrelays:
                                if name == "pblk":
                                    width = max(width, len(relay_type.pblk))
                                else:
                                    width = max(width, len(relay_type.ptyp))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(p)")
                        for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog",
                                     "sCopyright", "desc"):
                            width = 0
                            for relay_type in self.typrelays:
                                if name == "typemetadata_version":
                                    value = relay_type.typemetadata_version
                                elif name == "typemetadata_key":
                                    value = relay_type.typemetadata_key
                                elif name == "typemetadata_changeLog":
                                    value = relay_type.typemetadata_changeLog
                                elif name == "sCopyright":
                                    value = relay_type.sCopyright
                                else:
                                    value = relay_type.desc
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is TriDisc:
                        for name in ("cases", "desc"):
                            width = 0
                            for scale in self.tridiscs:
                                value = scale.cases if name == "cases" else scale.desc
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is IntQpcurve:
                        for index, name in enumerate(("P", "Q", "Ppu", "Qpu")):
                            width = max((len((curve.P, curve.Q, curve.Ppu, curve.Qpu)[index])
                                         for curve in self.intqpcurves), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(r)")
                        for index, name in enumerate(("desc", "cimRdfId")):
                            width = max((len(value.split("\n")) if value else 0 for value in
                                         ((curve.pfd_desc, curve.cimRdfId)[index] for curve in self.intqpcurves)), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(a)")
                    elif cls is IntMat:
                        for characteristic_matrix in self.intmats:
                            matrix_rows = max(matrix_rows, len(characteristic_matrix.matrix))
                            matrix_columns = max(matrix_columns, max((len(row) for row in characteristic_matrix.matrix), default=0))
                        extra_headers.extend(("M:SIZEROW(i)", "M:SIZECOL(i)"))
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"M:{row_index}:{column_index}(r)")
                        for index, name in enumerate(("RowLabels", "ColLabels")):
                            width = max((len(value.split("\n")) if value else 0 for value in
                                         ((matrix.pfd_row_labels, matrix.pfd_column_labels)[index]
                                          for matrix in self.intmats)), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(a)")
                    elif cls is IntQlim:
                        for index, name in enumerate(("cap_P", "cap_Qmn", "cap_Qmx", "cap_Ppu", "cap_Qmnpu", "cap_Qmxpu",
                                                      "volevel", "volevelpu", "psetpoin", "psetpoinpu")):
                            width = 0
                            for curve in self.intqlims:
                                curve_vectors: Tuple[List[float | None], ...] = (curve.cap_P or (curve.active_power if curve.inputmod != 1 else list()),
                                                 curve.cap_Qmn or (curve.reactive_power_min if curve.inputmod != 1 else list()),
                                                 curve.cap_Qmx or (curve.reactive_power_max if curve.inputmod != 1 else list()),
                                                 curve.cap_Ppu or (curve.active_power if curve.inputmod == 1 else list()),
                                                 curve.cap_Qmnpu or (curve.reactive_power_min if curve.inputmod == 1 else list()),
                                                 curve.cap_Qmxpu or (curve.reactive_power_max if curve.inputmod == 1 else list()),
                                                 curve.volevel, curve.volevelpu, curve.psetpoin, curve.psetpoinpu)
                                width = max(width, len(curve_vectors[index]))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(r)")
                        for index, name in enumerate(("MatrixQmax", "MatQmaxpu", "MatrixQmin", "MatQminpu")):
                            rows: int = 0
                            columns: int = 0
                            for curve in self.intqlims:
                                curve_matrix: List[List[float | None]] = (curve.MatrixQmax, curve.MatQmaxpu, curve.MatrixQmin, curve.MatQminpu)[index]
                                rows = max(rows, len(curve_matrix))
                                columns = max(columns, max((len(row) for row in curve_matrix), default=0))
                            rating_matrix_sizes.append((rows, columns))
                            extra_headers.extend((f"{name}:SIZEROW(i)", f"{name}:SIZECOL(i)"))
                            for row_index in range(rows):
                                for column_index in range(columns):
                                    extra_headers.append(f"{name}:{row_index}:{column_index}(r)")
                        width = max((len(curve.pfd_desc.split("\n")) if curve.pfd_desc else 0
                                     for curve in self.intqlims), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for column_index in range(width):
                            extra_headers.append(f"desc:{column_index}(a)")
                    elif cls is TypCabmult:
                        for vector_index, name in enumerate(TypCabmult.vector_names):
                            width = max((len(cable.vectors()[vector_index]) for cable in self.typcabmults), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                        matrix_rows = max((len(cable.Polar_c) for cable in self.typcabmults), default=0)
                        matrix_columns = max((len(row) for cable in self.typcabmults for row in cable.Polar_c), default=0)
                        extra_headers.append("Polar_c:SIZEROW(i)")
                        extra_headers.append("Polar_c:SIZECOL(i)")
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"Polar_c:{row_index}:{column_index}(r)")
                        for text_index, name in enumerate(TypCabmult.text_names):
                            width = max((len(cable.texts()[text_index].split("\n")) if cable.texts()[text_index] else 0
                                         for cable in self.typcabmults), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is TypCab:
                        for name in ("materialCond", "materialIns"):
                            if name == "materialCond":
                                width = max((len(cable.materialCond) for cable in self.typcabs), default=0)
                            else:
                                width = max((len(cable.materialIns) for cable in self.typcabs), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                        width = max((len(cable.pfd_desc.split("\n")) if cable.pfd_desc else 0
                                     for cable in self.typcabs), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is TypCabsys:
                        for vector_index, name in enumerate(TypCabsys.vector_names):
                            width = max((len(cable.vectors()[vector_index]) for cable in self.typcabsys), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                        for matrix_index, name in enumerate(TypCabsys.matrix_names):
                            rows = max((len((cable.coordinates(), cable.Polar_c)[matrix_index])
                                        for cable in self.typcabsys), default=0)
                            columns = max((len(row) for cable in self.typcabsys
                                           for row in (cable.coordinates(), cable.Polar_c)[matrix_index]), default=0)
                            rating_matrix_sizes.append((rows, columns))
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            extra_headers.append(f"{name}:SIZECOL(i)")
                            for row_index in range(rows):
                                for column_index in range(columns):
                                    extra_headers.append(f"{name}:{row_index}:{column_index}(r)")
                        width = max((len(cable.cable_references()) for cable in self.typcabsys), default=0)
                        vector_widths.append(width)
                        extra_headers.append("pcab_c:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"pcab_c:{index}(p)")
                        width = max((len(cable.desc.split("\n")) if cable.desc else 0
                                     for cable in self.typcabsys), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is ElmCabsys:
                        for vector_index, name in enumerate(ElmCabsys.vector_names):
                            width = max((len(cable.vectors()[vector_index]) for cable in self.elmcabsyss), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(r)")
                        for matrix_index, name in enumerate(ElmCabsys.matrix_names):
                            rows = max((len(cable.matrices()[matrix_index]) for cable in self.elmcabsyss), default=0)
                            columns = max((len(row) for cable in self.elmcabsyss
                                           for row in cable.matrices()[matrix_index]), default=0)
                            rating_matrix_sizes.append((rows, columns))
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            extra_headers.append(f"{name}:SIZECOL(i)")
                            for row_index in range(rows):
                                for column_index in range(columns):
                                    extra_headers.append(f"{name}:{row_index}:{column_index}(r)")
                        width = max((len(cable.plines) for cable in self.elmcabsyss), default=0)
                        vector_widths.append(width)
                        extra_headers.append("plines:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"plines:{index}(p)")
                        width = max((len(cable.desc.split("\n")) if cable.desc else 0
                                     for cable in self.elmcabsyss), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                    elif cls is IntThrating:
                        for index, name in enumerate(("preload", "duration", "configTa", "configWind", "configSolar")):
                            width = max((len((rating.preload, rating.duration, rating.configTa, rating.configWind,
                                              rating.configSolar)[index]) for rating in self.intthratings), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(r)")
                        for index, name in enumerate(("MyMatrix", "contRatMat")):
                            rows: int = 0
                            columns: int = 0
                            for rating in self.intthratings:
                                rating_matrix: List[List[float | None]] = (rating.MyMatrix, rating.contRatMat)[index]
                                rows = max(rows, len(rating_matrix))
                                columns = max(columns, max((len(row) for row in rating_matrix), default=0))
                            rating_matrix_sizes.append((rows, columns))
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            extra_headers.append(f"{name}:SIZECOL(i)")
                            for row_index in range(rows):
                                for column_index in range(columns):
                                    extra_headers.append(f"{name}:{row_index}:{column_index}(r)")
                        for index, name in enumerate(("desc", "typemetadata_version", "typemetadata_key", "typemetadata_changeLog")):
                            width = max((len(value.split("\n")) if value else 0 for value in
                                         ((rating.pfd_desc, rating.typemetadata_version, rating.typemetadata_key,
                                           rating.typemetadata_changeLog)[index] for rating in self.intthratings)), default=0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for column_index in range(width):
                                extra_headers.append(f"{name}:{column_index}(a)")
                    elif cls is ChaMat:
                        for characteristic in self.chamats:
                            matrix_rows = max(matrix_rows, len(characteristic.matrix))
                            for matrix_row in characteristic.matrix:
                                matrix_columns = max(matrix_columns, len(matrix_row))
                        extra_headers.append("matrix:SIZEROW(i)")
                        extra_headers.append("matrix:SIZECOL(i)")
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"matrix:{row_index}:{column_index}(r)")
                        for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "desc"):
                            width = 0
                            for characteristic in self.chamats:
                                if name == "typemetadata_version":
                                    value = characteristic.typemetadata_version
                                elif name == "typemetadata_key":
                                    value = characteristic.typemetadata_key
                                elif name == "typemetadata_changeLog":
                                    value = characteristic.typemetadata_changeLog
                                else:
                                    value = characteristic.desc
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is TypChatoc:
                        for characteristic in self.typchatocs:
                            matrix_rows = max(matrix_rows, len(characteristic.vmat))
                            for matrix_row in characteristic.vmat:
                                matrix_columns = max(matrix_columns, len(matrix_row))
                        extra_headers.append("vmat:SIZEROW(i)")
                        extra_headers.append("vmat:SIZECOL(i)")
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"vmat:{row_index}:{column_index}(r)")
                        for name in ("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "expr"):
                            width = 0
                            for characteristic in self.typchatocs:
                                if name == "typemetadata_version":
                                    value = characteristic.typemetadata_version
                                elif name == "typemetadata_key":
                                    value = characteristic.typemetadata_key
                                elif name == "typemetadata_changeLog":
                                    value = characteristic.typemetadata_changeLog
                                else:
                                    value = characteristic.expr
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls is IntMonsel:
                        width = max((len(selection.mon_ptrs) for selection in self.intmonsels), default=0)
                        vector_widths.append(width)
                        extra_headers.append("mon_ptrs:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"mon_ptrs:{index}(p)")
                    elif cls is SetFilt:
                        for name in ("objset", "expr", "sInFold", "ptrName"):
                            width = 0
                            for filt in self.setfilts:
                                if name == "objset":
                                    value = filt.objset
                                elif name == "expr":
                                    value = filt.expr
                                elif name == "sInFold":
                                    value = filt.sInFold
                                else:
                                    value = filt.ptrName
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                    elif cls in (ChaPol, TypVtsec, TypBar):
                        type_widths: List[int] = [0, 0, 0, 0]
                        if cls is ChaPol:
                            for characteristic in self.chapols:
                                for index, value in enumerate((characteristic.typemetadata_version, characteristic.typemetadata_key,
                                                               characteristic.typemetadata_changeLog, characteristic.desc)):
                                    type_widths[index] = max(type_widths[index], len(value.split("\n")) if value else 0)
                        elif cls is TypVtsec:
                            for voltage_type in self.typvtsecs:
                                for index, value in enumerate((voltage_type.typemetadata_version, voltage_type.typemetadata_key,
                                                               voltage_type.typemetadata_changeLog, voltage_type.desc)):
                                    type_widths[index] = max(type_widths[index], len(value.split("\n")) if value else 0)
                        else:
                            for bar_type in self.typbars:
                                for index, value in enumerate((bar_type.typemetadata_version, bar_type.typemetadata_key,
                                                               bar_type.typemetadata_changeLog, bar_type.desc)):
                                    type_widths[index] = max(type_widths[index], len(value.split("\n")) if value else 0)
                        for name, width in zip(("typemetadata_version", "typemetadata_key", "typemetadata_changeLog", "desc"), type_widths):
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        if cls is TypVtsec:
                            width = max((len(voltage_type.sectaps) for voltage_type in self.typvtsecs), default=0)
                            vector_widths.append(width)
                            extra_headers.append("sectaps:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"sectaps:{index}(r)")
                        else:
                            pass
                    elif cls is IntSubset:
                        for name in ("desc", "paraminfo"):
                            width = 0
                            for subset in self.intsubsets:
                                value = subset.desc if name == "desc" else subset.paraminfo
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        width = max((len(subset.pOpd) for subset in self.intsubsets), default=0)
                        vector_widths.append(width)
                        extra_headers.append("pOpd:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"pOpd:{index}(p)")
                    elif cls is IntRunarrange:
                        width = max((len(arrangement.desc.split("\n")) if arrangement.desc else 0
                                     for arrangement in self.intrunarranges), default=0)
                        vector_widths.append(width)
                        extra_headers.append("desc:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"desc:{index}(a)")
                        width = max((len(arrangement.pOpd) for arrangement in self.intrunarranges), default=0)
                        vector_widths.append(width)
                        extra_headers.append("pOpd:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"pOpd:{index}(p)")
                    elif cls is PltTitle:
                        width = max((len(title.titleString.split("\n")) if title.titleString else 0
                                     for title in self.plttitles), default=0)
                        vector_widths.append(width)
                        extra_headers.append("titleString:SIZEROW(i)")
                        for index in range(width):
                            extra_headers.append(f"titleString:{index}(a)")
                    elif cls is PltDataseries:
                        numeric_names: Tuple[str, ...] = ("curveTableVisible", "curveTableNormalise", "curveTableNormValue",
                            "curveTableAxisIndexY", "curveTableNormaliseX", "curveTableNormValueX", "curveTableAxisIndexX",
                            "curveTableColor", "curveTableLineStyle", "curveTableLineWidth", "curveTableSampleMarker",
                            "curveTableShape", "curveTableFillStyle")
                        series_text_names: Tuple[str, ...] = ("harmonicStandard", "harmonicLimits")
                        series_array_names: Tuple[str, ...] = ("curveVariableStore", "curveAngleStore", "curveVariableStoreX", "curveTableLabel")
                        series_ref_names: Tuple[str, ...] = ("curveTableResultFile", "curveTableElement", "curveFunctionStore",
                                                             "curveTableElementX", "discreteBarAxisElements")
                        series_widths: List[int] = [0] * 24
                        for series in self.pltdataseries:
                            numeric_vectors = (series.curveTableVisible, series.curveTableNormalise, series.curveTableNormValue,
                                series.curveTableAxisIndexY, series.curveTableNormaliseX, series.curveTableNormValueX,
                                series.curveTableAxisIndexX, series.curveTableColor, series.curveTableLineStyle,
                                series.curveTableLineWidth, series.curveTableSampleMarker, series.curveTableShape,
                                series.curveTableFillStyle)
                            text_values = (series.harmonicStandard, series.harmonicLimits)
                            text_arrays = (series.curveVariableStore, series.curveAngleStore, series.curveVariableStoreX,
                                           series.curveTableLabel)
                            reference_vectors = (series.curveTableResultFile, series.curveTableElement, series.curveFunctionStore,
                                                 series.curveTableElementX, series.discreteBarAxisElements)
                            for index, vector in enumerate(numeric_vectors):
                                series_widths[index] = max(series_widths[index], len(vector))
                            for index, value in enumerate(text_values, len(numeric_vectors)):
                                series_widths[index] = max(series_widths[index], len(value.split("\n")) if value else 0)
                            for index, vector in enumerate(text_arrays, len(numeric_vectors) + len(text_values)):
                                series_widths[index] = max(series_widths[index], len(vector))
                            for index, vector in enumerate(reference_vectors, len(numeric_vectors) + len(text_values) + len(text_arrays)):
                                series_widths[index] = max(series_widths[index], len(vector))
                        for names, code in ((numeric_names, "r"), (series_text_names, "a"),
                                            (series_array_names, "a"), (series_ref_names, "p")):
                            for name in names:
                                width = series_widths[len(vector_widths)]
                                vector_widths.append(width)
                                extra_headers.append(f"{name}:SIZEROW(i)")
                                for index in range(width):
                                    extra_headers.append(f"{name}:{index}({code})")
                    elif cls is VisPlot or cls is VisXyplot:
                        if cls is VisPlot:
                            plot_numeric_names: Tuple[str, ...] = ("Color", "Style", "Width", "Height", "Brush",
                                                                    "dIsNom", "dValNom", "cIdx")
                            plot_text_names: Tuple[str, ...] = ("Variable", "Objectx", "Variablex", "userdesc", "descx", "fullLimits")
                            plot_reference_names: Tuple[str, ...] = ("ResFile", "funObj", "Elements", "pObjs")
                        else:
                            plot_numeric_names = ("x_min", "x_max", "y_min", "y_max", "vColor", "vStyle", "vWidth", "cIdx",
                                                  "x_off", "y_off", "dIsNom", "dValNom", "dIsNomX", "dValNomX")
                            plot_text_names = ("unit", "xVar", "yVar", "userdy", "userdx")
                            plot_reference_names = ("pxObj", "pyObj", "ResFile")
                        plot_widths: List[int] = [0] * (len(plot_numeric_names) + len(plot_text_names) + len(plot_reference_names))
                        if cls is VisPlot:
                            for plot in self.visplots:
                                numeric_vectors = (plot.Color, plot.Style, plot.Width, plot.Height, plot.Brush,
                                                   plot.dIsNom, plot.dValNom, plot.cIdx)
                                text_values = (plot.Variable, plot.Objectx, plot.Variablex, plot.userdesc, plot.descx, plot.fullLimits)
                                reference_vectors = (plot.ResFile, plot.funObj, plot.Elements, plot.pObjs)
                                for index, vector in enumerate(numeric_vectors):
                                    plot_widths[index] = max(plot_widths[index], len(vector))
                                for index, value in enumerate(text_values, len(numeric_vectors)):
                                    plot_widths[index] = max(plot_widths[index], len(value.split("\n")) if value else 0)
                                for index, vector in enumerate(reference_vectors, len(numeric_vectors) + len(text_values)):
                                    plot_widths[index] = max(plot_widths[index], len(vector))
                        else:
                            for plot_xy in self.visxyplots:
                                numeric_vectors = (plot_xy.x_min, plot_xy.x_max, plot_xy.y_min, plot_xy.y_max, plot_xy.vColor,
                                                   plot_xy.vStyle, plot_xy.vWidth, plot_xy.cIdx, plot_xy.x_off, plot_xy.y_off,
                                                   plot_xy.dIsNom, plot_xy.dValNom, plot_xy.dIsNomX, plot_xy.dValNomX)
                                text_values = (plot_xy.unit, plot_xy.xVar, plot_xy.yVar, plot_xy.userdy, plot_xy.userdx)
                                reference_vectors = (plot_xy.pxObj, plot_xy.pyObj, plot_xy.ResFile)
                                for index, vector in enumerate(numeric_vectors):
                                    plot_widths[index] = max(plot_widths[index], len(vector))
                                for index, value in enumerate(text_values, len(numeric_vectors)):
                                    plot_widths[index] = max(plot_widths[index], len(value.split("\n")) if value else 0)
                                for index, vector in enumerate(reference_vectors, len(numeric_vectors) + len(text_values)):
                                    plot_widths[index] = max(plot_widths[index], len(vector))
                        for index in range(4):
                            extra_headers.append(f"Position:{index}(r)")
                        for names, code in ((plot_numeric_names, "r"), (plot_text_names, "a"), (plot_reference_names, "p")):
                            for name in names:
                                width = plot_widths[len(vector_widths)]
                                vector_widths.append(width)
                                extra_headers.append(f"{name}:SIZEROW(i)")
                                for index in range(width):
                                    extra_headers.append(f"{name}:{index}({code})")
                    elif cls is ElmRes:
                        for name in ("desc", "cases", "header"):
                            width = 0
                            for result in self.elmresults:
                                if name == "desc":
                                    value = result.desc
                                elif name == "cases":
                                    value = result.cases
                                else:
                                    value = result.header
                                width = max(width, len(value.split("\n")) if value else 0)
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(a)")
                        for name in ("pXObjs", "pObjs", "pObjects", "pXObjects"):
                            width = 0
                            for result in self.elmresults:
                                if name == "pXObjs":
                                    width = max(width, len(result.pXObjs))
                                elif name == "pObjs":
                                    width = max(width, len(result.pObjs))
                                elif name == "pObjects":
                                    width = max(width, len(result.pObjects))
                                else:
                                    width = max(width, len(result.pXObjects))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}(p)")
                    elif cls is ComOutage:
                        for name in ("IntState", "Elms", "Nodes", "Couplers", "CouplersClose", "Faults", "pSWSC"):
                            width = 0
                            for outage in self.comoutages:
                                if name == "IntState":
                                    width = max(width, len(outage.IntState))
                                elif name == "Elms":
                                    width = max(width, len(outage.Elms))
                                elif name == "Nodes":
                                    width = max(width, len(outage.Nodes))
                                elif name == "Couplers":
                                    width = max(width, len(outage.Couplers))
                                elif name == "CouplersClose":
                                    width = max(width, len(outage.CouplersClose))
                                elif name == "Faults":
                                    width = max(width, len(outage.Faults))
                                else:
                                    width = max(width, len(outage.pSWSC))
                            vector_widths.append(width)
                            extra_headers.append(f"{name}:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"{name}:{index}({'r' if name == 'IntState' else 'p'})")
                    elif cls is RelRecl or cls is TypRecl:
                        if cls is RelRecl:
                            matrix_name: str = "ilogic"
                            for relay in self.relrecls:
                                matrix_rows = max(matrix_rows, len(relay.ilogic))
                                for matrix_row in relay.ilogic:
                                    matrix_columns = max(matrix_columns, len(matrix_row))
                        else:
                            matrix_name = "ilogicpos"
                            for relay_type in self.typrecls:
                                matrix_rows = max(matrix_rows, len(relay_type.ilogicpos))
                                for matrix_row in relay_type.ilogicpos:
                                    matrix_columns = max(matrix_columns, len(matrix_row))
                        extra_headers.append(f"{matrix_name}:SIZEROW(i)")
                        extra_headers.append(f"{matrix_name}:SIZECOL(i)")
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"{matrix_name}:{row_index}:{column_index}(r)")
                        if cls is TypRecl:
                            width = max((len(relay_type.blockid.split("\n")) if relay_type.blockid else 0
                                         for relay_type in self.typrecls), default=0)
                            vector_widths.append(width)
                            extra_headers.append("blockid:SIZEROW(i)")
                            for index in range(width):
                                extra_headers.append(f"blockid:{index}(a)")
                        else:
                            pass
                    elif cls is TypLogic:
                        for logic in self.typlogics:
                            matrix_rows = max(matrix_rows, len(logic.imat))
                            for matrix_row in logic.imat:
                                matrix_columns = max(matrix_columns, len(matrix_row))
                        extra_headers.append("imat:SIZEROW(i)")
                        extra_headers.append("imat:SIZECOL(i)")
                        for row_index in range(matrix_rows):
                            for column_index in range(matrix_columns):
                                extra_headers.append(f"imat:{row_index}:{column_index}(r)")
                    else:
                        pass

                    header = "$$" + cls.element_type + ";" + ";".join(
                        f"{prop.name}({prop.dgs_type})"
                        for prop in output_properties
                    )
                    if extra_headers:
                        header += ";" + ";".join(extra_headers)
                    else:
                        pass
                    f.write(header + "\n")

                    comment = "*" * 80 + "\n"
                    for prp in output_properties:
                        comment += f"* {prp.name}: {prp.dgs_type}: {prp.description}\n"

                    comment += "*" * 80
                    f.write(comment + "\n")

                    for obj in objects:
                        serialized_line: str = obj.to_dgs_line()
                        if isinstance(obj, TypCabsys):
                            original_values: List[str] = next(csv.reader(io.StringIO(serialized_line), delimiter=";"))
                            scalar_values: List[str] = [value for prop, value in zip(cls.properties_list, original_values)
                                                        if prop.name.split(':', 1)[0]
                                                        not in ("pcab_c", "nphas", "xy_c", "dInom")]
                            scalar_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(scalar_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(scalar_values)
                            serialized_line = scalar_buffer.getvalue()[:-1]
                        else:
                            pass
                        if isinstance(obj, RelLslogic):
                            # Pad each vector to the shared header without changing its declared length.
                            extra_values: List[str] = list()
                            for vector, width in zip((obj.shed, obj.Tbreak, obj.iout, obj.pLoad), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, RelLogic):
                            extra_values = list()
                            for vector, width in zip((obj.iout, obj.pSwitch), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, RelLogdip):
                            extra_values = list()
                            for vector, width in zip((obj.iout, obj.pSwitch), vector_widths[:2]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip((obj.sTripsig, obj.sLogic), vector_widths[2:]):
                                logic_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(logic_lines)))
                                for index in range(width):
                                    extra_values.append(logic_lines[index] if index < len(logic_lines) else "")
                            logic_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(logic_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + logic_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypLogdip):
                            extra_values = list()
                            for value, width in zip((obj.sInput, obj.sOutput, obj.sOutTrip, obj.sDefLogic),
                                                    vector_widths):
                                logic_lines = value.split("\n") if value else list()
                                extra_values.append(str(len(logic_lines)))
                                for index in range(width):
                                    extra_values.append(logic_lines[index] if index < len(logic_lines) else "")
                            logic_buffer = io.StringIO(newline="")
                            csv.writer(logic_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + logic_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypChar):
                            extra_values = list()
                            for vector, width in zip((obj.pcharac, obj.prcharac), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, TypToc):
                            extra_values = list()
                            for vector, width in zip((obj.pcharac, obj.prcharac), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, SetLevelvis):
                            extra_values = list()
                            for vector, width in zip((obj.rPrioCols, obj.rPrioScals), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, IntGrflayer):
                            extra_values = list()
                            for vector, width in zip((obj.loadGenPrioColsR, obj.loadGenPrioScalsR), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, (VisTitle, VisButton)):
                            extra_values = list()
                            for index in range(4):
                                if index < len(obj.Position) and obj.Position[index] is not None:
                                    extra_values.append(str(obj.Position[index]))
                                else:
                                    extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, SetTitm):
                            bitmap_lines: List[str] = obj.tit_bmp.split("\n") if obj.tit_bmp else list()
                            extra_values = [str(len(bitmap_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(bitmap_lines[index] if index < len(bitmap_lines) else "")
                            bitmap_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(bitmap_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + bitmap_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntScheme):
                            extra_values = list()
                            for value, width in zip((obj.desc, obj.sRepres), vector_widths):
                                scheme_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(scheme_lines)))
                                for index in range(width):
                                    extra_values.append(scheme_lines[index] if index < len(scheme_lines) else "")
                            scheme_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(scheme_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + scheme_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntSym):
                            extra_values = list()
                            for vector, width in zip((obj.rX, obj.rY), vector_widths[:2]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            symbol_lines: List[str] = obj.sGeos.split("\n") if obj.sGeos else list()
                            extra_values.append(str(len(symbol_lines)))
                            for index in range(vector_widths[2]):
                                extra_values.append(symbol_lines[index] if index < len(symbol_lines) else "")
                            symbol_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(symbol_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + symbol_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntPrjfolder):
                            folder_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values = [str(len(folder_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(folder_lines[index] if index < len(folder_lines) else "")
                            folder_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(folder_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + folder_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntSstage):
                            stage_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values = [str(len(stage_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(stage_lines[index] if index < len(stage_lines) else "")
                            stage_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(stage_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + stage_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntEvt):
                            description_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values = [str(len(description_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(description_lines[index] if index < len(description_lines) else "")
                            description_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(description_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + description_buffer.getvalue()[:-1]
                        elif isinstance(obj, ComDpl):
                            extra_values = list()
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key, obj.typemetadata_changeLog,
                                                     obj.xDesc, obj.xScript, obj.xNotes), vector_widths[:6]):
                                dpl_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(dpl_lines)))
                                for index in range(width):
                                    extra_values.append(dpl_lines[index] if index < len(dpl_lines) else "")
                            for vector, width in zip((obj.obj_name, obj.obj_desc, obj.IntType,
                                                      obj.IntName, obj.IntExpr, obj.IntUnit,
                                                      obj.IntDesc, obj.IntResType, obj.IntResName,
                                                      obj.IntResExpr, obj.IntResDynModPar, obj.IntResUnit,
                                                      obj.IntResDesc), vector_widths[6:19]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(vector[index] if index < len(vector) else "")
                            extra_values.append(str(len(obj.obj_id)))
                            for index in range(vector_widths[19]):
                                if index < len(obj.obj_id) and obj.obj_id[index] is not None:
                                    extra_values.append(str(obj.obj_id[index]))
                                else:
                                    extra_values.append("")
                            dpl_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(dpl_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + dpl_buffer.getvalue()[:-1]
                        elif isinstance(obj, ComPython):
                            extra_values = list()
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key, obj.typemetadata_changeLog,
                                                     obj.xScript, obj.xDesc, obj.xNotes), vector_widths[:6]):
                                python_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(python_lines)))
                                for index in range(width):
                                    extra_values.append(python_lines[index] if index < len(python_lines) else "")
                            for vector, width in zip((obj.IntType, obj.IntName, obj.IntExpr, obj.IntUnit, obj.IntDesc,
                                                      obj.obj_name, obj.obj_desc, obj.IntResType, obj.IntResName,
                                                      obj.IntResExpr, obj.IntResUnit, obj.IntResDesc), vector_widths[6:18]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(vector[index] if index < len(vector) else "")
                            extra_values.append(str(len(obj.obj_id)))
                            for index in range(vector_widths[18]):
                                if index < len(obj.obj_id) and obj.obj_id[index] is not None:
                                    extra_values.append(str(obj.obj_id[index]))
                                else:
                                    extra_values.append("")
                            python_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(python_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + python_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntFormsel):
                            extra_values = list()
                            for value, width in zip((obj.otar_bas_s, obj.otar_ldf_s, obj.otar_ldf_r,
                                                     obj.otar_shc_s, obj.otar_shc_r, obj.otar_pro_s,
                                                     obj.otar_pro_r, obj.otar_hrm_s, obj.otar_hrm_r,
                                                     obj.otar_rms_s, obj.otar_rms_r, obj.otar_emt_r,
                                                     obj.otar_opf_s, obj.otar_opf_r, obj.otar_shcf_s,
                                                     obj.otar_shcf_r, obj.otar_rel_s, obj.otar_sans_s,
                                                     obj.otar_sans_r, obj.otar_s613_s), vector_widths[:20]):
                                selection_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(selection_lines)))
                                for index in range(width):
                                    extra_values.append(selection_lines[index] if index < len(selection_lines) else "")
                            for vector, width in zip((obj.form_bas_s, obj.form_ldf_s, obj.form_ldf_r,
                                                      obj.form_shc_s, obj.form_shc_r, obj.form_pro_s,
                                                      obj.form_pro_r, obj.form_hrm_s, obj.form_hrm_r,
                                                      obj.form_rms_s, obj.form_rms_r, obj.form_emt_r,
                                                      obj.form_opf_s, obj.form_opf_r, obj.form_shcf_s,
                                                      obj.form_shcf_r, obj.all_forms, obj.brc_forms,
                                                      obj.nod_forms, obj.form_this, obj.form_rel_s,
                                                      obj.form_sans_s, obj.form_sans_r, obj.form_s613_s), vector_widths[20:]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            selection_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(selection_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + selection_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntForm):
                            format_lines: List[str] = obj.lstr.split("\n") if obj.lstr else list()
                            extra_values = [str(len(format_lines))]
                            for index in range(vector_widths[0]):
                                if index < len(format_lines):
                                    extra_values.append(format_lines[index])
                                else:
                                    extra_values.append("")
                            format_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(format_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + format_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntMon):
                            extra_values = [str(len(obj.vars))]
                            for index in range(vector_widths[0]):
                                if index < len(obj.vars):
                                    extra_values.append(obj.vars[index])
                                else:
                                    extra_values.append("")
                            monitor_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(monitor_buffer, delimiter=";", lineterminator="\n").writerow(extra_values)
                            serialized_line += ";" + monitor_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypRelay):
                            extra_values = list()
                            for vector, width in zip((obj.pblk, obj.ptyp), vector_widths[:2]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key,
                                                     obj.typemetadata_changeLog, obj.sCopyright, obj.desc),
                                                    vector_widths[2:]):
                                relay_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(relay_lines)))
                                for index in range(width):
                                    extra_values.append(relay_lines[index] if index < len(relay_lines) else "")
                            relay_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(relay_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + relay_buffer.getvalue()[:-1]
                        elif isinstance(obj, TriDisc):
                            extra_values = list()
                            for value, width in zip((obj.cases, obj.desc), vector_widths):
                                scale_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(scale_lines)))
                                for index in range(width):
                                    extra_values.append(scale_lines[index] if index < len(scale_lines) else "")
                            scale_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(scale_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + scale_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntQpcurve):
                            extra_values = list()
                            for vector, width in zip((obj.P, obj.Q, obj.Ppu, obj.Qpu), vector_widths[:4]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            for value, width in zip((obj.pfd_desc, obj.cimRdfId), vector_widths[4:]):
                                curve_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(curve_lines)))
                                for index in range(width):
                                    extra_values.append(curve_lines[index] if index < len(curve_lines) else "")
                            curve_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(curve_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + curve_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntMat):
                            extra_values = [str(len(obj.matrix)), str(max((len(row) for row in obj.matrix), default=0))]
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(obj.matrix) and column_index < len(obj.matrix[row_index])
                                            and obj.matrix[row_index][column_index] is not None):
                                        extra_values.append(str(obj.matrix[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip((obj.pfd_row_labels, obj.pfd_column_labels), vector_widths):
                                label_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(label_lines)))
                                for index in range(width):
                                    extra_values.append(label_lines[index] if index < len(label_lines) else "")
                            matrix_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(matrix_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + matrix_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntQlim):
                            extra_values = list()
                            curve_vectors = (obj.cap_P or (obj.active_power if obj.inputmod != 1 else list()),
                                             obj.cap_Qmn or (obj.reactive_power_min if obj.inputmod != 1 else list()),
                                             obj.cap_Qmx or (obj.reactive_power_max if obj.inputmod != 1 else list()),
                                             obj.cap_Ppu or (obj.active_power if obj.inputmod == 1 else list()),
                                             obj.cap_Qmnpu or (obj.reactive_power_min if obj.inputmod == 1 else list()),
                                             obj.cap_Qmxpu or (obj.reactive_power_max if obj.inputmod == 1 else list()),
                                             obj.volevel, obj.volevelpu, obj.psetpoin, obj.psetpoinpu)
                            for vector, width in zip(curve_vectors, vector_widths[:10]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            for curve_matrix, (rows, columns) in zip((obj.MatrixQmax, obj.MatQmaxpu, obj.MatrixQmin,
                                                                      obj.MatQminpu), rating_matrix_sizes):
                                extra_values.append(str(len(curve_matrix)))
                                extra_values.append(str(max((len(row) for row in curve_matrix), default=0)))
                                for row_index in range(rows):
                                    for column_index in range(columns):
                                        if (row_index < len(curve_matrix) and column_index < len(curve_matrix[row_index])
                                                and curve_matrix[row_index][column_index] is not None):
                                            extra_values.append(str(curve_matrix[row_index][column_index]))
                                        else:
                                            extra_values.append("")
                            curve_lines: List[str] = obj.pfd_desc.split("\n") if obj.pfd_desc else list()
                            extra_values.append(str(len(curve_lines)))
                            for index in range(vector_widths[10]):
                                extra_values.append(curve_lines[index] if index < len(curve_lines) else "")
                            curve_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(curve_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + curve_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypCabmult):
                            extra_values = list()
                            for vector, width in zip(obj.vectors(), vector_widths[:len(TypCabmult.vector_names)]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            extra_values.append(str(len(obj.Polar_c)))
                            extra_values.append(str(max((len(row) for row in obj.Polar_c), default=0)))
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(obj.Polar_c) and column_index < len(obj.Polar_c[row_index])
                                            and obj.Polar_c[row_index][column_index] is not None):
                                        extra_values.append(str(obj.Polar_c[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip(obj.texts(), vector_widths[len(TypCabmult.vector_names):]):
                                text_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(text_lines)))
                                for index in range(width):
                                    extra_values.append(text_lines[index] if index < len(text_lines) else "")
                            multicore_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(multicore_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + multicore_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypCab):
                            extra_values = list()
                            for vector, width in zip((obj.materialCond, obj.materialIns), vector_widths[:2]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            physical_description: List[str] = obj.pfd_desc.split("\n") if obj.pfd_desc else list()
                            extra_values.append(str(len(physical_description)))
                            for index in range(vector_widths[2]):
                                extra_values.append(physical_description[index] if index < len(physical_description) else "")
                            physical_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(physical_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + physical_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypCabsys):
                            extra_values = list()
                            for vector, width in zip(obj.vectors(), vector_widths[:len(TypCabsys.vector_names)]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            for cable_matrix, (rows, columns) in zip((obj.coordinates(), obj.Polar_c), rating_matrix_sizes):
                                extra_values.append(str(len(cable_matrix)))
                                extra_values.append(str(max((len(row) for row in cable_matrix), default=0)))
                                for row_index in range(rows):
                                    for column_index in range(columns):
                                        if (row_index < len(cable_matrix) and column_index < len(cable_matrix[row_index])
                                                and cable_matrix[row_index][column_index] is not None):
                                            extra_values.append(str(cable_matrix[row_index][column_index]))
                                        else:
                                            extra_values.append("")
                            cable_references: List[str | None] = obj.cable_references()
                            extra_values.append(str(len(cable_references)))
                            for index in range(vector_widths[-2]):
                                extra_values.append(cable_references[index] if index < len(cable_references) and cable_references[index] is not None else "")
                            description_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values.append(str(len(description_lines)))
                            for index in range(vector_widths[-1]):
                                extra_values.append(description_lines[index] if index < len(description_lines) else "")
                            cable_type_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(cable_type_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + cable_type_buffer.getvalue()[:-1]
                        elif isinstance(obj, ElmCabsys):
                            extra_values = list()
                            for vector, width in zip(obj.vectors(), vector_widths[:len(ElmCabsys.vector_names)]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            for cable_matrix, (rows, columns) in zip(obj.matrices(), rating_matrix_sizes):
                                extra_values.append(str(len(cable_matrix)))
                                extra_values.append(str(max((len(row) for row in cable_matrix), default=0)))
                                for row_index in range(rows):
                                    for column_index in range(columns):
                                        if (row_index < len(cable_matrix) and column_index < len(cable_matrix[row_index])
                                                and cable_matrix[row_index][column_index] is not None):
                                            extra_values.append(str(cable_matrix[row_index][column_index]))
                                        else:
                                            extra_values.append("")
                            extra_values.append(str(len(obj.plines)))
                            for index in range(vector_widths[-2]):
                                extra_values.append(obj.plines[index] if index < len(obj.plines) and obj.plines[index] is not None else "")
                            cable_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values.append(str(len(cable_lines)))
                            for index in range(vector_widths[-1]):
                                extra_values.append(cable_lines[index] if index < len(cable_lines) else "")
                            cable_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(cable_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + cable_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntThrating):
                            extra_values = list()
                            for vector, width in zip((obj.preload, obj.duration, obj.configTa, obj.configWind,
                                                      obj.configSolar), vector_widths[:5]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(str(vector[index]) if index < len(vector) and vector[index] is not None else "")
                            for rating_matrix, (rows, columns) in zip((obj.MyMatrix, obj.contRatMat), rating_matrix_sizes):
                                extra_values.append(str(len(rating_matrix)))
                                extra_values.append(str(max((len(row) for row in rating_matrix), default=0)))
                                for row_index in range(rows):
                                    for column_index in range(columns):
                                        if (row_index < len(rating_matrix) and column_index < len(rating_matrix[row_index])
                                                and rating_matrix[row_index][column_index] is not None):
                                            extra_values.append(str(rating_matrix[row_index][column_index]))
                                        else:
                                            extra_values.append("")
                            for value, width in zip((obj.pfd_desc, obj.typemetadata_version, obj.typemetadata_key,
                                                     obj.typemetadata_changeLog), vector_widths[5:]):
                                rating_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(rating_lines)))
                                for index in range(width):
                                    extra_values.append(rating_lines[index] if index < len(rating_lines) else "")
                            rating_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(rating_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + rating_buffer.getvalue()[:-1]
                        elif isinstance(obj, ChaMat):
                            extra_values = [str(len(obj.matrix)), str(max((len(row) for row in obj.matrix), default=0))]
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(obj.matrix) and column_index < len(obj.matrix[row_index])
                                            and obj.matrix[row_index][column_index] is not None):
                                        extra_values.append(str(obj.matrix[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key,
                                                     obj.typemetadata_changeLog, obj.desc), vector_widths):
                                matrix_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(matrix_lines)))
                                for index in range(width):
                                    extra_values.append(matrix_lines[index] if index < len(matrix_lines) else "")
                            matrix_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(matrix_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + matrix_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypChatoc):
                            extra_values = [str(len(obj.vmat)), str(max((len(row) for row in obj.vmat), default=0))]
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(obj.vmat) and column_index < len(obj.vmat[row_index])
                                            and obj.vmat[row_index][column_index] is not None):
                                        extra_values.append(str(obj.vmat[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key,
                                                     obj.typemetadata_changeLog, obj.expr), vector_widths):
                                lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(lines)))
                                for index in range(width):
                                    extra_values.append(lines[index] if index < len(lines) else "")
                            characteristic_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(characteristic_buffer, delimiter=";", lineterminator="\n",
                                       quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + characteristic_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntMonsel):
                            extra_values = [str(len(obj.mon_ptrs))]
                            for index in range(vector_widths[0]):
                                if index < len(obj.mon_ptrs) and obj.mon_ptrs[index] is not None:
                                    extra_values.append(str(obj.mon_ptrs[index]))
                                else:
                                    extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, SetFilt):
                            extra_values = list()
                            for value, width in zip((obj.objset, obj.expr, obj.sInFold, obj.ptrName), vector_widths):
                                filter_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(filter_lines)))
                                for index in range(width):
                                    extra_values.append(filter_lines[index] if index < len(filter_lines) else "")
                            filter_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(filter_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + filter_buffer.getvalue()[:-1]
                        elif isinstance(obj, (ChaPol, TypVtsec, TypBar)):
                            extra_values = list()
                            for value, width in zip((obj.typemetadata_version, obj.typemetadata_key,
                                                     obj.typemetadata_changeLog, obj.desc), vector_widths[:4]):
                                metadata_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(metadata_lines)))
                                for index in range(width):
                                    extra_values.append(metadata_lines[index] if index < len(metadata_lines) else "")
                            if isinstance(obj, TypVtsec):
                                extra_values.append(str(len(obj.sectaps)))
                                for index in range(vector_widths[4]):
                                    if index < len(obj.sectaps) and obj.sectaps[index] is not None:
                                        extra_values.append(str(obj.sectaps[index]))
                                    else:
                                        extra_values.append("")
                            else:
                                pass
                            electrical_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(electrical_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + electrical_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntSubset):
                            extra_values = list()
                            for value, width in zip((obj.desc, obj.paraminfo), vector_widths[:2]):
                                subset_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(subset_lines)))
                                for index in range(width):
                                    extra_values.append(subset_lines[index] if index < len(subset_lines) else "")
                            extra_values.append(str(len(obj.pOpd)))
                            for index in range(vector_widths[2]):
                                if index < len(obj.pOpd) and obj.pOpd[index] is not None:
                                    extra_values.append(str(obj.pOpd[index]))
                                else:
                                    extra_values.append("")
                            subset_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(subset_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + subset_buffer.getvalue()[:-1]
                        elif isinstance(obj, IntRunarrange):
                            arrangement_lines: List[str] = obj.desc.split("\n") if obj.desc else list()
                            extra_values = [str(len(arrangement_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(arrangement_lines[index] if index < len(arrangement_lines) else "")
                            extra_values.append(str(len(obj.pOpd)))
                            for index in range(vector_widths[1]):
                                if index < len(obj.pOpd) and obj.pOpd[index] is not None:
                                    extra_values.append(str(obj.pOpd[index]))
                                else:
                                    extra_values.append("")
                            arrangement_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(arrangement_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + arrangement_buffer.getvalue()[:-1]
                        elif isinstance(obj, PltTitle):
                            title_lines: List[str] = obj.titleString.split("\n") if obj.titleString else list()
                            extra_values = [str(len(title_lines))]
                            for index in range(vector_widths[0]):
                                extra_values.append(title_lines[index] if index < len(title_lines) else "")
                            title_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(title_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + title_buffer.getvalue()[:-1]
                        elif isinstance(obj, PltDataseries):
                            numeric_vectors = (obj.curveTableVisible, obj.curveTableNormalise, obj.curveTableNormValue,
                                obj.curveTableAxisIndexY, obj.curveTableNormaliseX, obj.curveTableNormValueX,
                                obj.curveTableAxisIndexX, obj.curveTableColor, obj.curveTableLineStyle,
                                obj.curveTableLineWidth, obj.curveTableSampleMarker, obj.curveTableShape, obj.curveTableFillStyle)
                            text_values = (obj.harmonicStandard, obj.harmonicLimits)
                            text_arrays = (obj.curveVariableStore, obj.curveAngleStore, obj.curveVariableStoreX, obj.curveTableLabel)
                            reference_vectors = (obj.curveTableResultFile, obj.curveTableElement, obj.curveFunctionStore,
                                                 obj.curveTableElementX, obj.discreteBarAxisElements)
                            extra_values = list()
                            for vector, width in zip(numeric_vectors, vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip(text_values, vector_widths[13:15]):
                                series_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(series_lines)))
                                for index in range(width):
                                    extra_values.append(series_lines[index] if index < len(series_lines) else "")
                            for vector, width in zip(text_arrays, vector_widths[15:19]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    extra_values.append(vector[index] if index < len(vector) else "")
                            for vector, width in zip(reference_vectors, vector_widths[19:]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            series_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(series_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + series_buffer.getvalue()[:-1]
                        elif isinstance(obj, (VisPlot, VisXyplot)):
                            if isinstance(obj, VisPlot):
                                numeric_vectors = (obj.Color, obj.Style, obj.Width, obj.Height, obj.Brush,
                                                   obj.dIsNom, obj.dValNom, obj.cIdx)
                                text_values = (obj.Variable, obj.Objectx, obj.Variablex, obj.userdesc, obj.descx, obj.fullLimits)
                                reference_vectors = (obj.ResFile, obj.funObj, obj.Elements, obj.pObjs)
                            else:
                                numeric_vectors = (obj.x_min, obj.x_max, obj.y_min, obj.y_max, obj.vColor, obj.vStyle,
                                                   obj.vWidth, obj.cIdx, obj.x_off, obj.y_off, obj.dIsNom, obj.dValNom,
                                                   obj.dIsNomX, obj.dValNomX)
                                text_values = (obj.unit, obj.xVar, obj.yVar, obj.userdy, obj.userdx)
                                reference_vectors = (obj.pxObj, obj.pyObj, obj.ResFile)
                            extra_values = list()
                            for index in range(4):
                                if index < len(obj.Position) and obj.Position[index] is not None:
                                    extra_values.append(str(obj.Position[index]))
                                else:
                                    extra_values.append("")
                            for vector, width in zip(numeric_vectors, vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            for value, width in zip(text_values, vector_widths[len(numeric_vectors):]):
                                plot_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(plot_lines)))
                                for index in range(width):
                                    extra_values.append(plot_lines[index] if index < len(plot_lines) else "")
                            for vector, width in zip(reference_vectors, vector_widths[len(numeric_vectors) + len(text_values):]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            plot_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(plot_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + plot_buffer.getvalue()[:-1]
                        elif isinstance(obj, ElmRes):
                            extra_values = list()
                            for value, width in zip((obj.desc, obj.cases, obj.header), vector_widths[:3]):
                                result_lines: List[str] = value.split("\n") if value else list()
                                extra_values.append(str(len(result_lines)))
                                for index in range(width):
                                    extra_values.append(result_lines[index] if index < len(result_lines) else "")
                            for vector, width in zip((obj.pXObjs, obj.pObjs, obj.pObjects, obj.pXObjects), vector_widths[3:]):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            result_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(result_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + result_buffer.getvalue()[:-1]
                        elif isinstance(obj, ComOutage):
                            extra_values = list()
                            for vector, width in zip((obj.IntState, obj.Elms, obj.Nodes, obj.Couplers,
                                                      obj.CouplersClose, obj.Faults, obj.pSWSC), vector_widths):
                                extra_values.append(str(len(vector)))
                                for index in range(width):
                                    if index < len(vector) and vector[index] is not None:
                                        extra_values.append(str(vector[index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        elif isinstance(obj, (RelRecl, TypRecl)):
                            if isinstance(obj, RelRecl):
                                recloser_matrix: List[List[float | None]] = obj.ilogic
                            else:
                                recloser_matrix = obj.ilogicpos
                            extra_values = [str(len(recloser_matrix)),
                                            str(max((len(row) for row in recloser_matrix), default=0))]
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(recloser_matrix)
                                            and column_index < len(recloser_matrix[row_index])
                                            and recloser_matrix[row_index][column_index] is not None):
                                        extra_values.append(str(recloser_matrix[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            if isinstance(obj, TypRecl):
                                block_lines: List[str] = obj.blockid.split("\n") if obj.blockid else list()
                                extra_values.append(str(len(block_lines)))
                                for index in range(vector_widths[0]):
                                    extra_values.append(block_lines[index] if index < len(block_lines) else "")
                            else:
                                pass
                            recloser_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(recloser_buffer, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL).writerow(extra_values)
                            serialized_line += ";" + recloser_buffer.getvalue()[:-1]
                        elif isinstance(obj, TypLogic):
                            extra_values = [str(len(obj.imat)), str(max((len(row) for row in obj.imat), default=0))]
                            for row_index in range(matrix_rows):
                                for column_index in range(matrix_columns):
                                    if (row_index < len(obj.imat) and column_index < len(obj.imat[row_index])
                                            and obj.imat[row_index][column_index] is not None):
                                        extra_values.append(str(obj.imat[row_index][column_index]))
                                    else:
                                        extra_values.append("")
                            serialized_line += ";" + ";".join(extra_values)
                        else:
                            pass
                        if cls is ElmSind and not elm_sind_resistance_declared:
                            serialized_parts: List[str] = _split_dgs_line(
                                serialized_line
                            )
                            output_parts: List[str] = list()
                            property_index: int
                            for property_index, prop in enumerate(
                                    cls.properties_list
                            ):
                                if prop.name == "s:Rin":
                                    pass
                                else:
                                    output_parts.append(
                                        serialized_parts[property_index]
                                    )
                            row_buffer: io.StringIO = io.StringIO(newline="")
                            csv.writer(row_buffer, delimiter=";", lineterminator="\n").writerow(output_parts)
                            f.write(row_buffer.getvalue())
                        else:
                            f.write(serialized_line + "\n")

                    f.write("\n")

            # Preserve explicitly registered queues even when no typed folder was supplied.
            typed_folder_ids: set[str] = {folder.ID for folder in self.intevts}
            missing_folders: set[str] = self.simulation_event_folders - typed_folder_ids
            if missing_folders:
                f.write("$$IntEvt;FID(a:40);fold_id(p)\n")
                folder_writer = csv.writer(f, delimiter=";", lineterminator="\n")
                for folder_id in sorted(missing_folders):
                    folder_writer.writerow((folder_id, self.event_folder_parents.get(folder_id, None) or ""))
                f.write("\n")
            else:
                pass

            # Tables with different exported columns retain their individual schemas.
            event_groups: Dict[Tuple[DgsEventKind, Tuple[Tuple[str, str], ...]], List[DgsEventDeclaration]] = dict()
            for event in self.events:
                if event.origin == DgsEventOrigin.Table and event.kind is not None:
                    columns: List[Tuple[str, str]] = list()
                    for name in event.fields:
                        if name == "FID" and "ID" in event.fields:
                            pass
                        else:
                            declared_type: str | None = event.field_types.get(name, None)
                            columns.append((name, declared_type if declared_type is not None else event_field_type(name)))
                    group_key: Tuple[DgsEventKind, Tuple[Tuple[str, str], ...]] = (event.kind, tuple(columns))
                    group: List[DgsEventDeclaration] | None = event_groups.get(group_key, None)
                    if group is None:
                        event_groups[group_key] = [event]
                    else:
                        group.append(event)
                else:
                    pass
            for (kind, columns), group in event_groups.items():
                f.write("$$" + kind.value + ";" + ";".join(
                    f"{'FID' if name == 'ID' else name}({column_type})" for name, column_type in columns) + "\n")
                event_writer = csv.writer(f, delimiter=";", lineterminator="\n", quoting=csv.QUOTE_ALL)
                for event in group:
                    event_writer.writerow([event.fields[name] for name, _ in columns])
                f.write("\n")

    def build_dgs_element_index(self) -> Dict[str, DGSElement]:
        """
        Build an exact FID lookup over every parsed DGS class.

        :return: DGS element lookup keyed by FID.
        """
        element_by_id: Dict[str, DGSElement] = dict()
        element: DGSElement

        for element in self.get_all_elements_iter():
            if element.ID == "":
                pass
            else:
                element_by_id[element.ID] = element
        return element_by_id

    def build_dynamic_connection_map(self) -> DgsDynamicConnectionMap:
        """Inspect instance-scoped dynamic identities without creating symbolic models.

        :return: Source variables, relationships, identity groups and diagnostics.
        """
        return build_dynamic_connection_map(self)

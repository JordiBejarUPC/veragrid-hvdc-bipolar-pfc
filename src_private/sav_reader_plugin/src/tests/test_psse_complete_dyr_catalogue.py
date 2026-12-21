# SPDX-License-Identifier: MPL-2.0
"""Verify 100% DYR schema coverage in RawDyrV35."""

from sav_reader_plugin.dyr_models.dyr_parser import parse_dyr_plugin as parse_dyr
from VeraGridEngine.IO.raw.versioned.base.auxiliary import RecordStatus
from VeraGridEngine.IO.raw.versioned.base.dyr import DyrRecord
from sav_reader_plugin.dyr_models.dyr_parser import RawDyrV35Plugin as RawDyrV35


def test_resolve_all_436_models() -> None:
    """Confirm every ModelLibrary and Vendor model has a DYR schema.

    :return: None.
    """
    all_models: tuple[str, ...] = (
        'ABBSVC1', 'ABBSVC2', 'AC11C', 'AC1C', 'AC2C', 'AC3C', 'AC4C', 'AC5C',
        'AC6A', 'AC6C', 'AC6C2', 'AC7B', 'AC7C', 'AC8B', 'AC8BBU2', 'AC8C',
        'AC9C', 'ACMTALU1', 'ACMTARU1', 'ACMTBLU1', 'ACMTOWU1', 'ACMTZNU1', 'BASOELU2', 'BBGOV1',
        'BBSEX1', 'BEPSST', 'BUDCZT', 'CBEST', 'CCOMP4A', 'CDC1T', 'CDC4T', 'CDC6T',
        'CDC6TA', 'CDC7T', 'CDCABT', 'CDSMS1', 'CDVAR7U1', 'CEEL2T', 'CEELRIT', 'CEELT',
        'CELIN', 'CGEN1', 'CHAAUT', 'CHIGATT', 'CHSVCT', 'CHSVCT2', 'CHVDC2U1', 'CIM5AL',
        'CIM5AR', 'CIM5BL', 'CIM5OW', 'CIM5ZN', 'CIM6AL', 'CIM6AR', 'CIM6BL', 'CIM6OW',
        'CIM6ZN', 'CIMTR1', 'CIMTR2', 'CIMTR3', 'CIMTR4', 'CIMWAL', 'CIMWAR', 'CIMWBL',
        'CIMWOW', 'CIMWZN', 'CIROS1', 'CLODAL', 'CLODAR', 'CLODBL', 'CLODOW', 'CLODZN',
        'CMDWAST', 'CMDWS2T', 'CMFORDT', 'CMLDALDGU2', 'CMLDALU2', 'CMLDARDGU2', 'CMLDARU2', 'CMLDBLDGU2',
        'CMLDBLU2', 'CMLDOWU2', 'CMLDZNDGU2', 'CMLDZNU2', 'COMP', 'COMPCC', 'CPAAUT', 'CRANIT',
        'CRCMGV', 'CSMEST', 'CSSCST', 'CSTATT', 'CSTCNT', 'CSVGN1', 'CSVGN3', 'CSVGN4',
        'CSVGN5', 'CSVGN6', 'DC1C', 'DC2C', 'DC3A', 'DC4B', 'DC4C', 'DCCAUT',
        'DCTC1T', 'DCVRFT', 'DEGOV', 'DEGOV1', 'DEGOV1D', 'DERA1', 'DISTR1', 'DLSHAL',
        'DLSHAR', 'DLSHBL', 'DLSHOW', 'DLSHZN', 'DPDTR1', 'EMAC1T', 'ESAC1A', 'ESAC2A',
        'ESAC3A', 'ESAC4A', 'ESAC5A', 'ESAC6A', 'ESAC8B', 'ESDC1A', 'ESDC2A', 'ESST1A',
        'ESST2A', 'ESST3A', 'ESST4B', 'ESURRY', 'EX2000', 'EXAC1', 'EXAC1A', 'EXAC2',
        'EXAC3', 'EXAC4', 'EXBAS', 'EXDC2', 'EXELI', 'EXNEBB', 'EXNI', 'EXPIC1',
        'EXST1', 'EXST2', 'EXST2A', 'EXST3', 'EXTLAL', 'EXTLAR', 'EXTLBL', 'EXTLOW',
        'EXTLZN', 'FCTAXBU1', 'FCVWTU1', 'FRECHG', 'FRQDCAT', 'FRQTPAT', 'GAST', 'GAST2A',
        'GAST2ADU', 'GASTD', 'GASTWD', 'GASTWDD', 'GENCLS', 'GENDCO', 'GENQECU', 'GENROE',
        'GENROU', 'GENSAE', 'GENSAL', 'GENTPJ1', 'GENTRA', 'GETBRNSEQCURU', 'GETBUSPHSVLTU', 'GETBUSSEQVLTU',
        'GETGENSEQCURU', 'GEWT2MU1', 'GEWTARU1', 'GEWTECU1', 'GEWTGCU1', 'GEWTGDU1', 'GEWTPTU1', 'GGOV1',
        'GGOV1D', 'GOVSTEAMEUU', 'H6E1', 'H6E1HU', 'HICOFCTU', 'HVDCAT', 'HVDCLIGHT1', 'HVDCPL1',
        'HYG3', 'HYG3HU', 'HYGOV', 'HYGOV2', 'HYGOV2D', 'HYGOVD', 'HYGOVM', 'HYGOVR1',
        'HYGOVR1HU', 'HYGOVT', 'HYGOVWU', 'IEE2ST', 'IEEEG1', 'IEEEG1D', 'IEEEG2', 'IEEEG3',
        'IEEEG3D', 'IEEEST', 'IEEET1', 'IEEET2', 'IEEET3', 'IEEET4', 'IEEET5', 'IEEEVC',
        'IEEEX1', 'IEEEX2', 'IEEEX3', 'IEEEX4', 'IEELAL', 'IEELAR', 'IEELBL', 'IEELOW',
        'IEELZN', 'IEESGO', 'IEESGOD', 'IEET1A', 'IEET1B', 'IEET5A', 'IEEX2A', 'IRRADU1',
        'IVOEX', 'IVOGO', 'IVOST', 'LCFB1', 'LDFRAL', 'LDFRAR', 'LDFRBL', 'LDFROW',
        'LDFRZN', 'LDS3AL', 'LDS3AR', 'LDS3BL', 'LDS3OW', 'LDS3ZN', 'LDSHAL', 'LDSHAR',
        'LDSHBL', 'LDSHOW', 'LDSHZN', 'LDSTAL', 'LDSTAR', 'LDSTBL', 'LDSTOW', 'LDSTZN',
        'LOEXR1T', 'LVS3AL', 'LVS3AR', 'LVS3BL', 'LVS3OW', 'LVS3ZN', 'LVSHAL', 'LVSHAR',
        'LVSHBL', 'LVSHOW', 'LVSHZN', 'MAXEX1', 'MAXEX2', 'MCREPWU1', 'MNLEX1', 'MNLEX2',
        'MNLEX3', 'MTDC1T', 'MTDC2T', 'MTDC3T', 'NRCGP3U', 'OEL2C', 'OEL3CU', 'OEL4CU',
        'OEL5CU1', 'OEX12T', 'OEX3T', 'OLPS1T', 'OLPS3T', 'OLTC1T', 'OLTC3T', 'OSTB2T',
        'OSTB5T', 'PANELU1', 'PAUX1T', 'PAUX2T', 'PIDGOV', 'PIDGOVD', 'PLBVF1', 'PLNTBU1',
        'PSS1A', 'PSS2A', 'PSS2B', 'PSS2C', 'PSS3B', 'PSS4B', 'PSS4CU', 'PSS5CU',
        'PSS6C', 'PSS7C', 'PTIST1', 'PTIST3', 'PVEU1', 'PVGU1', 'PWTBD1', 'RBKELT',
        'REAX3BU1', 'REAX4BU1', 'REECA1', 'REECB1', 'REECC1', 'REECDU1', 'REGCA1', 'REGCAU2',
        'REGCBU1', 'REMCMP', 'REPCA1', 'REPCCU', 'REPCTA1', 'REXSY1', 'REXSYS', 'RUNBKT',
        'RXR1', 'SAT2T', 'SCGAP2', 'SCRX', 'SEXS', 'SGT2E1', 'SGT8HM1', 'SGT8HS1',
        'SHAF25', 'SITGT1', 'SLLP1', 'SLNOS1', 'SLYPN1', 'SMAGFWU1', 'SQBAUT', 'ST10C',
        'ST1C', 'ST2CU', 'ST2CUT', 'ST3CU', 'ST4C', 'ST5B', 'ST5C', 'ST6B',
        'ST6C', 'ST7B', 'ST7C', 'ST8C', 'ST9C', 'STAB1', 'STAB2A', 'STAB3',
        'STAB4', 'STABNI', 'STBSVC', 'SVSMO1T2', 'SVSMO1T3', 'SVSMO2T2', 'SVSMO2T3', 'SVSMO3T2',
        'SWCAPT', 'SWSAXBU1', 'SWSHNT', 'SWSHNT2', 'SYNAXBU1', 'TGOV1', 'TGOV1D', 'TGOV2',
        'TGOV3', 'TGOV3D', 'TGOV4', 'TGOV5', 'TIOCR1', 'TSTGOV1', 'TURCZT', 'TWDM1T',
        'TWDM2T', 'UEL1', 'UEL2', 'UEL2C', 'URCSCT', 'URGS3T', 'URHIDT', 'URST5T',
        'UVUFALU1', 'UVUFARU1', 'UVUFBLU1', 'UVUFOWU1', 'UVUFZNU1', 'VFT1', 'VHVDC1U', 'VIECPCU1',
        'VIECPCU2', 'VPERHZU1', 'VSCDCT', 'VTGDCAT', 'VTGTPAT', 'WEHGOV', 'WESGOV', 'WESGOVD',
        'WPIDHY', 'WPIDHYDU', 'WSHYDD', 'WSHYGP', 'WSIEG1', 'WT12A1', 'WT12A1U_B', 'WT12T1',
        'WT1G1', 'WT2E1', 'WT2G1', 'WT3E1', 'WT3G1', 'WT3G2', 'WT3P1', 'WT3T1',
        'WT4E1', 'WT4E2', 'WT4G1', 'WT4G2', 'WTARA1', 'WTDTA1', 'WTDTBU1', 'WTGIBFFRAU',
        'WTGWGOAU', 'WTPTA1', 'WTPTBU1', 'WTTQA1',
    )
    dyr_obj: RawDyrV35 = RawDyrV35()
    unresolved: list[str] = list()
    for name in all_models:
        if (dyr_obj.get_model_schema(name) is None
                and dyr_obj.get_user_model_schema(name) is None
                and dyr_obj.get_auxiliary_signal_schema(name) is None):
            unresolved.append(name)
        else:
            pass
    assert unresolved == [], f'Unresolved in RawDyrV35: {unresolved}'


def test_parses_new_builtin_and_usrmdl_records() -> None:
    """Parse representative newly added built-in and USRMDL records.

    :return: None.
    """
    dyr_text: str = (
        "1 'CBEST' '01' 1.0 1.0 1.0 1.2 10.0 0.02 0.1 0.1 0.02 1.0 -1.0 0.05 /\n"
        "1 'USRMDL' '01' 'GENQECU' 1 1 1 16 6 1 1 "
        "6.0 0.05 0.6 0.05 4.0 0.0 1.8 1.7 0.3 0.55 0.25 0.2 0.1 0.1 0.3 0.0 /\n"
    )
    parsed = parse_dyr(dyr_text, version=35)
    assert len(parsed.records) == 2
    cbest: DyrRecord = parsed.records[0]
    genqecu: DyrRecord = parsed.records[1]
    assert cbest.status is RecordStatus.VALID
    assert len(cbest.constants) == 12
    assert genqecu.status is RecordStatus.VALID
    assert genqecu.user_header is not None
    assert genqecu.user_header.name == 'GENQECU'
    assert len(genqecu.constants) == 16

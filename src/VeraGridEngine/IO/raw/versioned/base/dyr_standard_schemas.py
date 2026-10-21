# SPDX-License-Identifier: MPL-2.0
"""Reviewed numeric machine/controller CON orders, ModelLibrary 35.2 data sheets.

These layouts use BUS, quoted MODEL, ID followed by CONs; models with ICON or
remote-signal headers need their own grammar and must not be inferred here.
"""


def standard_dyr_parameters(model: str) -> tuple[str, ...] | None:
    """Look up explicit PSS/E constant order, independently of template parameter order.

    :param model: PSS/E model name.
    :return: Named CON layout, or None for a model needing another reviewed schema.
    """
    layouts: dict[str, tuple[str, ...]] = dict(
        GENTRA=('Tdo1', 'H', 'D', 'Xd', 'Xq', 'Xd1', 'S10', 'S12', 'AF'),
        GENSAE=('Tdo1', 'Tdo2', 'Tqo2', 'H', 'D', 'Xd', 'Xq', 'Xd1', 'Xd2', 'Xl', 'S10', 'S12'),
        GENROE=('Tdo1', 'Tdo2', 'Tqo1', 'Tqo2', 'H', 'D', 'Xd', 'Xq', 'Xd1', 'Xq1', 'Xd2', 'Xl', 'S10', 'S12'),
        SCRX=('TATB', 'TB', 'K', 'TE', 'EMIN', 'EMAX', 'CSWITCH', 'RC_RFD'),
        TGOV1=('R', 'T1', 'VMAX', 'VMIN', 'T2', 'T3', 'Dt'),
        GAST=('R', 'T1', 'T2', 'T3', 'AT', 'KT', 'VMAX', 'VMIN', 'Dturb'),
        IEESGO=('T1', 'T2', 'T3', 'T4', 'T5', 'T6', 'K1', 'K2', 'K3', 'PMAX', 'PMIN'),
        IEEEG2=('K', 'T1', 'T2', 'T3', 'PMAX', 'PMIN', 'T4'),
        STAB1=('KoverT', 'T', 'T1overT3', 'T3', 'T2overT4', 'T4', 'HLIM'),
        STAB2A=('K2', 'T2', 'K3', 'T3', 'K4', 'K5', 'T5', 'HLIM'),
        STAB3=('Tt', 'TX1', 'TX2', 'KX', 'VLIM'),
        STAB4=('KX', 'TT', 'TX1', 'TX2', 'Ta', 'Tb', 'Tc', 'Td', 'Te', 'L1', 'L2'),
        STABNI=('K', 'T1', 'T2', 'T0', 'LIMIT'),
        COMP=('Xe',),
        IEEEVC=('RC', 'XC'),
        REMCMP=('JBUS',),
        MNLEX1=('KF2', 'TF2', 'KM', 'TM', 'MELMAX', 'K'),
        MNLEX2=('KF2', 'TF2', 'KM', 'TM', 'MELMAX', 'Q0', 'Radius'),
        MNLEX3=('KF2', 'TF2', 'KM', 'TM', 'MELMAX', 'Q0', 'B'),
        HYGOV2=('KP','KI','KA','T1','T2','T3','T4','T5','T6','TR','r','R','VGMAX','GMAX','GMIN','PMAX'),
        HYGOV=('R', 'r', 'Tr', 'Tf', 'Tg', 'VELM', 'GMAX', 'GMIN', 'Tw', 'At', 'Dturb', 'qNL'),
        IEEEG3=('TG', 'TP', 'UO', 'UC', 'PMAX', 'PMIN', 'SIGMA', 'DELTA', 'TR', 'TW', 'A11', 'A13', 'A21', 'A23'),
        SEXS=('TATB', 'TB', 'K', 'TE', 'EMIN', 'EMAX'),
        EXST1=('TR', 'VIMAX', 'VIMIN', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KC', 'KF', 'TF'),
        EXST2A=('TR','KA','TA','VRMAX','VRMIN','KE','TE','KF','TF','KP','KI','KC','EFDMAX'),
        ESST2A=('TR','KA','TA','VRMAX','VRMIN','KE','TE','KF','TF','KP','KI','KC','EFDMAX'),
        EXST2=('TR', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF', 'KP', 'KI', 'KC', 'EFDMAX'),
        ESST3A=('TR', 'VIMAX', 'VIMIN', 'KM', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KG', 'KP', 'KI', 'VBMAX', 'KC', 'XL', 'VGMAX', 'THETAP', 'TM', 'VMMAX', 'VMMIN'),
        IEEET1=('TR', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        IEET1A=('KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF', 'EFDMIN', 'E1', 'SE1', 'EFDMAX', 'SEMAX'),
        IEEET4=('KR', 'TRH', 'KV', 'VRMAX', 'VRMIN', 'TE', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        IEEET5=('TRH', 'KV', 'VRMAX', 'VRMIN', 'TE', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        DC3A=('TR','KV','VRMAX','VRMIN','TRH','TE','KE','VEMIN','E1','SE1','E2','SE2'),
        IEEEX4=('TR', 'TRH', 'KV', 'VRMAX', 'VRMIN', 'TE', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        IEET5A=('KA', 'TRH', 'KV', 'VRMAX', 'VRMIN', 'TE', 'KE', 'E1', 'SE1', 'E2', 'SE2', 'EFDMAX', 'EFDMIN'),
        IEEET3=('TR','KA','TA','VRMAX','VRMIN','TE','KF','TF','KP','KI','VBMAX','KE'),
        IEEEX3=('TR','KA','TA','VRMAX','VRMIN','TE','KF','TF','KP','KI','VBMAX','KE'),
        IEEET2=('TR', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'TF2', 'E1', 'SE1', 'E2', 'SE2'),
        BBSEX1=('TF','K','T1','T2','T3','T4','VRMAX','VRMIN','EFDMAX','EFDMIN','Switch'),
        ESAC8B=('TR','KP','KI','KD','TD','KA','TA','VRMAX','VRMIN','TE','KE','E1','SE1','E2','SE2'),
        ESAC5A=('TR', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'TF2', 'TF3', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC4=('TR', 'VIMAX', 'VIMIN', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KC'),
        ESAC4A=('TR', 'VIMAX', 'VIMIN', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KC'),
        IEEEX2=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'TF2', 'E1', 'SE1', 'E2', 'SE2'),
        IEEX2A=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'E1', 'SE1', 'E2', 'SE2'),
        EXBAS=('TR', 'KP', 'KI', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KF', 'TF', 'TF1', 'TF2', 'KE', 'TE', 'KC', 'KD', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC1=('TR', 'TB', 'TC', 'KA', 'TA', 'VRMAX', 'VRMIN', 'TE', 'KF', 'TF', 'KC', 'KD', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC1A=('TR', 'TB', 'TC', 'KA', 'TA', 'VRMAX', 'VRMIN', 'TE', 'KF', 'TF', 'KC', 'KD', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        ESAC1A=('TR', 'TB', 'TC', 'KA', 'TA', 'VAMAX', 'VAMIN', 'TE', 'KF', 'TF', 'KC', 'KD', 'KE', 'E1', 'SE1', 'E2', 'SE2', 'VRMAX', 'VRMIN'),
        ESAC2A=('TR', 'TB', 'TC', 'KA', 'TA', 'VAMAX', 'VAMIN', 'KB', 'VRMAX', 'VRMIN', 'TE', 'VFEMAX', 'KH', 'KF', 'TF', 'KC', 'KD', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        ESAC3A=('TR', 'TB', 'TC', 'KA', 'TA', 'VAMAX', 'VAMIN', 'TE', 'VEMIN', 'KR', 'KF', 'TF', 'KN', 'EFDN', 'KC', 'KD', 'KE', 'VFEMAX', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC2=('TR', 'TB', 'TC', 'KA', 'TA', 'VAMAX', 'VAMIN', 'KB', 'VRMAX', 'VRMIN', 'TE', 'KL', 'KH', 'KF', 'TF', 'KC', 'KD', 'KE', 'VLR', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC3=('TR', 'TB', 'TC', 'KA', 'TA', 'VAMAX', 'VAMIN', 'TE', 'KLV', 'KR', 'KF', 'TF', 'KN', 'EFDN', 'KC', 'KD', 'KE', 'VLV', 'E1', 'SE1', 'E2', 'SE2'),
        ESDC2A=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        ESDC1A=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        EXDC2=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        IEEEX1=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF1', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
    )
    return layouts.get(model.upper(), None)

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
        TGOV1=('R', 'T1', 'VMAX', 'VMIN', 'T2', 'T3', 'Dt'),
        HYGOV=('R', 'r', 'Tr', 'Tf', 'Tg', 'VELM', 'GMAX', 'GMIN', 'Tw', 'At', 'Dturb', 'qNL'),
        SEXS=('TATB', 'TB', 'K', 'TE', 'EMIN', 'EMAX'),
        EXST1=('TR', 'VIMAX', 'VIMIN', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KC', 'KF', 'TF'),
        ESST3A=('TR', 'VIMAX', 'VIMIN', 'KM', 'TC', 'TB', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KG', 'KP', 'KI', 'VBMAX', 'KC', 'XL', 'VGMAX', 'THETAP', 'TM', 'VMMAX', 'VMMIN'),
        IEEET1=('TR', 'KA', 'TA', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        EXAC1=('TR', 'TB', 'TC', 'KA', 'TA', 'VRMAX', 'VRMIN', 'TE', 'KF', 'TF', 'KC', 'KD', 'KE', 'E1', 'SE1', 'E2', 'SE2'),
        ESDC2A=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
        IEEEX1=('TR', 'KA', 'TA', 'TB', 'TC', 'VRMAX', 'VRMIN', 'KE', 'TE', 'KF1', 'TF1', 'Switch', 'E1', 'SE1', 'E2', 'SE2'),
    )
    return layouts.get(model.upper(), None)

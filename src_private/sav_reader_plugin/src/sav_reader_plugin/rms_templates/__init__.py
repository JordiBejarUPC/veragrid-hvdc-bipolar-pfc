"""Plugin RMS model templates and standard model registry."""

from enum import Enum
from VeraGridEngine.Devices.Dynamic.rms_template import RmsModelTemplate
from VeraGridEngine.Devices.Dynamic.var_factory import VarFactory
from VeraGridEngine.Templates.Rms.auxiliary_signals.cpaaut import build_cpaaut_template
from VeraGridEngine.Templates.Rms.excitation_systems.exac1 import build_exac1_template
from VeraGridEngine.Templates.Rms.governors.tgov1 import build_tgov1_template
from VeraGridEngine.Templates.Rms.protection_relays.frqtpat import build_frqtpat_template
from VeraGridEngine.Templates.Rms.protection_relays.vtgtpat import build_vtgtpat_template
from sav_reader_plugin.rms_templates.battery_energy_storage.cbest import build_cbest_template
from sav_reader_plugin.rms_templates.battery_energy_storage.cdsms1 import build_cdsms1_template
from sav_reader_plugin.rms_templates.battery_energy_storage.csmest import build_csmest_template
from sav_reader_plugin.rms_templates.synchronous_machines.frechg import build_frechg_template
from sav_reader_plugin.rms_templates.synchronous_machines.gendco import build_gendco_template
from sav_reader_plugin.rms_templates.synchronous_machines.mcrepwu1 import build_mcrepwu1_template
from sav_reader_plugin.rms_templates.synchronous_machines.nrcgp3u import build_nrcgp3u_template
from sav_reader_plugin.rms_templates.synchronous_machines.plbvf1 import build_plbvf1_template
from sav_reader_plugin.rms_templates.voltage_compensators.abbsvc2 import build_abbsvc2_template
from sav_reader_plugin.rms_templates.voltage_compensators.chsvct2 import build_chsvct2_template
from sav_reader_plugin.rms_templates.voltage_compensators.cstatt import build_cstatt_template
from sav_reader_plugin.rms_templates.voltage_compensators.cstcnt import build_cstcnt_template
from sav_reader_plugin.rms_templates.voltage_compensators.csvgn3 import build_csvgn3_template
from sav_reader_plugin.rms_templates.voltage_compensators.csvgn4 import build_csvgn4_template
from sav_reader_plugin.rms_templates.voltage_compensators.csvgn5 import build_csvgn5_template
from sav_reader_plugin.rms_templates.voltage_compensators.csvgn6 import build_csvgn6_template
from sav_reader_plugin.rms_templates.voltage_compensators.hicofctu import build_hicofctu_template
from sav_reader_plugin.rms_templates.voltage_compensators.svsmo3t2 import build_svsmo3t2_template
from sav_reader_plugin.rms_templates.voltage_compensators.swsaxbu1 import build_swsaxbu1_template
from sav_reader_plugin.rms_templates.voltage_compensators.swshnt2 import build_swshnt2_template
from sav_reader_plugin.rms_templates.excitation_systems.ac8bbu2 import build_ac8bbu2_template
from sav_reader_plugin.rms_templates.excitation_systems.ex2000 import build_ex2000_template
from sav_reader_plugin.rms_templates.excitation_systems.exeli import build_exeli_template
from sav_reader_plugin.rms_templates.excitation_systems.exnebb import build_exnebb_template
from sav_reader_plugin.rms_templates.excitation_systems.exst3 import build_exst3_template
from sav_reader_plugin.rms_templates.excitation_systems.ivoex import build_ivoex_template
from sav_reader_plugin.rms_templates.excitation_systems.oex12t import build_oex12t_template
from sav_reader_plugin.rms_templates.excitation_systems.rexsy1 import build_rexsy1_template
from sav_reader_plugin.rms_templates.excitation_systems.rexsys import build_rexsys_template
from sav_reader_plugin.rms_templates.excitation_systems.st2cu import build_st2cu_template
from sav_reader_plugin.rms_templates.excitation_systems.st3cu import build_st3cu_template
from sav_reader_plugin.rms_templates.excitation_systems.urhidt import build_urhidt_template
from sav_reader_plugin.rms_templates.power_system_stabilizers.pss4cu import build_pss4cu_template
from sav_reader_plugin.rms_templates.power_system_stabilizers.pss5cu import build_pss5cu_template
from sav_reader_plugin.rms_templates.power_system_stabilizers.synaxbu1 import build_synaxbu1_template
from sav_reader_plugin.rms_templates.excitation_limiters.basoelu2 import build_basoelu2_template
from sav_reader_plugin.rms_templates.excitation_limiters.oel3cu import build_oel3cu_template
from sav_reader_plugin.rms_templates.excitation_limiters.oel4cu import build_oel4cu_template
from sav_reader_plugin.rms_templates.excitation_limiters.oel5cu1 import build_oel5cu1_template
from sav_reader_plugin.rms_templates.excitation_limiters.uel2 import build_uel2_template
from sav_reader_plugin.rms_templates.governors.crcmgv import build_crcmgv_template
from sav_reader_plugin.rms_templates.governors.gast2adu import build_gast2adu_template
from sav_reader_plugin.rms_templates.governors.gastwdd import build_gastwdd_template
from sav_reader_plugin.rms_templates.governors.govsteameuu import build_govsteameuu_template
from sav_reader_plugin.rms_templates.governors.h6e1 import build_h6e1_template
from sav_reader_plugin.rms_templates.governors.h6e1hu import build_h6e1hu_template
from sav_reader_plugin.rms_templates.governors.hyg3 import build_hyg3_template
from sav_reader_plugin.rms_templates.governors.hyg3hu import build_hyg3hu_template
from sav_reader_plugin.rms_templates.governors.hygovm import build_hygovm_template
from sav_reader_plugin.rms_templates.governors.hygovr1hu import build_hygovr1hu_template
from sav_reader_plugin.rms_templates.governors.hygovt import build_hygovt_template
from sav_reader_plugin.rms_templates.governors.hygovwu import build_hygovwu_template
from sav_reader_plugin.rms_templates.governors.pwtbd1 import build_pwtbd1_template
from sav_reader_plugin.rms_templates.governors.sgt2e1 import build_sgt2e1_template
from sav_reader_plugin.rms_templates.governors.sgt8hm1 import build_sgt8hm1_template
from sav_reader_plugin.rms_templates.governors.sgt8hs1 import build_sgt8hs1_template
from sav_reader_plugin.rms_templates.governors.sitgt1 import build_sitgt1_template
from sav_reader_plugin.rms_templates.governors.turczt import build_turczt_template
from sav_reader_plugin.rms_templates.governors.urcsct import build_urcsct_template
from sav_reader_plugin.rms_templates.governors.urgs3t import build_urgs3t_template
from sav_reader_plugin.rms_templates.solar_pv_generation.irradu1 import build_irradu1_template
from sav_reader_plugin.rms_templates.solar_pv_generation.panelu1 import build_panelu1_template
from sav_reader_plugin.rms_templates.solar_pv_generation.pveu1 import build_pveu1_template
from sav_reader_plugin.rms_templates.solar_pv_generation.pvgu1 import build_pvgu1_template
from sav_reader_plugin.rms_templates.renewable_controls.cdvar7u1 import build_cdvar7u1_template
from sav_reader_plugin.rms_templates.renewable_controls.plntbu1 import build_plntbu1_template
from sav_reader_plugin.rms_templates.renewable_controls.reax3bu1 import build_reax3bu1_template
from sav_reader_plugin.rms_templates.renewable_controls.reax4bu1 import build_reax4bu1_template
from sav_reader_plugin.rms_templates.renewable_controls.reecdu1 import build_reecdu1_template
from sav_reader_plugin.rms_templates.renewable_controls.regcau2 import build_regcau2_template
from sav_reader_plugin.rms_templates.renewable_controls.regcbu1 import build_regcbu1_template
from sav_reader_plugin.rms_templates.renewable_controls.repccu import build_repccu_template
from sav_reader_plugin.rms_templates.renewable_controls.smagfwu1 import build_smagfwu1_template
from sav_reader_plugin.rms_templates.renewable_controls.wt12a1u_b import build_wt12a1u_b_template
from sav_reader_plugin.rms_templates.renewable_controls.wtdtbu1 import build_wtdtbu1_template
from sav_reader_plugin.rms_templates.renewable_controls.wtptbu1 import build_wtptbu1_template
from sav_reader_plugin.rms_templates.wind_generation.gewt2mu1 import build_gewt2mu1_template
from sav_reader_plugin.rms_templates.wind_generation.gewtaru1 import build_gewtaru1_template
from sav_reader_plugin.rms_templates.wind_generation.gewtecu1 import build_gewtecu1_template
from sav_reader_plugin.rms_templates.wind_generation.gewtg import build_gewtg_template
from sav_reader_plugin.rms_templates.wind_generation.gewtgcu1 import build_gewtgcu1_template
from sav_reader_plugin.rms_templates.wind_generation.gewtgdu1 import build_gewtgdu1_template
from sav_reader_plugin.rms_templates.wind_generation.gewtptu1 import build_gewtptu1_template
from sav_reader_plugin.rms_templates.wind_generation.wt1g1 import build_wt1g1_template
from sav_reader_plugin.rms_templates.wind_generation.wt3g2 import build_wt3g2_template
from sav_reader_plugin.rms_templates.wind_generation.wt4e2 import build_wt4e2_template
from sav_reader_plugin.rms_templates.wind_generation.wt4g2 import build_wt4g2_template
from sav_reader_plugin.rms_templates.wind_generation.wtgibffrau import build_wtgibffrau_template
from sav_reader_plugin.rms_templates.wind_generation.wtgwgoau import build_wtgwgoau_template
from sav_reader_plugin.rms_templates.hvdc.cdc1t import build_cdc1t_template
from sav_reader_plugin.rms_templates.hvdc.cdc4t import build_cdc4t_template
from sav_reader_plugin.rms_templates.hvdc.cdc6t import build_cdc6t_template
from sav_reader_plugin.rms_templates.hvdc.cdc6ta import build_cdc6ta_template
from sav_reader_plugin.rms_templates.hvdc.cdc7t import build_cdc7t_template
from sav_reader_plugin.rms_templates.hvdc.cdcabt import build_cdcabt_template
from sav_reader_plugin.rms_templates.hvdc.ceel2t import build_ceel2t_template
from sav_reader_plugin.rms_templates.hvdc.ceelrit import build_ceelrit_template
from sav_reader_plugin.rms_templates.hvdc.ceelt import build_ceelt_template
from sav_reader_plugin.rms_templates.hvdc.chigatt import build_chigatt_template
from sav_reader_plugin.rms_templates.hvdc.chvdc2u1 import build_chvdc2u1_template
from sav_reader_plugin.rms_templates.hvdc.cmdwast import build_cmdwast_template
from sav_reader_plugin.rms_templates.hvdc.cmdws2t import build_cmdws2t_template
from sav_reader_plugin.rms_templates.hvdc.cmfordt import build_cmfordt_template
from sav_reader_plugin.rms_templates.hvdc.hvdclight1 import build_hvdclight1_template
from sav_reader_plugin.rms_templates.hvdc.hvdcpl1 import build_hvdcpl1_template
from sav_reader_plugin.rms_templates.hvdc.mtdc1t import build_mtdc1t_template
from sav_reader_plugin.rms_templates.hvdc.mtdc2t import build_mtdc2t_template
from sav_reader_plugin.rms_templates.hvdc.mtdc3t import build_mtdc3t_template
from sav_reader_plugin.rms_templates.hvdc.vhvdc1u import build_vhvdc1u_template
from sav_reader_plugin.rms_templates.hvdc.vscdct import build_vscdct_template
from sav_reader_plugin.rms_templates.load_characteristics.acmtblu1 import build_acmtblu1_template
from sav_reader_plugin.rms_templates.load_characteristics.clod import build_clod_template
from sav_reader_plugin.rms_templates.load_characteristics.cmld_dg import build_cmld_dg_template
from sav_reader_plugin.rms_templates.load_characteristics.extl import build_extl_template
from sav_reader_plugin.rms_templates.protection_relays.ciros1 import build_ciros1_template
from sav_reader_plugin.rms_templates.protection_relays.distr1 import build_distr1_template
from sav_reader_plugin.rms_templates.protection_relays.dlsh import build_dlsh_template
from sav_reader_plugin.rms_templates.protection_relays.dpdtr1 import build_dpdtr1_template
from sav_reader_plugin.rms_templates.protection_relays.frqdcat import build_frqdcat_template
from sav_reader_plugin.rms_templates.protection_relays.lds3 import build_lds3_template
from sav_reader_plugin.rms_templates.protection_relays.ldsh import build_ldsh_template
from sav_reader_plugin.rms_templates.protection_relays.loexr1t import build_loexr1t_template
from sav_reader_plugin.rms_templates.protection_relays.rxr1 import build_rxr1_template
from sav_reader_plugin.rms_templates.protection_relays.scgap2 import build_scgap2_template
from sav_reader_plugin.rms_templates.protection_relays.sllp1 import build_sllp1_template
from sav_reader_plugin.rms_templates.protection_relays.slnos1 import build_slnos1_template
from sav_reader_plugin.rms_templates.protection_relays.slypn1 import build_slypn1_template
from sav_reader_plugin.rms_templates.protection_relays.tiocr1 import build_tiocr1_template
from sav_reader_plugin.rms_templates.protection_relays.vperhzu1 import build_vperhzu1_template
from sav_reader_plugin.rms_templates.protection_relays.vtgdcat import build_vtgdcat_template
from sav_reader_plugin.rms_templates.transformers.olps1t import build_olps1t_template
from sav_reader_plugin.rms_templates.transformers.olps3t import build_olps3t_template
from sav_reader_plugin.rms_templates.transformers.oltc1t import build_oltc1t_template
from sav_reader_plugin.rms_templates.transformers.oltc3t import build_oltc3t_template
from sav_reader_plugin.rms_templates.transformers.vft1 import build_vft1_template
from sav_reader_plugin.rms_templates.auxiliary_signals.cranit import build_cranit_template
from sav_reader_plugin.rms_templates.auxiliary_signals.sat2t import build_sat2t_template
from sav_reader_plugin.rms_templates.auxiliary_signals.swcapt import build_swcapt_template
from VeraGridEngine.Templates.Rms.governors.gov_hydro_d_d import build_gov_hydro_d_d_template
from VeraGridEngine.Templates.Rms.governors.wpidhy import build_wpidhy_template
from VeraGridEngine.Templates.Rms.governors.wehgov import build_wehgov_template
from VeraGridEngine.Templates.Rms.excitation_systems.exc_elin1 import build_exc_e_l_i_n1_template
from VeraGridEngine.Templates.Rms.excitation_systems.exc_oex3_t import build_exc_o_e_x3_t_template
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss_ptist1 import build_pss_p_t_i_s_t1_template
from VeraGridEngine.Templates.Rms.power_system_stabilizers.pss_ptist3 import build_pss_p_t_i_s_t3_template
from sav_reader_plugin.rms_templates.protection_relays.line_relay_base import build_line_relay_template
from VeraGridEngine.Templates.Rms.load_characteristics.load_composite import build_load_composite_template
from sav_reader_plugin.rms_templates.synchronous_machines.genqec import build_genqec_template


class PluginStandardModel(Enum):
    """Extended standard RMS model identifiers provided by the plugin."""

    CBEST = 'cbest'
    GENQEC = 'genqec'
    CSVGN3 = 'csvgn3'
    CSVGN4 = 'csvgn4'
    CSVGN5 = 'csvgn5'
    CSVGN6 = 'csvgn6'
    CSTATT = 'cstatt'
    CSTCNT = 'cstcnt'
    HICOFCTU = 'hicofctu'
    SVSMO3T2 = 'svsmo3t2'
    ABBSVC2 = 'abbsvc2'
    CHSVCT2 = 'chsvct2'
    SWSHNT2 = 'swshnt2'
    SWSAXBU1 = 'swsaxbu1'
    CSMEST = 'csmest'
    CDSMS1 = 'cdsms1'
    GENDCO = 'gendco'
    FRECHG = 'frechg'
    PLBVF1 = 'plbvf1'
    MCREPWU1 = 'mcrepwu1'
    NRCGP3U = 'nrcgp3u'
    AC8BBU2 = 'ac8bbu2'
    ST2CU = 'st2cu'
    ST3CU = 'st3cu'
    EX2000 = 'ex2000'
    EXELI = 'exeli'
    EXNEBB = 'exnebb'
    EXST3 = 'exst3'
    IVOEX = 'ivoex'
    OEX12T = 'oex12t'
    REXSY1 = 'rexsy1'
    REXSYS = 'rexsys'
    URHIDT = 'urhidt'
    PSS4CU = 'pss4cu'
    PSS5CU = 'pss5cu'
    SYNAXBU1 = 'synaxbu1'
    BASOELU2 = 'basoelu2'
    OEL3CU = 'oel3cu'
    OEL4CU = 'oel4cu'
    OEL5CU1 = 'oel5cu1'
    UEL2 = 'uel2'
    CRCMGV = 'crcmgv'
    GAST2ADU = 'gast2adu'
    GASTWDD = 'gastwdd'
    GOVSTEAMEUU = 'govsteameuu'
    HYGOVM = 'hygovm'
    HYGOVT = 'hygovt'
    HYG3 = 'hyg3'
    H6E1 = 'h6e1'
    HYGOVR1HU = 'hygovr1hu'
    HYGOVWU = 'hygovwu'
    HYG3HU = 'hyg3hu'
    H6E1HU = 'h6e1hu'
    PWTBD1 = 'pwtbd1'
    SGT2E1 = 'sgt2e1'
    SGT8HM1 = 'sgt8hm1'
    SGT8HS1 = 'sgt8hs1'
    SITGT1 = 'sitgt1'
    TURCZT = 'turczt'
    URCSCT = 'urcsct'
    URGS3T = 'urgs3t'
    PVGU1 = 'pvgu1'
    PVEU1 = 'pveu1'
    PANELU1 = 'panelu1'
    IRRADU1 = 'irradu1'
    REGCAU2 = 'regcau2'
    REGCBU1 = 'regcbu1'
    REECDU1 = 'reecdu1'
    WTDTBU1 = 'wtdtbu1'
    WTPTBU1 = 'wtptbu1'
    REPCCU = 'repccu'
    PLNTBU1 = 'plntbu1'
    REAX3BU1 = 'reax3bu1'
    REAX4BU1 = 'reax4bu1'
    CDVAR7U1 = 'cdvar7u1'
    WTGWGOAU = 'wtgwgoau'
    WTGIBFFRAU = 'wtgibffrau'
    WT1G1 = 'wt1g1'
    WT3G2 = 'wt3g2'
    WT4G2 = 'wt4g2'
    WT4E2 = 'wt4e2'
    WT12A1U_B = 'wt12a1u_b'
    SMAGFWU1 = 'smagfwu1'
    GEWTG = 'gewtg'
    GEWT2MU1 = 'gewt2mu1'
    GEWTARU1 = 'gewtaru1'
    GEWTECU1 = 'gewtecu1'
    GEWTGCU1 = 'gewtgcu1'
    GEWTGDU1 = 'gewtgdu1'
    GEWTPTU1 = 'gewtptu1'
    CDC1T = 'cdc1t'
    CDC4T = 'cdc4t'
    CDC6T = 'cdc6t'
    CDC6TA = 'cdc6ta'
    CDC7T = 'cdc7t'
    CDCABT = 'cdcabt'
    CEEL2T = 'ceel2t'
    CEELRIT = 'ceelrit'
    CEELT = 'ceelt'
    CHIGATT = 'chigatt'
    CHVDC2U1 = 'chvdc2u1'
    CMDWAST = 'cmdwast'
    CMDWS2T = 'cmdws2t'
    CMFORDT = 'cmfordt'
    MTDC1T = 'mtdc1t'
    MTDC2T = 'mtdc2t'
    MTDC3T = 'mtdc3t'
    HVDCPL1 = 'hvdcpl1'
    VSCDCT = 'vscdct'
    VHVDC1U = 'vhvdc1u'
    HVDCLIGHT1 = 'hvdclight1'
    CLOD = 'clod'
    CMLD_DG = 'cmld_dg'
    EXTL = 'extl'
    ACMTBLU1 = 'acmtblu1'
    DLSH = 'dlsh'
    LDS3 = 'lds3'
    LDSH = 'ldsh'
    FRQDCAT = 'frqdcat'
    VTGDCAT = 'vtgdcat'
    CIROS1 = 'ciros1'
    DISTR1 = 'distr1'
    DPDTR1 = 'dpdtr1'
    RXR1 = 'rxr1'
    SCGAP2 = 'scgap2'
    SLLP1 = 'sllp1'
    SLNOS1 = 'slnos1'
    SLYPN1 = 'slypn1'
    TIOCR1 = 'tiocr1'
    LOEXR1T = 'loexr1t'
    VPERHZU1 = 'vperhzu1'
    OLPS1T = 'olps1t'
    OLPS3T = 'olps3t'
    OLTC1T = 'oltc1t'
    OLTC3T = 'oltc3t'
    VFT1 = 'vft1'
    CRANIT = 'cranit'
    SAT2T = 'sat2t'
    SWCAPT = 'swcapt'
    ABBSVC1 = 'abbsvc1'
    CHSVCT = 'chsvct'
    SWSHNT = 'swshnt'
    CSSCST = 'csscst'
    SVSMO1T2 = 'svsmo1t2'
    SVSMO1T3 = 'svsmo1t3'
    SVSMO2T2 = 'svsmo2t2'
    SVSMO2T3 = 'svsmo2t3'
    GENTPJ1 = 'gentpj1'
    SHAF25 = 'shaf25'
    TSTGOV1 = 'tstgov1'
    WSHYDD = 'wshydd'
    WSHYGP = 'wshygp'
    WPIDHYDU = 'wpidhydu'
    WEHGOV = 'wehgov'
    TWDM1T = 'twdm1t'
    TWDM2T = 'twdm2t'
    RUNBKT = 'runbkt'
    CELIN = 'celin'
    OEX3T = 'oex3t'
    PTIST1 = 'ptist1'
    PTIST3 = 'ptist3'
    EMAC1T = 'emac1t'
    DCTC1T = 'dctc1t'
    DCVRFT = 'dcvrft'
    HVDCAT = 'hvdcat'
    FCTAXBU1 = 'fctaxbu1'
    PAUX1T = 'paux1t'
    PAUX2T = 'paux2t'
    CHAAUT = 'chaaut'
    DCCAUT = 'dccaut'
    SQBAUT = 'sqbaut'
    FCVWTU1 = 'fcvwtu1'
    VIECPCU1 = 'viecpcu1'
    VIECPCU2 = 'viecpcu2'
    RBKELT = 'rbkelt'
    GETBRNSEQCURU = 'getbrnseqcuru'
    GETBUSPHSVLTU = 'getbusphsvltu'
    GETBUSSEQVLTU = 'getbusseqvltu'
    GETGENSEQCURU = 'getgenseqcuru'
    IEEL_LOAD = 'ieel_load'
    LDFR = 'ldfr'
    LDST = 'ldst'
    LVS3 = 'lvs3'
    LVSH = 'lvsh'
    UVUF = 'uvuf'
    CGEN1 = 'cgen1'
    TGOV5 = 'tgov5'
    WT12A1 = 'wt12a1'
    WT2E1 = 'wt2e1'
    WT2G1 = 'wt2g1'


def build_plugin_rms_template(model: PluginStandardModel, vf: VarFactory, name: str | None = None) -> RmsModelTemplate:
    """Build an RMS model template for a plugin-provided model identifier.

    :param model: Plugin standard model identifier.
    :param vf: Symbolic variable factory.
    :param name: Optional runtime instance name.
    :return: Instantiated RMS model template.
    """
    template: RmsModelTemplate
    if model == PluginStandardModel.CBEST:
        template = build_cbest_template(vf=vf, name=name)
    elif model == PluginStandardModel.GENQEC:
        template = build_genqec_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSVGN3:
        template = build_csvgn3_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSVGN4:
        template = build_csvgn4_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSVGN5:
        template = build_csvgn5_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSVGN6:
        template = build_csvgn6_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSTATT:
        template = build_cstatt_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSTCNT:
        template = build_cstcnt_template(vf=vf, name=name)
    elif model == PluginStandardModel.HICOFCTU:
        template = build_hicofctu_template(vf=vf, name=name)
    elif model == PluginStandardModel.SVSMO3T2:
        template = build_svsmo3t2_template(vf=vf, name=name)
    elif model == PluginStandardModel.ABBSVC2:
        template = build_abbsvc2_template(vf=vf, name=name)
    elif model == PluginStandardModel.CHSVCT2:
        template = build_chsvct2_template(vf=vf, name=name)
    elif model == PluginStandardModel.SWSHNT2:
        template = build_swshnt2_template(vf=vf, name=name)
    elif model == PluginStandardModel.SWSAXBU1:
        template = build_swsaxbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSMEST:
        template = build_csmest_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDSMS1:
        template = build_cdsms1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GENDCO:
        template = build_gendco_template(vf=vf, name=name)
    elif model == PluginStandardModel.FRECHG:
        template = build_frechg_template(vf=vf, name=name)
    elif model == PluginStandardModel.PLBVF1:
        template = build_plbvf1_template(vf=vf, name=name)
    elif model == PluginStandardModel.MCREPWU1:
        template = build_mcrepwu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.NRCGP3U:
        template = build_nrcgp3u_template(vf=vf, name=name)
    elif model == PluginStandardModel.AC8BBU2:
        template = build_ac8bbu2_template(vf=vf, name=name)
    elif model == PluginStandardModel.ST2CU:
        template = build_st2cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.ST3CU:
        template = build_st3cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.EX2000:
        template = build_ex2000_template(vf=vf, name=name)
    elif model == PluginStandardModel.EXELI:
        template = build_exeli_template(vf=vf, name=name)
    elif model == PluginStandardModel.EXNEBB:
        template = build_exnebb_template(vf=vf, name=name)
    elif model == PluginStandardModel.EXST3:
        template = build_exst3_template(vf=vf, name=name)
    elif model == PluginStandardModel.IVOEX:
        template = build_ivoex_template(vf=vf, name=name)
    elif model == PluginStandardModel.OEX12T:
        template = build_oex12t_template(vf=vf, name=name)
    elif model == PluginStandardModel.REXSY1:
        template = build_rexsy1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REXSYS:
        template = build_rexsys_template(vf=vf, name=name)
    elif model == PluginStandardModel.URHIDT:
        template = build_urhidt_template(vf=vf, name=name)
    elif model == PluginStandardModel.PSS4CU:
        template = build_pss4cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.PSS5CU:
        template = build_pss5cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.SYNAXBU1:
        template = build_synaxbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.BASOELU2:
        template = build_basoelu2_template(vf=vf, name=name)
    elif model == PluginStandardModel.OEL3CU:
        template = build_oel3cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.OEL4CU:
        template = build_oel4cu_template(vf=vf, name=name)
    elif model == PluginStandardModel.OEL5CU1:
        template = build_oel5cu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.UEL2:
        template = build_uel2_template(vf=vf, name=name)
    elif model == PluginStandardModel.CRCMGV:
        template = build_crcmgv_template(vf=vf, name=name)
    elif model == PluginStandardModel.GAST2ADU:
        template = build_gast2adu_template(vf=vf, name=name)
    elif model == PluginStandardModel.GASTWDD:
        template = build_gastwdd_template(vf=vf, name=name)
    elif model == PluginStandardModel.GOVSTEAMEUU:
        template = build_govsteameuu_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYGOVM:
        template = build_hygovm_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYGOVT:
        template = build_hygovt_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYG3:
        template = build_hyg3_template(vf=vf, name=name)
    elif model == PluginStandardModel.H6E1:
        template = build_h6e1_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYGOVR1HU:
        template = build_hygovr1hu_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYGOVWU:
        template = build_hygovwu_template(vf=vf, name=name)
    elif model == PluginStandardModel.HYG3HU:
        template = build_hyg3hu_template(vf=vf, name=name)
    elif model == PluginStandardModel.H6E1HU:
        template = build_h6e1hu_template(vf=vf, name=name)
    elif model == PluginStandardModel.PWTBD1:
        template = build_pwtbd1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SGT2E1:
        template = build_sgt2e1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SGT8HM1:
        template = build_sgt8hm1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SGT8HS1:
        template = build_sgt8hs1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SITGT1:
        template = build_sitgt1_template(vf=vf, name=name)
    elif model == PluginStandardModel.TURCZT:
        template = build_turczt_template(vf=vf, name=name)
    elif model == PluginStandardModel.URCSCT:
        template = build_urcsct_template(vf=vf, name=name)
    elif model == PluginStandardModel.URGS3T:
        template = build_urgs3t_template(vf=vf, name=name)
    elif model == PluginStandardModel.PVGU1:
        template = build_pvgu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.PVEU1:
        template = build_pveu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.PANELU1:
        template = build_panelu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.IRRADU1:
        template = build_irradu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REGCAU2:
        template = build_regcau2_template(vf=vf, name=name)
    elif model == PluginStandardModel.REGCBU1:
        template = build_regcbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REECDU1:
        template = build_reecdu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.WTDTBU1:
        template = build_wtdtbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.WTPTBU1:
        template = build_wtptbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REPCCU:
        template = build_repccu_template(vf=vf, name=name)
    elif model == PluginStandardModel.PLNTBU1:
        template = build_plntbu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REAX3BU1:
        template = build_reax3bu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.REAX4BU1:
        template = build_reax4bu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDVAR7U1:
        template = build_cdvar7u1_template(vf=vf, name=name)
    elif model == PluginStandardModel.WTGWGOAU:
        template = build_wtgwgoau_template(vf=vf, name=name)
    elif model == PluginStandardModel.WTGIBFFRAU:
        template = build_wtgibffrau_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT1G1:
        template = build_wt1g1_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT3G2:
        template = build_wt3g2_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT4G2:
        template = build_wt4g2_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT4E2:
        template = build_wt4e2_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT12A1U_B:
        template = build_wt12a1u_b_template(vf=vf, name=name)
    elif model == PluginStandardModel.SMAGFWU1:
        template = build_smagfwu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTG:
        template = build_gewtg_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWT2MU1:
        template = build_gewt2mu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTARU1:
        template = build_gewtaru1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTECU1:
        template = build_gewtecu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTGCU1:
        template = build_gewtgcu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTGDU1:
        template = build_gewtgdu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.GEWTPTU1:
        template = build_gewtptu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDC1T:
        template = build_cdc1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDC4T:
        template = build_cdc4t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDC6T:
        template = build_cdc6t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDC6TA:
        template = build_cdc6ta_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDC7T:
        template = build_cdc7t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CDCABT:
        template = build_cdcabt_template(vf=vf, name=name)
    elif model == PluginStandardModel.CEEL2T:
        template = build_ceel2t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CEELRIT:
        template = build_ceelrit_template(vf=vf, name=name)
    elif model == PluginStandardModel.CEELT:
        template = build_ceelt_template(vf=vf, name=name)
    elif model == PluginStandardModel.CHIGATT:
        template = build_chigatt_template(vf=vf, name=name)
    elif model == PluginStandardModel.CHVDC2U1:
        template = build_chvdc2u1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CMDWAST:
        template = build_cmdwast_template(vf=vf, name=name)
    elif model == PluginStandardModel.CMDWS2T:
        template = build_cmdws2t_template(vf=vf, name=name)
    elif model == PluginStandardModel.CMFORDT:
        template = build_cmfordt_template(vf=vf, name=name)
    elif model == PluginStandardModel.MTDC1T:
        template = build_mtdc1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.MTDC2T:
        template = build_mtdc2t_template(vf=vf, name=name)
    elif model == PluginStandardModel.MTDC3T:
        template = build_mtdc3t_template(vf=vf, name=name)
    elif model == PluginStandardModel.HVDCPL1:
        template = build_hvdcpl1_template(vf=vf, name=name)
    elif model == PluginStandardModel.VSCDCT:
        template = build_vscdct_template(vf=vf, name=name)
    elif model == PluginStandardModel.VHVDC1U:
        template = build_vhvdc1u_template(vf=vf, name=name)
    elif model == PluginStandardModel.HVDCLIGHT1:
        template = build_hvdclight1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CLOD:
        template = build_clod_template(vf=vf, name=name)
    elif model == PluginStandardModel.CMLD_DG:
        template = build_cmld_dg_template(vf=vf, name=name)
    elif model == PluginStandardModel.EXTL:
        template = build_extl_template(vf=vf, name=name)
    elif model == PluginStandardModel.ACMTBLU1:
        template = build_acmtblu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.DLSH:
        template = build_dlsh_template(vf=vf, name=name)
    elif model == PluginStandardModel.LDS3:
        template = build_lds3_template(vf=vf, name=name)
    elif model == PluginStandardModel.LDSH:
        template = build_ldsh_template(vf=vf, name=name)
    elif model == PluginStandardModel.FRQDCAT:
        template = build_frqdcat_template(vf=vf, name=name)
    elif model == PluginStandardModel.VTGDCAT:
        template = build_vtgdcat_template(vf=vf, name=name)
    elif model == PluginStandardModel.CIROS1:
        template = build_ciros1_template(vf=vf, name=name)
    elif model == PluginStandardModel.DISTR1:
        template = build_distr1_template(vf=vf, name=name)
    elif model == PluginStandardModel.DPDTR1:
        template = build_dpdtr1_template(vf=vf, name=name)
    elif model == PluginStandardModel.RXR1:
        template = build_rxr1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SCGAP2:
        template = build_scgap2_template(vf=vf, name=name)
    elif model == PluginStandardModel.SLLP1:
        template = build_sllp1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SLNOS1:
        template = build_slnos1_template(vf=vf, name=name)
    elif model == PluginStandardModel.SLYPN1:
        template = build_slypn1_template(vf=vf, name=name)
    elif model == PluginStandardModel.TIOCR1:
        template = build_tiocr1_template(vf=vf, name=name)
    elif model == PluginStandardModel.LOEXR1T:
        template = build_loexr1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.VPERHZU1:
        template = build_vperhzu1_template(vf=vf, name=name)
    elif model == PluginStandardModel.OLPS1T:
        template = build_olps1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.OLPS3T:
        template = build_olps3t_template(vf=vf, name=name)
    elif model == PluginStandardModel.OLTC1T:
        template = build_oltc1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.OLTC3T:
        template = build_oltc3t_template(vf=vf, name=name)
    elif model == PluginStandardModel.VFT1:
        template = build_vft1_template(vf=vf, name=name)
    elif model == PluginStandardModel.CRANIT:
        template = build_cranit_template(vf=vf, name=name)
    elif model == PluginStandardModel.SAT2T:
        template = build_sat2t_template(vf=vf, name=name)
    elif model == PluginStandardModel.SWCAPT:
        template = build_swcapt_template(vf=vf, name=name)
    elif model == PluginStandardModel.ABBSVC1:
        template = build_abbsvc2_template(vf=vf, name=name)
    elif model == PluginStandardModel.CHSVCT:
        template = build_chsvct2_template(vf=vf, name=name)
    elif model == PluginStandardModel.SWSHNT:
        template = build_swshnt2_template(vf=vf, name=name)
    elif model == PluginStandardModel.CSSCST:
        template = build_cstatt_template(vf=vf, name=name)
    elif model in (
        PluginStandardModel.SVSMO1T2,
        PluginStandardModel.SVSMO1T3,
        PluginStandardModel.SVSMO2T2,
        PluginStandardModel.SVSMO2T3,
    ):
        template = build_svsmo3t2_template(vf=vf, name=name)
    elif model == PluginStandardModel.GENTPJ1:
        template = build_genqec_template(vf=vf, name=name)
    elif model in (
        PluginStandardModel.SHAF25,
        PluginStandardModel.TWDM1T,
        PluginStandardModel.TWDM2T,
    ):
        template = build_wtdtbu1_template(vf=vf, name=name)
    elif model in (PluginStandardModel.TSTGOV1, PluginStandardModel.RUNBKT):
        template = build_tgov1_template(vf=vf, name=name)
    elif model in (PluginStandardModel.WSHYDD, PluginStandardModel.WSHYGP):
        template = build_gov_hydro_d_d_template(vfactory=vf, name=name)
    elif model == PluginStandardModel.WPIDHYDU:
        template = build_wpidhy_template(vf=vf, name=name)
    elif model == PluginStandardModel.WEHGOV:
        template = build_wehgov_template(vf=vf, name=name)
    elif model == PluginStandardModel.CELIN:
        template = build_exc_e_l_i_n1_template(vfactory=vf, name=name)
    elif model == PluginStandardModel.OEX3T:
        template = build_exc_o_e_x3_t_template(vfactory=vf, name=name)
    elif model == PluginStandardModel.PTIST1:
        template = build_pss_p_t_i_s_t1_template(vfactory=vf, name=name)
    elif model == PluginStandardModel.PTIST3:
        template = build_pss_p_t_i_s_t3_template(vfactory=vf, name=name)
    elif model == PluginStandardModel.EMAC1T:
        template = build_exac1_template(vf=vf, name=name)
    elif model == PluginStandardModel.DCTC1T:
        template = build_cdc1t_template(vf=vf, name=name)
    elif model == PluginStandardModel.DCVRFT:
        template = build_vscdct_template(vf=vf, name=name)
    elif model == PluginStandardModel.HVDCAT:
        template = build_hvdcpl1_template(vf=vf, name=name)
    elif model in (
        PluginStandardModel.FCTAXBU1,
        PluginStandardModel.PAUX1T,
        PluginStandardModel.PAUX2T,
        PluginStandardModel.GETBRNSEQCURU,
        PluginStandardModel.GETBUSPHSVLTU,
        PluginStandardModel.GETBUSSEQVLTU,
        PluginStandardModel.GETGENSEQCURU,
    ):
        template = build_synaxbu1_template(vf=vf, name=name)
    elif model in (
        PluginStandardModel.CHAAUT,
        PluginStandardModel.DCCAUT,
        PluginStandardModel.SQBAUT,
    ):
        template = build_cpaaut_template(vf=vf, name=name)
    elif model == PluginStandardModel.FCVWTU1:
        template = build_wt4g2_template(vf=vf, name=name)
    elif model in (PluginStandardModel.VIECPCU1, PluginStandardModel.VIECPCU2):
        template = build_repccu_template(vf=vf, name=name)
    elif model == PluginStandardModel.RBKELT:
        template = build_line_relay_template(
            vf=vf, name='RBKELT' if name is None else name, description='RBKELT relay RMS model',
        )
    elif model == PluginStandardModel.IEEL_LOAD:
        template = build_load_composite_template(vfactory=vf, name=name)
    elif model in (PluginStandardModel.LDFR, PluginStandardModel.LDST):
        template = build_frqtpat_template(vf=vf, name=name)
    elif model in (
        PluginStandardModel.LVS3,
        PluginStandardModel.LVSH,
        PluginStandardModel.UVUF,
    ):
        template = build_vtgtpat_template(vf=vf, name=name)
    elif model == PluginStandardModel.CGEN1:
        template = build_genqec_template(vf=vf, name=name)
    elif model == PluginStandardModel.TGOV5:
        template = build_tgov1_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT12A1:
        template = build_wt12a1u_b_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT2E1:
        template = build_wt4e2_template(vf=vf, name=name)
    elif model == PluginStandardModel.WT2G1:
        template = build_wt1g1_template(vf=vf, name=name)
    else:
        raise ValueError(f"Unsupported plugin RMS template: {model}")
    return template

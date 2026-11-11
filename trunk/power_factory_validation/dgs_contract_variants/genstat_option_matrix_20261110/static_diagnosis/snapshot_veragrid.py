import json
from pathlib import Path
import VeraGridEngine.api as gce
from VeraGridEngine.IO.dgs.dgs_to_veragrid import dgs_to_circuit
from VeraGridEngine.enumerations import DynamicSimulationMode
p=Path('trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/native/ppc_mode3_source1_delay0_vq1.dgs')
g=dgs_to_circuit(str(p),use_dynamic_information=True,dynamic_simulation_mode=DynamicSimulationMode.RMS)
r=gce.power_flow(g,options=gce.PowerFlowOptions(tolerance=1e-10,max_iter=100,use_stored_guess=False))
d={'converged':bool(r.converged),'buses':[],'branches':[],'injections':[]}
import numpy as np
for i,b in enumerate(g.buses):d['buses'].append({'name':b.name,'Vm':float(abs(r.voltage[i])),'Va_deg':float(np.angle(r.voltage[i])*180/np.pi),'Vnom':b.Vnom})
for i,b in enumerate(g.get_branches_iter(add_vsc=False,add_hvdc=False,add_switch=True)):
 row={'name':b.name,'type':type(b).__name__,'from':b.bus_from.name,'to':b.bus_to.name,'Pf':float(r.Sf[i].real),'Qf':float(r.Sf[i].imag),'Pt':float(r.St[i].real),'Qt':float(r.St[i].imag)}
 for a in ['R','X','G','B','tap_module','tap_phase','tap_module_control_mode','rate']:
  try:
   v=getattr(b,a)
   if isinstance(v,(int,float,str)):row[a]=v
  except AttributeError:pass
 d['branches'].append(row)
for x in g.get_injection_devices_iter():
 row={'name':x.name,'type':type(x).__name__,'bus':x.bus.name,'active':bool(x.active)}
 for a in ['P','Q','G','B','Vset','Snom']:
  if hasattr(x,a):row[a]=getattr(x,a)
 d['injections'].append(row)
Path('trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/static_diagnosis/veragrid_snapshot.json').write_text(json.dumps(d,indent=2))
print('converged',d['converged']);print('buses',d['buses']);print('branches',d['branches']);print('injections',d['injections'])

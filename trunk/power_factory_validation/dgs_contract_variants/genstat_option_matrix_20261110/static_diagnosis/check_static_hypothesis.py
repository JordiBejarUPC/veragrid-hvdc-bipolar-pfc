exec(open('trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/static_diagnosis/snapshot_veragrid.py').read().split("Path('trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/static_diagnosis/veragrid_snapshot.json')")[0])
n=json.load(open('trunk/power_factory_validation/dgs_contract_variants/genstat_option_matrix_20261110/static_diagnosis/native_snapshot.json'))
nb={o['name']:o['attributes'] for o in n['objects'] if o['class']=='ElmTerm'}
branches={b.name:b for b in g.get_branches_iter(add_switch=True)}
for name in ['LA_AMD','LS_AMD']:
 b=branches[name];o=next(o for o in n['objects'] if o['name']==name);a=o['attributes']
 vf=nb[b.bus_from.name]['m:u']*np.exp(1j*np.deg2rad(nb[b.bus_from.name]['m:phiu']))
 vt=nb[b.bus_to.name]['m:u']*np.exp(1j*np.deg2rad(nb[b.bus_to.name]['m:phiu']))
 sf=complex(a['m:P:bus1'],a['m:Q:bus1'])/g.Sbase;st=complex(a['m:P:bus2'],a['m:Q:bus2'])/g.Sbase
 iff=np.conj(sf/vf);itt=np.conj(st/vt)
 yhalf=(iff+itt)/(vf+vt);z=(vf-vt)/(iff-yhalf*vf)
 print(name,'old',b.R,b.X,b.G,b.B,'recovered',z.real,z.imag,2*yhalf.real,2*yhalf.imag,'ohms',z*(b.bus_from.Vnom**2/g.Sbase))
 b.R=z.real;b.X=z.imag;b.G=2*yhalf.real;b.B=2*yhalf.imag
for b in g.transformers2w:b.tap_phase=-np.pi/6
r=gce.power_flow(g,options=gce.PowerFlowOptions(tolerance=1e-10,max_iter=100,use_stored_guess=False))
print('corrected converged',r.converged)
for i,b in enumerate(g.buses):
 if b.name in nb: print(b.name,'Vmag error',abs(r.voltage[i])-nb[b.name]['m:u'],'angle error',np.angle(r.voltage[i],deg=True)-nb[b.name]['m:phiu'])

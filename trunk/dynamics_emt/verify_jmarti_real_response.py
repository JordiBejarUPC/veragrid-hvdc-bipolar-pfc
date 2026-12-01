"""Check the fitted JMarti real-output equivalent through 100 history updates."""
import experiment_jmarti_transformer_initialization as e
import numpy as np
grid,vsc,line,y,fit=e.build_case('jmarti',5e-6)
rt=e.JMartiHistoryRuntime(line,line.emt_model,5e-6,model=fit)
rt.idx_vf=list(range(3));rt.idx_vt=list(range(3,6));rt.idx_p_hf=list(range(3));rt.idx_p_ht=list(range(3,6))
p=np.exp(-2j*np.pi*np.arange(3)/3)
v=np.array([1, .97-.03j]);i=y@v
hf,ht=rt.initialize_from_fundamental_phasors(v[0]*p,v[1]*p,i[0]*p,i[1]*p,50)
params=np.r_[hf.real,ht.real];worst=0.
for k in range(100):
 rotation=np.exp(2j*np.pi*50*max(0,k-1)*rt.h)
 rt.update_history(k,np.sqrt(2)*np.imag(np.r_[v[0]*p,v[1]*p]*rotation),params)
 rotation=np.exp(2j*np.pi*50*k*rt.h)
 actual=np.r_[rt.direct_yc_phase@(np.sqrt(2)*np.imag(v[0]*p*rotation)),rt.direct_yc_phase@(np.sqrt(2)*np.imag(v[1]*p*rotation))]+params
 expected=np.sqrt(2)*np.imag(np.r_[i[0]*p,i[1]*p]*rotation)
 worst=max(worst,float(np.max(abs(actual-expected))))
print('100 callback periodic terminal-current error:',worst)
assert worst<1e-9

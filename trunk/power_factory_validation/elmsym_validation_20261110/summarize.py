"""Summarize native-export coverage and recorded simulation outcomes."""
import json
from pathlib import Path
root=Path(__file__).parent
before=json.loads((root/'runs/summary_0.001.json').read_text())
for i,run in enumerate(before['runs']):
    p=root/'runs'/f"{Path(run['file']).stem}_{run['mode']}_0.001.json"
    if p.exists():before['runs'][i]=json.loads(p.read_text())
(root/'runs/summary_0.001.json').write_text(json.dumps(before,indent=2)+'\n')
after=json.loads((root/'fixed_runs/summary_0.001.json').read_text())
assert len(after['runs'])==28
summary={'before':{'passed':sum(r['passed'] for r in before['runs']),'total':len(before['runs'])},
         'after':{'passed':sum(r['passed'] for r in after['runs']),'total':len(after['runs'])},
         'rows':[],'tests':{'passed':513,'skipped':4},
         'native_startup':{'job_id':'8946e174ac3f4b48b3c66a0d6f974ac7','status':'failed_before_loading_project','error_code':4002}}
for name in dict.fromkeys(r['file'] for r in after['runs']):
    rows=[r for r in after['runs'] if r['file']==name]
    summary['rows'].append({'file':name,'states':rows[0]['states'],
                            'scenarios':{r['mode']:r['passed'] for r in rows},
                            'maximum_baseline_departure':max(rows[0]['maximum_departure'].values()),
                            'compiled_storage_conflicts':max(r['compiled_storage_conflicts'] for r in rows)})
(root/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))

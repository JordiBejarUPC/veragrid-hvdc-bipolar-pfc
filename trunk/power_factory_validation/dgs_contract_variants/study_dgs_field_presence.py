"""Read source DGS tables directly, without applying parser defaults."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

FIELDS={
 'ElmVsc':('vsctype','i_acdc','phisetp','i_ctrl','i_mod','iVIsource','iVacMax','iZarmDCside','Unomdc','mmcCmod','NmmcSM','MmmcSM','Td','Tq','Kd','Kq'),
 'ElmVscmono':('vsctype','i_acdc','phisetp','i_ctrl','i_mod','iVIsource','iVacMax','iZarmDCside','mmcCmod','NmmcSM','MmmcSM','Td','Tq','Kd','Kq'),
 'ElmGenstat':('iSimModel','iDelay','Tdelay','umin','uonthr','Tondelay','uk','Pcu','m:P:bus1','m:Q:bus1'),
 'TypLod':('lodst','loddy','i_nln','t1','tpu','tqu','tpf','tqf','kpf','kqf','udmin','udmax'),
 'TypSym':('isat','isatSalient','iusesat','i_speedVar','sg10','sg12','sg10q','sg12q','smoothFac','xrl','tag','dpu','dkd','dpe'),
 'ElmSym':('ifdBaseType','ifdBaseValue','efdBaseRatio','ve_const','ve_rated'),
}


def tables(path):
    result=[];current=None
    for number,line in enumerate(path.read_bytes().decode('utf-8-sig',errors='replace').splitlines(),1):
        if line.startswith('$$'):
            cells=next(csv.reader([line[2:]],delimiter=';'))
            kind=cells[0]
            current={'class':kind,'columns':[v.rsplit('(',1)[0] for v in cells[1:]],'rows':[]}
            if kind in FIELDS:result.append(current)
        elif current is not None and current['class'] in FIELDS and line.startswith('  '):
            current['rows'].append({'line':number,'values':next(csv.reader([line.strip()],delimiter=';'))})
    return [table for table in result if table['rows']]


def run(root):
    paths=sorted(set((root/'src/tests/data/grids/DGS').rglob('*.dgs')) | set((root/'trunk/power_factory_validation').rglob('*.dgs')))
    unique={};aliases=defaultdict(list)
    for path in paths:
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        aliases[digest].append(str(path.relative_to(root)))
        unique.setdefault(digest,path)
    summary={};file_records=[];exceptions=[]
    for digest,path in unique.items():
        parsed=tables(path)
        for table in parsed:
            kind=table['class'];columns=table['columns'];mapping={name:i for i,name in enumerate(columns)}
            selectors={name:[] for name in FIELDS[kind] if name.startswith('i') or name in ('vsctype','lodst')}
            states={}
            for field in FIELDS[kind]:
                bucket=summary.setdefault(kind,{}).setdefault(field,{'column_absent_rows':0,'blank_rows':0,'star_rows':0,'truncated_rows':0,'numeric_or_text_rows':0,'values':Counter(),'missing_examples':[]})
                values=[]
                for row in table['rows']:
                    index=mapping.get(field)
                    value=None if index is None or index>=len(row['values']) else row['values'][index].strip()
                    state='column_absent_rows' if index is None else 'truncated_rows' if index>=len(row['values']) else 'blank_rows' if value=='' else 'star_rows' if value=='*' else 'numeric_or_text_rows'
                    bucket[state]+=1
                    if state=='numeric_or_text_rows':bucket['values'][value]+=1
                    elif len(bucket['missing_examples'])<4:bucket['missing_examples'].append({'file':str(path.relative_to(root)),'line':row['line'],'representation':state})
                    if state in ('blank_rows','star_rows','truncated_rows'):exceptions.append({'file':str(path.relative_to(root)),'class':kind,'field':field,'line':row['line'],'representation':state})
                    values.append(value)
                states[field]=values
            file_records.append({'file':str(path.relative_to(root)),'aliases':aliases[digest],'sha256':digest,'class':kind,'rows':len(table['rows']),'columns':columns,'selected_values':states})
    return {'files_scanned':len(paths),'unique_file_contents':len(unique),'summary':summary,'row_placeholders':exceptions,'files':file_records}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[3])
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    result=run(args.root)
    args.output.write_text(json.dumps(result,indent=2)+'\n')
    print('Files:',result['files_scanned'],'unique:',result['unique_file_contents'])
    print('Blank/star/truncated selected cells:',len(result['row_placeholders']))

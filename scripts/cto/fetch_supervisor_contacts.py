"""Retrieve public Gram Manchitra sarpanch contacts for sampled main GPs."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode
import json
import re
import time
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / 'work/sarpanch_lookup'
OUT = ROOT / 'reports/supervisors'
ACCESS_DATE = '2026-12-23'
ENDPOINT = 'https://grammanchitra.gov.in/gm4MVC/Home/GetPanchAreaDetails'
BLOCKS = {'ANUGUL':'3276','ATHMALLIK':'3277','KISHORENAGAR':'3281','PALALAHADA':'3282','GONDIA':'3351','HINDOL':'3352','KAMAKHYANAGAR':'3353'}
ALIASES = {
    ('ANUGUL','jaganathapur'): '115565', ('ANUGUL','manikajodi'): '115571',
    ('ANUGUL','balanganew'): '115554', ('ANUGUL','antulia'): '115551',
    ('ATHMALLIK','kandhapada'): '115588', ('ATHMALLIK','purunamanitri'): '115600',
    ('ATHMALLIK','nagaon'): '115597', ('KISHORENAGAR','jamunali'): '115701',
    ('KISHORENAGAR','bileinali'): '115693', ('PALALAHADA','namapashi'): '115722',
    ('PALALAHADA','seagarh'): '115737', ('GONDIA','poruhakhoj'): '117303',
    ('GONDIA','raitola'): '117304', ('GONDIA','karmul'): '117292',
    ('HINDOL','jharada'): '117322', ('HINDOL','kansara'): '117325',
    ('KAMAKHYANAGAR','kusumajodi'): '117360',
}
FIELDS = ['localBodyCode','localBodyName','stateId','distId','isActive','lastUpdated',
          'nameOfSarpanch','mobileNoOfSarpanch','emailIdOfSarpanch',
          'nameOfSecretary','mobileNoOfSecretary','emailIdOfSecretary',
          'mobile','landLine','emaiId','addLine1','addLine2','addLine3','pinCode']


def norm(value): return re.sub('[^a-z]', '', str(value).lower())

def cleaned(value):
    if value is None or str(value).strip().lower() in ['', 'null', 'none', 'n/a', 'na', 'nil', '0']:
        return ''
    return str(value).strip()

def phone(value):
    raw = cleaned(value)
    digits = re.sub('[^0-9]', '', raw)
    if len(digits)==12 and digits.startswith('91'):digits=digits[2:]
    if len(digits)==11 and digits.startswith('0'):digits=digits[1:]
    return digits if re.fullmatch('[6-9][0-9]{9}',digits) else ''


def fetch(row):
    code=row['lgd_gp_code']
    request=Request(ENDPOINT,data=urlencode({'index':'0','gpCode':code}).encode(),headers={'Content-Type':'application/x-www-form-urlencoded','Referer':'https://grammanchitra.gov.in/gm4MVC/'})
    cache=WORK / ('profile_'+code+'.json')
    data=None
    if cache.exists():data=json.loads(cache.read_text(encoding='utf-8'))
    else:
        for attempt in range(3):
            try:
                with urlopen(request,timeout=35) as response:data=json.load(response)
                if isinstance(data,str):data=json.loads(data)
                assert isinstance(data,dict) and str(data.get('localBodyCode'))==code,(code,str(data)[:100])
                assert str(data.get('stateId'))=='21'
                assert str(data.get('distId'))=={'ANGUL':'344','DHENKANAL':'352'}[row['district']]
                data={key:data.get(key) for key in FIELDS}
                cache.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
                break
            except Exception as exc:
                if attempt==2:return {**row,'lookup_error':type(exc).__name__+': '+str(exc),'sarpanch_name':'','sarpanch_phone':''}
                time.sleep(2)
    updated=''
    if data.get('lastUpdated'):
        updated=datetime.fromtimestamp(int(data['lastUpdated'])/1000,timezone.utc).astimezone(timezone(timedelta(hours=5,minutes=30))).date().isoformat()
    notes=[]
    if row['panchayat_id']=='2421007017':
        notes.append('Sample calls this GP Namapashi; Gram Manchitra lists Kamapasi. Profile office address/village list identifies Namapasi. Confirm this alias before scheduling.')
    if row['lgd_gp_code']=='117325':
        notes.append('Kansara is absent from the map dropdown; code matched to the supplied official LGD mapping and its Gram Manchitra profile.')
    if data.get('isActive') is False:notes.append('Gram Manchitra marks the profile inactive; reconfirm current office holder.')
    result={**row,'sarpanch_name':cleaned(data.get('nameOfSarpanch')),
            'sarpanch_phone':phone(data.get('mobileNoOfSarpanch')),
            'sarpanch_phone_as_listed':cleaned(data.get('mobileNoOfSarpanch')),
            'sarpanch_email':cleaned(data.get('emailIdOfSarpanch')),
            'secretary_name':cleaned(data.get('nameOfSecretary')),
            'secretary_phone':phone(data.get('mobileNoOfSecretary')),
            'gp_office_phone':phone(data.get('mobile')),
            'office_address':', '.join(cleaned(data.get(k)) for k in ['addLine1','addLine2','addLine3','pinCode'] if cleaned(data.get(k))),
            'profile_updated':updated,'accessed_on':ACCESS_DATE,
            'profile_active':str(data.get('isActive')),
            'source_url':'https://grammanchitra.gov.in/gm4MVC/?gpcode='+code,
            'source_api':ENDPOINT,'notes':' '.join(notes),'lookup_error':''}
    if not result['sarpanch_name']:result['notes']+=' Sarpanch name not published in the profile.'
    if not result['sarpanch_phone']:result['notes']+=' Direct sarpanch mobile not published/invalid; do not substitute the secretary number.'
    return result


def main():
    WORK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(ROOT/'data/processed/assets/odisha_assets_prefill.csv',dtype=str,keep_default_na=False)
    selected=data[data.gp_role.eq('main') & data.district.isin(['ANGUL','DHENKANAL'])]
    gps=selected[['district','block','gram_panchayat','panchayat_id']].drop_duplicates().sort_values(['district','block','gram_panchayat'])
    dropdown=WORK/'gp_dropdown.json'
    if not dropdown.exists():
        query=urlencode({'f':'json','where':'blk_lgd IN ('+','.join(BLOCKS.values())+')',
                         'outFields':'gp_name,gp_code,blk_lgd','returnGeometry':'false'})
        url='https://grammanchitragis.nic.in/grammanchitra/rest/services/panchayat/gppoint2021/MapServer/0/query?'+query
        with urlopen(url,timeout=35) as response:payload=json.load(response)
        assert 'features' in payload,'Gram Manchitra GP lookup was unavailable'
        dropdown.write_text(json.dumps([f['attributes'] for f in payload['features']],ensure_ascii=False,indent=2),encoding='utf-8')
    live=json.loads(dropdown.read_text(encoding='utf-8'))
    official=pd.read_csv(ROOT/'forms/current/odisha_villages.csv',dtype=str,keep_default_na=False)
    rows=[]
    for gp in gps.to_dict('records'):
        block=BLOCKS[gp['block']]
        matches=[r for r in live if str(int(r['blk_lgd']))==block and norm(r['gp_name'])==norm(gp['gram_panchayat'])]
        code=ALIASES.get((gp['block'],norm(gp['gram_panchayat'])))
        if not code:
            assert len(matches)==1,gp
            code=str(int(matches[0]['gp_code']))
        names=[r['gp_name'] for r in live if str(int(r['gp_code']))==code and str(int(r['blk_lgd']))==block]
        if not names:
            names=official.loc[official.gp_code.eq(code)&official.block_code.eq(block),'gp_name'].drop_duplicates().tolist()
        assert len(set(names))==1,(gp,names)
        row={**gp,'lgd_gp_code':code,'lgd_block_code':block,'portal_gp_name':names[0]}
        row['main_asset_count']=str(len(selected[selected.panchayat_id.eq(gp['panchayat_id']) & selected.asset_role.eq('main')]))
        rows.append(row)
    assert len(rows)==46 and len({r['panchayat_id'] for r in rows})==46
    contacts=[]
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending=[pool.submit(fetch,row) for row in rows]
        for i,future in enumerate(as_completed(pending),1):
            record=future.result();contacts.append(record)
            print(i,'/',len(rows),record['gram_panchayat'],record['sarpanch_name'],record['sarpanch_phone'] or 'NO DIRECT PHONE',flush=True)
    contacts.sort(key=lambda r:(r['district'],r['block'],r['gram_panchayat'].lower()))
    (OUT/'sarpanch_contact_sources.json').write_text(json.dumps(contacts,ensure_ascii=False,indent=2),encoding='utf-8')
    pd.DataFrame(contacts).to_csv(OUT/'main_gp_sarpanch_contacts.csv',index=False,encoding='utf-8-sig')
    print('TOTAL',len(contacts),'NAMES',sum(bool(r.get('sarpanch_name')) for r in contacts),'DIRECT_PHONES',sum(bool(r.get('sarpanch_phone')) for r in contacts),'ERRORS',sum(bool(r.get('lookup_error')) for r in contacts),flush=True)


if __name__=='__main__':main()

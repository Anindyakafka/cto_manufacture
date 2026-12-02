"""Review suspicious phonetic candidates and full labels with protected markup."""
from project_paths import TRANSLATIONS, TRANSLATION_REPORTS, ensure_directories
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from pathlib import Path
import json
import re
import unicodedata
from build_cto_languages import normalize_name
from translate_cto_languages import request_json, STRUCTURE

CONSONANTS = dict(zip('कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसहळ',
                     ['k','kh','g','gh','ng','ch','chh','j','jh','ny','t','th','d','dh','n','t','th','d','dh','n','p','ph','b','bh','m','y','r','l','v','sh','sh','s','h','l']))
VOWELS = dict(zip('अआइईउऊऋॠएऐओऔऍऑ', ['a','a','i','i','u','u','ri','ri','e','ai','o','au','e','o']))
SIGNS = dict(zip('ािीुूृॄेैोौॅॉ', ['a','i','i','u','u','ri','ri','e','ai','o','au','e','o']))


def romanize(text):
    text = ''.join(chr(ord(c)-0x200) if 0xb00 <= ord(c) <= 0xb7f else c for c in text)
    text = unicodedata.normalize('NFD', text)
    out = []
    for i,c in enumerate(text):
        if c in CONSONANTS:
            out.append(CONSONANTS[c])
            next_c = text[i+1] if i+1 < len(text) else ''
            if next_c not in SIGNS and next_c != '्':
                out.append('a')
        elif c in VOWELS:
            out.append(VOWELS[c])
        elif c in SIGNS:
            out.append(SIGNS[c])
        elif c in 'ंँ':
            out.append('n')
        elif c == '\u0971':
            out.append('va')
        elif c.isascii():
            out.append(c)
    return ''.join(out)


def phonetic(text):
    text = re.sub('[^a-z]', '', text.lower()).replace('sh','s').replace('w','v').replace('ee','i').replace('oo','u')
    text = re.sub(r'(.)\1+',r'\1',text)
    return text.rstrip('a')


def score(name, candidate):
    left,right = phonetic(name),phonetic(romanize(candidate))
    return SequenceMatcher(None,left,right).ratio()


def candidates(job):
    language, name, old = job
    response = request_json('https://inputtools.google.com/request', {'text':name,'itc':language+'-t-i0-und','num':5})
    if response[0] != 'SUCCESS':
        raise ValueError(str(response)[:200])
    options = [normalize_name(c,language) for c in response[1][0][1]]
    best = max([old] + options, key=lambda c:score(name,c))
    return {'language':language,'english':name,'old':old,'new':best,'options':options,
            'old_score':score(name,old),'new_score':score(name,best)}


def whole_label(text):
    protected=[]
    def mask(match):
        protected.append(match[0])
        return ' ZXQ'+str(len(protected)-1).zfill(4)+'ZXQ '
    masked=STRUCTURE.sub(mask,text)
    response=request_json('https://translate.googleapis.com/translate_a/single',{
        'client':'gtx','sl':'auto','tl':'or','dt':'t','q':masked})
    result=''.join(p[0] or '' for p in response[0])
    found=re.findall(r'ZXQ([0-9]{4})ZXQ',result)
    assert sorted(found)==[str(i).zfill(4) for i in range(len(protected))]
    result=re.sub(r'ZXQ([0-9]{4})ZXQ',lambda m:protected[int(m[1])],result)
    assert STRUCTURE.findall(result)==STRUCTURE.findall(text)
    return result


def main():
    ensure_directories()
    cache=json.loads((TRANSLATIONS / 'CTO_language_cache.json').read_text(encoding='utf-8'))
    labels=json.loads((TRANSLATIONS / 'CTO_translated_labels.json').read_text(encoding='utf-8'))
    jobs=[]
    for language, low in [('hi',0x904),('or',0xb05)]:
        vowels={chr(i) for i in range(low,low+17)}
        for name,value in cache[language].items():
            normalized=normalize_name(value,language)
            vowel_mismatch=bool(re.match('[AEIOUaeiou]',name)) and normalized[0] not in vowels
            bad_suffix=language=='or' and name.lower().endswith('pur') and normalized.endswith('ପୁତ୍ର')
            if vowel_mismatch or bad_suffix or score(name,normalized)<.58:
                jobs.append((language,name,normalized))
    print('Suspicious name candidates to review:',len(jobs),flush=True)
    refinements=[]
    with ThreadPoolExecutor(max_workers=8) as pool:
        for i,f in enumerate(as_completed([pool.submit(candidates,job) for job in jobs]),1):
            try:refinements.append(f.result())
            except Exception as e:print('Candidate review failed:',str(e)[:100],flush=True)
            if i%25==0:print('Candidate checks',i,'/',len(jobs),flush=True)
    updates={(r['language'],r['english']):r['new'] for r in refinements}
    texts=sorted({t['hindi'] or t['english'] for t in labels if t['kind']!='place' and STRUCTURE.search(t['hindi'] or t['english'])})
    print('Full labels with protected references/markup:',len(texts),flush=True)
    whole={}
    with ThreadPoolExecutor(max_workers=6) as pool:
        pending={pool.submit(whole_label,text):text for text in texts}
        for f in as_completed(pending):
            try:whole[pending[f]]=f.result()
            except Exception as e:print('Full-label fallback retained:',str(e)[:100],flush=True)
    for t in labels:
        if t['kind']=='place':
            t['new_hindi']=updates.get(('hi',t['english']),t['new_hindi'])
            t['odia']=updates.get(('or',t['english']),t['odia'])
        else:
            source=t['hindi'] or t['english']
            if source in whole:t['odia']=whole[source]
    (TRANSLATIONS / 'CTO_translated_labels.json').write_text(json.dumps(labels,ensure_ascii=False,indent=2),encoding='utf-8')
    (TRANSLATION_REPORTS / 'CTO_language_refinements.json').write_text(json.dumps({'name_candidates':refinements,'full_labels_refined':len(whole)},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Improved name candidates:',sum(r['new']!=r['old'] for r in refinements),'Full-label refinements:',len(whole),flush=True)


if __name__=='__main__':main()

"""Correct visible machine-translation artifacts while retaining form markup."""
from project_paths import TRANSLATIONS, TRANSLATION_REPORTS, ensure_directories
from pathlib import Path
import json
import re
import unicodedata
from translate_cto_languages import STRUCTURE

REPAIRS = [
    (r'କ [A-Za-z]+ ଣସି', 'କୌଣସି'),
    (r'ସାଧାରଣତ [A-Za-z]+', 'ସାଧାରଣତଃ'),
    (r'ପ୍ରାୟତ [A-Za-z]+', 'ପ୍ରାୟତଃ'),
    (r'ଆଦ [A-Za-z]+', 'ଆଦୌ'),
    (r'ସ୍ [A-Za-z]+ ୟଂ', 'ସ୍ୱୟଂ'),
    (r'ଜ [A-Za-z]+ ବ', 'ଜୈବ'),
    (r'ଦ [A-Za-z]+ ନିକ', 'ଦୈନିକ'),
    (r'ଦ [A-Za-z]+ ନନ୍ଦିନ', 'ଦୈନନ୍ଦିନ'),
    (r'ଅନ [A-Za-z]+ ପଚାରିକ', 'ଅନୌପଚାରିକ'),
    (r'ମ [A-Za-z]+ ସୁମୀ', 'ମୌସୁମୀ'),
    (r'ସ [A-Za-z]+ ର', 'ସୌର'),
    (r'ବ [A-Za-z]+ ବାହିକ', 'ବୈବାହିକ'),
    (r'ବ [A-Za-z]+ ାଇଥାଏ', 'ବଢ଼ାଇଥାଏ'),
    (r'ବ [A-Za-z]+ ଼ାନ୍ତି', 'ଚାଷ କରନ୍ତି'),
    (r'ବ [A-Za-z]+ ାଇବାକୁ', 'ଚାଷ କରିବାକୁ'),
    (r'ବ [A-Za-z]+ ିଲା', 'ଚାଷ କରିଥିଲେ'),
    (r'ପ [Rr]ead ଼ନ୍ତୁ', 'ପଢ଼ନ୍ତୁ'),
    (r'ପ read ନ୍ତୁ', 'ପଢ଼ନ୍ତୁ'),
    (r'ପ read ିଥିବା', 'ପଢ଼ିଥିବା'),
    (r'ପ to ିବାକୁ', 'ପଢ଼ିବାକୁ'),
    (r'ଅବ alid ଧ', 'ଅବୈଧ'),
    (r'ଆହ୍ about ାନ', 'ଆହ୍ୱାନ'),
    (r'ବିଶ୍ believe ାସ', 'ବିଶ୍ୱାସ'),
    (r'ପହ or ୍ଚାଇ', 'ପହଞ୍ଚାଇ'),
    (r'ବୁ explained ାଇବା', 'ବୁଝାଇବା'),
    (r'ଦ୍ AS ାରା', 'ଦ୍ୱାରା'),
    (r'ଗା ow', 'ଗାଈ'),
    (r'ବଫାଲୋ', 'ମଇଁଷି'),
    (r'loan ଣ', 'ଋଣ'),
    (r'(?:during|season|in) ତୁ', 'ଋତୁ'),
    (r'ଅଧିକ al ତୁକାଳୀନ', 'ଅଧିକ ଋତୁକାଳୀନ'),
    (r'ଗତ years', 'ଗତ 5'),
    (r'ମୁଖ୍ୟତ fuel', 'ମୁଖ୍ୟତଃ'),
    (r'Ud ଗଡା', 'ଝଗଡ଼ା'),
    (r'fight ଗଡା', 'ଝଗଡ଼ା'),
    (r'stream ରଣା', 'ଝରଣା'),
    (r'ପ୍ରାକୃତିକ ope ାଲରୁ', 'ପ୍ରାକୃତିକ ଢାଲୁ ଦ୍ୱାରା'),
    (r'ପୁନ rest ଆରମ୍ଭ', 'ପୁଣି ଆରମ୍ଭ'),
    (r'ପୁନ enter ପ୍ରବେଶ', 'ପୁଣି ପ୍ରବେଶ'),
    (r'ପୁନ en ନିର୍ମାଣ', 'ପୁନରୁତ୍ପାଦନ'),
    (r'orm ଡ', 'ଝଡ଼'),
    (r'ଶ ets ଚାଳୟ', 'ଶୌଚାଳୟ'),
    (r'ଗ୍ରାମ ପ Panchayat ୍ଚାୟତ', 'ଗ୍ରାମ ପଞ୍ଚାୟତ'),
    (r'ସାଧାରଣତ\s*,,', 'ସାଧାରଣତଃ'),
    (r'ତୁମର', 'ଆପଣଙ୍କର'),
    (r'ତୁମେ', 'ଆପଣ'),
    (r'ତୁମକୁ', 'ଆପଣଙ୍କୁ'),
    (r'ସମସ୍ତ ତଥ୍ୟ ହରାଇବ', 'ସମସ୍ତ ତଥ୍ୟ ହରାଇଯିବ'),
    (r'ବଟନ୍ ଦୃଶ୍ୟମାନ ନୁହେଁ', 'ବଟନ୍ ଦେଖାଯାଏ'),
]
OVERRIDES = {
    ('choices', 29): 'ଜିଆରଏସ୍ / ପିଆରଏସ୍',
    ('choices', 53): 'ପରିବାର ମୁଖ୍ୟଙ୍କ ସନ୍ତାନ',
    ('choices', 54): 'ପରିବାର ମୁଖ୍ୟଙ୍କ ଭାଇ/ଭଉଣୀ',
    ('choices', 69): 'ଉଚ୍ଚ ମାଧ୍ୟମିକ (12ମ ଶ୍ରେଣୀ ପର୍ଯ୍ୟନ୍ତ)',
    ('choices', 106): 'ଜୈନ',
    ('choices', 107): 'ବୌଦ୍ଧ',
    ('choices', 123): 'ମୁଖିଆଙ୍କ ପ୍ରତିନିଧି',
    ('choices', 126): 'ପିଆରଏସ୍',
    ('choices', 131): 'ସିଆରପି',
    ('choices', 132): 'ଏମ୍ବିକେ',
    ('choices', 191): 'କୌଣସି ପରିବାର ଏହା ପାଳନ କରନ୍ତି ନାହିଁ',
    ('choices', 209): 'ସମୟ ନଥିଲା',
    ('choices', 220): 'ରୋଜଗାର ସୁଯୋଗର ଅଭାବ',
    ('choices', 229): 'ରୋଜଗାର ସୁଯୋଗର ଅଭାବ',
    ('choices', 246): 'ବର୍ଷା ଜଳ ସଂଗ୍ରହ',
    ('choices', 415): 'ଲଟେରି ବାଛନ୍ତୁ',
    ('choices', 428): 'ପ୍ରାୟତଃ ମିଥ୍ୟା',
    ('choices', 442): 'ଅଧିକାଂଶ',
    ('choices', 505): 'ମୁଖିଆଙ୍କ ପ୍ରତିନିଧି',
    ('survey', 40): 'ଏହି ପରିବାରର ବିବରଣୀ ନିମ୍ନରେ ଦିଆଯାଇଛି:\nଏହା ${gp_name} ପଞ୍ଚାୟତରେ ଅଛି, ଯାହାର LGD କୋଡ୍ ${LGD_code}।\nଏହା ${village_name} ଗାଁରେ ଅଛି, ଏବଂ ଘରର ଆଇଡି ${building_id}।\nଆପଣଙ୍କ ସ୍ଲଟ୍ ନମ୍ବର ${slot_num}, ଏବଂ ନିର୍ଦ୍ଧାରିତ ଉତ୍ତରଦାତାଙ୍କ ଲିଙ୍ଗ ${target_gender}।',
    ('survey', 52): 'ଆପଣଙ୍କ ରାଜ୍ୟର ନାମ କ’ଣ?',
    ('survey', 53): 'ଆପଣଙ୍କ ଜିଲ୍ଲାର ନାମ କ’ଣ?',
    ('survey', 54): 'ଆପଣଙ୍କ ବ୍ଲକର ନାମ କ’ଣ?',
    ('survey', 58): 'ଯଦି <b>ପ୍ରୟାସ 1</b>: ଦୟାକରି ଏହି <b>ଘରକୁ ଏକ କ୍ରମିକ ସଂଖ୍ୟା</b> ଦିଅନ୍ତୁ।\n<br>\nଉଦାହରଣ ସ୍ୱରୂପ, ଯଦି ଏହି ଗାଁରେ ଆପଣ ଯାଉଥିବା ଘରଟି ତୃତୀୟ ଘର, ତେବେ 3 ଲେଖନ୍ତୁ।\n<br>\n<br>\nଦୟାକରି ଏହି ସଂଖ୍ୟା <b>ଭରିବାବେଳେ ଆପଣଙ୍କ ଟ୍ରାକିଂ ସିଟ୍ ଦେଖନ୍ତୁ।</b>',
    ('survey', 64): 'ନମସ୍କାର, ମୋର ନାମ ${surveyor_name}। ମୁଁ IFMRର ଇନ୍କ୍ଲୁଜନ୍ ଇକନୋମିକ୍ସ ଇଣ୍ଡିଆ ସେଣ୍ଟରରୁ ଆସିଛି। ଆମେ ଏକ ବେସରକାରୀ ଗବେଷଣା ସଂସ୍ଥା ଏବଂ ଓହାଇଓ ଷ୍ଟେଟ୍ ୟୁନିଭର୍ସିଟିର ଗବେଷକମାନଙ୍କ ସହ ମିଶି କାମ କରୁଛୁ। ଆପଣଙ୍କ ଅନୁଭବ ଜାଣିବା ପାଇଁ ଆମେ ବର୍ତ୍ତମାନ ଆପଣଙ୍କ ଅଞ୍ଚଳର ଲୋକଙ୍କ ସହ ସର୍ବେକ୍ଷଣ କରୁଛୁ—ବିଶେଷକରି ଜଳର ଉପଲବ୍ଧତା ଓ ମନରେଗା ଭଳି କାମ ସମ୍ପର୍କରେ।',
    ('survey', 66): 'ଏହି ଅଧ୍ୟୟନରେ ଅଂଶଗ୍ରହଣ କରିବାରୁ ଅତି କମ୍ ବିପଦ ହେବାର ଆଶଙ୍କା ରହିଛି। ଏଥିରେ ଅଂଶଗ୍ରହଣ କରିବାରୁ ଆପଣଙ୍କୁ କୌଣସି ପ୍ରତ୍ୟକ୍ଷ ଲାଭ ମିଳିବ ନାହିଁ। କିନ୍ତୁ ଆପଣ ଦେଇଥିବା ସୂଚନା ସମୁଦାୟର ବିନିଯୋଗ ଓ ଏହି ଅଞ୍ଚଳରେ ଜଳ ସୁରକ୍ଷା କିପରି ଉନ୍ନତ କରାଯାଇପାରିବ, ତାହା ବୁଝିବାରେ ଆମକୁ ସାହାଯ୍ୟ କରିବ।',
    ('survey', 79): 'ବିଭାଗ 1: ଜନସଂଖ୍ୟାଗତ ଓ ବ୍ୟକ୍ତିଗତ ସୂଚନା',
    ('survey', 104): 'ଆପଣଙ୍କ ପରିବାରରେ ଗୋରୁ ଅଛନ୍ତି କି: ଗାଈ, ମଇଁଷି କିମ୍ବା ବଳଦ?',
    ('survey', 180): 'ବିଭାଗ 5: ଗ୍ରାମ ଶାସନ ଓ ଗ୍ରାମର କାର୍ଯ୍ୟକଳାପ',
    ('survey', 329): 'ଧରନ୍ତୁ ଗ୍ରାମ ପଞ୍ଚାୟତର ନେତୃତ୍ୱ ନିଷ୍ପତ୍ତି ନେଲେ ଯେ ଗ୍ରୀଷ୍ମ ଋତୁରେ ସମସ୍ତେ ବୋରୱେଲରୁ ପାଣି ଉଠାଇବା ସୀମିତ କରିବେ। ପ୍ରକୃତରେ କେତେ ପରିବାର ଏହି ନିୟମ ମାନିବେ ବୋଲି ଆପଣ ଭାବନ୍ତି?',
    ('survey', 330): 'ଧରନ୍ତୁ ଗ୍ରାମ ପଞ୍ଚାୟତର ନେତୃତ୍ୱ ନିଷ୍ପତ୍ତି ନେଲେ ଯେ ସମସ୍ତେ ପାଳି କରି ଏକ ସାମୁହିକ ପୋଖରୀର ରକ୍ଷଣାବେକ୍ଷଣ କରିବେ। ପ୍ରକୃତରେ କେତେ ପରିବାର ନିଜ ଭାଗର କାମ କରିବେ ବୋଲି ଆପଣ ଭାବନ୍ତି?',
    ('survey', 331): 'ଆପଣଙ୍କ ଗାଁରେ ଏପରି ଏକ ନିୟମ ଅଛି ବୋଲି କଳ୍ପନା କରନ୍ତୁ: ଶୁଷ୍କ ଋତୁରେ ଅପରାହ୍ନ 2ଟା ପରେ କୌଣସି କୂଅରୁ ପାଣି ପମ୍ପ କରାଯିବ ନାହିଁ। କେହି ଏହି ନିୟମ ଭଙ୍ଗ କଲେ କ’ଣ ହେବା ଉଚିତ ବୋଲି ଆପଣ ଭାବନ୍ତି?',
    ('survey', 375): 'ଆପଣଙ୍କ ଫୋନ୍ ନମ୍ବର କ’ଣ?',
}


def hindi_name_to_odia(text):
    result=[]
    specials={'व':'ୱ','ॉ':'ୋ','ॅ':'େ','ऍ':'ଏ','ऑ':'ଅ','ऎ':'ଏ','ऒ':'ଓ','।':'।','॥':'॥'}
    for char in unicodedata.normalize('NFD',text):
        if char in specials:
            result.append(specials[char])
        elif 0x900 <= ord(char) <= 0x963:
            candidate=chr(ord(char)+0x200)
            result.append(candidate if unicodedata.name(candidate,'') else char)
        else:result.append(char)
    return ''.join(result)


def main():
    ensure_directories()
    path=TRANSLATIONS / 'CTO_translated_labels.json'
    labels=json.loads(path.read_text(encoding='utf-8'))
    changes=[]
    for label in labels:
        if label['kind']=='place':
            if label['english']=='Hatuapada':label['new_hindi']='हतुआपाड़ा'
            continue
        old=label['odia']
        if label['sheet']=='choices' and label['list_name'] in ['caste','surveyor_name','supervisor_name'] and label['name'] not in ['-997','-997.0','-998','-998.0','-999','-999.0']:
            label['odia']=hindi_name_to_odia(label['hindi'])
            label['proper_name_transliteration']=True
        else:
            text=old
            for pattern,replacement in REPAIRS:
                text=re.sub(pattern,replacement,text)
            text=text.replace('सभी का चयन करें','ସବୁ ଚୟନ କରନ୍ତୁ')
            label['odia']=OVERRIDES.get((label['sheet'],label['row']),text)
        original=label['hindi'] or label['english']
        assert STRUCTURE.findall(original)==STRUCTURE.findall(label['odia']),(label['sheet'],label['row'])
        if old!=label['odia']:changes.append({'sheet':label['sheet'],'row':label['row'],'before':old,'after':label['odia']})
    path.write_text(json.dumps(labels,ensure_ascii=False,indent=2),encoding='utf-8')
    (TRANSLATION_REPORTS / 'CTO_translation_text_corrections.json').write_text(json.dumps(changes,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Corrected labels:',len(changes))


if __name__=='__main__':main()

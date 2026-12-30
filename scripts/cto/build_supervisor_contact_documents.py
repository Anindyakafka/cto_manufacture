"""Create district supervisor contact documents from the sourced Gram Manchitra records."""
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
from xml.etree import ElementTree as ET
from html import escape
import json
import re
import pymupdf

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'reports/supervisors'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
CHECKED = '23 December 2026'


def clean(value):return re.sub(r'\s+', ' ', str(value)).strip()
def title(value):return clean(value).title().replace('(New)', ' (New)')
def xml(value):return escape(str(value), quote=True)


def gp_lines(row):
    lines=[title(row['gram_panchayat'])]
    if re.sub('[^a-z]','',row['gram_panchayat'].lower())!=re.sub('[^a-z]','',row['portal_gp_name'].lower()):
        lines.append('Portal: '+title(row['portal_gp_name']))
    lines += ['Sample GP ID: '+row['panchayat_id'], 'LGD GP code: '+row['lgd_gp_code']]
    return lines


def html_block(district,block,rows,total):
    content=f'<h1>{title(district)} | Village Leader Surveys</h1><p class="subtitle">MAIN GPs ONLY &nbsp; | &nbsp; District sample: {total} GPs &nbsp; | &nbsp; Checked {CHECKED}</p>'
    content+=f'<h2>Block: {title(block)} <span class="small">({len(rows)} GPs)</span></h2>'
    content+='<p class="formline">Supervisor: _______________________ &nbsp;&nbsp; Planned visit date: _________________</p>'
    content+='<p class="note">Call first to confirm the current sarpanch and arrange the interview. Use the sample GP ID to match your prefill. Mobile numbers below are the direct sarpanch numbers listed on Gram Manchitra.</p>'
    content+='<table><tr><th>Sample GP / identifiers</th><th>Sarpanch / listing date</th><th>Direct mobile / email</th><th>Contact &amp; survey record</th></tr>'
    for row in rows:
        gp='<b>'+escape(gp_lines(row)[0])+'</b><br>'+'<br>'.join(escape(s) for s in gp_lines(row)[1:])
        gp+=f'<br><a href="{escape(row["source_url"],quote=True)}">Gram Manchitra profile</a>'
        person='<b>'+escape(title(row['sarpanch_name']))+'</b><br><span class="small">Profile updated: '+escape(row['profile_updated'] or 'Not stated')+'</span>'
        mobile=f'<b><a href="tel:+91{row["sarpanch_phone"]}">+91 {row["sarpanch_phone"]}</a></b>'
        if row['sarpanch_email']:
            mobile+='<br><span class="email">'+escape(row['sarpanch_email'])+'</span>'
        content+='<tr><td>'+gp+'</td><td>'+person+'</td><td>'+mobile+'</td><td class="tracking">Call date: __________<br>Appointment: _______<br>Survey done: ________</td></tr>'
    content+='</table>'
    for row in rows:
        if row['notes']:content+='<p class="note"><b>'+escape(title(row['gram_panchayat']))+':</b> '+escape(row['notes'])+'</p>'
    content+='<p class="foot">Source: Gram Manchitra public GP profiles (profile links above). Listing dates are source-update dates; phone connection and current office holder must be confirmed by the supervisor. Start the survey using the approved consent process.</p>'
    return content


CSS='body{font-family:sans-serif;font-size:9pt;color:#203346}h1{font-size:18pt;margin:0 0 5pt 0}h2{font-size:13pt;margin:12pt 0 7pt 0}.subtitle{font-size:8.5pt;color:#586b7c;margin:0 0 10pt 0}.small{font-size:7.5pt;color:#526273}.formline{font-size:9pt;margin:5pt 0 8pt 0}.note{font-size:8pt;margin:7pt 0;line-height:1.25}.foot{font-size:7.5pt;color:#536477;margin-top:10pt}table{width:100%;border-collapse:collapse;table-layout:fixed}th,td{border:0.5pt solid #b7c5d2;padding:6pt 5pt;vertical-align:top;line-height:1.25}th{background-color:#e8eff5;font-size:8.5pt;text-align:left}th:nth-child(1),td:nth-child(1){width:27%;font-size:8pt}th:nth-child(2),td:nth-child(2){width:32%}th:nth-child(3),td:nth-child(3){width:21%}th:nth-child(4),td:nth-child(4){width:20%}.email{font-size:7pt;overflow-wrap:anywhere}.tracking{font-size:7.5pt}a{color:#175577;text-decoration:none}'


def make_pdf(district,blocks,rows):
    path=OUT/(title(district)+'_main_GP_village_leader_contacts.pdf')
    doc=pymupdf.open()
    for block,records in blocks.items():
        page=doc.new_page(width=595.28,height=841.89)
        spare,scale=page.insert_htmlbox(pymupdf.Rect(30,30,565,800),html_block(district,block,records,len(rows)),css=CSS,scale_low=.92)
        assert spare>=0,(block,'PDF page overflow')
        page.insert_text((30,820),f'{title(district)} supervisor sheet | {title(block)} | Page {len(doc)}',fontsize=7,color=(.35,.4,.45))
    doc.set_metadata({'title':title(district)+' main GP sarpanch contacts','subject':'Village leader survey supervisor contact sheet; Gram Manchitra public listings'})
    doc.save(path,deflate=True,garbage=4)
    doc.close()
    with pymupdf.open(path) as check:
        text=''.join(p.get_text() for p in check)
        normalized=re.sub(r'\s+',' ',text)
        for row in rows:
            assert row['sarpanch_phone'] in normalized,row['panchayat_id']
            assert row['panchayat_id'] in normalized,row['panchayat_id']
            assert title(row['sarpanch_name']) in normalized,row['sarpanch_name']
        assert len(check)==len(blocks)
    return path


def run(text,bold=False,size=18,color=None):
    props=f'<w:sz w:val="{size}"/>' + ('<w:b/>' if bold else '')+(f'<w:color w:val="{color}"/>' if color else '')
    return '<w:r><w:rPr>'+props+'</w:rPr><w:t xml:space="preserve">'+xml(text)+'</w:t></w:r>'


def paragraph(text='',bold=False,size=18,after=50,keep=False):
    return '<w:p><w:pPr><w:spacing w:after="'+str(after)+'"/>'+('<w:keepNext/>' if keep else '')+'</w:pPr>'+run(text,bold,size)+'</w:p>'


def make_docx(district,blocks,rows):
    path=OUT/(title(district)+'_main_GP_village_leader_contacts.docx')
    relationships=[('rIdStyles','styles','styles.xml',False),('rIdFooter','footer','footer1.xml',False)]
    body=[]
    widths=[2826,3349,2198,2093]
    def cell(paragraphs,index,header=False):
        fill='<w:shd w:fill="E8EFF5"/>' if header else ''
        return '<w:tc><w:tcPr><w:tcW w:w="'+str(widths[index])+'" w:type="dxa"/>'+fill+'<w:vAlign w:val="top"/></w:tcPr>'+''.join(paragraphs)+'</w:tc>'
    for block_index,(block,records) in enumerate(blocks.items()):
        if block_index:body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
        body.append(paragraph(title(district)+' | Village Leader Surveys',True,34,70,True))
        body.append(paragraph(f'MAIN GPs ONLY | District sample: {len(rows)} GPs | Checked {CHECKED}',False,17,100,True))
        body.append(paragraph(f'Block: {title(block)} ({len(records)} GPs)',True,25,90,True))
        body.append(paragraph('Supervisor: _______________________    Planned visit date: _________________',False,18,90))
        body.append(paragraph('Call first to confirm the current sarpanch and arrange the interview. Match the sample GP ID to your prefill. Numbers below are the direct sarpanch numbers listed on Gram Manchitra.',False,16,100))
        table='<w:tbl><w:tblPr><w:tblW w:w="10466" w:type="dxa"/><w:tblLayout w:type="fixed"/><w:tblBorders>'
        for border in ['top','left','bottom','right','insideH','insideV']:
            table+=f'<w:{border} w:val="single" w:sz="4" w:color="B7C5D2"/>'
        table+='</w:tblBorders><w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:left w:w="75" w:type="dxa"/><w:bottom w:w="80" w:type="dxa"/><w:right w:w="75" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'+''.join(f'<w:gridCol w:w="{w}"/>' for w in widths)+'</w:tblGrid>'
        table+='<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>'
        for i,text in enumerate(['Sample GP / identifiers','Sarpanch / listing date','Direct mobile / email','Contact & survey record']):table+=cell([paragraph(text,True,17,30)],i,True)
        table+='</w:tr>'
        for row in records:
            parts=[paragraph(gp_lines(row)[0],True,18,20)]
            parts += [paragraph(text,False,15,10) for text in gp_lines(row)[1:]]
            rid='gp'+row['lgd_gp_code']
            relationships.append((rid,'hyperlink',row['source_url'],True))
            parts.append('<w:p><w:hyperlink r:id="'+rid+'">'+run('Gram Manchitra profile',False,15,'175577')+'</w:hyperlink></w:p>')
            name=[paragraph(title(row['sarpanch_name']),True,18,40),paragraph('Profile updated: '+(row['profile_updated'] or 'Not stated'),False,15,10)]
            contact=[paragraph('+91 '+row['sarpanch_phone'],True,18,40)]
            if row['sarpanch_email']:contact.append(paragraph(row['sarpanch_email'],False,14,10))
            tracker=[paragraph('Call date: __________',False,15,50),paragraph('Appointment: _______',False,15,50),paragraph('Survey done: _______',False,15,10)]
            table+='<w:tr><w:trPr><w:cantSplit/></w:trPr>'+''.join(cell(value,i) for i,value in enumerate([parts,name,contact,tracker]))+'</w:tr>'
        table+='</w:tbl>'
        body.append(table)
        for row in records:
            if row['notes']:body.append(paragraph(title(row['gram_panchayat'])+': '+row['notes'],False,16,80))
        body.append(paragraph('Source: Gram Manchitra public profiles (links above). Listing dates reflect source updates; confirm the current office holder and appointment by phone. Follow the approved survey consent process.',False,15,50))
    section='<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="600" w:right="720" w:bottom="720" w:left="720" w:header="240" w:footer="300"/></w:sectPr>'
    document='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="'+W+'" xmlns:r="'+R+'"><w:body>'+''.join(body)+section+'</w:body></w:document>'
    rels='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    for rid,kind,target,external in relationships:
        rels+='<Relationship Id="'+rid+'" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'+kind+'" Target="'+xml(target)+'"'+(' TargetMode="External"' if external else '')+'/>'
    rels+='</Relationships>'
    content_types='<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>'
    package_rels='<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
    styles='<?xml version="1.0" encoding="UTF-8"?><w:styles xmlns:w="'+W+'"><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri"/><w:sz w:val="18"/><w:lang w:val="en-IN"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="30"/></w:pPr></w:pPrDefault></w:docDefaults></w:styles>'
    footer='<?xml version="1.0" encoding="UTF-8"?><w:ftr xmlns:w="'+W+'"><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'+run('Gram Manchitra | '+title(district)+' main GP supervisor sheet | Page ',False,14,'586B7C')+'<w:fldSimple w:instr="PAGE"/></w:p></w:ftr>'
    with ZipFile(path,'w',ZIP_DEFLATED) as z:
        for name,content in {'[Content_Types].xml':content_types,'_rels/.rels':package_rels,'word/document.xml':document,'word/_rels/document.xml.rels':rels,'word/styles.xml':styles,'word/footer1.xml':footer}.items():
            ET.fromstring(content)
            z.writestr(name,content.encode('utf-8'))
    with ZipFile(path) as z:
        tree=ET.fromstring(z.read('word/document.xml'))
        text=' '.join(t.text or '' for t in tree.findall('.//{'+W+'}t'))
        for row in rows:
            assert row['sarpanch_phone'] in text and row['panchayat_id'] in text
            assert title(row['sarpanch_name']) in text
        assert len(tree.findall('.//{'+W+'}tbl'))==len(blocks)
    return path


def main():
    contacts=json.loads((OUT/'sarpanch_contact_sources.json').read_text(encoding='utf-8'))
    assert len(contacts)==46 and all(r['sarpanch_name'] and r['sarpanch_phone'] and not r['lookup_error'] for r in contacts)
    for district in ['ANGUL','DHENKANAL']:
        rows=[r for r in contacts if r['district']==district]
        assert len(rows)=={'ANGUL':26,'DHENKANAL':20}[district]
        blocks=defaultdict(list)
        for row in rows:blocks[row['block']].append(row)
        print(make_docx(district,blocks,rows))
        print(make_pdf(district,blocks,rows))
    print('Verified all 46 GP IDs, names and direct phone numbers in both document formats.')


if __name__=='__main__':main()

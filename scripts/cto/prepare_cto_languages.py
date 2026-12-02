"""Prepare Hindi/Odia label tasks and a review copy without contacting services."""
from project_paths import FORM_ARCHIVE, TRANSLATIONS, WORK, ensure_directories
from pathlib import Path
from collections import Counter
import hashlib
import json
import re

from zipfile import ZipFile
from openpyxl.utils import get_column_letter, column_index_from_string
from update_cto_locations import read_book, LOCATION_LISTS


def prepare():
    ensure_directories()

    source = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_grouped_spaced.xlsx'
    book = read_book(source)
    tasks = []
    for sheet in ('choices', 'survey'):
        for number, row in book[sheet]['rows'][1:]:
            if not row.get('A'):
                continue
            if sheet == 'survey' and not row.get('D'):
                continue
            kind = 'place' if sheet == 'choices' and row['A'] in LOCATION_LISTS and row.get('B') != '-997' else 'label'
            tasks.append({'sheet': sheet, 'row': number, 'name': row.get('B', ''),
                          'list_name': row.get('A', ''), 'kind': kind,
                          'english': row.get('C', ''), 'hindi': row.get('D', ''),
                          'hindi_needed': sheet == 'choices' and not bool(re.search('[\u0900-\u097f]', row.get('D', ''))),
                          'source_key': hashlib.sha256((kind + '\0' + row.get('C', '')).encode()).hexdigest()})
    (TRANSLATIONS / 'CTO_language_tasks.json').write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding='utf-8')
    edits = {}
    def shift_ref(match):
        col = column_index_from_string(match[2])
        return match[1] + get_column_letter(col + (col >= 5)) + match[3] + match[4]
    ref_pattern = re.compile(r'(?<![A-Za-z0-9_])(\$?)([A-Z]{1,3})(\$?)([0-9]+)(?![A-Za-z0-9_])')
    for sheet in ('choices', 'survey'):
        with ZipFile(source) as z:
            xml = z.read(book[sheet]['member']).decode('utf-8')
        xml = re.sub(r'\b(r|sqref|ref|activeCell|topLeftCell)="([^"]*)"',
                     lambda m: m[1] + '="' + ref_pattern.sub(shift_ref, m[2]) + '"', xml)
        xml = re.sub(r'(<(?:f|formula)>)(.*?)(</(?:f|formula)>)',
                     lambda m: m[1] + ref_pattern.sub(shift_ref, m[2]) + m[3], xml, flags=re.S)
        def shift_col(match):
            text = match.group()
            return re.sub(r'\b(min|max)="([0-9]+)"',
                          lambda m: m[1] + '="' + str(int(m[2]) + (int(m[2]) >= 5)) + '"', text)
        xml = re.sub(r'<col\b[^>]*/>', shift_col, xml)
        xml = xml.replace('</cols>', '<col min="5" max="5" width="55" customWidth="1"/></cols>')
        xml = re.sub(r'<cols>(.*?)</cols>', lambda m: '<cols>' + ''.join(sorted(
            re.findall(r'<col\b[^>]*/>', m[1]), key=lambda c: int(re.search(r'\bmin="([0-9]+)"', c)[1]))) + '</cols>', xml, flags=re.S)
        eligible = {t['row'] for t in tasks if t['sheet'] == sheet}
        def insert_label(match):
            raw = match.group()
            number = int(re.search(r'\br="([0-9]+)"', raw)[1])
            if number not in eligible and number != 1:
                return raw
            next_cell = re.search(r'<c\b[^>]*\br="F' + str(number) + r'"', raw)
            offset = next_cell.start() if next_cell else raw.index('</row>')
            label = 'label:oriya' if number == 1 else ''
            prior = re.search(r'<c\b(?=[^>]*\br="D' + str(number) + r'")[^>]*>', raw)
            style = re.search(r'\bs="([0-9]+)"', prior.group())[1] if prior and re.search(r'\bs="([0-9]+)"', prior.group()) else '40'
            cell = f'<c r="E{number}" s="{style}" t="inlineStr"><is><t>{label}</t></is></c>'
            return raw[:offset] + cell + raw[offset:]
        xml = re.sub(r'<row\b[^>]*?(?:/>|>.*?</row>)', insert_label, xml, flags=re.S)
        edits[book[sheet]['member']] = xml.encode('utf-8')
    output = WORK / 'CTO_languages_prepared_NOT_TRANSLATED.xlsx'
    with ZipFile(source) as zin, ZipFile(output, 'w') as zout:
        for info in zin.infolist():
            zout.writestr(info, edits.get(info.filename, zin.read(info.filename)))
    checked = read_book(output)
    for name in ('choices', 'survey'):
        assert dict(checked[name]['rows'])[1]['E'] == 'label:oriya'
        after_rows = dict(checked[name]['rows'])
        for number, before in book[name]['rows']:
            after = after_rows[number]
            for col, value in before.items():
                idx = column_index_from_string(col)
                newcol = get_column_letter(idx + (idx >= 5))
                assert after.get(newcol, '') == value, (name, number, col)
    print('Prepared', output.name)
    print('Tasks:', dict(Counter((t['sheet'], t['kind']) for t in tasks)))
    print('Hindi labels needing completion:', sum(t['hindi_needed'] for t in tasks))


if __name__ == '__main__':
    prepare()

"""Update only the CTO location choices from the supplied LGD workbooks."""
from project_paths import LGD_INPUTS, FORM_SOURCE, FORM_ARCHIVE, CTO_REPORTS, ensure_directories
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import re
from collections import Counter, defaultdict
from xml.sax.saxutils import escape
import json
import hashlib

NS = {'s': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}


def read_book(path):
    sheets = {}
    with ZipFile(path) as z:
        strings = []
        if 'xl/sharedStrings.xml' in z.namelist():
            strings = [''.join(t.text or '' for t in si.findall('.//s:t', NS))
                       for si in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        rels = {r.attrib['Id']: r.attrib['Target'] for r in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for sh in ET.fromstring(z.read('xl/workbook.xml')).find('s:sheets', NS):
            target = rels[sh.attrib['{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id']]
            member = target.lstrip('/') if target.startswith('/') else 'xl/' + target
            tree = ET.fromstring(z.read(member))
            rows = []
            for row in tree.findall('s:sheetData/s:row', NS):
                cells = {}
                for cell in row.findall('s:c', NS):
                    col = re.match(r'[A-Z]+', cell.attrib['r'])[0]
                    v = cell.find('s:v', NS)
                    value = v.text or '' if v is not None else ''
                    if cell.attrib.get('t') == 's':
                        value = strings[int(value)]
                    elif cell.attrib.get('t') == 'inlineStr':
                        value = ''.join(t.text or '' for t in cell.findall('.//s:t', NS))
                    cells[col] = value
                rows.append((int(row.attrib['r']), cells))
            sheets[sh.attrib['name']] = {'member': member, 'tree': tree, 'rows': rows}
    return sheets


LOCATION_LISTS = ('state', 'district', 'block', 'gram_panchayat', 'village')
FILTERS = {
    'V53': 'filter=${state}',
    'V54': 'filter=${district}',
    'V55': 'selected(filter, ${block_id})',
    'V56': "(filter=${gp_id} and block_filter=${block_id}) or value='-997'",
}


def cell_pattern(address):
    return re.compile(r'<c\b(?=[^>]*\br="' + re.escape(address) + r'")[^>]*?(?:/>|>.*?</c>)', re.S)


def replace_cell(xml, address, value):
    pattern = cell_pattern(address)
    match = pattern.search(xml)
    if not match:
        number = re.search(r'[0-9]+$', address)[0]
        row = re.search(r'<row\b(?=[^>]*\br="' + number + r'")[^>]*>.*?</row>', xml, re.S)
        if not row:
            raise ValueError(f'Missing row for {address}')
        def column_index(letters):
            result = 0
            for c in letters:
                result = result * 26 + ord(c) - ord('A') + 1
            return result
        wanted = column_index(re.match(r'[A-Z]+', address)[0])
        offset = row.end() - len('</row>')
        for candidate in re.finditer(r'<c\b[^>]*\br="([A-Z]+)[0-9]+"', row.group()):
            if column_index(candidate[1]) > wanted:
                offset = row.start() + candidate.start()
                break
        empty = f'<c r="{address}" s="40"/>'
        xml = xml[:offset] + empty + xml[offset:]
        match = pattern.search(xml)
    opening = match.group(0).split('>')[0].rstrip('/')
    opening = re.sub(r'\s+t="[^"]*"', '', opening)
    new = opening + ' t="inlineStr"><is><t xml:space="preserve">' + escape(str(value)) + '</t></is></c>'
    return xml[:match.start()] + new + xml[match.end():]


def main():
    ensure_directories()

    original = FORM_SOURCE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO.xlsx'
    output = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_updated.xlsx'
    book = read_book(original)
    source_rows = []
    for filename in ('anugul.xlsx', 'dhenkanal.xlsx', 'kendujhar.xlsx'):
        rows = read_book(LGD_INPUTS / filename)['Sheet1']['rows'][1:]
        for row_number, row in rows:
            if not any(row.values()):
                continue
            assert all(row.get(c, '').strip() for c in 'BCDEFGHI'), (filename, row_number)
            for c in 'BDFH':
                assert re.fullmatch(r'[0-9]+', row[c]), (filename, row_number, c)
            source_rows.append({**row, 'source_file': filename, 'source_row': row_number})
    assert len(source_rows) == 5110
    districts, blocks, gps, villages = {}, {}, {}, {}
    gp_blocks = defaultdict(set)
    for row in source_rows:
        district, block, gp, village = (row[c] for c in 'BDFH')
        for mapping, key, value in [
            (districts, district, (row['C'],)),
            (blocks, block, (row['E'], district)),
            (gps, gp, (row['G'], district)),
            (villages, village, (row['I'], gp, block)),
        ]:
            assert key not in mapping or mapping[key] == value, (key, mapping.get(key), value)
            mapping[key] = value
        gp_blocks[gp].add(block)
    assert (len(districts), len(blocks), len(gps), len(villages)) == (3, 29, 730, 5110)

    def choice(list_name, value, label, parent='', block='', hindi=None):
        # Source workbooks contain English labels only; never retain Bihar Hindi names.
        return dict(zip('ABCDEFG', [list_name, value, label, label if hindi is None else hindi, '', parent, block]))

    choices = {'state': [choice('state', '21', 'Odisha', hindi='ओडिशा')]}
    choices['district'] = [choice('district', code, label[0], '21') for code, label in districts.items()]
    choices['block'] = [choice('block', code, label, district) for code, (label, district) in blocks.items()]
    choices['gram_panchayat'] = [choice('gram_panchayat', code, label, ' '.join(sorted(gp_blocks[code])))
                                  for code, (label, district) in gps.items()]
    choices['village'] = [choice('village', code, label, gp, block)
                          for code, (label, gp, block) in villages.items()]
    choices['village'].append(choice('village', '-997', 'Others', hindi='अन्य'))
    counts = {name: len(rows) for name, rows in choices.items()}

    with ZipFile(original) as z:
        original_choices = z.read(book['choices']['member']).decode('utf-8')
        original_survey = z.read(book['survey']['member']).decode('utf-8')
    row_pattern = re.compile(r'<row\b[^>]*>.*?</row>', re.S)
    old_choice_rows = {n: row for n, row in book['choices']['rows']}
    used = Counter()
    allowed_rows = set()

    def edit_row(match):
        raw = match.group(0)
        number = int(re.search(r'\br="([0-9]+)"', raw)[1])
        if number == 1:
            return replace_cell(raw, 'G1', 'block_filter')
        name = old_choice_rows[number].get('A', '')
        if name not in LOCATION_LISTS:
            return raw
        allowed_rows.add(number)
        values = choices[name][used[name]]
        used[name] += 1
        for col, value in values.items():
            raw = replace_cell(raw, f'{col}{number}', value)
        return raw

    edited_choices = row_pattern.sub(edit_row, original_choices)
    last_row = max(old_choice_rows)
    appended = []
    for name in LOCATION_LISTS:
        for values in choices[name][used[name]:]:
            last_row += 1
            cells = ''.join(f'<c r="{col}{last_row}" s="40" t="inlineStr"><is><t xml:space="preserve">{escape(str(value))}</t></is></c>'
                            for col, value in values.items())
            appended.append(f'<row r="{last_row}">{cells}</row>')
    edited_choices = edited_choices.replace('</sheetData>', ''.join(appended) + '</sheetData>')
    edited_choices, changed = re.subn(r'(<dimension\b[^>]*\bref="A1:[A-Z]+)[0-9]+("/>)',
                                    lambda m: m[1] + str(last_row) + m[2], edited_choices)
    assert changed in (0, 1)
    edited_survey = original_survey
    for address, expression in FILTERS.items():
        edited_survey = replace_cell(edited_survey, address, expression)

    # Preserve every package member other than the two narrowly edited worksheets.
    edits = {book['choices']['member']: edited_choices.encode('utf-8'),
             book['survey']['member']: edited_survey.encode('utf-8')}
    with ZipFile(original) as zin, ZipFile(output, 'w') as zout:
        for info in zin.infolist():
            zout.writestr(info, edits.get(info.filename, zin.read(info.filename)))

    # Check exact preservation of all non-location rows, including formulas/styles.
    before_rows = {int(re.search(r'\br="([0-9]+)"', m.group())[1]): m.group() for m in row_pattern.finditer(original_choices)}
    after_rows = {int(re.search(r'\br="([0-9]+)"', m.group())[1]): m.group() for m in row_pattern.finditer(edited_choices)}
    for number, raw in before_rows.items():
        if number not in allowed_rows and number != 1:
            assert after_rows[number] == raw, number
    reverted_survey = edited_survey
    for address in FILTERS:
        old = cell_pattern(address).search(original_survey).group()
        reverted_survey = cell_pattern(address).sub(lambda m: old, reverted_survey)
    assert reverted_survey == original_survey
    with ZipFile(original) as zin, ZipFile(output) as zout:
        assert zin.namelist() == zout.namelist()
        assert {n for n in zin.namelist() if zin.read(n) != zout.read(n)} == set(edits)

    updated = read_book(output)
    result = defaultdict(list)
    for number, row in updated['choices']['rows'][1:]:
        if row.get('A') in LOCATION_LISTS:
            result[row['A']].append(row)
    assert {name: len(rows) for name, rows in result.items()} == counts
    for name, rows in result.items():
        assert len({r['B'] for r in rows}) == len(rows), name
    by_value = {name: {r['B']: r for r in rows} for name, rows in result.items()}
    # Exhaustively simulate the cascade for every supplied village mapping.
    for source in source_rows:
        d, b, g, v = (source[c] for c in 'BDFH')
        assert by_value['district'][d]['F'] == '21'
        assert by_value['block'][b]['F'] == d
        assert b in by_value['gram_panchayat'][g]['F'].split()
        assert (by_value['village'][v]['F'], by_value['village'][v]['G']) == (g, b)
    actual_by_gp_block = defaultdict(set)
    for row in result['village']:
        if row['B'] != '-997':
            actual_by_gp_block[(row['F'], row['G'])].add(row['B'])
    for gp, parents in gp_blocks.items():
        for block in parents:
            expected = {s['H'] for s in source_rows if (s['F'], s['D']) == (gp, block)}
            assert actual_by_gp_block[(gp, block)] == expected
    assert len(result['village']) == len(villages) + 1
    assert by_value['village']['-997']['F'] == by_value['village']['-997']['G'] == ''

    # Ensure the updated CTO is still readable by a standard Excel library.
    from openpyxl import load_workbook
    import pandas as pd
    check = load_workbook(output, read_only=True, data_only=False)
    assert check.sheetnames == list(book)
    for address, expression in FILTERS.items():
        assert check['survey'][address].value == expression
    check.close()

    multi = [{'gp_code': g, 'gp_name': gps[g][0], 'district': districts[gps[g][1]][0],
              'block_codes': ' '.join(sorted(parents)),
              'block_names': '; '.join(blocks[b][0] for b in sorted(parents)),
              'resolution': 'Source mappings preserved; villages filtered by both GP and block'}
             for g, parents in gp_blocks.items() if len(parents) > 1]
    report = CTO_REPORTS / 'CTO_LGD_validation.xlsx'
    with pd.ExcelWriter(report, engine='openpyxl') as writer:
        pd.DataFrame([{'choice_list': name, 'old_count': used[name], 'new_count': counts[name]} for name in LOCATION_LISTS]).to_excel(writer, sheet_name='Choice_counts', index=False)
        pd.DataFrame(multi).to_excel(writer, sheet_name='Multi_block_GPs', index=False)
        pd.DataFrame([{'source_file': r['source_file'], 'source_row': r['source_row'],
                       **dict(zip(['district_code', 'district', 'block_code', 'block', 'gp_code', 'gp', 'village_code', 'village'], [r[c] for c in 'BCDEFGHI']))}
                      for r in source_rows]).to_excel(writer, sheet_name='Source_hierarchy', index=False)
        pd.DataFrame([{'survey_cell': k, 'choice_filter': v} for k, v in FILTERS.items()]).to_excel(writer, sheet_name='Filters', index=False)
    summary = {
        'output': output.name, 'choice_counts': counts,
        'non_location_choices_preserved': sum(bool(r.get('A')) and r.get('A') not in LOCATION_LISTS for _, r in book['choices']['rows'][1:]),
        'original_sha256': hashlib.sha256(original.read_bytes()).hexdigest(),
        'output_sha256': hashlib.sha256(output.read_bytes()).hexdigest(),
        'source_village_paths_checked': len(source_rows), 'multi_block_GPs': multi,
        'survey_cells_changed': FILTERS,
        'other_zip_members_byte_identical': True,
        'notes': [
            'All source districts/blocks/GPs/villages included, not restricted to the asset-audit sample.',
            'English LGD names copied into label:hindi where source Hindi names were unavailable; no invented translations.',
            'District Anugola retains the source spelling from anugul.xlsx.',
            'One universal Others choice, value -997, preserves the existing village_id_others relevance.',
            'GP filter contains a space-separated set of parent block codes; selected() tests membership.',
            'Other survey content, settings, labels, calculations, and nawada_pilot_sample preload references are unchanged.',
            'Local structural/hierarchy verification completed; no SurveyCTO server upload or compilation performed.',
        ],
        'references': [
            'https://docs.surveycto.com/02-designing-forms/03-advanced-topics/02.cascading-selects.html',
            'https://www.surveycto.com/kb/how-to-create-a-choice-filter/',
            'https://dilrmp.gov.in/dilrmpold/dashboard/state-list-dashboard',
        ],
    }
    (CTO_REPORTS / 'CTO_LGD_validation.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

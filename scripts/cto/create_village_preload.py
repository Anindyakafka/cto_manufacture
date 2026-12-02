"""Move final-form village options into a multilingual SurveyCTO CSV attachment."""
from project_paths import FORM_ARCHIVE, FORM_CURRENT, VILLAGE_DATA, CTO_REPORTS, ensure_directories
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook
from update_cto_locations import read_book, replace_cell, cell_pattern

SOURCE = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_Hindi_Oriya.xlsx'
OUT = FORM_CURRENT
SEARCH = "search('odisha_villages', 'matches', 'gp_code', ${gp_id}, 'block_code', ${block_id})"
VERSION = '2612020001'


def main():
    ensure_directories()
    OUT.mkdir(exist_ok=True)
    book = read_book(SOURCE)
    choice_rows = book['choices']['rows']
    villages = [(n, r) for n, r in choice_rows if r.get('A') == 'village' and r.get('B') != '-997']
    others = [(n, r) for n, r in choice_rows if r.get('A') == 'village' and r.get('B') == '-997']
    assert len(villages) == 5110 and len(others) == 1
    assert len({r['B'] for n, r in villages}) == len(villages)
    block_lookup = {r['B']: r for n, r in choice_rows if r.get('A') == 'block'}
    gp_lookup = {r['B']: r for n, r in choice_rows if r.get('A') == 'gram_panchayat'}
    district_lookup = {r['B']: r for n, r in choice_rows if r.get('A') == 'district'}
    data = []
    for ordinal, (number, row) in enumerate(villages, 1):
        gp, block = row['G'], row['H']
        district = block_lookup[block]['G']
        assert block in gp_lookup[gp]['G'].split()
        assert all(row.get(c) for c in 'BCDEGH')
        data.append({
            'village_code': row['B'], 'village_name': row['C'],
            'village_name_hindi': row['D'], 'village_name_oriya': row['E'],
            'gp_code': gp, 'block_code': block, 'district_code': district,
            'gp_name': gp_lookup[gp]['C'], 'block_name': block_lookup[block]['C'],
            'district_name': district_lookup[district]['C'], 'sortby': str(ordinal),
        })
    csv_path = OUT / 'odisha_villages.csv'
    with csv_path.open('w', newline='', encoding='utf-8') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    frame = pd.DataFrame(data)
    frame.to_excel(VILLAGE_DATA / 'odisha_villages.xlsx', sheet_name='villages', index=False)
    with csv_path.open(newline='', encoding='utf-8') as handle:
        assert list(csv.DictReader(handle)) == data

    with ZipFile(SOURCE) as archive:
        originals = {name: archive.read(book[name]['member']).decode('utf-8') for name in ('survey', 'choices', 'settings')}
    first = villages[0][0]
    assert first == 1401 and others[0][0] == 6511
    survey = replace_cell(originals['survey'], 'I56', SEARCH)
    survey = replace_cell(survey, 'W56', '')
    settings = replace_cell(originals['settings'], 'C2', VERSION)

    row_pattern = re.compile(r'<row\b[^>]*?(?:/>|>.*?</row>)', re.S)
    raw_rows = {int(re.search(r'\br="([0-9]+)"', m[0])[1]): m[0] for m in row_pattern.finditer(originals['choices'])}
    dynamic = raw_rows[first]
    values = {'A': 'village', 'B': 'village_code', 'C': 'village_name',
              'D': 'village_name_hindi', 'E': 'village_name_oriya', 'F': '', 'G': '', 'H': ''}
    for col, value in values.items():
        dynamic = replace_cell(dynamic, f'{col}{first}', value)
    static = re.sub(r'(<row\b[^>]*\br=")[0-9]+', lambda m: m[1]+str(first+1), raw_rows[others[0][0]], count=1)
    static = re.sub(r'(<c\b[^>]*\br="[A-Z]+)[0-9]+', lambda m: m[1]+str(first+1), static)
    # The village list is the final group, so no unrelated choice rows need moving.
    assert all(not any(r.values()) for n, r in choice_rows if n > others[0][0])
    village_numbers = {n for n, r in choice_rows if r.get('A') == 'village'}
    def edit_row(match):
        number = int(re.search(r'\br="([0-9]+)"', match[0])[1])
        if number == first:
            return dynamic + static + f'<row r="{first+2}"/>'
        if number in village_numbers or number > others[0][0]:
            return ''
        return match[0]
    choices = row_pattern.sub(edit_row, originals['choices'])
    edits = {book['survey']['member']: survey.encode('utf-8'),
             book['choices']['member']: choices.encode('utf-8'),
             book['settings']['member']: settings.encode('utf-8')}
    form = FORM_ARCHIVE / 'Odisha_CTO_village_preload.xlsx'
    with ZipFile(SOURCE) as zin, ZipFile(form, 'w') as zout:
        for info in zin.infolist():
            zout.writestr(info, edits.get(info.filename, zin.read(info.filename)))

    # Verify exact, limited edits to the existing survey and settings cells.
    reverted = survey
    for address in ('I56', 'W56'):
        previous = cell_pattern(address).search(originals['survey'])[0]
        reverted = cell_pattern(address).sub(lambda m: previous, reverted)
    assert reverted == originals['survey']
    previous_version = cell_pattern('C2').search(originals['settings'])[0]
    assert cell_pattern('C2').sub(lambda m: previous_version, settings) == originals['settings']
    for number, raw in raw_rows.items():
        if number < first:
            assert raw in choices
    with ZipFile(SOURCE) as zin, ZipFile(form) as zout:
        assert zin.namelist() == zout.namelist()
        assert {n for n in zin.namelist() if zin.read(n) != zout.read(n)} == set(edits)
    updated = read_book(form)
    actual = [(n, r) for n, r in updated['choices']['rows'] if r.get('A') == 'village']
    assert len(actual) == 2
    assert actual[0][1]['B'] == 'village_code' and actual[1][1]['B'] == '-997'
    assert {k: actual[0][1].get(k, '') for k in values} == values
    assert {k: v for k, v in actual[1][1].items() if v} == {k: v for k, v in others[0][1].items() if v}
    old_other = [(n, r) for n, r in choice_rows if r.get('A') != 'village' and n < first]
    new_other = [(n, r) for n, r in updated['choices']['rows'] if r.get('A') != 'village' and n < first]
    assert old_other == new_other
    source_groups = defaultdict(set)
    csv_groups = defaultdict(set)
    for n, r in villages:
        source_groups[(r['G'], r['H'])].add(r['B'])
    for r in data:
        csv_groups[(r['gp_code'], r['block_code'])].add(r['village_code'])
    assert source_groups == csv_groups
    for n, r in villages:
        new = data[n-first]
        assert [new[k] for k in ('village_code','village_name','village_name_hindi','village_name_oriya','gp_code','block_code')] == [r[k] for k in ('B','C','D','E','G','H')]
    checked = load_workbook(form, read_only=True, data_only=False)
    assert checked['survey']['I56'].value == SEARCH and checked['survey']['W56'].value == ''
    assert checked['survey']['A56'].value == 'select_one village'
    assert checked['survey']['B56'].value == 'village_id'
    checked.close()

    counts = frame.groupby(['district_code','district_name']).agg(villages=('village_code','size'), blocks=('block_code','nunique'), gps=('gp_code','nunique')).reset_index()
    old_version = dict(book['settings']['rows'])[2]['C']
    changes = [
        {'sheet':'survey','cell':'I56','column':'appearance','old':dict(book['survey']['rows'])[56].get('I',''),'new':SEARCH},
        {'sheet':'survey','cell':'W56','column':'choice_filter','old':dict(book['survey']['rows'])[56]['W'],'new':'CLEAR / leave empty'},
        {'sheet':'settings','cell':'C2','column':'version','old':old_version,'new':VERSION},
        {'sheet':'choices','cell':'1401:6511','column':'village group','old':'5110 village rows plus Others','new':'Two rows at 1401 and 1402; blank row 1403'},
    ]
    checks = {
        'source_form': SOURCE.name, 'output_form': form.name,
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'data_rows': len(data), 'unique_village_codes': len(set(frame.village_code)),
        'districts': len(district_lookup), 'blocks': len(block_lookup), 'gps': len(gp_lookup),
        'gp_block_combinations_checked': len(csv_groups),
        'old_static_village_options': 5111, 'new_village_choice_rows': 2,
        'other_survey_cells_unchanged': True, 'non_village_choices_unchanged': True,
        'language_labels_and_village_codes_preserved': True,
        'source_form_preserved': True, 'server_upload_or_compilation': 'Not performed',
    }
    (CTO_REPORTS / 'village_preload_validation.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding='utf-8')
    with pd.ExcelWriter(CTO_REPORTS / 'preload_changes_and_checks.xlsx', engine='openpyxl') as writer:
        pd.DataFrame(changes).to_excel(writer, sheet_name='Exact_changes', index=False)
        pd.DataFrame([{'list_name':'village','value':'village_code','label':'village_name','label:hindi':'village_name_hindi','label:oriya':'village_name_oriya','image':'','filter':'','block_filter':''},
                      {'list_name':'village','value':'-997','label':others[0][1]['C'],'label:hindi':others[0][1]['D'],'label:oriya':others[0][1]['E'],'image':'','filter':'','block_filter':''}]).to_excel(writer, sheet_name='Replacement_choices', index=False)
        counts.to_excel(writer, sheet_name='District_counts', index=False)
        pd.DataFrame(list(checks.items()), columns=['check','result']).to_excel(writer, sheet_name='Checks', index=False)
    instructions = f'''Use Odisha_CTO_village_preload.xlsx with odisha_villages.csv.
These are based on {SOURCE.name}; your source workbook is preserved.

1. The attached CSV contains 5,110 villages, with the existing English, Hindi,
   and Oriya labels, village codes, GP codes, block codes, and district codes.
   odisha_villages.xlsx is an Excel copy for inspection. Upload the CSV as the
   form attachment; do not attach both copies as separate data sources.

2. In the survey sheet, find row 56 (name = village_id):
   A56 / type: keep select_one village
   B56 / name: keep village_id
   I56 / appearance: enter exactly:
   {SEARCH}
   W56 / choice_filter: delete the existing expression and leave this cell empty.
   All labels, relevance (M56), and required (O56) remain as before.

3. In the choices sheet, replace the entire village group (original rows
   1401:6511) with only the following two rows, then one empty row.
   The replacement occupies rows 1401 and 1402; row 1403 is empty.

   Cell/column                 Row 1401                 Row 1402
   A / list_name              village                  village
   B / value                  village_code             -997
   C / label                  village_name             {others[0][1]['C']}
   D / label:hindi            village_name_hindi       {others[0][1]['D']}
   E / label:oriya            village_name_oriya       {others[0][1]['E']}
   F / image                  empty                    empty
   G / filter                 empty                    empty
   H / block_filter           empty                    empty

   Row 1401 contains CSV COLUMN NAMES, not literal village names.
   Row 1402 is a normal, static numeric choice so Others remains available.
   Keep every other choice group, including state/district/block/GP, unchanged.

4. In settings, C2 / version changes from {old_version} to {VERSION}.
   The form ID and title are unchanged. If your server has a newer version
   already, use a version higher than that version instead.

5. In SurveyCTO's Design tab, upload the updated form to your existing form.
   At its attachment/support-file step attach odisha_villages.csv. Keep all
   other existing attachments, including any sample/prefill data the form uses.
   Attaching this CSV does not replace the existing nawada_pilot_sample source.
   The name odisha_villages in I56 must match odisha_villages.csv exactly.

   Alternative: create a server dataset with ID odisha_villages, upload this CSV
   as its data, and ATTACH that dataset to the form. The search expression is
   the same. Use either this method or the direct file attachment, not both.

6. Test the uploaded draft before deployment: choose a district, block and GP;
   check that only that GP/block's villages appear; switch between English,
   Hindi and Oriya; select Others and check the Please specify question.
   Include one of the shared-code GPs (115586, 119428, 119503) in the test.
   Download/update the form and its attachments on collection devices.

How the filter works: 'matches' selects rows with gp_code equal to gp_id.
The final two search arguments restrict those rows to block_code = block_id.
This matches the previous GP-and-block village choice_filter. The choice_filter
cell itself must be empty because search() performs the data filtering.
The selected village_id remains the original LGD village code; Others stays -997.

No household information is being filled automatically by this change. This
moves the dropdown's choice list into attached data. No new pulldata() fields
are needed for the requested village dropdown migration.

Validation completed locally: all 5,110 records, multilingual labels and codes
preserved; all {len(csv_groups)} GP/block sets match the original choices; all non-village
choices and other survey cells preserved. Server compilation was not run.
Keep the CSV as a code-to-label crosswalk for analysis/exported data.

Official SurveyCTO references:
https://docs.surveycto.com/02-designing-forms/03-advanced-topics/04.search-and-select.html
https://docs.surveycto.com/02-designing-forms/03-advanced-topics/03.preloading.html
https://www.surveycto.com/kb/how-to-create-a-choice-filter/
'''
    (CTO_REPORTS / 'preload_build_notes.txt').write_text(instructions, encoding='utf-8')
    print(json.dumps(checks, indent=2))
    print(counts.to_string(index=False))


if __name__ == '__main__':
    main()

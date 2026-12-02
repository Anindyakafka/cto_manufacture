"""Group CTO choice lists without changing choice data or other worksheets."""
from project_paths import FORM_ARCHIVE, ensure_directories
from collections import OrderedDict, Counter
from pathlib import Path
import argparse
import re
from zipfile import ZipFile

from openpyxl import load_workbook
from update_cto_locations import read_book, NS, LOCATION_LISTS


def main():
    ensure_directories()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--space-groups', action='store_true', help='Add one empty row after each existing group')
    args = parser.parse_args()

    source = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_updated.xlsx'
    output = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_grouped.xlsx'
    if args.space_groups:
        source = output
        output = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_grouped_spaced.xlsx'
    book = read_book(source)
    choices = book['choices']
    with ZipFile(source) as archive:
        xml = archive.read(choices['member']).decode('utf-8')
    row_pattern = re.compile(r'<row\b[^>]*>.*?</row>', re.S)
    raw_rows = {int(re.search(r'\br="([0-9]+)"', match.group())[1]): match.group()
                for match in row_pattern.finditer(xml)}
    groups = OrderedDict()
    for number, values in choices['rows'][1:]:
        name = values.get('A', '')
        if not name:
            assert not any(values.values()), f'Unclassified data in row {number}'
            continue
        groups.setdefault(name, []).append(number)
    ordered_names = [name for name in groups if name not in LOCATION_LISTS] + list(LOCATION_LISTS)
    old_order = [n for name in ordered_names for n in groups[name]]
    assert len(old_order) == len(set(old_order))
    row_map = {}
    blank_after = {}
    next_row = 2
    for name in ordered_names:
        for old in groups[name]:
            row_map[old] = next_row
            next_row += 1
        if args.space_groups:
            blank_after[groups[name][-1]] = next_row
            next_row += 1
    rewritten = [raw_rows[1]]
    formula_count = 0
    for old in old_order:
        new = row_map[old]
        raw = raw_rows[old]
        raw = re.sub(r'(<row\b[^>]*\br=")[0-9]+', lambda m: m[1] + str(new), raw, count=1)
        raw = re.sub(r'(<c\b[^>]*\br="[A-Z]+)[0-9]+', lambda m: m[1] + str(new), raw)

        def translate_formula(match):
            nonlocal formula_count
            formula_count += 1
            formula = match[1]
            references = re.findall(r'GOOGLETRANSLATE\(([A-Z]+)([0-9]+),', formula)
            # All current choice formulas translate a label on the same row.
            # Handle embedded Google Sheets formulas as well as cached values.
            assert len(references) == 1 and int(references[0][1]) == old, (old, formula)
            formula = re.sub(r'(GOOGLETRANSLATE\([A-Z]+)[0-9]+(,)',
                             lambda m: m[1] + str(new) + m[2], formula)
            return '<f>' + formula + '</f>'

        raw = re.sub(r'<f>(.*?)</f>', translate_formula, raw, flags=re.S)
        rewritten.append(raw)
        if old in blank_after:
            rewritten.append(f'<row r="{blank_after[old]}"/>')
    grouped_xml = re.sub(r'(?<=<sheetData>).*?(?=</sheetData>)',
                         lambda m: ''.join(rewritten), xml, flags=re.S)
    with ZipFile(source) as zin, ZipFile(output, 'w') as zout:
        for info in zin.infolist():
            content = grouped_xml.encode('utf-8') if info.filename == choices['member'] else zin.read(info.filename)
            zout.writestr(info, content)

    result = read_book(output)
    before = dict(choices['rows'])
    after = dict(result['choices']['rows'])
    assert before[1] == after[1]
    for old, new in row_map.items():
        assert before[old] == after[new], (old, new)
    names = [r['A'] for n, r in result['choices']['rows'][1:] if r.get('A')]
    if args.space_groups:
        blanks = {n for n, r in result['choices']['rows'][1:] if not any(r.values())}
        assert blanks == set(blank_after.values())
        assert len(blanks) == len(groups)
        for name in ordered_names:
            last = row_map[groups[name][-1]]
            assert not any(after[last + 1].values())
            if last + 2 in after:
                assert after[last + 2].get('A')
    runs = [name for i, name in enumerate(names) if i == 0 or name != names[i - 1]]
    assert runs == ordered_names
    assert runs[-5:] == list(LOCATION_LISTS)
    assert Counter(names) == Counter(before[n]['A'] for n in old_order)
    with ZipFile(source) as zin, ZipFile(output) as zout:
        assert zin.namelist() == zout.namelist()
        assert [n for n in zin.namelist() if zin.read(n) != zout.read(n)] == [choices['member']]
    # Independently check formula references using a standard Excel reader.
    workbook = load_workbook(output, read_only=True, data_only=False)
    checked = 0
    for row in workbook['choices'].iter_rows():
        for cell in row:
            if cell.data_type == 'f':
                refs = re.findall(r'GOOGLETRANSLATE\(([A-Z]+)([0-9]+),', cell.value)
                assert len(refs) == 1 and int(refs[0][1]) == cell.row
                checked += 1
    assert checked == formula_count
    workbook.close()
    print(f'Created: {output}')
    print(f'Grouped {len(names)} choices into {len(groups)} contiguous lists.')
    print(f'Updated and checked {checked} translation formula row references.')
    print('All choice values, labels, filter values, and non-choices workbook members preserved.')
    print('Final lists:', ', '.join(runs[-5:]))
    if args.space_groups:
        print(f'Exactly one empty row after each of the {len(groups)} groups verified.')


if __name__ == '__main__':
    main()

"""Insert generated labels and verify the location hierarchy and workbook scope."""
from project_paths import FORM_ARCHIVE, TRANSLATIONS, CTO_REPORTS, WORK, ensure_directories
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import json
import re
import unicodedata
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, column_index_from_string
import pandas as pd
from update_cto_locations import read_book, replace_cell, LOCATION_LISTS
from translate_cto_languages import STRUCTURE



def number_tokens(text):
    text = re.sub(r'\$\{[^}]+\}|<[^>]+>', '', text)
    text = ''.join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)
    return re.findall(r'\d+(?:[,.]\d+)*', text)


def normalize_name(text, language):
    # Input Tools sometimes starts a new line with a dependent vowel sign.
    # Use the corresponding independent vowel at a word boundary.
    maps = {
        'hi': dict(zip('ािीुूृॄॅेैॉोौंँ', ['आ', 'इ', 'ई', 'उ', 'ऊ', 'ऋ', 'ॠ', 'ऍ', 'ए', 'ऐ', 'ऑ', 'ओ', 'औ', 'अं', 'अँ'])),
        'or': dict(zip('ାିୀୁୂୃୄେୈୋୌଂଁ', ['ଆ', 'ଇ', 'ଈ', 'ଉ', 'ଊ', 'ଋ', 'ୠ', 'ଏ', 'ଐ', 'ଓ', 'ଔ', 'ଅଂ', 'ଅଁ'])),
    }
    mapping = maps[language]
    script = '\u0900-\u097f' if language == 'hi' else '\u0b00-\u0b7f'
    pattern = re.compile('(?<![' + script + '])([' + ''.join(mapping) + '])')
    return pattern.sub(lambda m: mapping[m[1]], text)


def main():
    ensure_directories()
    source = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_LGD_grouped_spaced.xlsx'
    prepared = WORK / 'CTO_languages_prepared_NOT_TRANSLATED.xlsx'
    output = FORM_ARCHIVE / 'Odisha_BR_Citizen_Pilot_Baseline_v3_codedCTO_Hindi_Oriya.xlsx'
    labels = json.loads((TRANSLATIONS / 'CTO_translated_labels.json').read_text(encoding='utf-8'))
    tasks = json.loads((TRANSLATIONS / 'CTO_language_tasks.json').read_text(encoding='utf-8'))
    assert len(labels) == len(tasks) == 6769, 'Missing label translations'
    assert len({(t['sheet'], t['row']) for t in labels}) == len(labels)
    original = read_book(source)
    prep = read_book(prepared)
    corrections = []
    quality_flags = []
    for label in labels:
        if label['kind'] == 'place':
            for key, language in [('new_hindi', 'hi'), ('odia', 'or')]:
                before = label[key]
                label[key] = normalize_name(before, language)
                if before != label[key]:
                    corrections.append({'sheet': label['sheet'], 'row': label['row'], 'english': label['english'],
                                        'language': language, 'before': before, 'after': label[key]})
        else:
            text = label['hindi'] or label['english']
            assert STRUCTURE.findall(text) == STRUCTURE.findall(label['odia']), (label['sheet'], label['row'])
            assert number_tokens(text) == number_tokens(label['odia']), ('Numbers changed', label['sheet'], label['row'])
        for key, script in [('new_hindi', r'[\u0900-\u097f]'), ('odia', r'[\u0b00-\u0b7f]')]:
            assert label[key].strip(), (label['row'], key)
            if not re.search(script, label[key]):
                quality_flags.append({'sheet': label['sheet'], 'row': label['row'], 'english': label['english'],
                                      'column': key, 'text': label[key], 'flag': 'No target-script letters; review acronyms/numbers'})
            if label['kind'] == 'place' and label[key] and unicodedata.category(label[key][0]).startswith('M'):
                quality_flags.append({'sheet': label['sheet'], 'row': label['row'], 'english': label['english'],
                                      'column': key, 'text': label[key], 'flag': 'Leading combining mark; linguistic review needed'})
        assert re.findall(r'\$\{[^}]+\}', label['english']) == re.findall(r'\$\{[^}]+\}', label['odia']), (label['sheet'], label['row'])

    edits = {}
    for name in ('choices', 'survey'):
        with ZipFile(prepared) as z:
            xml = z.read(prep[name]['member']).decode('utf-8')
        selected = {t['row']: t for t in labels if t['sheet'] == name}
        def replace_row(match):
            raw = match.group()
            number = int(re.search(r'\br="([0-9]+)"', raw)[1])
            label = selected.get(number)
            if not label:
                return raw
            if label['kind'] == 'place':
                raw = replace_cell(raw, 'D' + str(number), label['new_hindi'])
            return replace_cell(raw, 'E' + str(number), label['odia'])
        xml = re.sub(r'<row\b[^>]*?(?:/>|>.*?</row>)', replace_row, xml, flags=re.S)
        edits[prep[name]['member']] = xml.encode('utf-8')
    with ZipFile(prepared) as zin, ZipFile(output, 'w') as zout:
        for info in zin.infolist():
            zout.writestr(info, edits.get(info.filename, zin.read(info.filename)))
    result = read_book(output)
    by_label = {(t['sheet'], t['row']): t for t in labels}
    for name in ('choices', 'survey'):
        actual = dict(result[name]['rows'])
        assert actual[1]['D'] == 'label:hindi' and actual[1]['E'] == 'label:oriya'
        for number, old in original[name]['rows']:
            new = actual[number]
            label = by_label.get((name, number))
            for col, value in old.items():
                idx = column_index_from_string(col)
                shifted = get_column_letter(idx + (idx >= 5))
                expected = label['new_hindi'] if col == 'D' and label and label['kind'] == 'place' else value
                assert new.get(shifted, '') == expected, (name, number, col)
            assert new.get('E', '') == ('label:oriya' if number == 1 else label['odia'] if label else ''), (name, number)
        assert len(original[name]['rows']) == len(result[name]['rows'])
    with ZipFile(source) as zin, ZipFile(output) as zout:
        assert zin.namelist() == zout.namelist()
        assert {n for n in zin.namelist() if zin.read(n) != zout.read(n)} == set(edits)
    rows = dict(result['survey']['rows'])
    assert rows[53]['W'] == 'filter=${state}'
    assert rows[54]['W'] == 'filter=${district}'
    assert rows[55]['W'] == 'selected(filter, ${block_id})'
    assert rows[56]['W'] == "(filter=${gp_id} and block_filter=${block_id}) or value='-997'"
    expected_choices = {n: r for n, r in original['choices']['rows']}
    for n, row in result['choices']['rows']:
        if n == 1:
            continue
        assert row.get('G', '') == expected_choices[n].get('F', '')
        assert row.get('H', '') == expected_choices[n].get('G', '')
    workbook = load_workbook(output, read_only=True, data_only=True)
    assert workbook['choices']['E1'].value == workbook['survey']['E1'].value == 'label:oriya'
    workbook.close()
    report_rows = [{'sheet': t['sheet'], 'row': t['row'], 'name_or_code': t['name'], 'list_name': t['list_name'],
                    'english': t['english'], 'hindi': t['new_hindi'], 'odia': t['odia'],
                    'method': 'Hindi-to-Odia script transliteration of proper name' if t.get('proper_name_transliteration') else 'Google Input Tools transliteration with local checks' if t['kind'] == 'place' else 'Google Translate with local text corrections',
                    'review_status': 'Machine-generated; linguistic review recommended'} for t in labels]
    summary = [
        {'check': 'Choice labels with Odia', 'result': sum(t['sheet'] == 'choices' for t in labels)},
        {'check': 'Survey labels with Odia', 'result': sum(t['sheet'] == 'survey' for t in labels)},
        {'check': 'Place labels with Hindi/Odia transliterations', 'result': sum(t['kind'] == 'place' for t in labels)},
        {'check': 'Variable references and markup preserved', 'result': 'PASS'},
        {'check': 'Numbers in existing Hindi labels preserved in Odia labels', 'result': 'PASS'},
        {'check': 'All existing choice codes/filters preserved', 'result': 'PASS'},
        {'check': 'Blank rows and group order preserved', 'result': 'PASS'},
        {'check': 'Original Hindi survey labels preserved', 'result': 'PASS'},
        {'check': 'Other workbook package members byte-identical', 'result': 'PASS'},
        {'check': 'SurveyCTO server compilation', 'result': 'Not run'},
    ]
    with pd.ExcelWriter(CTO_REPORTS / 'CTO_translation_review.xlsx', engine='openpyxl') as writer:
        pd.DataFrame(summary).to_excel(writer, sheet_name='Checks', index=False)
        pd.DataFrame(report_rows).to_excel(writer, sheet_name='All_labels', index=False)
        pd.DataFrame(quality_flags).to_excel(writer, sheet_name='Review_flags', index=False)
        pd.DataFrame(corrections).to_excel(writer, sheet_name='Vowel_normalization', index=False)
    print('Created:', output)
    print('Translated labels:', Counter(t['sheet'] for t in labels))
    print('Review flags:', len(quality_flags), 'Vowel normalizations:', len(corrections))
    print('All structure, scope and reference checks passed.')


if __name__ == '__main__':
    main()

"""Include Village Leaders in the preloaded village question."""
from pathlib import Path
from zipfile import ZipFile
import json
from project_paths import FORM_ARCHIVE, FORM_CURRENT, CTO_REPORTS, ensure_directories
from update_cto_locations import read_book, replace_cell, cell_pattern


def main():
    ensure_directories()
    source = FORM_ARCHIVE / 'Odisha_CTO_village_preload.xlsx'
    output = FORM_CURRENT / 'Odisha_CTO_village_preload_all_respondents.xlsx'
    book = read_book(source)
    version = str(int(dict(book['settings']['rows'])[2]['C']) + 1)
    relevance = "${block_id} != '' and ${gp_id} != ''"
    with ZipFile(source) as zin:
        originals = {name: zin.read(book[name]['member']).decode('utf-8') for name in ('survey', 'settings')}
        edits = {
            book['survey']['member']: replace_cell(originals['survey'], 'M56', relevance).encode('utf-8'),
            book['settings']['member']: replace_cell(originals['settings'], 'C2', version).encode('utf-8'),
        }
        with ZipFile(output, 'w') as zout:
            for info in zin.infolist():
                zout.writestr(info, edits.get(info.filename, zin.read(info.filename)))
    with ZipFile(source) as before, ZipFile(output) as after:
        assert before.namelist() == after.namelist()
        assert {n for n in before.namelist() if before.read(n) != after.read(n)} == set(edits)
        for name, address in [('survey', 'M56'), ('settings', 'C2')]:
            current = after.read(book[name]['member']).decode('utf-8')
            old_cell = cell_pattern(address).search(originals[name])[0]
            assert cell_pattern(address).sub(lambda m: old_cell, current) == originals[name]
    updated = read_book(output)
    assert dict(updated['survey']['rows'])[56]['M'] == relevance
    assert dict(updated['settings']['rows'])[2]['C'] == version
    report = {'form': output.name, 'survey!M56': relevance, 'settings!C2': version,
              'verified': 'Only survey!M56 and settings!C2 changed from the archived preload form',
              'server_compilation': 'Not performed'}
    (CTO_REPORTS / 'current_form_validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(output)


if __name__ == '__main__':
    main()

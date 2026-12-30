"""Build a review copy and exact change register for the asset audit form."""
from pathlib import Path
import csv
import re
import json
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'BR_Odisha_pilot_asset_audit.xlsx'
CSV = ROOT / 'data/processed/assets/odisha_assets_prefill.csv'
OUT = ROOT / 'reports/cto/asset_audit_prefill'


def pull(column):
    return f"pulldata('odisha_assets_prefill', '{column}', 'assetid_key', ${{asset_id}})"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(CSV.open(encoding='utf-8-sig', newline='')))
    book = openpyxl.load_workbook(SOURCE)
    survey = book['survey']
    changes = []

    def edit(cell, value, reason):
        old = survey[cell].value
        if old != value:
            changes.append(['Replace cell', cell, survey[f'C{survey[cell].row}'].value,
                            old, value, reason])
            survey[cell] = value

    mapping = {10: 'block', 11: 'gram_panchayat', 12: 'asset_code', 13: 'assetname',
               14: 'asset_class4', 15: 'category', 16: 'image_path1', 17: 'subcategory',
               18: 'fy', 19: 'photo_date', 24: 'latitude', 25: 'longitude'}
    for row, column in mapping.items():
        edit(f'P{row}', pull(column), f'Read CSV column {column}; use the unique assetid_key.')
        edit(f'D{row}', f'CALC: pull {column} from odisha_assets_prefill.csv',
             'Make the calculation description match the actual CSV source.')
    edit('I21', "regex(.,'^[0-9]{11}$') and "
         "pulldata('odisha_assets_prefill', 'assetid', 'assetid_key', .) != ''",
         'Require both an 11-digit ID and a record in the attached CSV.')
    edit('J21', 'Enter an 11-digit asset ID that exists in the attached asset list.',
         'Explain the format and lookup checks.')
    edit('K22', "${asset_id} != '' and ${asset_class} = ''",
         'Replace the undefined null reference with an explicit empty-string check.')
    edit('I23', "regex(.,'^[0-9]{11}$') and . = ${asset_id}",
         'Compare the current re-entered response with the first ID.')
    edit('J23', 'Re-enter the same 11-digit asset ID entered above.',
         'Explain both length and mismatch errors.')
    edit('D34', 'Asset work code category: ${asset_type}',
         'asset_code contains codes such as WC and DP, rather than descriptive asset names.')
    edit('E34', 'परिसंपत्ति कार्य श्रेणी का कोड: ${asset_type}', 'Match the English code label.')
    english = '''Asset information prefilled from the attached MIS/Bhuvan asset list. Do not edit.
Asset ID: ${asset_id}
District: ${preload_district}; Block: ${curr_block}; GP: ${curr_gp}
Coordinates: ${concat_coords}
Asset/work name or work code: ${asset_display_name}
Work code: ${preload_workcode}
Work category code: ${asset_type}
Asset class: ${asset_class}
Work category: ${workcategory}
Asset sub-category: ${asset_subcategory}
Financial year recorded in source: ${asset_year_constructed}
Photo date recorded in source: ${asset_year_uploaded}
Asset period: ${preload_period}
Asset role: ${preload_asset_role}; GP role: ${preload_gp_role}
Blank source fields mean not supplied in the CSV. A financial year or photo date does not establish the original construction year or completion status.
Please locate and physically verify this asset on the ground.'''
    hindi = '''संलग्न MIS/भुवन परिसंपत्ति सूची से जानकारी पहले से भरी गई है। इसमें बदलाव न करें।
परिसंपत्ति ID: ${asset_id}
जिला: ${preload_district}; ब्लॉक: ${curr_block}; ग्राम पंचायत: ${curr_gp}
निर्देशांक: ${concat_coords}
परिसंपत्ति/कार्य का नाम या कार्य कोड: ${asset_display_name}
कार्य कोड: ${preload_workcode}
कार्य श्रेणी का कोड: ${asset_type}
परिसंपत्ति वर्ग: ${asset_class}
कार्य श्रेणी: ${workcategory}
परिसंपत्ति उपश्रेणी: ${asset_subcategory}
स्रोत में दर्ज वित्तीय वर्ष: ${asset_year_constructed}
स्रोत में दर्ज फोटो की तारीख: ${asset_year_uploaded}
परिसंपत्ति अवधि: ${preload_period}
परिसंपत्ति की भूमिका: ${preload_asset_role}; ग्राम पंचायत की भूमिका: ${preload_gp_role}
खाली विवरण CSV में उपलब्ध नहीं हैं। वित्तीय वर्ष या फोटो की तारीख से मूल निर्माण वर्ष या कार्य पूरा होने की स्थिति की पुष्टि नहीं होती।
कृपया इस परिसंपत्ति को खोजें और मौके पर जाकर इसकी पुष्टि करें।'''
    edit('D36', english, 'Show identifying work code, distinct roles and accurate date labels; explain source blanks.')
    edit('E36', hindi, 'Update the Hindi label alongside English; field values remain source text.')
    edit('D41', 'Is the asset as depicted in the primary photo?\n'
         '<a href="${image_path1}" target="_blank">Open primary photo</a>\n'
         'Use the additional photo links on the preceding screens for context where available.',
         'Retain one primary comparison question; show supplemental links only when available.')
    edit('E41', 'क्या परिसंपत्ति मुख्य फोटो में दिखाई गई परिसंपत्ति जैसी है?\n'
         '<a href="${image_path1}" target="_blank">मुख्य फोटो खोलें</a>\n'
         'जहाँ उपलब्ध हों, संदर्भ के लिए पिछली स्क्रीन पर दिए गए अतिरिक्त फोटो लिंक देखें।',
         'Keep the Hindi photo prompt consistent.')
    edit('D70', 'Is this asset intended to store water? ${asset_display_name}',
         'Use the name fallback wherever the old asset name is displayed.')
    edit('E70', 'क्या इस परिसंपत्ति का उद्देश्य पानी जमा करना है? ${asset_display_name}',
         'Use the same identifying information in Hindi.')

    additions = []
    for name, col in [('photo_2_older', 'photo_2_older'),
                      ('photo_stage1_newer', 'photo_stage1_newer'),
                      ('photo_stage2_newer', 'photo_stage2_newer'),
                      ('preload_district', 'district'), ('preload_workcode', 'workcode'),
                      ('preload_workname', 'workname'), ('preload_period', 'period'),
                      ('preload_asset_role', 'asset_role'), ('preload_gp_role', 'gp_role')]:
        additions.append({'B': 'calculate', 'C': name, 'D': f'CALC: pull {col} from odisha_assets_prefill.csv',
                          'P': pull(col)})
    additions.append({'B': 'calculate', 'C': 'asset_display_name',
                      'D': 'CALC: display asset name, otherwise work name, otherwise work code',
                      'P': "if(${assetname} != '', ${assetname}, if(${preload_workname} != '', ${preload_workname}, ${preload_workcode}))"})
    notes = []
    for field, en, hi in [('photo_2_older', 'Additional photo (older asset)', 'अतिरिक्त फोटो (पुरानी परिसंपत्ति)'),
                          ('photo_stage1_newer', 'Stage 1 photo (newer asset)', 'चरण 1 का फोटो (नई परिसंपत्ति)'),
                          ('photo_stage2_newer', 'Stage 2 photo (newer asset)', 'चरण 2 का फोटो (नई परिसंपत्ति)')]:
        notes.append({'B': 'note', 'C': f'link_{field}',
                      'D': f'<a href="${{{field}}}" target="_blank">{en}</a>',
                      'E': f'<a href="${{{field}}}" target="_blank">{hi}</a>',
                      'K': f"${{asset_present_MIS}} = '1' and ${{{field}}} != ''"})

    # Insert from the bottom so the insertion points retain original coordinates.
    for original_row, additions_here in [(41, notes), (34, additions)]:
        survey.insert_rows(original_row, len(additions_here))
        for offset, values in enumerate(additions_here):
            for col, value in values.items():
                survey[f'{col}{original_row+offset}'] = value
            for cell in survey[original_row+offset]:
                cell.alignment = Alignment(wrap_text=True, vertical='top')
            changes.append(['Insert before original row', str(original_row), values['C'], '',
                            json.dumps(values, ensure_ascii=False),
                            'Unlisted cells are blank; preserve the listed order.'])

    proposed = OUT / 'BR_Odisha_pilot_asset_audit_prefill_PROPOSED.xlsx'
    book.save(proposed)
    # Validate the saved copy, not just the in-memory changes.
    check = openpyxl.load_workbook(proposed)
    fields = {r[2].value: r[0].row for r in check['survey'] if r[1].value and r[2].value}
    names = [r[2].value for r in check['survey'] if r[1].value and r[2].value and r[1].value != 'end group']
    assert len(names) == len(set(names))
    all_names = set(fields)
    lookup_count = 0
    for row in check['survey']:
        for cell in row:
            if not isinstance(cell.value, str):
                continue
            assert 'odisha_audit_ordered_list' not in cell.value
            for ref in re.findall(r'\$\{([^}]+)\}', cell.value):
                assert ref in all_names, (cell.coordinate, ref)
            for returned, key in re.findall(r"pulldata\('odisha_assets_prefill', '([^']+)', '([^']+)'", cell.value):
                assert returned in rows[0] and key in rows[0]
                lookup_count += 1
    assert len({r['assetid_key'] for r in rows}) == len(rows)
    assert all(r['assetid_key'] == r['assetid'] and re.fullmatch(r'\d{11}', r['assetid']) for r in rows)
    assert all(-90 <= float(r['latitude']) <= 90 and -180 <= float(r['longitude']) <= 180 for r in rows)
    assert all(check[s].cell(r,c).value == openpyxl.load_workbook(SOURCE)[s].cell(r,c).value
               for s,r,c in [('settings',2,1),('settings',2,2)])

    register = openpyxl.Workbook()
    sheet = register.active
    sheet.title = 'Exact changes'
    sheet.append(['Action', 'Original survey cell or row', 'Field name', 'Exact existing value',
                  'Exact replacement / new row cells (JSON)', 'Reason', 'Proposed survey row'])
    for change in changes:
        sheet.append(change + [fields.get(change[2], '')])
    sheet.freeze_panes = 'A2'
    sheet.auto_filter.ref = sheet.dimensions
    for cell in sheet[1]:
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill('solid', fgColor='24476B')
    for col, width in {'A':24,'B':25,'C':28,'D':65,'E':95,'F':65,'G':23}.items():
        sheet.column_dimensions[col].width = width
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical='top')
    register.save(OUT / 'asset_audit_exact_changes.xlsx')

    lines = ['# Asset audit prefill: exact changes', '',
             'Source: `BR_Odisha_pilot_asset_audit.xlsx`. CSV: `data/processed/assets/odisha_assets_prefill.csv`.',
             'The original workbook and CSV are untouched. The proposed workbook applies the changes below. '
             'All original coordinates refer to the workbook you supplied, before inserting rows.', '',
             '## 1. Attachment and lookup rules', '',
             'Attach the existing **odisha_assets_prefill.csv** to the asset audit form. '
             'Use `odisha_assets_prefill` without `.csv` in every pulldata call. '
             'Use CSV key `assetid_key` and form value `${asset_id}`. '
             'Keep the form field named `asset_id`; the form field and CSV column do not need identical names. '
             'Keep IDs as text, not integer fields. All 1,289 IDs are unique 11-digit strings, and assetid_key equals assetid for every row.', '',
             '## 2. Existing lookup calculations: replace these exact cells', '',
             '| Original cell | Existing form field | Old CSV return column | New CSV return column |',
             '|---|---|---|---|']
    original = openpyxl.load_workbook(SOURCE)['survey']
    for row, col in mapping.items():
        old_col = re.findall(r"'([^']+)'", original[f'P{row}'].value)[1]
        lines.append(f'| P{row} | {original[f"C{row}"].value} | {old_col} | {col} |')
    lines += ['', 'Exact formulas to paste into column P:', '', '```text']
    lines += [f'P{row}: {pull(col)}' for row,col in mapping.items()]
    lines += ['```', '', 'The matching D-column calculation descriptions are also corrected in the proposed copy and change register.', '',
              '## 3. Other replacements, with exact cell contents', '']
    for action,cell,name,old,new,reason in changes:
        if action != 'Replace cell' or (cell.startswith(('P','D')) and int(cell[1:]) in mapping):
            continue
        lines += [f'### survey!{cell} — {name}', '', reason, '', 'Replace:', '```text', str(old),
                  '```', 'With:', '```text', str(new), '```', '']
    lines += ['## 4. Insert the new calculation rows', '',
              '**Before original row 34**, insert 10 rows in this order. '
              'These become proposed rows 34–43. Column B is type, C name, D label, P calculation. '
              'Leave other cells blank, including required and relevance.', '']
    for n, values in enumerate(additions,34):
        lines += [f'### Proposed row {n}: {values["C"]}', '', '```text']
        lines += [f'{col}: {val}' for col,val in values.items()]
        lines += ['```','']
    lines += ['## 5. Insert conditional links for the three additional photo columns', '',
              '**Immediately before original row 41 (`asset_photo_match`)**, insert the following three note rows. '
              'After both insertions these are proposed rows 51–53, and asset_photo_match is row 54. '
              'Leave required blank: these are information screens. '
              'Each note only appears when the photo comparison question applies and its URL exists. '
              'The primary link remains in the comparison question.', '']
    for n, values in enumerate(notes,51):
        lines += [f'### Proposed row {n}: {values["C"]}', '', '```text']
        lines += [f'{col}: {val}' for col,val in values.items()]
        lines += ['```','']
    lines += ['## 6. Important data findings', '',
              '- 1,289 assets: 664 asset_role=main and 625 asset_role=buffer. There are 777 records in main GPs and 512 in buffer GPs. Roles differ on 641 records; never substitute gp_role for asset_role.',
              '- 643 older assets: 632 have a second older photo and 11 have only the primary photo. All 646 newer assets have the primary photo plus stage 1 and stage 2 URLs. There are 3,213 nonblank photo URL cells in total. A populated URL does not prove that the remote image is reachable.',
              '- assetname is blank on 659 records, including every newer asset. workname is blank on 658. One asset with no assetname has a workname; the other 658 fall back to workcode. All workcodes are populated. The fallback is for display only: raw assetname remains unchanged.',
              '- category and subcategory are each blank on 658 records. Do not invent descriptions or infer them from class or asset code. asset_code and asset_class4 are populated on all records.',
              '- fy is blank on 291 records. It is a financial-year source field, not proof of original construction year. photo_date is populated on every record as YYYY-MM-DD; display it as a photo date, not an upload year. Keep the old form field names for compatibility, but interpret exported values using these corrected meanings.',
              '- found and not_found_reason are blank on all records. Do not prefill field observations from these columns or confuse not_found_reason with the form answer asset_not_found_reason.',
              '- Keep source URLs verbatim. Do not replace them with the historical local image paths in outputs/auditor_images. Additional link labels identify source stage columns; stage meaning and photograph availability still need field verification.',
              '- A CSV containing remote URLs provides clickable links, not offline image attachments. The proposed form preserves the existing hyperlink approach. Test image access on the actual collection device.', '',
              '## 7. Remaining CSV columns: explicit disposition', '',
              'The prefill changes use assetid_key as the lookup key, assetid for membership validation, '
              'and read all location, classification, description, date, role and photo columns shown above. '
              'The following allocation fields are not needed for existing questions and are not added to the proposed form. '
              'If you need them in submissions, add separate calculate fields with the following exact formulas; do not overwrite unrelated form fields.', '',
              '| Optional new field name | Calculation |', '|---|---|']
    used = set(mapping.values()) | {'assetid_key','assetid','district','workcode','workname','period','asset_role','gp_role',
                                   'photo_2_older','photo_stage1_newer','photo_stage2_newer','found','not_found_reason'}
    for col in rows[0]:
        if col not in used:
            lines.append(f'| preload_{col} | `{pull(col)}` |')
    lines += ['', '## 8. Existing questionnaire issues requiring a separate decision', '',
              'These are findings from the full active survey and choices review. They are not changed in the proposed prefill copy because they concern questionnaire intent.', '',
              '1. **survey!K40, asset_not_found_reason:** currently `${asset_exists}=\'2\' and ${asset_present_MIS}=\'2\'`, '
              'but asset_present_MIS is asked only when asset_exists=1. This makes the intended not-found branch unreachable in the normal flow. '
              'If the question should apply both when no asset exists and when an existing asset is away from the MIS location, replace K40 with '
              '` ${asset_exists} = \'2\' or (${asset_exists} = \'1\' and ${asset_present_MIS} = \'2\') `. '
              'If it should cover only assets that exist elsewhere, use `${asset_exists} = \'1\' and ${asset_present_MIS} = \'2\'` instead. '
              'Choose based on the intended interview flow, and recheck K42 afterward.',
              '2. **survey!K42, asset_access:** `${asset_not_found_reason}!=2 or ${asset_present_MIS}=1` can be true when the reason is blank. '
              'If access is to be assessed only for assets whose existence has been confirmed, a candidate replacement is '
              '`${asset_exists} = \'1\' and (${asset_not_found_reason} != \'2\' or ${asset_present_MIS} = \'1\')`. '
              'Confirm whether an asset located elsewhere should receive access questions before changing it.',
              '3. **survey!C20 / choices!C9:C10 and D9:D10:** asset_status choices are 1=completed and 2=completed_buffer. '
              'CSV asset_role only identifies main/buffer, not completion. Keep this question manual until its purpose is confirmed. '
              'Do not automatically equate main with completed or buffer with incomplete. The proposed note shows both CSV roles separately.',
              '4. **survey!C37 asset_work_type:** the choices include Other (-997) but no follow-up text field is present. '
              'If Other requires an explanation, insert a text field named asset_work_type_other after this question, with '
              '`K: ${asset_work_type} = \'-997\'`, `M: yes`, `D: Please specify the other type of work.`, '
              '`E: कृपया कार्य का अन्य प्रकार बताएं।`.',
              '5. **survey!C44 know_asset_creation_year, C58 individual_control, C60 mgnrega_funds_received, C67 asset_restrictions:** '
              'some answers control later questions but are not required. Confirm intended optionality; set M to yes for each question that must always be answered when relevant.',
              '6. **survey!C69/C79/C89 groups and earlier condition fields:** water, well and plantation modules are correctly gated by confirmed existence. '
              'Several earlier questions (including asset_access, know_asset_creation_year and access_control) can still be asked when existence is unconfirmed. '
              'Confirm whether that is intended before changing their relevance.', '',
              '## 9. Row translation and upload checks', '',
              '| Original row | Proposed row |', '|---|---|',
              '| 2–33 | unchanged |', '| 34–40 | original + 10 |', '| 41–107 | original + 13 |', '',
              'Apply original-cell replacements before inserting rows, or locate fields by column C rather than assuming original row numbers still apply. '
              'The Excel change register includes the proposed row for each field. '
              'No changes are needed to the choice lists or form_id for this prefill update. '
              'settings!C2 already contains a date/time version formula: ensure Excel recalculates it and SurveyCTO accepts the resulting newer version when updating a deployed form.', '',
              'Local checks passed: all lookup return/key columns exist; all referenced survey fields exist; '
              'no old attachment references remain in the proposed survey; field names are unique; '
              'IDs are unique and correctly formatted; coordinates are numeric and in range. '
              f'The proposed survey contains {lookup_count} pulldata expressions including the ID constraint. '
              'This is structural checking, not a SurveyCTO server compilation or device test.', '',
              'Before deploying, upload the proposed XLSX and attach the exact CSV filename, then test:', '',
              '- 24000139876: older asset, primary and second older photo; blank financial year.',
              '- 24002767640: newer asset, name falls back to work code; primary, stage 1 and stage 2 photos.',
              '- An older asset with no second photo: the extra photo screen must disappear.',
              '- A valid-format ID absent from the CSV, a short ID, and a mismatched confirmation: validation must reject each.',
              '- Change one valid ID to another using Back: all details and photo links must recalculate.',
              '- Switch English/Hindi and inspect the updated labels and hyperlinks.',
              '- Verify navigation, valid record details, and main/buffer roles on the actual collection device.', '',
              'Hyperlinks have not been downloaded or checked for remote availability. Hindi replacement labels should receive the same language review as the rest of the form.', '',
              'SurveyCTO references: [preload expression reference](https://github.com/surveycto/surveycto-agent-skill/blob/develop/references/expressions.md), '
              '[required notes for missing lookup values](https://www.surveycto.com/kb/failed-publishing-due-to-missing-unique-id-field/), '
              '[constraints](https://docs.surveycto.com/02-designing-forms/01-core-concepts/07.constraints.html).', '']
    older_one = next(r for r in rows if r['period']=='older' and not r['photo_2_older'])
    lines.append(f'Concrete older asset with only a primary photo: **{older_one["assetid"]}**.')
    (OUT / 'asset_audit_change_guide.md').write_text('\n'.join(lines), encoding='utf-8')
    print(f'Created {proposed.name}, asset_audit_exact_changes.xlsx, asset_audit_change_guide.md')
    print(f'{len(changes)} change-register entries; {lookup_count} validated pulldata expressions.')


if __name__ == '__main__':
    main()

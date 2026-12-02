# Current CTO upload

Use these two files together:

- `forms/current/Odisha_CTO_village_preload_all_respondents.xlsx`
- `forms/current/odisha_villages.csv`

Upload the workbook to the existing SurveyCTO form and retain/attach the CSV under that exact filename. Keep the form's other support files and datasets, including its existing household-sample preload. The village attachment only supplies dropdown options.

The current form uses these cells on `survey`, on the row named `village_id`:

| Cell | Property | Value |
|---|---|---|
| A56 | type | `select_one village` |
| B56 | name | `village_id` |
| I56 | appearance | `search('odisha_villages', 'matches', 'gp_code', ${gp_id}, 'block_code', ${block_id})` |
| M56 | relevance | `${block_id} != '' and ${gp_id} != ''` |
| W56 | choice_filter | Empty |

The village question is included for Village Leaders and all other respondent types. Both block and GP must be selected first. The lookup matches both fields because three GP codes occur under multiple blocks in the source mappings.

Only two `village` rows remain in `choices`:

| Row | list_name | value | label | label:hindi | label:oriya |
|---|---|---|---|---|---|
| 1401 | village | village_code | village_name | village_name_hindi | village_name_oriya |
| 1402 | village | -997 | Others | existing Hindi label | existing Odia label |

Columns F-H are empty for both rows. Row 1403 is empty. Row 1401 contains CSV column names, not village names. The `-997` option retains the existing follow-up at `survey!M57`: `${village_id}='-997'`.

The current version in `settings!C2` is `2612020002`. If the server already has a newer version, increase this number before uploading.

After uploading, update the form and attachments in Collect and start a new blank form. Test a Village Leader respondent, select a district/block/GP, check the village list in all three languages, and check Others. An already saved form may retain the previous form version. Local validation does not replace this device/server test.

The earlier role-excluding preload form is retained in `forms/archive/`. `reports/cto/` contains the build checks. The original source form still refers to `nawada_pilot_sample`; replacing that household data is a separate change.

SurveyCTO documentation: https://docs.surveycto.com/02-designing-forms/03-advanced-topics/04.search-and-select.html

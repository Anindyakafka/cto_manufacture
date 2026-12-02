# Rebuild the CTO files

Run these commands from the repository root. Inputs are in `data/raw/lgd/` and `forms/source/`. Existing reviewed translation records are in `data/processed/translations/`.

The offline sequence is:

```powershell
python scripts/cto/update_cto_locations.py
python scripts/cto/group_cto_choices.py
python scripts/cto/group_cto_choices.py --space-groups
python scripts/cto/prepare_cto_languages.py
python scripts/cto/build_cto_languages.py
python scripts/cto/create_village_preload.py
python scripts/cto/enable_all_respondents.py
```

Earlier versions go to `forms/archive/`. The final step creates the current all-respondent form in `forms/current/`, beside the village CSV. Reports go to `reports/`; temporary untranslated workbooks go to ignored `work/cto/`.

The language build uses the saved translations without network access. To deliberately regenerate translations, insert these steps after preparation and before building:

```powershell
python scripts/cto/translate_cto_languages.py
python scripts/cto/refine_cto_languages.py
python scripts/cto/clean_cto_translations.py
```

Translation and refinement contact Google and send label text to its services. They can replace edited translation records; review the results before using them in the form. `reports/cto/CTO_translation_review.xlsx` lists the generated labels and checks.

The district workbooks contain malformed Excel style metadata, so the LGD reader extracts their values directly from workbook XML. Keep using `update_cto_locations.read_book` for those source files.

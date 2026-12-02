# CTO Manufacture

SurveyCTO form preparation and asset-audit image assignments for three Odisha districts: Anugola (Angul), Dhenkanal and Kendujhar.

The current upload files are in [`forms/current/`](forms/current/):
- `Odisha_CTO_village_preload_all_respondents.xlsx` is the latest form.
- Attach `odisha_villages.csv` to that form. It contains 5,110 villages in English, Hindi and Odia.
- The village question appears for every respondent type after selecting a block and GP. Other existing form attachments are still required.

```text
cto_manufacture/
|-- data/
|   |-- raw/
|   |   |-- assets/              Original asset workbook and Stata dataset
|   |   `-- lgd/                 Original district mapping workbooks
|   `-- processed/
|       |-- asset_allocations/   GP counts and 4/8-auditor assignment previews
|       |-- translations/       Translation records and reusable local cache
|       `-- villages/           Excel copy of the village CSV
|-- forms/
|   |-- current/                Latest form and CSV to upload together
|   |-- archive/                Earlier generated form versions
|   `-- source/                 Original CTO workbook
|-- scripts/
|   |-- audit_images.py         Asset allocation and image downloading
|   `-- cto/                    LGD, translation and preload preparation
|-- outputs/
|   `-- auditor_images/
|       `-- 1 ... 8/            District / block / GP / asset-ID photos
|-- reports/
|   |-- assets/                 Details of the 27 missing images
|   |-- cto/                    Form and hierarchy validation reports
|   `-- translations/           Translation review history
|-- docs/                       Upload, rebuild and image workflow notes
|-- requirements.txt
`-- LICENSE
```

From the repository root:

```powershell
python -m pip install -r requirements.txt
python scripts/audit_images.py analyze
```

The audit sample has 1,061 assets: 1,034 photos downloaded and 27 unavailable. Existing assignments, status CSVs and photos are kept together under `outputs/auditor_images/`. Photo filenames are asset IDs; stored photo paths are relative to the repository root.

See [CTO upload instructions](docs/cto_upload.md), [form rebuild steps](docs/rebuild_cto.md), and the [asset-image workflow](docs/asset_images.md).

The original inputs, earlier forms and useful audit reports are retained. Python bytecode caches, an empty service log, an obsolete rename log, old notes and a superseded untranslated workbook have been removed. Future Office lock files are ignored. Temporary rebuild files go into ignored `work/`. Machine-assisted translations still need native-speaker review before field use.

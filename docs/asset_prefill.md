# Asset prefill CSV

`data/processed/assets/odisha_assets_prefill.csv` combines `main_assets` and `buffer_assets` from the updated workbook in `data/raw/assets/odisha_audit_ordered_list.xlsx`.

The CSV contains all source asset columns, including `gp_role`, `asset_role`, coordinates and all four photo-link columns. GP lists and summary sheets are not appended as asset records. The added `assetid_key` column is unique and matches `assetid` exactly; use it as the lookup key for asset prefills. IDs are exported as full digit strings.

Regenerate from the repository root:

```powershell
python scripts/export_asset_prefill.py
```

The output is comma-separated UTF-8 with one row per asset. Blank values remain blank. The exporter verifies unique IDs and a lossless CSV round-trip. Attach the CSV under the supplied filename when configuring the asset form; it is separate from the village dropdown CSV.

The previous source workbook is retained in `data/raw/assets/archive/`. Old image downloads were removed on 2026-12-03. Previous allocation records and download reports remain historical references; the new download/allocation plan is pending.

# Asset images

The previous photos were deleted on 2026-12-03. The remaining manifests and reports describe the earlier run. Replan the allocation before starting another download.

Run commands from the repository root. The source workbook is `data/raw/assets/odisha_audit_ordered_list.xlsx`.

`main_assets` and `buffer_assets` identify the asset role. Both sheets contain main and buffer GPs (`gp_role`). Allocation balances `asset_role` within each GP; the workbook summary sheets are not extra assets.

Inspect counts and generate four- and eight-folder previews:

```powershell
python scripts/audit_images.py analyze
```

Counts and previews are written to `data/processed/asset_allocations/`. The retained eight-auditor assignment is `data/processed/asset_allocations/preview_8_folders/assignments.csv`.

Download or resume that assignment:

```powershell
python scripts/audit_images.py download --plan data/processed/asset_allocations/preview_8_folders/assignments.csv --output outputs/auditor_images
```

This command accesses the source image hosts. Valid existing images are verified and skipped; unavailable images are logged. The previous run saved 1,034 photos and had 27 failed source links; those photos have now been removed. `reports/assets/27_assets_not_downloaded.xlsx` lists the failed assets.

The delivery layout is `outputs/auditor_images/<auditor 1-8>/<district>/<block>/<GP name>_<GP ID>/<asset ID>.jpg`. Each auditor and GP folder has an `assets.csv`. Full assignments, download status and `audit_summary.xlsx` are at the delivery root. The `path` column is relative to the repository root; `image_directory` is relative to the delivery root.

To create another assignment, choose a separate output directory:

```powershell
python scripts/audit_images.py plan --folders 8 --output data/processed/asset_allocations/new_assignment
```

Each GP's main count differs by at most one across folders, and so does its buffer count. This balances sample counts; travel and audit difficulty are not part of the allocation. A fixed seed makes the allocation reproducible.

"""Combine the main and buffer asset sheets into a SurveyCTO prefill CSV."""
from pathlib import Path
import argparse
import re

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]


def export_prefill(source, destination):
    parts = []
    columns = None
    for sheet, role in [('main_assets', 'main'), ('buffer_assets', 'buffer')]:
        frame = pd.read_excel(source, sheet_name=sheet, dtype=str, keep_default_na=False)
        if columns is None:
            columns = list(frame.columns)
        if list(frame.columns) != columns:
            raise ValueError('Main and buffer sheets must have the same columns in the same order.')
        if not {'assetid', 'asset_role', 'gp_role'}.issubset(frame.columns):
            raise ValueError(f'{sheet} is missing asset identifiers or role columns.')
        if not frame.asset_role.eq(role).all():
            raise ValueError(f'{sheet} contains an unexpected asset_role.')
        parts.append(frame)
    result = pd.concat(parts, ignore_index=True)
    identifiers = result.assetid
    if identifiers.eq('').any() or identifiers.duplicated().any():
        raise ValueError('assetid must be present and unique across both sheets.')
    if not identifiers.map(lambda value: bool(re.fullmatch(r'[0-9]+', value))).all():
        raise ValueError('Asset IDs must be complete digit strings without spaces or decimal suffixes.')
    if 'assetid_key' in result.columns:
        raise ValueError('The source already has assetid_key; inspect it before exporting.')
    result.insert(0, 'assetid_key', identifiers)
    destination.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(destination, index=False, encoding='utf-8', lineterminator='\n')
    check = pd.read_csv(destination, dtype=str, keep_default_na=False)
    if not check.equals(result):
        raise ValueError('CSV round-trip did not preserve the source values.')
    print(f'Created: {destination}')
    print(f'{len(result)} assets; {len(result.columns)} columns; unique assetid_key verified')
    print(result.asset_role.value_counts().to_string())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=REPO_ROOT / 'data/raw/assets/odisha_audit_ordered_list.xlsx')
    parser.add_argument('--output', type=Path, default=REPO_ROOT / 'data/processed/assets/odisha_assets_prefill.csv')
    args = parser.parse_args()
    export_prefill(args.input, args.output)


if __name__ == '__main__':
    main()

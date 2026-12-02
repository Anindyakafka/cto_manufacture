"""Inspect the sample, preview balanced assignments, and download assigned images."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path
import random
import re
import time
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import pandas as pd
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]


GP = ['district', 'block', 'panchayat_id', 'gram_panchayat', 'gp_role']
ROLES = ['main', 'buffer']


def load_assets(path):
    parts = []
    for sheet, role in [('main_assets', 'main'), ('buffer_assets', 'buffer')]:
        part = pd.read_excel(path, sheet_name=sheet, dtype=str).fillna('')
        required = GP + ['assetid', 'asset_role', 'image_path1']
        missing = set(required) - set(part.columns)
        if missing:
            raise ValueError(f'{sheet}: missing columns {sorted(missing)}')
        for col in required:
            part.loc[:, col] = part[col].str.strip()
        if not part.asset_role.eq(role).all():
            raise ValueError(f'{sheet}: unexpected asset_role')
        part.loc[:, 'source_sheet'] = sheet
        parts.append(part)
    data = pd.concat(parts, ignore_index=True)
    if data.assetid.eq('').any() or data.assetid.duplicated().any():
        raise ValueError('Asset IDs must be present and unique across both sheets.')
    if data.panchayat_id.eq('').any():
        raise ValueError('Missing panchayat IDs.')
    if (data.groupby('panchayat_id')[GP].nunique() > 1).any().any():
        raise ValueError('Inconsistent GP metadata for a panchayat ID.')
    return data


def counts(data):
    result = data.groupby(GP + ['asset_role']).size().unstack(fill_value=0)
    result = result.reindex(columns=ROLES, fill_value=0).reset_index()
    result.loc[:, 'total'] = result.main + result.buffer
    return result


def allocate(data, folders, seed):
    """Every GP/role differs by at most one across folders, including zeros.

    Full rounds give everyone one asset. Remainders go to the least-loaded
    folders for that role, then for that GP, then overall. Seeded shuffling
    avoids assigning assets systematically by source row order.
    """
    rng = random.Random(seed)
    role_load = {r: [0] * folders for r in ROLES}
    total_load = [0] * folders
    result = data.copy()
    result['folder'] = 0
    for _, gp in data.sort_values(GP + ['assetid']).groupby(GP, sort=True):
        gp_load = [0] * folders
        for role in ROLES:
            indices = gp.index[gp.asset_role.eq(role)].tolist()
            rng.shuffle(indices)
            for start in range(0, len(indices), folders):
                batch = indices[start:start + folders]
                tie = list(range(folders))
                rng.shuffle(tie)
                rank = {f: i for i, f in enumerate(tie)}
                choices = sorted(range(folders), key=lambda f: (
                    role_load[role][f], gp_load[f], total_load[f], rank[f]))
                for idx, f in zip(batch, choices):
                    result.loc[idx, 'folder'] = f + 1
                    role_load[role][f] += 1
                    total_load[f] += 1
                    gp_load[f] += 1
    assert result.folder.between(1, folders).all()
    check = result.groupby(['panchayat_id', 'asset_role', 'folder']).size()
    check = check.unstack(fill_value=0).reindex(columns=range(1, folders + 1), fill_value=0)
    assert ((check.max(axis=1) - check.min(axis=1)) <= 1).all()
    assert len(result) == len(data) and result.assetid.is_unique
    return result.sort_values(['folder'] + GP + ['asset_role', 'assetid'])


def save_plan(data, folders, seed, output):
    output.mkdir(parents=True, exist_ok=True)
    plan = allocate(data, folders, seed)
    summary = plan.groupby(['folder', 'asset_role']).size().unstack(fill_value=0)
    summary = summary.reindex(index=range(1, folders + 1), columns=ROLES, fill_value=0)
    summary.loc[:, 'total'] = summary.main + summary.buffer
    counts_by_folder = plan.groupby(GP + ['folder', 'asset_role']).size().unstack(fill_value=0)
    gp_folder = counts_by_folder.reindex(columns=ROLES, fill_value=0).reset_index()
    gp_folder.loc[:, 'total'] = gp_folder.main + gp_folder.buffer
    plan.to_csv(output / 'assignments.csv', index=False, encoding='utf-8-sig')
    summary.to_csv(output / 'folder_counts.csv', encoding='utf-8-sig')
    gp_folder.to_csv(output / 'gp_folder_counts.csv', index=False, encoding='utf-8-sig')
    with pd.ExcelWriter(output / 'allocation_preview.xlsx') as writer:
        summary.to_excel(writer, sheet_name='folder_counts')
        gp_folder.to_excel(writer, sheet_name='gp_folder_counts', index=False)
        plan.to_excel(writer, sheet_name='assignments', index=False)
    print(f'\n{folders} folders: {output.resolve()}\n{summary.to_string()}')


def image_format(content):
    with Image.open(BytesIO(content)) as img:
        fmt = img.format
        img.verify()
    extensions = {'JPEG': '.jpg', 'PNG': '.png', 'WEBP': '.webp', 'GIF': '.gif', 'TIFF': '.tif', 'BMP': '.bmp'}
    if fmt not in extensions:
        raise ValueError(f'Unsupported image format: {fmt}')
    return extensions[fmt]


def safe_component(value):
    """Make a single Windows-safe directory name from a workbook value."""
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(value)).strip().rstrip('. ')
    if not value or value in ('.', '..'):
        raise ValueError('Empty or unsafe directory component')
    if value.split('.')[0].upper() in {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}:
        value = '_' + value
    return value


def asset_directory(row):
    folder = str(row['folder'])
    if not folder.isdigit() or int(folder) < 1:
        raise ValueError('Invalid folder number')
    return Path(folder) / safe_component(row['district']) / safe_component(row['block']) / safe_component(
        row['gram_panchayat'] + '_' + row['panchayat_id'])


def stored_image_path(path):
    """Keep paths portable for images stored inside this repository."""
    path = path.resolve()
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def fetch(row, output, retries, timeout):
    asset = row['assetid']
    folder = row['folder']
    url = row['image_path1']
    record = {'assetid': asset, 'folder': folder, 'url': url, 'status': 'failed', 'path': '', 'error': ''}
    if not asset or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in asset):
        record['error'] = 'Unsafe or empty asset ID'
        return record
    if not folder.isdigit() or int(folder) < 1:
        record['error'] = 'Invalid folder number'
        return record
    if urlparse(url).scheme not in ('http', 'https'):
        record['error'] = 'Missing or invalid HTTP(S) URL'
        return record
    target = output / asset_directory(row)
    target.mkdir(parents=True, exist_ok=True)
    stem = asset
    for old in target.glob(stem + '.*'):
        if old.suffix == '.part':
            continue
        try:
            image_format(old.read_bytes())
            record.update(status='cached', path=stored_image_path(old))
            return record
        except Exception:
            pass
    for attempt in range(retries + 1):
        try:
            request = Request(url, headers={'User-Agent': 'OdishaAssetAuditDownloader/1.0', 'Accept': 'image/*'})
            with urlopen(request, timeout=timeout) as response:
                content = response.read(50 * 1024 * 1024 + 1)
            if len(content) > 50 * 1024 * 1024:
                raise ValueError('Image exceeds 50 MB limit')
            extension = image_format(content)
            path = target / (stem + extension)
            temp = target / (stem + '.part')
            temp.write_bytes(content)
            temp.replace(path)
            record.update(status='downloaded', path=stored_image_path(path), error='')
            return record
        except Exception as exc:
            record['error'] = f'{type(exc).__name__}: {exc}'
            if isinstance(exc, HTTPError) and exc.code in (400, 401, 403, 404, 410):
                break
            if attempt < retries:
                time.sleep(min(2 ** attempt, 8))
    return record


def write_delivery(full_plan, log, output):
    """Write consistent asset lists and a workbook after downloads or retries."""
    log.to_csv(output / 'download_log.csv', index=False, encoding='utf-8-sig')
    log[log.status.eq('failed')].to_csv(output / 'failed_downloads.csv', index=False)
    clean_plan = full_plan.drop(columns=['status', 'path', 'error'], errors='ignore')
    delivery = clean_plan.merge(log[['assetid', 'status', 'path', 'error']], on='assetid', how='left', validate='one_to_one')
    delivery.loc[:, 'status'] = delivery.status.fillna('not_attempted')
    delivery.to_csv(output / 'assignments.csv', index=False, encoding='utf-8-sig')
    for folder, rows in delivery.groupby('folder'):
        destination = output / str(folder)
        destination.mkdir(parents=True, exist_ok=True)
        rows.to_csv(destination / 'assets.csv', index=False, encoding='utf-8-sig')
    for directory, rows in delivery.groupby('image_directory'):
        destination = output / directory
        destination.mkdir(parents=True, exist_ok=True)
        rows.to_csv(destination / 'assets.csv', index=False, encoding='utf-8-sig')
    summary = delivery.groupby(['folder', 'asset_role']).size().unstack(fill_value=0).reindex(columns=ROLES, fill_value=0)
    summary.loc[:, 'assigned'] = summary.main + summary.buffer
    saved = delivery.status.isin(['downloaded', 'cached']).groupby(delivery.folder).sum()
    summary.loc[:, 'images_saved'] = saved
    summary.loc[:, 'images_missing'] = summary.assigned - summary.images_saved
    summary.to_csv(output / 'download_summary.csv', encoding='utf-8-sig')
    with pd.ExcelWriter(output / 'audit_summary.xlsx') as writer:
        summary.to_excel(writer, sheet_name='Auditor_totals')
        counts(delivery).to_excel(writer, sheet_name='GP_totals', index=False)
        delivery.to_excel(writer, sheet_name='All_assignments', index=False)
        delivery[~delivery.status.isin(['downloaded', 'cached'])].to_excel(writer, sheet_name='Missing_images', index=False)


def download(args):
    plan = pd.read_csv(args.plan, dtype=str).fillna('')
    required = {'assetid', 'folder', 'image_path1', 'asset_role', *GP}
    if not required.issubset(plan.columns) or plan.assetid.duplicated().any():
        raise ValueError('Plan needs unique asset IDs, folder, URL, asset role and GP metadata.')
    if not plan.asset_role.isin(ROLES).all():
        raise ValueError('Asset roles must be main or buffer.')
    plan.loc[:, 'image_directory'] = [asset_directory(row).as_posix() for row in plan.to_dict('records')]
    full_plan = plan.copy()
    if args.limit:
        plan = plan.head(args.limit)
    args.output.mkdir(parents=True, exist_ok=True)
    # This manifest describes the full allocation, even after a partial download.
    full_plan.to_csv(args.output / 'assignments.csv', index=False, encoding='utf-8-sig')
    records = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending = [pool.submit(fetch, row, args.output, args.retries, args.timeout)
                   for row in plan.to_dict('records')]
        for future in as_completed(pending):
            records.append(future.result())
            # Persist progress so interrupted runs retain an audit trail.
            if len(records) % 20 == 0:
                pd.DataFrame(records).to_csv(args.output / 'download_log.csv', index=False)
                print(f'{len(records)}/{len(plan)} processed', flush=True)
    log = pd.DataFrame(records, columns=['assetid', 'folder', 'url', 'status', 'path', 'error'])
    write_delivery(full_plan, log, args.output)
    print(log.status.value_counts().to_string())
    return int(log.status.eq('failed').any())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for command in ['analyze', 'plan']:
        sub = commands.add_parser(command)
        sub.add_argument('--input', type=Path, default=REPO_ROOT / 'data/raw/assets/odisha_audit_ordered_list.xlsx')
        sub.add_argument('--output', type=Path, default=REPO_ROOT / 'data/processed/asset_allocations')
        sub.add_argument('--seed', type=int, default=20261201)
        if command == 'plan':
            sub.add_argument('--folders', type=int, required=True, choices=range(1, 84))
    sub = commands.add_parser('download')
    sub.add_argument('--plan', type=Path, required=True)
    sub.add_argument('--output', type=Path, required=True)
    sub.add_argument('--workers', type=int, default=4, choices=range(1, 17))
    sub.add_argument('--retries', type=int, default=3, choices=range(0, 11))
    sub.add_argument('--timeout', type=float, default=45)
    sub.add_argument('--limit', type=int, default=0, help='Download only the first N rows for a smoke test')
    args = parser.parse_args()
    if args.command == 'download':
        if args.limit < 0 or args.timeout <= 0:
            parser.error('limit must be nonnegative and timeout must be positive')
        return download(args)
    data = load_assets(args.input)
    if args.command == 'plan':
        save_plan(data, args.folders, args.seed, args.output)
        return 0
    args.output.mkdir(parents=True, exist_ok=True)
    gp_counts = counts(data)
    gp_counts.to_csv(args.output / 'gp_asset_counts.csv', index=False, encoding='utf-8-sig')
    with pd.ExcelWriter(args.output / 'gp_asset_counts.xlsx') as writer:
        gp_counts.to_excel(writer, sheet_name='GP_counts', index=False)
        pd.crosstab(data.gp_role, data.asset_role).to_excel(writer, sheet_name='role_totals')
    print(f'{len(data)} assets; {len(gp_counts)} GPs\n{pd.crosstab(data.gp_role, data.asset_role)}')
    for folders in [4, 8]:
        save_plan(data, folders, args.seed, args.output / f'preview_{folders}_folders')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

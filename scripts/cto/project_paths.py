"""Repository paths shared by the CTO preparation scripts."""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LGD_INPUTS = REPO_ROOT / 'data/raw/lgd'
FORM_SOURCE = REPO_ROOT / 'forms/source'
FORM_ARCHIVE = REPO_ROOT / 'forms/archive'
FORM_CURRENT = REPO_ROOT / 'forms/current'
TRANSLATIONS = REPO_ROOT / 'data/processed/translations'
VILLAGE_DATA = REPO_ROOT / 'data/processed/villages'
CTO_REPORTS = REPO_ROOT / 'reports/cto'
TRANSLATION_REPORTS = REPO_ROOT / 'reports/translations'
WORK = REPO_ROOT / 'work/cto'

def ensure_directories():
    for directory in (FORM_ARCHIVE, FORM_CURRENT, TRANSLATIONS, VILLAGE_DATA,
                      CTO_REPORTS, TRANSLATION_REPORTS, WORK):
        directory.mkdir(parents=True, exist_ok=True)

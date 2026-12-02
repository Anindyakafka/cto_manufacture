"""Generate Google-assisted Hindi/Odia labels after explicit external-sharing approval."""
from project_paths import TRANSLATIONS, WORK, ensure_directories
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
import json
from pathlib import Path
import re
import time
from urllib.parse import urlencode
from urllib.request import urlopen, Request

CACHE = TRANSLATIONS / 'CTO_language_cache.json'
STRUCTURE = re.compile(r'(\$\{[^}]+\}|<[^>]+>|&(?:#[0-9]+|#x[0-9a-fA-F]+|[A-Za-z]+);|\r\n|\r|\n)')


def request_json(base, params):
    url = base + '?' + urlencode(params)
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=35) as response:
                return json.load(response)
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def transliterate(names, language):
    result = request_json('https://inputtools.google.com/request', {
        'text': '\n'.join(names), 'itc': language + '-t-i0-und', 'num': 1})
    if result[0] != 'SUCCESS':
        raise ValueError(str(result)[:300])
    output = result[1][0][1][0].split('\n')
    if len(output) != len(names) or any(not v.strip() for v in output):
        if len(names) == 1:
            raise ValueError('Transliteration returned an incomplete result')
        return {name: transliterate([name], language)[name] for name in names}
    return dict(zip(names, [v.strip() for v in output]))


def translate(segments):
    result = request_json('https://translate.googleapis.com/translate_a/single', {
        'client': 'gtx', 'sl': 'auto', 'tl': 'or', 'dt': 't', 'q': '\n'.join(segments)})
    output = ''.join(part[0] or '' for part in result[0]).split('\n')
    if len(output) != len(segments) or any(not value.strip() for value in output):
        if len(segments) == 1:
            raise ValueError('Translation returned an incomplete result')
        return {text: translate([text])[text] for text in segments}
    return dict(zip(segments, [value.strip() for value in output]))


def pieces(text):
    """Protect exact form variables, tags, entities and line breaks."""
    result = []
    for part in STRUCTURE.split(text):
        if not part:
            continue
        if STRUCTURE.fullmatch(part):
            result.append((False, part))
            continue
        while len(part) > 600:
            split = part.rfind(' ', 0, 600)
            if split < 100:
                split = 600
            result.append((True, part[:split]))
            part = part[split:]
        if part:
            result.append((True, part))
    return result


def batches(values, max_chars, max_items):
    batch = []
    size = 0
    for value in values:
        if batch and (len(batch) >= max_items or size + len(value) + 1 > max_chars):
            yield batch
            batch, size = [], 0
        batch.append(value)
        size += len(value) + 1
    if batch:
        yield batch


def main():
    ensure_directories()
    tasks = json.loads((TRANSLATIONS / 'CTO_language_tasks.json').read_text(encoding='utf-8'))
    cache = json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {'hi': {}, 'or': {}, 'translations': {}}
    place_names = sorted({t['english'] for t in tasks if t['kind'] == 'place'})
    segments = set()
    for task in tasks:
        if task['kind'] == 'place':
            continue
        source = task['hindi'] or task['english']
        for convert, text in pieces(source):
            if convert and re.search(r'[A-Za-z\u0900-\u097f]', text):
                segments.add(text.strip())
    jobs = []
    for language in ('hi', 'or'):
        needed = [s for s in place_names if s not in cache[language]]
        jobs.extend((language, batch) for batch in batches(needed, 900, 40))
    needed = sorted(segments - set(cache['translations']))
    jobs.extend(('translations', batch) for batch in batches(needed, 650, 12))
    print(f'{len(place_names)} unique location names; {len(segments)} unique label segments; {len(jobs)} API batches pending', flush=True)
    failures = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        pending = {executor.submit(translate if language == 'translations' else transliterate,
                                   batch, *([] if language == 'translations' else [language])): (language, batch)
                   for language, batch in jobs}
        for count, future in enumerate(as_completed(pending), start=1):
            language, batch = pending[future]
            try:
                cache[language].update(future.result())
            except Exception as exc:
                failures.append({'language': language, 'texts': batch, 'error': str(exc)})
            if count % 10 == 0 or count == len(jobs):
                CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding='utf-8')
                print(f'{count}/{len(jobs)} batches complete; {len(failures)} failed batches', flush=True)
    (WORK / 'CTO_language_service_failures.json').write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding='utf-8')
    overrides = {
        'Odisha': ('ओडिशा', 'ଓଡ଼ିଶା'),
        'Anugola': ('अनुगुल', 'ଅନୁଗୋଳ'),
        'Dhenkanal': ('ढेंकानाल', 'ଢେଙ୍କାନାଳ'),
        'Kendujhar': ('केन्दुझर', 'କେନ୍ଦୁଝର'),
    }
    for name, (hindi, odia) in overrides.items():
        cache['hi'][name], cache['or'][name] = hindi, odia
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding='utf-8')
    output = []
    for task in tasks:
        if task['kind'] == 'place':
            name = task['english']
            if name not in cache['hi'] or name not in cache['or']:
                continue
            hindi, odia = cache['hi'][name], cache['or'][name]
        else:
            hindi = task['hindi']
            source = hindi or task['english']
            parts = []
            complete = True
            for convert, text in pieces(source):
                if convert and re.search(r'[A-Za-z\u0900-\u097f]', text):
                    if text.strip() not in cache['translations']:
                        complete = False
                        break
                    start = re.match(r'\s*', text)[0]
                    end = re.search(r'\s*$', text)[0]
                    parts.append(start + cache['translations'][text.strip()] + end)
                else:
                    parts.append(text)
            if not complete:
                continue
            odia = ''.join(parts)
            assert STRUCTURE.findall(odia) == STRUCTURE.findall(source), (task['sheet'], task['row'])
        output.append({**task, 'new_hindi': hindi, 'odia': odia})
    (TRANSLATIONS / 'CTO_translated_labels.json').write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Completed labels:', len(output), '/', len(tasks), flush=True)
    print('Coverage:', dict(Counter(t['sheet'] for t in output)), flush=True)
    return int(len(output) != len(tasks))


if __name__ == '__main__':
    raise SystemExit(main())

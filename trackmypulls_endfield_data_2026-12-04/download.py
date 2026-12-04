"""Fetch the public Next.js data response and extract Endfield aggregates."""
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
URL = 'https://trackmypulls.com/en/endfield/global-stats.txt'


def save(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def main():
    raw = ROOT / 'raw'
    chars = ROOT / 'character_banners'
    other = ROOT / 'other_banners'
    for folder in (raw, chars, other):
        folder.mkdir(parents=True, exist_ok=True)
    source = raw / 'global-stats.txt'
    if not source.exists():
        request = urllib.request.Request(URL, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(request, timeout=45) as response:
            body = response.read()
            # Validate before writing a reusable snapshot.
            extract(body)
            source.write_bytes(body)
            save(ROOT / 'manifest.json', {
                'url': URL, 'page_url': URL.removesuffix('.txt'),
                'retrieved_at_utc': datetime.now(timezone.utc).isoformat(),
                'http_status': response.status, 'content_type': response.headers.get('Content-Type'),
                'raw_sha256': hashlib.sha256(body).hexdigest(),
                'raw_file': 'raw/global-stats.txt',
                'transport': 'Public Next.js React Server Components text payload; embedded globalStats JSON',
            })
    body = source.read_bytes()
    manifest = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
    assert hashlib.sha256(body).hexdigest() == manifest['raw_sha256']
    data = extract(body)
    save(raw / 'global_stats.json', data)
    special = data['banners']['special']
    save(chars / 'all_time.json', {k: v for k, v in special.items() if k != 'phases'})
    save(chars / 'phases.json', special['phases'])
    for key, stats in data['banners'].items():
        if key != 'special':
            save(other / f'{key}.json', stats)

    rows, checks = [], []
    scopes = [('all_time', special)] + [(p['id'], p['stats']) for p in special['phases']]
    for scope, stats in scopes:
        for rarity, result in stats['rarities'].items():
            counts = result['pityDistribution']
            assert all(isinstance(c, int) and c >= 0 for c in counts)
            total, cumulative = sum(counts), 0
            checks.append({'scope': scope, 'rarity': int(rarity), 'bins': len(counts),
                           'reported_count': result['count'], 'histogram_count': total,
                           'reported_minus_histogram': result['count'] - total})
            for pity, count in enumerate(counts, 1):
                cumulative += count
                rows.append({'scope': scope, 'rarity': int(rarity), 'pity': pity,
                             'count': count, 'histogram_total': total,
                             'probability': count / total if total else None,
                             'cdf': cumulative / total if total else None})
    (chars / 'pity_distributions.jsonl').write_text(
        ''.join(json.dumps(row) + '\n' for row in rows), encoding='utf-8')
    save(chars / 'six_star_distribution.json', {
        'scope': 'Site-reported special/Chartered Headhunting all-time histogram; not a sum of phases',
        'source_updated_at': data['updatedAt'],
        'reported_six_star_count': special['rarities']['6']['count'],
        'histogram_count': sum(special['rarities']['6']['pityDistribution']),
        'distribution': [row for row in rows if row['scope'] == 'all_time' and row['rarity'] == 6]})
    report = {
        'source_updated_at': data['updatedAt'], 'character_phases': len(special['phases']),
        'recorded_character_pulls': special['totalPulls'],
        'estimated_character_pulls': special.get('estimated', {}).get('totalPulls'),
        'sum_phase_recorded_pulls': sum(p['stats']['totalPulls'] for p in special['phases']),
        'all_time_six_star_histogram_count': sum(special['rarities']['6']['pityDistribution']),
        'sum_phase_six_star_histogram_counts': sum(sum(p['stats']['rarities']['6']['pityDistribution']) for p in special['phases']),
        'histogram_checks': checks, 'raw_sha256_verified': True,
        'notes': ['Source discrepancies are retained, not repaired.',
                  'Estimated fields and featured[].count are not used to build observed distributions.',
                  'All-time and phase histograms overlap; do not add them together.',
                  'No per-pity pull exposure is provided; observed hazard is not computed.',
                  'fiftyFifty is null; item shares are not validated 50/50-win rates.']}
    save(ROOT / 'validation.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'histogram_checks'}, indent=2))


def extract(body):
    text = body.decode('utf-8')
    match = re.search(r'"globalStats":(\{"game":"endfield")', text)
    if not match:
        raise ValueError('Expected globalStats object missing; inspect the site before changing the parser.')
    data, _ = json.JSONDecoder().raw_decode(text[match.start(1):])
    assert data['game'] == 'endfield' and 'special' in data['banners']
    return data


if __name__ == '__main__':
    main()

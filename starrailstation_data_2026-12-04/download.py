"""Download the public banner aggregates; resume from existing raw files."""
import hashlib
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = 'https://starrailstation.com/api/v1/'


def banner_folder(banner_id):
    return ROOT / ('character_banners' if str(banner_id).startswith(('2', '5')) else 'other_banners')


def raw_path(banner_id):
    folder = banner_folder(banner_id) / 'raw'
    folder.mkdir(parents=True, exist_ok=True)
    return folder / f'banner_{banner_id}.json'


def now():
    return datetime.now(timezone.utc).isoformat()


def save(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def get(endpoint):
    request = urllib.request.Request(BASE + endpoint, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(request, timeout=45) as response:
        body = response.read()
        return body, {'url': BASE + endpoint, 'retrieved_at_utc': now(),
                      'http_status': response.status, 'sha256': hashlib.sha256(body).hexdigest()}


def main():
    raw = ROOT / 'raw'
    raw.mkdir(exist_ok=True)
    config_path = raw / 'warp_config.json'
    manifest_path = ROOT / 'manifest.json'
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {'source': BASE, 'responses': {}, 'errors': {}}
    if not config_path.exists():
        body, meta = get('warp_config')
        json.loads(body)
        config_path.write_bytes(body)
        manifest['config'] = meta
        save(manifest_path, manifest)
    config = json.loads(config_path.read_bytes())
    banners = config['config']['banners']
    for index, banner_id in enumerate(sorted(banners, key=int), 1):
        path = raw_path(banner_id)
        if path.exists() and banner_id in manifest['responses']:
            continue
        try:
            body, meta = get(f'warp_fetch/{banner_id}')
            data = json.loads(body)
            meta['has_stats'] = isinstance(data.get('stats'), dict)
            path.write_bytes(body)
            manifest['responses'][banner_id] = meta
            manifest['errors'].pop(banner_id, None)
        except Exception as exc:
            manifest['errors'][banner_id] = {'error': str(exc), 'at_utc': now()}
            save(manifest_path, manifest)
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (401, 403, 429):
                raise
        save(manifest_path, manifest)
        if index % 20 == 0:
            print(f'{index}/{len(banners)} processed; {len(manifest["errors"])} errors', flush=True)
        time.sleep(0.35)

    summaries, pity_rows, daily_rows, issues = [], [], [], []
    pooled_hits, pooled_exposure = Counter(), Counter()
    pooled_ids = []
    groups = {'1': 'standard', '2': 'character_event', '3': 'light_cone_event',
              '4': 'beginner', '5': 'collaboration_character', '6': 'collaboration_light_cone'}
    for bid, banner in sorted(banners.items(), key=lambda item: int(item[0])):
        path = raw_path(bid)
        status = ('permanent' if not banner['start_time'] else
                  'upcoming' if banner['start_time'] > config['time'] else
                  'completed' if banner['end_time'] <= config['time'] else 'active')
        base = {'banner_id': int(bid), 'category_inferred_from_id': groups.get(bid[0], 'unknown'),
                'status_at_config_time': status, **banner}
        stats = json.loads(path.read_bytes()).get('stats') if path.exists() else None
        if not isinstance(stats, dict):
            summaries.append({**base, 'has_stats': False})
            continue
        summaries.append({**base, 'has_stats': True, **{k: v for k, v in stats.items() if not isinstance(v, (dict, list))}})
        hits = stats.get('by_rollnum_pulls_5', {})
        exposure = stats.get('by_rollnum_pulls_all', {})
        total_hits = sum(hits.values())
        if total_hits != stats.get('total_pulls_5'):
            issues.append({'banner_id': int(bid), 'issue': 'histogram_sum_differs_from_total_pulls_5',
                           'histogram_sum': total_hits, 'total_pulls_5': stats.get('total_pulls_5')})
        keys = set().union(*(stats.get(key, {}).keys() for key in
                             ['by_rollnum_pulls_5', 'by_rollnum_pulls_all', 'by_rollnum_pulls_4', 'by_rollnum_chance_5', 'by_rollnum_chance_4']))
        for key in sorted(keys, key=int):
            pity_rows.append({'banner_id': int(bid), 'pity': int(key),
                'five_star_count': hits.get(key), 'five_star_pity_exposure': exposure.get(key),
                'five_star_rate_reported': stats.get('by_rollnum_chance_5', {}).get(key),
                'four_star_count': stats.get('by_rollnum_pulls_4', {}).get(key),
                'four_star_rate_reported': stats.get('by_rollnum_chance_4', {}).get(key),
                'five_star_histogram_probability': hits[key] / total_hits if key in hits and total_hits else None})
        for day, count in stats.get('by_day', {}).items():
            daily_rows.append({'banner_id': int(bid), 'banner_day_index': int(day), 'pull_count': count})
        if bid.startswith(('2', '5')) and status == 'completed' and total_hits:
            pooled_ids.append(int(bid))
            pooled_hits.update({int(k): v for k, v in hits.items()})
            pooled_exposure.update({int(k): v for k, v in exposure.items()})
    for filename, rows in [('banners.jsonl', summaries), ('pity_distributions.jsonl', pity_rows), ('daily_pulls.jsonl', daily_rows)]:
        for group in ['character_banners', 'other_banners']:
            selected = [row for row in rows if banner_folder(row['banner_id']).name == group]
            (ROOT / group / filename).write_text(''.join(json.dumps(row) + '\n' for row in selected), encoding='utf-8')
    valid_total = sum(v for k, v in pooled_hits.items() if 1 <= k <= 90)
    cumulative = 0
    pooled = []
    for pity in range(1, 91):
        count = pooled_hits[pity]
        cumulative += count
        pooled.append({'pity': pity, 'five_star_count': count, 'five_star_pity_exposure': pooled_exposure[pity],
                       'probability': count / valid_total if valid_total else None,
                       'cdf': cumulative / valid_total if valid_total else None,
                       'observed_hazard': count / pooled_exposure[pity] if pooled_exposure[pity] else None})
    save(ROOT / 'character_banners' / 'completed_character_distribution.json', {
        'scope': 'Completed ordinary and collaboration character banners, pooled together',
        'banner_ids': pooled_ids, 'five_star_count_in_range': valid_total,
        'excluded_five_star_counts_outside_1_to_90': {str(k): v for k, v in pooled_hits.items() if not 1 <= k <= 90},
        'exposure_outside_1_to_90': {str(k): v for k, v in pooled_exposure.items() if not 1 <= k <= 90},
        'distribution': pooled})
    report = {'configured_banners': len(banners), 'downloaded_responses': len(manifest['responses']),
              'banners_with_stats': sum(row['has_stats'] for row in summaries),
              'group_counts': dict(Counter(banner_folder(row['banner_id']).name for row in summaries)),
              'status_counts': dict(Counter(row['status_at_config_time'] for row in summaries)),
              'completed_character_banners_pooled': len(pooled_ids), 'pooled_five_star_count': valid_total,
              'pity_rows': len(pity_rows), 'daily_rows': len(daily_rows),
              'download_errors': manifest['errors'], 'data_checks': issues}
    save(ROOT / 'validation.json', report)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == '__main__':
    main()

"""Пересчёт по works.csv и индексу Атласа. Python 3.10+, стандартная библиотека."""
from collections import Counter
import csv
from itertools import combinations
import json
from math import dist
from pathlib import Path
from statistics import median, mean
import sys

HERE = Path(__file__).resolve().parent
INDEX = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / 'data/index.json'
data = json.loads(INDEX.read_text(encoding='utf-8'))
if data['version'] != '8de4890a':
    raise SystemExit('Для воспроизведения нужен data/index.json из ревизии 2a2da8b. См. evidence.md.')
styles = {s['id']: s for s in data['styles']}
links = [(styles[p['id']], s) for s in styles.values() for p in s['parents']]
print(f'{len(styles)} карточек, {len(links)} направленных связей')

with (HERE / 'works.csv').open(encoding='utf-8-sig', newline='') as f:
    works = list(csv.DictReader(f, delimiter=';'))
assert len(set(w['url'] for w in works)) == len(works) == 90
assert all(w['id'] in styles and 'europe' in styles[w['id']]['regions'] for w in works)
early, late = [[w for w in works if (int(w['year']) >= 1900) == side] for side in (False, True)]
for group in [early, late]:
    codes = Counter(w['c'] for w in group)
    print(len(group), 'работ, узнаваемы', len(group)-codes['0'], 'объём или глубина',
          codes['2'] + codes['2?'], 'все оценки', dict(codes))

# Стандартные отклонения шести признаков по 258 растровым обложкам.
# Вычитание общего среднего не меняет разности двух векторов.
scale = dict(zip(['Y', 'sdY', 'chroma', 'R-B', 'gradient', 'axis'], [
    0.14146698532932897, 0.06532906661322904, 0.11427509339417757,
    0.14322732520481415, 0.025444961800993655, 0.11111785248543496,
]))


def spread(group, identifiable):
    pts = [[float(w[k])/sd for k, sd in scale.items()] for w in group
           if not identifiable or w['c'] != '0']
    return median(dist(a, b) for a, b in combinations(pts, 2))


for identified in [False, True]:
    a, b = [spread(g, identified) for g in [early, late]]
    print('Только узнаваемые' if identified else 'Все', f'{a:.3f} → {b:.3f}, {b/a-1:+.1%}')

for skip_revival in [False, True]:
    cases = {}
    for s in styles.values():
        ps = [p for p in s['parents'] if not (skip_revival and p['type'] == 'revival')]
        rivals = [p for p in ps if p['type'] == 'reaction']
        if len(ps) < 2 or len(rivals) != 1:
            continue
        rival = rivals[0]
        cases[s['id']] = all(styles[p['id']]['start'] < styles[rival['id']]['start']
                             for p in ps if p != rival)
    print('Самый недавний оппонент, исключены возрождения?', skip_revival,
          sum(cases.values()), 'из', len(cases), cases)

actual, weighted = [], []
for source, target in links:
    region = set(target['regions'])
    if 'global' in region or 'global' in source['regions'] or source['start'] > target['start']:
        continue
    pool = [s for s in styles.values() if s['id'] != target['id']
            and s['start'] <= target['start'] and 'global' not in s['regions']
            and s['era'] == source['era'] and set(s['medium']).intersection(source['medium'])]
    if len(pool) < 4:
        continue
    actual.append(bool(region.intersection(source['regions'])))
    weighted.append(mean(bool(region.intersection(s['regions'])) for s in pool for _ in s['children']))
print('Общий регион', sum(actual), 'из', len(actual), f'{mean(actual):.1%}, ориентир {mean(weighted):.1%}')
for europe in [True, False]:
    group = [s for s in styles.values() if ('europe' in s['regions']) == europe]
    print('Европа' if europe else 'Без Европы', 'с предшественниками',
          sum(bool(s['parents']) for s in group), 'из', len(group))

gaps = [(t['start'], t['start'] - s['start']) for s, t in links if t['start'] > s['start']]
train = [d for y, d in gaps if 1900 <= y < 1990]
test = [d for y, d in gaps if 1990 <= y < 2027]


def hits(group, low):
    return sum(low <= d <= low + 10 for d in group)


best = max(range(1, max(train)+1), key=lambda lo: hits(train, lo))
for lo in [best, 20]:
    print(f'Разрыв {lo}–{lo+10} лет. До 1990 года {hits(train, lo)}/{len(train)}, '
          f'с 1990 года {hits(test, lo)}/{len(test)}')

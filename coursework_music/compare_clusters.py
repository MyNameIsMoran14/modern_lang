"""Compare hierarchical partitions of the fixed 1,000-track FMA sample."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import cut_tree, linkage
from scipy.spatial.distance import pdist, squareform
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
PREPARATIONS = {
    'standard': 'Исходные 8 признаков',
    'log': 'Логарифмирование 4 признаков',
    'pca95': 'PCA, 95% дисперсии',
    'pca85': 'PCA, 85% дисперсии',
    'equal_blocks': 'Меньший вес акустичности и энергии',
}
METHODS = ('ward', 'complete', 'average')
COUNTS = range(2, 9)


def prepare(frame, features, kind):
    features_frame = frame[features].copy()
    if kind == 'log':
        skewed = ['instrumentalness', 'liveness', 'speechiness', 'acousticness']
        features_frame[skewed] = np.log1p(20 * features_frame[skewed])
    values = StandardScaler().fit_transform(features_frame)
    if kind in ('pca95', 'pca85'):
        values = PCA(n_components=.95 if kind == 'pca95' else .85,
                     svd_solver='full').fit_transform(values)
    if kind == 'equal_blocks':
        indices = [features.index(name) for name in ('acousticness', 'energy')]
        values[:, indices] /= np.sqrt(2)
    return values


def compare(frame, features):
    rows = []
    partitions = {}
    with threadpool_limits(limits=1):
        reference = squareform(pdist(prepare(frame, features, 'standard')))
        for kind in PREPARATIONS:
            values = prepare(frame, features, kind)
            distances = reference if kind == 'standard' else squareform(pdist(values))
            for method in METHODS:
                tree = linkage(values, method=method)
                for k, labels in zip(COUNTS, cut_tree(tree, n_clusters=list(COUNTS)).T):
                    sizes = np.bincount(labels)
                    key = (kind, method, k)
                    partitions[key] = labels
                    rows.append({
                        'prep': kind, 'method': method, 'k': k, 'dimensions': values.shape[1],
                        'silhouette_local': silhouette_score(distances, labels, metric='precomputed'),
                        'silhouette_common': silhouette_score(reference, labels, metric='precomputed'),
                        'minimum': sizes.min(), 'maximum': sizes.max(),
                    })
    return pd.DataFrame(rows), partitions


def stability(frame, features, key, full, repetitions=10):
    kind, method, k = key
    random = np.random.default_rng(42)
    scores = []
    with threadpool_limits(limits=1):
        for _ in range(repetitions):
            selection = np.sort(random.choice(len(frame), size=int(.8 * len(frame)), replace=False))
            values = prepare(frame.iloc[selection], features, kind)
            recreated = cut_tree(linkage(values, method=method), n_clusters=k).ravel()
            scores.append(adjusted_rand_score(full[selection], recreated))
    return np.array(scores)


def summarize(frame, features, sweep, partitions):
    # Keep the catalogue comparison at k=5 and avoid tiny or dominant groups.
    accepted = sweep.query('k == 5 and minimum >= 40 and maximum <= 650')
    alternatives = accepted.query("prep != 'standard' or method != 'ward'")
    best_common = alternatives.nlargest(1, 'silhouette_common').iloc[0]
    best_local = alternatives.nlargest(1, 'silhouette_local').iloc[0]
    best_pair = sweep.query('minimum >= 40 and maximum <= 650').nlargest(
        1, 'silhouette_common').iloc[0]
    runs = [
        ('Базовый Уорд', ('standard', 'ward', 5)),
        ('Альтернатива при k=5 по общей шкале',
         (best_common.prep, best_common.method, int(best_common.k))),
        ('Альтернатива при k=5 по своей шкале',
         (best_local.prep, best_local.method, int(best_local.k))),
        ('Лучший при k=2–8 в общих координатах',
         (best_pair.prep, best_pair.method, int(best_pair.k))),
    ]
    report = []
    seen = set()
    for role, key in runs:
        if key in seen:
            continue
        seen.add(key)
        kind, method, k = key
        row = sweep.loc[(sweep.prep == kind) & (sweep.method == method) & (sweep.k == k)].iloc[0]
        repeats = stability(frame, features, key, partitions[key])
        report.append(dict(row, role=role, ari_median=np.median(repeats),
                           ari_min=repeats.min(), ari_max=repeats.max(),
                           sizes=', '.join(map(str, sorted(np.bincount(partitions[key]))))))
    return pd.DataFrame(report)


def save_comparison(frame, features, output):
    import matplotlib.pyplot as plt
    sweep, partitions = compare(frame, features)
    report = summarize(frame, features, sweep, partitions)
    sweep.to_csv(output / 'cluster_sweep.csv', index=False)
    report.to_csv(output / 'cluster_comparison.csv', index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout='constrained')
    names = [f'{r.method}, {r.prep}, k={r.k}' for r in report.itertuples()]
    positions = np.arange(len(report))
    axes[0].barh(positions+.17, report.silhouette_common, .3, label='Общие координаты',
                 color='#397E91')
    axes[0].barh(positions-.17, report.silhouette_local, .3, label='Свои координаты',
                 color='#B9663D')
    axes[0].set(yticks=positions, yticklabels=names, xlabel='Средний силуэт',
                title='Сравнение качества разбиений')
    axes[0].legend(fontsize=8, loc='lower right')
    axes[1].errorbar(report.ari_median, positions,
                     xerr=[report.ari_median-report.ari_min, report.ari_max-report.ari_median],
                     fmt='o', capsize=4, color='#397E91')
    axes[1].set(yticks=positions, yticklabels=names, xlabel='ARI на подвыборках',
                title='Устойчивость: минимум, медиана, максимум', xlim=(-.05, 1))
    for ax in axes:
        ax.invert_yaxis()
        ax.grid(axis='x', alpha=.2)
    fig.savefig(output / '15_cluster_quality.png', dpi=180)
    return sweep, report, fig


if __name__ == '__main__':
    frame = pd.read_csv(ROOT / 'data/fma_tracks_1000.csv')
    features = json.loads((ROOT / 'data/source.json').read_text(encoding='utf-8'))['features']
    _, report, _ = save_comparison(frame, features, ROOT / 'output')
    print(report.to_string(index=False))

from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from scipy.cluster.hierarchy import linkage, cut_tree, dendrogram
from scipy.spatial.distance import pdist, squareform
from sklearn.metrics import silhouette_score, silhouette_samples
from sklearn.preprocessing import StandardScaler
from complex_numbers import ComplexNumber, plot_operations

root = Path(__file__).resolve().parent
out = root / 'output'
data = pd.read_csv(root / 'data/fma_tracks_1000.csv')
features = json.loads((root / 'data/source.json').read_text(encoding='utf-8'))['features']
scaler = StandardScaler()
X = scaler.fit_transform(data[features])
D = squareform(pdist(X))
results = []
trees = {}
for method in ('ward', 'complete', 'average', 'single'):
    tree = linkage(X, method=method)
    trees[method] = tree
    for k in range(2, 9):
        labels = cut_tree(tree, n_clusters=k).ravel()
        sizes = np.bincount(labels)
        results.append((method, k, silhouette_score(D, labels, metric='precomputed'),
                        sizes.min(), sizes.max()))
comparison = pd.DataFrame(results, columns=['method', 'k', 'silhouette', 'smallest', 'largest'])
comparison.to_csv(out / 'method_comparison.csv', index=False)
print(comparison.loc[comparison.groupby('method').silhouette.idxmax()].to_string(index=False))
plt.rcParams.update({'font.size': 11, 'savefig.dpi': 165, 'axes.spines.top': False,
                     'axes.spines.right': False})
fig, axs = plt.subplots(1, 2, figsize=(11,4.2), layout='constrained')
for method, group in comparison.groupby('method'):
    axs[0].plot(group.k, group.silhouette, 'o-', label=method)
    axs[1].plot(group.k, group.smallest, 'o-', label=method)
axs[0].set(title='Силуэт для разных способов связи', xlabel='Групп', ylabel='Средний силуэт')
axs[1].set(title='Размер самой малой группы', xlabel='Групп', ylabel='Треков', yscale='log')
for ax in axs:
    ax.legend(frameon=False)
    ax.grid(alpha=.2)
fig.savefig(out / '09_methods.png')
plt.close(fig)

fig, axs = plt.subplots(2, 2, figsize=(11,6), layout='constrained')
for ax, (method, tree) in zip(axs.flat, trees.items()):
    dendrogram(tree, truncate_mode='lastp', p=9, ax=ax, above_threshold_color='#397E91',
               color_threshold=0, leaf_font_size=8)
    ax.set(title=method, ylabel='Высота объединения')
fig.savefig(out / '10_method_trees.png')
plt.close(fig)

labels = cut_tree(trees['ward'], n_clusters=5).ravel() + 1
values = silhouette_samples(D, labels, metric='precomputed')
fig, ax = plt.subplots(figsize=(11,4.5), layout='constrained')
offset = 0
positions = []
for label in np.unique(labels):
    a = np.sort(values[labels == label])
    idx = np.arange(offset, offset + len(a))
    ax.fill_betweenx(idx, 0, a, alpha=.7, label=f'Группа {label}')
    positions.append(offset + len(a)/2)
    offset += len(a)+10
ax.axvline(values.mean(), color='#222222', linestyle='--')
ax.axvline(0, color='#888888', lw=.8)
ax.set(title='Силуэт отдельных треков, Уорд и пять групп', xlabel='Силуэт трека',
       ylabel='Группа', yticks=positions, yticklabels=range(1,6))
fig.savefig(out / '11_object_silhouettes.png')
plt.close(fig)
stats = pd.DataFrame({'cluster': labels, 'silhouette': values}).groupby('cluster').agg(
    size=('silhouette','size'), mean=('silhouette','mean'),
    negative=('silhouette',lambda x: (x < 0).sum()))
stats.to_csv(out / 'object_silhouettes.csv')
print(stats.to_string())

fig, axs = plt.subplots(2, 2, figsize=(11,6), layout='constrained')
for ax, feature, title in zip(axs.flat, ['tempo','energy','acousticness','speechiness'],
                            ['Темп, BPM','Энергия','Акустичность','Речевые фрагменты']):
    ax.boxplot([data.loc[labels==i, feature] for i in range(1,6)], showfliers=False)
    ax.set(title=title, xlabel='Группа', ylabel='Значение признака')
fig.savefig(out / '12_cluster_boxplots.png')
plt.close(fig)

fig, axs = plt.subplots(1, 2, figsize=(11,4.6), layout='constrained')
for ax, points, title in [
    (axs[0], [(1,1),(0,1),(-1,1),(1,-1),(-2,2)], 'Контрольный пример'),
    (axs[1], [(1,.5),(-1,.8),(-1,-.8),(1,-.5)], 'Аргумент в четырёх четвертях'),
]:
    ax.axhline(0,color='#94a3b8'); ax.axvline(0,color='#94a3b8')
    for a,b in points:
        z=ComplexNumber(a,b)
        ax.annotate('',xy=(a,b),xytext=(0,0),arrowprops={'arrowstyle':'->','color':'#397E91'})
        ax.annotate(f'{a:g} {b:+g}i\n{z.argument():+.2f} рад',(a,b),
                    xytext=((-5 if a>0 else 5), (5 if b>0 else -5)),
                    textcoords='offset points', ha=('right' if a>0 else 'left'), va=('bottom' if b>0 else 'top'))
    ax.set(title=title, xlabel='Re', ylabel='Im', aspect='equal', xlim=(-2.5,2.5), ylim=(-2,2.6))
    ax.grid(alpha=.2)
fig.savefig(out / '13_complex_angles.png')
plt.close(fig)

fig = Figure(figsize=(11,4),layout='constrained')
plot_operations(fig, ComplexNumber(-2,1), ComplexNumber(1,-1), -2)
fig.savefig(out / '14_complex_negative.png')

"""Build and execute the FMA proposal notebook entirely from the small local CSV."""
from pathlib import Path
import asyncio
import os
import sys
import nbformat as nbf
from nbclient import NotebookClient
from nbconvert import HTMLExporter

if sys.platform == 'win32' and sys.version_info < (3, 14):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
ROOT = Path(__file__).resolve().parent
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md('''
# FMA: небольшая выборка для курсовой

**Тема:** иерархическая кластеризация музыкальных треков по аудиохарактеристикам.

**Цель:** найти группы похожих композиций, описать их свойства и сравнить жанровый состав.
Практическое применение — просмотр каталога и помощь в составлении музыкальных подборок.

Здесь представлены реальные строки, обоснование отбора и пробный расчёт. Часть задания
про комплексные числа выполняется отдельно. Текущий этап — кластеризация;
классификация жанров остаётся возможным продолжением на следующий год.
''')
md('''
## Шаг 1. Источник и границы выборки

[FMA — Free Music Archive](https://github.com/mdeff/fma) — исследовательский музыкальный архив
с метаданными, жанрами и рассчитанными аудиопризнаками. Происхождение и построение набора
описаны в [статье авторов](https://arxiv.org/abs/1612.01840). Задача не ограничена одной страной;
географические поля не используются. Это не утверждение о российском происхождении треков.

Взяты `tracks.csv` и восемь готовых признаков из `echonest.csv`. Таблицы соединены по
`track_id`. Их целостность проверена по контрольным суммам из официального архива.
Метаданные распространяются по CC BY 4.0; авторы и сделанные преобразования указаны в
`data/ATTRIBUTION.txt`. Аудиофайлы не нужны для табличного расчёта и в папку не включены.

**Это собственная подвыборка FMA с признаками Echonest, а не официальный FMA Small.**
''')
code(r'''
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display, Markdown

ROOT = Path.cwd()
if not (ROOT / 'data' / 'fma_tracks_1000.csv').exists():
    ROOT = ROOT / 'coursework_music'
DATA, OUT = ROOT / 'data', ROOT / 'output'
OUT.mkdir(exist_ok=True)
source = json.loads((DATA / 'source.json').read_text(encoding='utf-8'))
csv = DATA / 'fma_tracks_1000.csv'
assert hashlib.sha256(csv.read_bytes()).hexdigest() == source['sha256_csv']
df = pd.read_csv(csv)
features = source['features']
pd.set_option('display.max_columns', 16)
pd.set_option('display.precision', 3)
plt.rcParams.update({'figure.figsize': (11, 4.5), 'font.size': 11,
    'axes.titlesize': 12, 'axes.titleweight': 'bold', 'axes.titlepad': 12,
    'axes.spines.top': False, 'axes.spines.right': False,
    'savefig.dpi': 160, 'savefig.bbox': 'tight', 'savefig.pad_inches': .15})
print(f'Рабочий CSV: {csv.stat().st_size / 1024:.1f} КиБ. '
      f'Строк: {len(df)}; признаков для кластеризации: {len(features)}.')
''')
md('''
## Шаг 2. Загрузка и проверка данных

1. Оставлены треки с известным основным жанром и конечными значениями восьми
   аудиопризнаков; темп должен быть положительным.
2. Выбраны пять знакомых жанров: **рок, электроника, хип-хоп, фолк и поп**. Для каждого
   после проверки данных доступно не менее 200 треков. Это ограничение учебной задачи,
   а не утверждение, что в FMA существуют только эти жанры.
3. Случайно выбрано по **200 треков на жанр**, без повторений, с `random_state=20`.
   Равные группы упрощают сравнение жанрового состава кластеров и сохраняют примеры
   каждого жанра для будущей классификации. Доли жанров всей музыки по этой выборке не оцениваются.
4. **1 000 треков** — бюджет первого эксперимента: 499 500 пар расстояний, около 3.81 МиБ
   только для массива расстояний float64. Полная память алгоритма больше. SciPy `linkage`
   использует память порядка O(n²): [документация](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html).

Отбор по жанрам задаёт область исследования, но жанр не участвует в расчёте расстояний.
''')
code(r'''
display(df.head(5))
df.info(verbose=True, show_counts=True)

stages = pd.DataFrame({'Этап': ['Все треки FMA', 'Есть признаки Echonest',
    'Есть жанр и допустимые аудиопризнаки', 'Доступны в выбранных пяти жанрах', 'Рабочая выборка'],
    'Треков': [source['original_tracks'], source['echonest_tracks'],
    source['eligible_labeled_tracks'], source['eligible_selected_genres'], len(df)]})
display(stages.style.hide(axis='index'))
display(pd.read_csv(DATA / 'genre_selection.csv').query('selected_tracks > 0')
        .rename(columns={'genre': 'Жанр', 'eligible_tracks': 'Доступно', 'selected_tracks': 'Выбрано'})
        .style.hide(axis='index'))
''')
md('''
## Шаг 3. Проверка признаков и визуализация

Одна строка — один трек. `track_title` и `artist_name` нужны для показа в каталоге,
`genre` — для объяснения результатов. `track_id`, `artist_id`, `original_split` и
`original_subset` сохраняют происхождение записи. В расстояния входят только восемь
числовых аудиопризнаков. ID, жанр и названия в них не включаются.

| Признак | Смысл |
|:---|:---|
| `tempo` | Оценка темпа, ударов в минуту |
| `energy` | Оценка интенсивности и активности звучания |
| `danceability` | Оценка пригодности для танца |
| `acousticness` | Оценка акустичности записи |
| `instrumentalness` | Оценка инструментальности |
| `liveness` | Оценка признаков живого исполнения |
| `speechiness` | Оценка присутствия речи |
| `valence` | Оценка музыкальной позитивности |

Все показатели, кроме темпа, представлены на шкале 0–1. Это оценки аудиоанализатора,
а не измерения эмоционального состояния человека. Перед расчётом стандартизируем признаки,
чтобы темп в BPM не получил преимущество из-за численного масштаба.
''')
code(r'''
display(pd.DataFrame({'Тип': df.dtypes.astype(str), 'Пропусков': df.isna().sum()}))
assert df.track_id.is_unique
assert df[features + ['genre', 'artist_id']].notna().all().all()
assert np.isfinite(df[features]).all().all() and df.tempo.gt(0).all()
assert df[[f for f in features if f != 'tempo']].ge(0).all().all()
assert df[[f for f in features if f != 'tempo']].le(1).all().all()
print('Совпадающих наборов аудиопризнаков:', df.duplicated(features).sum())
print('Исполнителей:', df.artist_id.nunique())
display(df[features].describe().T.round(3))
''')
code(r'''
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout='constrained')
df.genre.value_counts().sort_index().plot.bar(ax=axes[0], color='#397E91', rot=25)
axes[0].set(title='Состав учебной выборки', xlabel='Жанр', ylabel='Количество треков')
for genre, group in df.groupby('genre'):
    axes[1].scatter(group.tempo, group.energy, s=12, alpha=.5, label=genre)
axes[1].set(title='Темп и энергия: исходные данные', xlabel='Темп, BPM', ylabel='Энергия, 0–1')
axes[1].legend(fontsize=8, frameon=False)
fig.savefig(OUT / '01_dataset.png')
plt.show()
display(Markdown('**Наблюдение:** жанры могут пересекаться по аудиопризнакам. '
    'Количество кластеров поэтому не обязано совпадать с количеством жанров.'))
''')
md('''
## Шаг 4. Иерархическая кластеризация

Применяем стандартизацию и метод Уорда с евклидовым расстоянием. Сравниваем разрезы
дерева на 2–8 групп по [среднему силуэту](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html).
Силуэт оценивает разделённость групп; он не является долей правильно определённых жанров.
Выбранное число групп — предварительный результат для этого набора признаков и этой выборки.

Кластеризация исследует структуру всего рабочего набора. Прогноз на независимых данных
здесь не проверяется. Проверку других признаков, способов связи и устойчивости выполним
в основной курсовой. Готовые жанровые метки позволят описать полученные группы.
''')
code(r'''
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from scipy.cluster.hierarchy import linkage, cut_tree, dendrogram
from threadpoolctl import threadpool_limits

scaler = StandardScaler()
X = scaler.fit_transform(df[features])
with threadpool_limits(limits=1):
    Z = linkage(X, method='ward', metric='euclidean')
    partitions = {k: cut_tree(Z, n_clusters=k).ravel() for k in range(2, 9)}
    scores = pd.DataFrame([{'k': k, 'silhouette': silhouette_score(X, labels)}
                          for k, labels in partitions.items()])
best_k = int(scores.loc[scores.silhouette.idxmax(), 'k'])
result = df.copy()
result['cluster'] = partitions[best_k] + 1
display(scores.round(3))
print(f'Предварительный максимум силуэта: {scores.silhouette.max():.3f}; групп: {best_k}.')
display(Markdown('**Ограничение первого расчёта:** силуэт около '
    f'{scores.silhouette.max():.3f} указывает на слабое разделение в выбранном пространстве. '
    'Этот результат требует сравнения признаков и способов связи. Совпадение числа '
    'групп с числом жанров само по себе не доказывает восстановление жанров.'))
''')
code(r'''
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout='constrained')
dendrogram(Z, truncate_mode='lastp', p=15, color_threshold=0,
           above_threshold_color='#397E91', leaf_font_size=8, ax=axes[0])
axes[0].set(title='Дендрограмма: 15 свёрнутых ветвей',
            xlabel='Размер свёрнутой ветви в скобках', ylabel='Высота объединения, Уорд')
axes[1].plot(scores.k, scores.silhouette, 'o-', color='#BE653D')
axes[1].set(title='Сравнение разрезов дерева', xlabel='Количество кластеров',
            ylabel='Средний силуэт', xticks=range(2, 9), ylim=(-.05, 1))
axes[1].grid(alpha=.2)
fig.savefig(OUT / '02_hierarchy.png')
plt.show()
''')
code(r'''
composition = pd.crosstab(result.cluster, result.genre)
composition.index.name = 'Кластер'
display(composition)
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout='constrained')
composition.div(composition.sum(axis=1), axis=0).plot.bar(
    stacked=True, ax=axes[0], rot=0, colormap='Set2')
axes[0].set(title='Жанровый состав кластеров', xlabel='Кластер', ylabel='Доля треков')
axes[0].legend(fontsize=8, frameon=False, loc='upper center',
               bbox_to_anchor=(.5, -.18), ncol=3)
centers = pd.DataFrame(X, columns=features).groupby(result.cluster).mean()
im = axes[1].imshow(centers, cmap='RdBu_r', vmin=-2, vmax=2, aspect='auto')
axes[1].set(title='Средние стандартизированные признаки',
    xticks=range(len(features)), xticklabels=features,
    yticks=range(len(centers)), yticklabels=centers.index, ylabel='Кластер')
axes[1].tick_params(axis='x', labelrotation=60)
fig.colorbar(im, ax=axes[1], label='Отклонение от среднего, σ')
fig.savefig(OUT / '03_cluster_profiles.png')
plt.show()
display(result.groupby('cluster')[features].mean().round(3))
display(Markdown('**Как читать результат:** сопоставляем числовой профиль группы '
    'с её жанровым составом. Название жанра не присваивается кластеру автоматически: '
    'в одной группе могут встречаться разные жанры со схожими характеристиками.'))
''')
md('''
## Шаг 5. Демонстрация поиска похожих треков

Сотрудник выбирает трек из каталога. Программа показывает его известный жанр,
кластер, свойства группы и несколько ближайших по признакам треков той же группы.
Кластеризация формирует группы; поиск ближайших объектов внутри группы — отдельный
расчёт расстояний. Ниже показан прототип результата этого сценария на реальной записи.
Это поиск похожего звучания в выбранных признаках; понравится ли подборка слушателю,
этим экспериментом не проверяется.

Для ручного ввода восьми аудиопризнаков запустите `python music_window.py`. Окно пересчитывает дерево для расширенного набора и показывает результаты на одном полотне Tkinter. Прослушивание потребует отдельно добавить аудиофрагменты. Для демонстрации
кластеризации достаточно каталога, характеристик и результатов поиска.
''')
code(r'''
chosen = 0
cluster = result.loc[chosen, 'cluster']
print('Выбранный трек:')
display(result.loc[[chosen], ['track_title', 'artist_name', 'genre', 'cluster']])
distances = np.linalg.norm(X - X[chosen], axis=1)
candidates = result.index[(result.cluster == cluster) & (result.index != chosen)]
nearest = candidates[np.argsort(distances[candidates])[:5]]
similar = result.loc[nearest, ['track_title', 'artist_name', 'genre', 'cluster']].copy()
similar['distance'] = distances[nearest]
display(similar)
''')
md('''
## 6. Пригодность для следующего года

**Да, эти данные подходят и для учебных задач машинного обучения с учителем.**
Возможное продолжение — классификация пяти жанров по восьми аудиопризнакам.
Жанр тогда станет целевой меткой. Название, ID, номер кластера и жанр нельзя добавлять
во входные признаки такого классификатора.

Для корректной проверки сначала выделяется независимая тестовая часть. Желательно
разделить записи по `artist_id`, чтобы один исполнитель не попадал и в обучение,
и в тест. Разбиение проверяется на наличие всех пяти жанров. Стандартизация и подбор
параметров выполняются только на обучающей части. Можно начать с простого базового
классификатора и затем сравнить модели по macro-F1, balanced accuracy и матрице ошибок.

1 000 треков достаточно для первого учебного сравнения, но не гарантирует высокой
точности и не заменяет большую обучающую базу для нейросетей. Сохранены 503 разных
исполнителя. При необходимости ту же схему можно расширить данными FMA позже.
Ранее просмотренный кластерный анализ не следует выдавать за независимую проверку
будущего классификатора; протокол его оценки согласуем отдельно.
''')
md('''
## 7. Обоснование преподавателю и источники

> Я выбрала FMA, потому что в нём каждому треку соответствуют числовые аудиопризнаки,
> название и известный жанр. Иерархическая кластеризация позволяет исследовать
> сходство звучания и показать структуру объединения на дендрограмме. Для первого
> расчёта я взяла по 200 случайных треков пяти жанров. Жанры используются для анализа
> состава найденных групп. Практический результат — каталог, в котором можно выбрать
> композицию и найти близкие по характеристикам треки. Эти же признаки и жанровые метки
> позволят в следующем году перейти к задаче классификации.

1. [Defferrard et al. FMA: A Dataset For Music Analysis, ISMIR 2017](https://arxiv.org/abs/1612.01840).
2. [FMA: состав данных, лицензия и исходные таблицы](https://github.com/mdeff/fma).
3. [SciPy: linkage](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html).
4. [scikit-learn: silhouette_score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html).

Запуск без интернета: открыть ноутбук в папке `coursework_music` и выполнить ячейки
по порядку. Сведения об отборе и исходных файлах — `data/source.json`.
Пересоздание выборки из источника — `python prepare_dataset.py` (нужен интернет).
''')
code(r'''
result.to_csv(OUT / 'tracks_with_clusters.csv', index=False, encoding='utf-8-sig')
scores.to_csv(OUT / 'silhouette.csv', index=False)
composition.to_csv(OUT / 'cluster_genres.csv', encoding='utf-8-sig')
similar.to_csv(OUT / 'similar_tracks_example.csv', index=False, encoding='utf-8-sig')
from importlib.metadata import version
run = {'features': features, 'best_k': best_k,
       'silhouette': float(scores.silhouette.max()), 'rows': len(df),
       'versions': {p: version(p) for p in ['pandas', 'numpy', 'scipy', 'scikit-learn']}}
(OUT / 'run.json').write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding='utf-8')
print('Результаты сохранены в output. Исходный CSV не изменялся.')
''')


md('''
## Дополнительный эксперимент. Можно ли улучшить кластеры?

Исходный метод Уорда при пяти группах даёт силуэт 0,153. Проверяем 105 комбинаций:
пять способов подготовки аудиопризнаков, три способа связи и разрезы на 2–8 групп.
Подготовка включает исходную стандартизацию, логарифмирование четырёх признаков,
PCA с сохранением 95% и 85% дисперсии и уменьшение вклада акустичности и энергии.
Жанр не участвует в подборе. Для просмотра каталога задаём рабочие границы
от 40 до 650 треков в каждой группе.

Силуэт считаем дважды. Первый раз в координатах конкретного варианта, второй раз
в одних и тех же восьми стандартизированных координатах. Общая шкала помогает
сравнить разбиения, когда само преобразование меняет расстояния.

Для выбранных вариантов заново строим кластеры на десяти подвыборках по 800 треков
с фиксированным seed. ARI сравнивает разбиение подвыборки с ограничением исходного
разбиения на те же записи. Значение 1 соответствует совпадению разбиений с учётом
перестановки номеров групп. Это проверка чувствительности на текущем FMA, а не
проверка на новом каталоге.
''')
code(r'''
from compare_clusters import PREPARATIONS, save_comparison

sweep, comparison, comparison_figure = save_comparison(df, features, OUT)
print(f'Проверено комбинаций: {len(sweep)}')
display(comparison.assign(подготовка=comparison.prep.map(PREPARATIONS))[
    ['role', 'подготовка', 'method', 'k', 'sizes', 'silhouette_common',
     'silhouette_local', 'ari_median', 'ari_min', 'ari_max']].round(3))
plt.show()
''')
md('''
При пяти группах альтернативы не улучшили базовый результат. Для четырёх групп
PCA (95% дисперсии, семь компонент) и полная связь дали силуэт 0,159 на общей шкале
и 0,168 в собственных координатах. Медиана ARI снизилась с 0,468 до 0,229.
Небольшой выигрыш по силуэту сопровождается заметным снижением устойчивости,
поэтому для демонстрации каталога оставляем Уорда и пять групп.

Источники: [силуэт](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html),
[скорректированный индекс Рэнда](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.adjusted_rand_score.html).
''')

if __name__ == '__main__':
    for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
        os.environ.setdefault(key, '1')
    nb = nbf.v4.new_notebook(cells=cells, metadata={
        'kernelspec': {'name': 'python3', 'display_name': 'Python 3', 'language': 'python'},
        'language_info': {'name': 'python'}})
    print('Executing FMA notebook...', flush=True)
    NotebookClient(nb, timeout=180, kernel_name='python3',
                   resources={'metadata': {'path': str(ROOT)}}).execute()
    nbf.validate(nb)
    nbf.write(nb, ROOT / '01_fma_dataset.ipynb')
    exporter = HTMLExporter(template_name='lab', exclude_input=True,
                            exclude_input_prompt=True, exclude_output_prompt=True)
    html, _ = exporter.from_notebook_node(nb)
    (ROOT / '01_fma_dataset.html').write_text(html, encoding='utf-8')
    print('Executed and saved FMA notebook and HTML.', flush=True)

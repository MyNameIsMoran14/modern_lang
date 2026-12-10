"""Build and execute the short Yambda dataset proposal, using local source files."""
from pathlib import Path
import asyncio
import os
import sys

if sys.platform == 'win32' and sys.version_info < (3, 14):
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import nbformat as nbf
from nbclient import NotebookClient
from nbconvert import HTMLExporter

ROOT = Path(__file__).resolve().parent
cells = []


def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbf.v4.new_code_cell(text.strip()))


md('''
# Yambda: выбор данных для курсовой

**Практическая задача:** иерархическая кластеризация пользователей Яндекс Музыки
по поведению при оценивании треков.

**Исследовательский вопрос:** какие группы пользователей можно выделить по активности
оценивания, соотношению реакций и способу обращения к музыке?

В ноутбуке показаны исходные записи, построение признаков, обоснование подвыборки
и пробный расчёт. Это материал для согласования датасета; окончательный выбор
модели и интерфейс относятся к следующему этапу курсовой.
''')

md('''
## 1. Почему выбран Yambda и какая часть используется

Yambda опубликован Яндексом на основе данных Яндекс Музыки. Происхождение описано
в [статье авторов, 2025](https://arxiv.org/abs/2505.22238).
В работе корректно говорить **«данные российского музыкального сервиса»**:
страна каждого пользователя в выбранных таблицах не указана.

Из версии **Yambda-50M** взяты четыре полные таблицы реакций. Их структура описана
в [карточке датасета](https://huggingface.co/datasets/yandex/yambda).

| Файл | Действие | Зачем нужен |
|:---|:---|:---|
| `likes.parquet` | Поставлен лайк | Положительные оценки |
| `dislikes.parquet` | Поставлен дизлайк | Отрицательные оценки |
| `unlikes.parquet` | Отменён лайк | Изменение ранее поставленной оценки |
| `undislikes.parquet` | Отменён дизлайк | Изменение ранее поставленной оценки |

**Обоснование:** реакции позволяют получить понятные числовые признаки поведения.
Для них не требуется загружать прослушивания и аудиоэмбеддинги. Сначала сохраняются
все записи выбранных четырёх таблиц; затем отбираются целые пользовательские профили.
Это содержательный отбор типов событий, а не случайная выборка всех событий Yambda.

По карточке автора вся версия 50M охватывает 10 000 пользователей. Числа для нашей
части вычисляются ниже. Лицензия и карточка сохранены в `data`, версия — в `source.json`.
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
if not (ROOT / 'data' / 'source.json').exists():
    ROOT = ROOT / 'coursework_music'
DATA, OUT = ROOT / 'data', ROOT / 'output' / 'selection'
OUT.mkdir(parents=True, exist_ok=True)
SEED, SAMPLE_SIZE, MIN_RATINGS = 20, 500, 20
KINDS = ['likes', 'dislikes', 'unlikes', 'undislikes']
NAMES = ['Лайк', 'Дизлайк', 'Отмена лайка', 'Отмена дизлайка']
COLORS = ['#3366A3', '#C46542', '#55978E', '#8A709B']
pd.set_option('display.max_columns', 12)
pd.set_option('display.precision', 3)
plt.rcParams.update({'figure.figsize': (11, 4.5), 'figure.dpi': 110,
    'font.size': 11, 'axes.spines.top': False, 'axes.spines.right': False,
    'axes.titleweight': 'bold', 'axes.titlesize': 12, 'axes.titlepad': 12,
    'savefig.dpi': 160, 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.15})
source = json.loads((DATA / 'source.json').read_text(encoding='utf-8'))
for record in source['files']:
    assert hashlib.sha256((DATA / record['file']).read_bytes()).hexdigest() == record['sha256']
print('Контрольные суммы исходных файлов совпали. Версия:', source['revision'])
''')

code(r'''
tables = {kind: pd.read_parquet(DATA / f'{kind}.parquet') for kind in KINDS}
overview = pd.DataFrame([{
    'Тип реакции': name, 'Событий': len(tables[kind]),
    'Пользователей': tables[kind]['uid'].nunique(),
    'Треков': tables[kind]['item_id'].nunique(),
    'Размер, МиБ': (DATA / f'{kind}.parquet').stat().st_size / 1024**2
} for kind, name in zip(KINDS, NAMES)])
display(overview.style.hide(axis='index').format({'Размер, МиБ': '{:.2f}'}))
events = pd.concat([frame.assign(event_type=kind)
                    for kind, frame in tables.items()], ignore_index=True)
display(Markdown(
    f"**Фактически загружено:** {len(events):,} событий, "
    f"{events.uid.nunique():,} пользователей и {events.item_id.nunique():,} треков. "
    f"Четыре исходных файла занимают {overview['Размер, МиБ'].sum():.2f} МиБ. "
    "Пользователи и треки повторяются между таблицами: их количества нельзя складывать."
))
''')

md('''
## 2. Как выглядят реальные записи

**Одна строка — одно действие пользователя с треком.** Ниже показаны по две реальные
записи каждого типа. Они нужны для знакомства со структурой, а не для обучения.

| Поле | Смысл и роль |
|:---|:---|
| `uid` | Обезличенный номер пользователя; ключ группировки |
| `item_id` | Обезличенный номер трека; позволяет посчитать разные треки |
| `timestamp` | Относительное время с шагом 5 секунд; сохраняем порядок событий |
| `is_organic` | 1 — органическое действие, 0 — через рекомендации |
| `event_type` | Тип реакции, добавленный нами по имени файла |

Определения полей: [карточка Yambda](https://huggingface.co/datasets/yandex/yambda).
Номера пользователей и треков не включаются в расчёт расстояний. В выбранных файлах
нет названий песен, жанров и возраста слушателей. Отмена оценки — отдельное событие,
а не текущая оценка трека.
''')

code(r'''
examples = pd.concat([frame.head(2).assign(event_type=kind)
                      for kind, frame in tables.items()], ignore_index=True)
display(examples[['uid', 'item_id', 'timestamp', 'is_organic', 'event_type']])
''')

code(r'''
fig, ax = plt.subplots(layout='constrained')
values = overview['Событий'].to_numpy()
bars = ax.barh(NAMES, values, color=COLORS)
ax.bar_label(bars, labels=[f'{v:,}'.replace(',', ' ') for v in values], padding=6)
ax.invert_yaxis()
ax.set(xlabel='Количество событий', title='Состав выбранной части Yambda',
       xlim=(0, values.max() * 1.22))
ax.ticklabel_format(axis='x', style='plain')
fig.savefig(OUT / '01_reactions.png')
plt.show()
display(Markdown('**Наблюдение:** лайки преобладают, но отмены и отрицательные оценки '
                 'тоже представлены. Поэтому сохраняем все четыре типа действий.'))
''')

md('''
## 3. Проверка качества

Проверяем типы, пропуски, допустимые значения флага и полные совпадения записей.
Совпадающие строки сохраняем в этой демонстрации: без уникального номера события
нельзя установить, относятся ли они к повторной регистрации или разным действиям
в одном временном интервале. Их влияние нужно отдельно проверить в основной работе.
''')

code(r'''
quality = pd.DataFrame([{
    'Таблица': kind, 'Пропущено значений': frame.isna().sum().sum(),
    'Повторов сверх первого': frame.duplicated().sum(),
    'Некорректный is_organic': (~frame.is_organic.isin([0, 1])).sum()
} for kind, frame in tables.items()])
display(quality.style.hide(axis='index'))
display(events.dtypes.astype(str).rename('Тип данных').to_frame())
assert events.notna().all().all()
assert events.is_organic.isin([0, 1]).all()
duplicate_count = int(quality['Повторов сверх первого'].sum())
display(Markdown(f'Полных повторов сверх первого: **{duplicate_count:,} '
                 f'({duplicate_count / len(events):.2%})**. Пропусков нет; '
                 'заполнять значения искусственно не требуется.'))
''')

md('''
## 4. От событий к объектам кластеризации

**Один объект кластеризации — один пользователь.** Его профиль строится по всем
его событиям в четырёх выбранных таблицах. Обозначим их общее число через `N`,
количество лайков и дизлайков — через `L` и `D`, отмен — через `U`.

| Признак | Расчёт | Что сравниваем |
|:---|:---|:---|
| `log_reaction_count` | ln(1 + N) | Активность оценивания; логарифм уменьшает разброс |
| `dislike_share` | D / (L + D) | Долю отрицательных оценок среди поставленных |
| `undo_share` | U / N | Долю действий отмены среди всех реакций |
| `organic_share` | Среднее `is_organic` | Долю органических реакций |
| `unique_track_share` | Число разных треков / N | Разнообразие треков в событиях оценивания |

Это **производные признаки**, а не готовые столбцы автора. Доля отмен не равна
вероятности отмены конкретной оценки. Активность оценивания не равна времени
прослушивания. При `L + D = 0` доля дизлайков не определена; такие пользователи
не проходят последующий отбор.
''')

code(r'''
profiles = pd.crosstab(events.uid, events.event_type).reindex(columns=KINDS, fill_value=0)
profiles.columns.name = None
profiles['reaction_count'] = profiles[KINDS].sum(axis=1)
profiles['rating_count'] = profiles.likes + profiles.dislikes
profiles['dislike_share'] = profiles.dislikes / profiles.rating_count.replace(0, np.nan)
profiles['undo_share'] = (profiles.unlikes + profiles.undislikes) / profiles.reaction_count
profiles['organic_share'] = events.groupby('uid').is_organic.mean()
profiles['unique_track_share'] = events.groupby('uid').item_id.nunique() / profiles.reaction_count
profiles['log_reaction_count'] = np.log1p(profiles.reaction_count)
features = ['log_reaction_count', 'dislike_share', 'undo_share',
            'organic_share', 'unique_track_share']
feature_names = ['Активность, ln(1+N)', 'Доля дизлайков', 'Доля отмен',
                 'Доля органических реакций', 'Разные треки / реакции']
print('Пример рассчитанных профилей (uid остаётся индексом):')
display(profiles[['reaction_count', 'rating_count'] + features].head(5))
assert profiles.reaction_count.sum() == len(events)
''')

md('''
## 5. Почему для демонстрации выбраны 500 пользователей

1. **Не менее 20 поставленных оценок** (`likes + dislikes`). При одной оценке доля
   дизлайков принимает только 0 или 1. Порог уменьшает влияние очень коротких историй;
   это рабочее решение, а не доказанная граница статистической надёжности.
2. **Случайные 500 пользователей без повторений**, `random_state=20`. Не берём первые
   строки файлов: они упорядочены по пользователю и времени, а истории могут оборваться.
3. **Сохраняем все доступные реакции выбранных пользователей** из четырёх таблиц.
   Полная история прослушиваний в эту часть не входит.

500 объектов достаточно для быстрого пробного расчёта и просмотра дендрограммы.
Это вычислительный бюджет демонстрации, а не оценка необходимого размера выборки
для всех слушателей. В основной работе проверим другие размеры и пороги.
Ниже видно, как меняется охват при порогах 10, 20 и 50 оценок.
''')

code(r'''
thresholds = pd.DataFrame([{'Минимум оценок': t,
    'Подходящих пользователей': int(profiles.rating_count.ge(t).sum()),
    'Доля пользователей с реакциями, %': profiles.rating_count.ge(t).mean() * 100
} for t in [10, 20, 50]])
display(thresholds.style.hide(axis='index').format({'Доля пользователей с реакциями, %': '{:.1f}'}))
eligible = profiles.loc[profiles.rating_count >= MIN_RATINGS].copy()
assert len(eligible) >= SAMPLE_SIZE, 'Недостаточно пользователей для заданного размера.'
sample = eligible.sample(n=SAMPLE_SIZE, random_state=SEED).sort_index().copy()
selected_events = events.loc[events.uid.isin(sample.index)].copy()
display(pd.DataFrame({'Этап': ['Все пользователи четырёх таблиц',
    f'Не менее {MIN_RATINGS} оценок', 'Демонстрационная выборка'],
    'Пользователей': [len(profiles), len(eligible), len(sample)]}).style.hide(axis='index'))
print(f'Сохранено событий выбранных пользователей: {len(selected_events):,}')
assert len(selected_events) == sample.reaction_count.sum()
assert sample.index.is_unique and np.isfinite(sample[features]).all().all()
''')

code(r'''
n_values = [SAMPLE_SIZE, len(eligible), len(profiles)]
cost = pd.DataFrame({'Объектов': n_values})
cost['Пар расстояний'] = cost['Объектов'] * (cost['Объектов'] - 1) // 2
cost['Только расстояния float64, МиБ'] = cost['Пар расстояний'] * 8 / 1024**2
display(cost.style.hide(axis='index').format({'Только расстояния float64, МиБ': '{:.2f}'}))
''')

md('''
В таблице оценён только объём массива попарных расстояний; полное потребление памяти
выше. Реализация иерархической кластеризации SciPy использует память порядка
`O(n²)` — это объясняет ограничение числа **пользователей**, а не произвольное
обрезание числа событий. [Документация SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html).

**Проверка отбора:** сравним распределения признаков у выбранных 500 пользователей
и у всех пользователей, прошедших тот же порог. Близость этих распределений ещё
не означает представительность относительно всей аудитории Яндекс Музыки.
''')

code(r'''
comparison = pd.DataFrame({
    'Признак': feature_names,
    'Среднее: доступная группа': eligible[features].mean().to_numpy(),
    'Среднее: выборка': sample[features].mean().to_numpy(),
    'Сдвиг среднего / σ группы': (
        (sample[features].mean() - eligible[features].mean()) /
        eligible[features].std().replace(0, np.nan)).to_numpy()
})
display(comparison.style.hide(axis='index').format(precision=3))
fig, axes = plt.subplots(2, 3, figsize=(11, 6), layout='constrained')
for ax, feature, title in zip(axes.flat, features, feature_names):
    for frame, label, color in [(eligible, 'Все подходящие', '#3366A3'),
                                 (sample, 'Выборка 500', '#C46542')]:
        values = np.sort(frame[feature].to_numpy())
        ax.step(values, np.arange(1, len(values) + 1) / len(values),
                where='post', label=label, color=color, linewidth=1.6)
    ax.set(title=title, ylabel='Накопленная доля', ylim=(0, 1.03))
    ax.grid(alpha=0.15)
axes.flat[-1].axis('off')
axes.flat[-1].legend(*axes.flat[0].get_legend_handles_labels(), loc='center', frameon=False)
fig.suptitle('Распределения признаков: доступная группа и выборка', fontsize=13)
fig.savefig(OUT / '02_sampling.png')
plt.show()
max_shift = comparison['Сдвиг среднего / σ группы'].abs().max()
display(Markdown(f'Максимальный сдвиг среднего среди пяти признаков — **{max_shift:.3f} σ**. '
    'Средние близки; графики позволяют дополнительно сравнить распределения целиком. '
    'Это проверка конкретной выборки, а не доказательство отсутствия смещения.'))
''')

md('''
## 6. Пробная иерархическая кластеризация

Проверяем, можно ли выполнить выбранный метод на подготовленных профилях.
Приводим пять признаков к сопоставимому масштабу с помощью стандартизации
и строим дерево методом Уорда с евклидовым расстоянием.
Идентификаторы и число поставленных оценок отдельно в модель не добавляются.

Для разбиений на 2–6 групп рассчитаем
[коэффициент силуэта](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html).
Это внутренняя оценка разделения групп, **не процент правильных ответов**.
Лучший вариант в таком небольшом переборе — предварительный результат.
Мы исследуем один набор объектов, поэтому здесь нет задачи предсказания на тестовой
выборке. Обобщение на новые данные этим расчётом не проверяется.
''')

code(r'''
from scipy.cluster.hierarchy import linkage, cut_tree, dendrogram
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from threadpoolctl import threadpool_limits

scaler = StandardScaler()
X = scaler.fit_transform(sample[features])
with threadpool_limits(limits=1):
    Z = linkage(X, method='ward', metric='euclidean')
    labels_by_k = {k: cut_tree(Z, n_clusters=k).ravel() for k in range(2, 7)}
    scores = pd.DataFrame([{'Число групп': k, 'Силуэт': silhouette_score(X, labels)}
                          for k, labels in labels_by_k.items()])
best_k = int(scores.loc[scores['Силуэт'].idxmax(), 'Число групп'])
best_score = float(scores['Силуэт'].max())
sample['cluster'] = labels_by_k[best_k] + 1
display(scores.style.hide(axis='index').format({'Силуэт': '{:.3f}'}))
print(f'В этом переборе: {best_k} группы; силуэт = {best_score:.3f}.')
''')

code(r'''
fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), layout='constrained',
                         gridspec_kw={'width_ratios': [1.65, 1]})
dendrogram(Z, truncate_mode='lastp', p=15, show_leaf_counts=True,
           color_threshold=0, above_threshold_color='#3366A3', ax=axes[0], leaf_font_size=9)
axes[0].set(title='Дендрограмма: 15 свёрнутых ветвей',
            xlabel='Лист / размер свёрнутой ветви в скобках', ylabel='Высота объединения, Уорд')
axes[1].plot(scores['Число групп'], scores['Силуэт'], 'o-', color='#C46542')
axes[1].set(title='Сравнение числа групп', xlabel='Количество кластеров',
            ylabel='Средний силуэт', xticks=range(2, 7), ylim=(-0.05, 1))
axes[1].grid(alpha=0.2)
fig.savefig(OUT / '03_clustering.png')
plt.show()
''')

code(r'''
readable = ['reaction_count', 'dislike_share', 'undo_share', 'organic_share', 'unique_track_share']
cluster_summary = sample.groupby('cluster')[readable].mean()
cluster_summary.insert(0, 'Пользователей', sample.groupby('cluster').size())
cluster_summary.index.name = 'Кластер'
print('Средние значения в исходных единицах (доли от 0 до 1):')
display(cluster_summary.round(3))
scaled = pd.DataFrame(X, index=sample.index, columns=feature_names)
scaled['Кластер'] = sample.cluster
means = scaled.groupby('Кластер').mean()
fig, ax = plt.subplots(figsize=(11, 4.5), layout='constrained')
limit = max(1, np.abs(means.to_numpy()).max())
im = ax.imshow(means, cmap='RdBu_r', vmin=-limit, vmax=limit, aspect='auto')
ax.set(xticks=range(len(features)), xticklabels=['Активность\nln(1+N)', 'Доля\nдизлайков',
    'Доля\nотмен', 'Доля органических\nреакций', 'Разные треки /\nреакции'],
    yticks=range(len(means)), yticklabels=[f'Кластер {i}' for i in means.index],
    title='Профили кластеров: средние стандартизированные признаки')
for i in range(len(means)):
    for j in range(len(features)):
        value = means.iloc[i, j]
        ax.text(j, i, f'{value:.2f}', ha='center', va='center',
                color='white' if abs(value) > limit * 0.6 else '#17212C')
fig.colorbar(im, ax=ax, label='Отклонение от среднего выборки, σ')
fig.savefig(OUT / '04_cluster_profiles.png')
plt.show()
undo_cluster = int(cluster_summary['undo_share'].idxmax())
undo_mean = cluster_summary.loc[undo_cluster, 'undo_share']
display(Markdown(f'В этом расчёте кластер **{undo_cluster}** имеет самую высокую '
    f'среднюю долю отмен: **{undo_mean:.1%}** реакций пользователя. '
    'Это характеристика действий с оценками; она не определяет музыкальный вкус.'))
''')

md('''
## 7. Вывод для согласования темы

> Для практической части я выбрала открытые данные Yambda от Яндекса. Моя задача —
> выделить группы пользователей с похожим поведением при оценивании музыки.
> Для этого я использую четыре таблицы: лайки, дизлайки и отмены этих оценок.
> Из событий строю пять числовых признаков каждого пользователя. Для первого
> эксперимента случайно выбираю 500 пользователей с не менее чем 20 поставленными
> оценками, сохраняя все их реакции в выбранных таблицах. Такой объём позволяет
> быстро выполнить иерархическую кластеризацию и наглядно показать дендрограмму.
> Данные, правила отбора и результаты расчёта представлены в ноутбуке.

**Почему датасет подходит:** есть реальные события, понятный объект кластеризации,
вычисляемые признаки, воспроизводимый отбор и возможность применить заданный метод.

**Границы задачи:** полученные группы описывают оценивание музыки. По этим признакам
нельзя назвать любимые жанры, определить страну пользователя или измерить его
время прослушивания. Выборка относится только к пользователям с достаточным числом
оценок. Она не доказывает наличие тех же групп у всей аудитории сервиса.

**Следующий этап:** проверить влияние совпадающих записей, порога активности,
набора признаков и случайного отбора; сравнить способы объединения кластеров.
Признаки могут быть связаны между собой — перед окончательным выбором нужна
проверка корреляций. Для интерфейса можно показывать профиль введённого пользователя,
его группу и её характеристики; способ обработки нового профиля описывается отдельно.
''')

code(r'''
display(Markdown(
    f'**Результат проверки:** из {len(profiles):,} пользователей с реакциями '
    f'{len(eligible):,} прошли порог. Выбраны {len(sample)} пользователей '
    f'и все их {len(selected_events):,} событий в четырёх таблицах. '
    f'Пробный расчёт выполнен; максимум силуэта среди 2–6 групп — **{best_score:.3f}** '
    f'при **{best_k} группах**. Это подтверждает техническую применимость метода; '
    'окончательная интерпретация и устойчивость групп ещё требуют исследования.'
))
''')

md('''
## 8. Источники и воспроизводимость

1. [Yandex. Yambda — карточка и файлы](https://huggingface.co/datasets/yandex/yambda).
   Описание таблиц и полей; локальная версия указана в `data/source.json`.
2. [Ploshkin A. et al. Yambda-5B, 2025](https://arxiv.org/abs/2505.22238).
   Происхождение данных и назначение набора.
3. [SciPy: linkage](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html).
   Метод Уорда и вычислительная сложность.
4. [scikit-learn: silhouette_score](https://scikit-learn.org/stable/modules/generated/sklearn.metrics.silhouette_score.html).
   Внутренняя оценка кластеризации.

Все ссылки проверены 09.12.2026. Числа и рисунки в этом ноутбуке рассчитаны из
локальных файлов. **Запуск:** открыть ноутбук в этой папке, выбрать Python и выполнить
все ячейки сверху вниз. Загрузка из интернета при выполнении не требуется.
Следующая ячейка сохраняет подвыборку, результаты и параметры в `output/selection`.
''')

code(r'''
import platform
from importlib.metadata import version

profiles.to_csv(OUT / 'all_user_profiles.csv', encoding='utf-8-sig')
sample.to_csv(OUT / 'selected_users_500.csv', encoding='utf-8-sig')
selected_events.to_parquet(OUT / 'selected_reactions.parquet', index=False)
examples.to_csv(OUT / 'source_examples.csv', index=False, encoding='utf-8-sig')
scores.to_csv(OUT / 'silhouette.csv', index=False, encoding='utf-8-sig')
comparison.to_csv(OUT / 'sample_comparison.csv', index=False, encoding='utf-8-sig')
manifest = {'source': source['source'], 'source_revision': source['revision'],
    'files': KINDS, 'minimum_ratings': MIN_RATINGS, 'sample_size': len(sample),
    'random_state': SEED, 'selection': 'uniform users without replacement; all their reaction rows',
    'duplicate_policy': 'retained; sensitivity not yet evaluated',
    'users_with_reactions': len(profiles), 'eligible_users': len(eligible),
    'selected_events': len(selected_events), 'features': features,
    'selected_uids': [int(uid) for uid in sample.index],
    'preliminary_k': best_k, 'preliminary_silhouette': best_score,
    'python': platform.python_version(),
    'packages': {name: version(name) for name in ['pandas', 'numpy', 'pyarrow',
        'matplotlib', 'scipy', 'scikit-learn']}}
(OUT / 'selection_manifest.json').write_text(
    json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
print('Подвыборка, таблицы и рисунки сохранены в output/selection.')
''')


def main():
    # Avoid oversubscribed BLAS on classroom PCs. Does not change the calculation.
    os.environ.setdefault('OMP_NUM_THREADS', '1')
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    os.environ.setdefault('MKL_NUM_THREADS', '1')
    nb = nbf.v4.new_notebook(cells=cells, metadata={
        'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
        'language_info': {'name': 'python', 'file_extension': '.py'},
    })
    print('Executing notebook...', flush=True)
    NotebookClient(nb, timeout=180, kernel_name='python3',
                   resources={'metadata': {'path': str(ROOT)}}).execute()
    nbf.validate(nb)
    dest = ROOT / '01_yambda_dataset.ipynb'
    nbf.write(nb, dest)
    exporter = HTMLExporter(template_name='lab')
    exporter.exclude_input = True
    exporter.exclude_input_prompt = True
    exporter.exclude_output_prompt = True
    html, _ = exporter.from_notebook_node(nb)
    (ROOT / '01_yambda_dataset.html').write_text(html, encoding='utf-8')
    print(f'Saved executed notebook and HTML preview: {dest}', flush=True)


if __name__ == '__main__':
    main()

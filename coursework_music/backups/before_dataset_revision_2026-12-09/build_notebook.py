"""Build and execute the introductory coursework notebook."""
from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parent
cells = []
def md(s):
    cells.append(nbf.v4.new_markdown_cell(s.strip()))
def code(s):
    cells.append(nbf.v4.new_code_cell(s.strip()))

md('''
# Выбор данных для курсовой работы
## Иерархическая кластеризация пользователей Яндекс Музыки

**Датасет: Yambda-50M, автор — Яндекс.** Предлагаемая тема практической части: «Иерархическая кластеризация пользователей Яндекс Музыки по поведению при оценивании треков».

Здесь собраны исходные данные, первые строки, проверка качества, числовые профили пользователей и небольшой пробный расчёт. Это подготовка музыкальной части курсовой. Задание о классе комплексных чисел выполняется отдельно.

**Что исследуем:** похожим ли образом пользователи ставят и отменяют оценки музыке. Это кластеризация поведения; она сама по себе не определяет любимые жанры или сходство звучания треков.
''')
md('''
## Источники и варианты

| Вариант | Что можно исследовать | Решение |
|---|---|---|
| [Yambda от Яндекса](https://huggingface.co/datasets/yandex/yambda) | Реакции пользователей на музыку | Выбран российский источник |
| [FMA](https://github.com/mdeff/fma) | Сходство треков по звуковым признакам | Исследовательская альтернатива без ограничения одной страной |
| [Spotify Tracks](https://huggingface.co/datasets/maharshipandya/spotify-tracks-dataset) | Сходство аудиопризнаков | Рассмотрен, для этой работы не используется |

[Сообщение Яндекса о публикации](https://www.yandex.ru/company/news/03-28-05-2025) подтверждает происхождение данных. Описание и методология опубликованы в [статье авторов](https://arxiv.org/abs/2505.22238).

Российский источник не означает, что все пользователи или исполнители из России: гражданство и страна здесь не установлены. Названия композиций, исполнителей и демографические сведения для выбранного анализа не нужны.
''')
md('''
## Какая часть Yambda загружена

Взята версия **50M**, но локально загружены только четыре полные таблицы реакций: `likes`, `dislikes`, `unlikes`, `undislikes`. Это не все 50 миллионов событий. Прослушивания (`listens`) и аудиоэмбеддинги не загружались.

По карточке автора Yambda-50M включает 10 000 пользователей, 934 057 треков и 46 467 212 прослушиваний. Фактическое число объектов в наших четырёх файлах вычисляется ниже; оно может отличаться от охвата всей версии.

Источник распространяется с лицензией Apache 2.0; автор указывает научное и исследовательское назначение. Копии карточки и лицензии находятся в `data`, версия и контрольные суммы — в `data/source.json`.
''')
code('''
from pathlib import Path
import json
import hashlib
import io
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from IPython.display import display

# Работает при запуске из папки курсовой и из корня modern_lang.
ROOT = Path.cwd()
if not (ROOT / 'data' / 'likes.parquet').exists():
    ROOT = ROOT / 'coursework_music'
DATA = ROOT / 'data'
OUTPUT = ROOT / 'output'
OUTPUT.mkdir(exist_ok=True)
pd.set_option('display.max_columns', 20)
pd.set_option('display.precision', 4)

sources = json.loads((DATA / 'source.json').read_text(encoding='utf-8'))
for record in sources['files']:
    actual = hashlib.sha256((DATA / record['file']).read_bytes()).hexdigest()
    assert actual == record['sha256'], f"Изменён исходный файл: {record['file']}"
print('Источник:', sources['source'])
print('Версия:', sources['revision'])
print('Дата загрузки:', sources['download_date'])
''')
code('''
tables = {kind: pd.read_parquet(DATA / f'{kind}.parquet')
          for kind in ['likes', 'dislikes', 'unlikes', 'undislikes']}
counts = pd.DataFrame([
    {'Таблица': kind, 'Строк': len(frame), 'Столбцов': frame.shape[1],
     'Пользователей': frame['uid'].nunique(), 'Треков': frame['item_id'].nunique()}
    for kind, frame in tables.items()
])
display(counts)
events = pd.concat([frame.assign(event_type=kind) for kind, frame in tables.items()], ignore_index=True)
print(f'Всего загружено реакций: {len(events):,}')
print(f'Уникальных пользователей: {events.uid.nunique():,}')
print(f'Уникальных треков: {events.item_id.nunique():,}')
print(f'Размер исходных Parquet: {sum((DATA / r["file"]).stat().st_size for r in sources["files"]) / 1024**2:.2f} МиБ')
''')
md('''
## Первые строки исходных данных

Одна строка — одно действие пользователя с треком. Первые строки удобны для просмотра структуры, но не являются случайной выборкой: файлы упорядочены по пользователю и времени.

| Поле | Смысл | Использование |
|---|---|---|
| `uid` | Обезличенный идентификатор пользователя | Группировка; не числовой признак расстояния |
| `item_id` | Обезличенный идентификатор трека | Подсчёт уникальных треков |
| `timestamp` | Относительное время с шагом 5 секунд | Порядок событий; не календарная дата Unix |
| `is_organic` | 1 — органическое действие; 0 — через рекомендации | Доля органических реакций |
| `event_type` | Тип реакции, добавленный из имени файла | Подсчёт оценок и отмен |

`unlikes` означает отмену лайка, `undislikes` — отмену дизлайка. Это события, а не итоговое состояние оценки.
''')
code('''
print('Первые 10 лайков:')
display(tables['likes'].head(10))
print('Примеры каждого типа реакции:')
display(pd.concat([frame.head(3).assign(event_type=kind)
                   for kind, frame in tables.items()], ignore_index=True))
tables['likes'].head(20).to_csv(OUTPUT / 'likes_first20.csv', index=False, encoding='utf-8-sig')
''')
md('''
## Типы, пропуски и диапазоны

Идентификаторы нельзя включать в евклидово расстояние: близкие номера не означают похожих пользователей. Проверим наличие пропусков и допустимые значения флага. Полные повторы строк покажем, но автоматически удалять не будем: время округлено, и совпадение записей требует отдельного анализа.
''')
code('''
buffer = io.StringIO()
events.info(buf=buffer)
print(buffer.getvalue())
display(pd.DataFrame({'Тип': events.dtypes.astype(str), 'Пропусков': events.isna().sum()}))
display(events.select_dtypes(include='number').describe().T)
print('Полных повторов строк:', events.duplicated().sum())
print('Значения is_organic:', sorted(events.is_organic.unique().tolist()))
assert events[['uid', 'item_id', 'timestamp', 'is_organic', 'event_type']].notna().all().all()
assert events.is_organic.isin([0, 1]).all()
''')
md('''
## Преобразование событий в профили пользователей

Объект кластеризации — **пользователь**, а не отдельная реакция. Для каждого пользователя рассчитаем пять признаков:

1. `reaction_count` — количество реакций в загруженных таблицах: мера активности именно оценивания.
2. `dislike_share` — доля дизлайков среди событий постановки лайка или дизлайка; при отсутствии таких событий задаём 0 и ниже исключаем эти случаи из пробного расчёта.
3. `undo_share` — доля событий отмены среди всех реакций. Это не вероятность отмены конкретного лайка.
4. `organic_share` — доля органических реакций.
5. `unique_track_share` — число разных треков, делённое на число реакций: характеризует повторные действия с теми же треками.

Это наши производные показатели. Количество реакций логарифмируем через `log1p`, затем все пять признаков стандартизируем. Доли при малом числе событий неустойчивы, поэтому для пробного расчёта возьмём пользователей с не менее чем 20 реакциями и хотя бы одной поставленной оценкой.
''')
code('''
profiles = pd.crosstab(events['uid'], events['event_type']).reindex(
    columns=['likes', 'dislikes', 'unlikes', 'undislikes'], fill_value=0)
profiles['reaction_count'] = profiles[['likes', 'dislikes', 'unlikes', 'undislikes']].sum(axis=1)
ratings = profiles['likes'] + profiles['dislikes']
profiles['dislike_share'] = (profiles['dislikes'] / ratings.replace(0, np.nan)).fillna(0)
profiles['undo_share'] = (profiles['unlikes'] + profiles['undislikes']) / profiles['reaction_count']
profiles['organic_share'] = events.groupby('uid')['is_organic'].mean()
profiles['unique_track_share'] = events.groupby('uid')['item_id'].nunique() / profiles['reaction_count']
profiles['log_reaction_count'] = np.log1p(profiles['reaction_count'])
features = ['log_reaction_count', 'dislike_share', 'undo_share', 'organic_share', 'unique_track_share']
profiles.index.name = 'uid'
assert np.isfinite(profiles[features].to_numpy()).all()
profiles.to_csv(OUTPUT / 'user_profiles.csv', encoding='utf-8-sig')
print('Первые 10 пользовательских профилей:')
display(profiles.head(10))
display(profiles[features].describe().T)
''')
code('''
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
counts.plot.bar(x='Таблица', y='Строк', ax=axes[0], legend=False, color='#287b8e', rot=0)
axes[0].set(title='Реакции в загруженных файлах', xlabel='Тип реакции', ylabel='Количество событий')
axes[1].hist(profiles['log_reaction_count'], bins=35, color='#b47943', edgecolor='white')
axes[1].set(title='Активность оценивания пользователей', xlabel='ln(1 + число реакций)', ylabel='Пользователи')
fig.tight_layout()
fig.savefig(OUTPUT / 'data_overview.png', dpi=160)
plt.show()
''')
md('''
## Пробная иерархическая кластеризация

Каждый пользователь сначала образует отдельный кластер. Метод Уорда последовательно объединяет пары кластеров с наименьшим увеличением суммы квадратов отклонений внутри кластеров. Используем евклидово расстояние после стандартизации.

Для быстрой демонстрации случайно выбираем до 500 подходящих пользователей с `random_state=20`. Полные исходные таблицы при этом сохранены. Дендрограмма показывает последние 20 объединённых ветвей; число в скобках обозначает размер свёрнутой ветви.

Переберём от 2 до 6 кластеров и сравним коэффициент силуэта. Выбор по силуэту — предварительный ориентир: содержательную интерпретацию и устойчивость на других выборках нужно проверять в основной курсовой. Отрицательные значения или значения около нуля означают слабое разделение.

Основа метода: [статья из задания](https://habr.com/ru/articles/101338/) и [документация SciPy](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html).
''')
code('''
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import silhouette_score
from scipy.cluster.hierarchy import linkage, cut_tree, dendrogram

eligible = profiles[(profiles['reaction_count'] >= 20) & ((profiles['likes'] + profiles['dislikes']) > 0)]
sample = eligible.sample(n=min(500, len(eligible)), random_state=20).copy()
X = StandardScaler().fit_transform(sample[features])
Z = linkage(X, method='ward', metric='euclidean')
scores = []
for k in range(2, 7):
    labels = cut_tree(Z, n_clusters=k).ravel()
    scores.append({'k': k, 'silhouette': silhouette_score(X, labels)})
scores = pd.DataFrame(scores)
display(scores)
best_k = int(scores.loc[scores['silhouette'].idxmax(), 'k'])
sample['cluster'] = cut_tree(Z, n_clusters=best_k).ravel() + 1
print(f'Подходящих пользователей: {len(eligible)}; в пробе: {len(sample)}')
print(f'Предварительное число кластеров: {best_k}')
display(sample.groupby('cluster')[['reaction_count', 'dislike_share', 'undo_share', 'organic_share', 'unique_track_share']].mean().round(3))
print('Размеры кластеров:')
display(sample['cluster'].value_counts().sort_index().rename('Пользователей').to_frame())
sample.to_csv(OUTPUT / 'demo_clusters_500.csv', encoding='utf-8-sig')
scores.to_csv(OUTPUT / 'demo_silhouette.csv', index=False)
fig, ax = plt.subplots(figsize=(11, 5))
dendrogram(Z, truncate_mode='lastp', p=20, show_leaf_counts=True, ax=ax)
ax.set(title='Пробная дендрограмма пользователей Яндекс Музыки', xlabel='Свёрнутые ветви', ylabel='Расстояние объединения по Уорду')
fig.tight_layout()
fig.savefig(OUTPUT / 'dendrogram.png', dpi=160)
plt.show()
''')
md('''
## Как аргументировать выбор преподавателю

«Для практической части я выбрала открытый датасет Yambda от Яндекса. Музыкальная тема позволяет исследовать реальные действия пользователей: лайки, дизлайки и отмены оценок. Я преобразую события в числовые профили пользователей и применю иерархическую кластеризацию, чтобы найти группы с похожим поведением при оценивании музыки. Число кластеров заранее неизвестно, поэтому дендрограмма поможет изучить структуру объединений. Для учебного расчёта использую небольшую воспроизводимую выборку пользователей, а исходные данные сохраняю полностью в пределах выбранных таблиц».

**Что можно показать:** первые строки реакций, число записей и пользователей, таблицу производных признаков, пробную дендрограмму и средние значения признаков по кластерам.

**Границы выводов:** анализируются пользователи с оценками, а не все слушатели. Частота оценивания не равна времени прослушивания. Наличие российского источника не устанавливает страну каждого пользователя. Данные обезличены, поэтому здесь нельзя назвать песни и исполнителей. Похожие поведенческие профили не обязательно означают похожие музыкальные вкусы. Для кластеризации по звучанию потребуется отдельная таблица аудиоэмбеддингов.

**Дальнейшая работа:** сравнить Уорда со средней и полной связью, проверить разные наборы признаков и пороги активности, повторить расчёт на нескольких случайных выборках, выбрать содержательные названия групп по результатам анализа. Проверить корреляции признаков, чтобы не придавать связанным показателям лишний вес.
''')
code('''
summary = (
    'Yambda / Яндекс Музыка — данные для курсовой\\n'
    f'Событий реакций: {len(events):,}\\n'
    f'Пользователей с реакциями: {events.uid.nunique():,}\\n'
    f'Треков с реакциями: {events.item_id.nunique():,}\\n'
    f'Пользователей в пробной кластеризации: {len(sample)}\\n'
    f'Предварительное число кластеров: {best_k}\\n'
    'Задача: кластеризация поведения при оценивании музыки.\\n'
    'Исходные прослушивания и аудиоэмбеддинги не загружены.\\n'
)
(OUTPUT / 'summary.txt').write_text(summary, encoding='utf-8')
print(summary)
''')

nb = nbf.v4.new_notebook(cells=cells, metadata={
    'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
    'language_info': {'name': 'python', 'file_extension': '.py'}
})
dest = ROOT / '01_yambda_dataset.ipynb'
nbf.write(nb, dest)
NotebookClient(nb, timeout=180, kernel_name='python3', resources={'metadata': {'path': str(ROOT)}}).execute()
nbf.validate(nb)
nbf.write(nb, dest)
print(f'Executed and saved: {dest}')

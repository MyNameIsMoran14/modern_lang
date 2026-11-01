# %% [markdown]
# # Практика в библиотеке sklearn, часть 2: Titanik
#
# В этом задании применим полученные знания к датасету Titanik для соревнования:
# https://www.kaggle.com/c/titanic
#
# Данные уже лежат в папке рядом с этим ноутбуком (`train_titanik.csv`, `test_titanik.csv`).
#
# ## Часть 0. Загрузка датасета

# %%
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
%matplotlib inline

import warnings
warnings.filterwarnings('ignore')

# %% [markdown]
# С помощью библиотеки pandas загрузим данные из файла `train_titanik.csv` в память
# и выведем первые 5 записей на экран:

# %%
data = pd.read_csv('train_titanik.csv')
data.head()

# %% [markdown]
# В датасете представлены данные 891 пассажира Титаника. Данные содержат:
#
# - id пассажира (PassengerId)
# - класс каюты, в которой ехал пассажир (Pclass, 1, 2 или 3)
# - имя пассажира (Name)
# - пол пассажира (Sex)
# - возраст пассажира (Age)
# - количество родственников пассажира на борту Титаника (SibSp)
# - количество родителей/детей пассажира на борту Титаника (Parch)
# - номер билета пассажира (Ticket)
# - цена билета пассажира (Fare)
# - номер каюты пассажира (Cabin)
# - пункт посадки пассажира на Титаник (Embarked)
# - отметка, выжил человек или не выжил после крушения Титаника (Survived) — целевая переменная
#
# Нужно построить модель, которая по имеющимся данным о пассажире могла бы предсказывать,
# выжил человек после крушения Титаника или нет.
#
# В данных есть пропуски (NaN в колонке Cabin), некоторые данные категориальные
# (представлены текстом, а не числами). Чтобы на этих данных можно было обучать модели,
# нужно заполнить пропуски (избавиться от NaN) и перевести категориальные признаки в числовые.
#
# ## Часть 1. Предобработка признаков
#
# ### Удалим ненужные колонки
#
# Выживаемость на Титанике не зависела от имени пассажира и номера билета, поэтому
# удалим эти колонки. Также удалим PassengerId, так как он добавлен в данные для
# удобства и очевидно не влияет на выживаемость.

# %%
# https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.drop.html
data = data.drop(["PassengerId", "Name", "Ticket"], axis=1)

# %% [markdown]
# ### Посмотрим на данные
#
# Отделим колонку целевой переменной от датасета. На тренировочном датасете будем
# обучать KNN, на тестовом — тестировать.

# %%
y = data['Survived']
# https://pandas.pydata.org/pandas-docs/stable/generated/pandas.DataFrame.drop.html
data = data.drop(["Survived"], axis=1)

# %% [markdown]
# Посмотрим, какие в данных есть колонки и какого типа данные в них записаны:

# %%
print(data.columns)
print(data.dtypes)

# %% [markdown]
# И посмотрим, в каких столбцах данных содержатся NaN:

# %%
data.columns[data.isna().any()].tolist()

# %% [markdown]
# Посмотрим на связь признаков Age и Parch — это помогает выявить выбросы и
# неожиданные связи между признаками:

# %%
# https://matplotlib.org/3.1.1/api/_as_gen/matplotlib.pyplot.scatter.html
plt.scatter(data["Age"], data["Parch"])

# %% [markdown]
# ### Заполним пропуски в данных
#
# Чтобы лучше понять, какие значения для пропусков выбрать, полезно посмотреть
# на данные с точки зрения статистик (среднее, медиана, самое частое значение).
#
# #### 1. Age
#
# Возраст может быть любым числом, поэтому смотреть на количество строк с каждым
# отдельным значением не имеет смысла — лучше посмотреть на статистики.

# %%
data["Age"].mean(), data["Age"].median()

# %%
# https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.fillna.html
data["Age"] = data["Age"].fillna(28)

# %% [markdown]
# #### 2. Embarked
#
# Колонка Embarked категориальная и имеет мало разных значений — для неё имеет
# смысл найти количество записей с каждым значением.

# %%
data["Embarked"].value_counts()

# %% [markdown]
# Заполним отсутствующие значения самым часто встречающимся значением S:

# %%
data["Embarked"] = data["Embarked"].fillna('S')

# %% [markdown]
# #### Cabin
#
# Посмотрим, сколько всего неизвестных значений в колонке Cabin:

# %%
data['Cabin'].isna().sum(), len(data)

# %% [markdown]
# Пропусков в этой колонке больше, чем имеющихся значений. Заполнение пропусков
# было бы очень неточным, а сам признак вряд ли очень полезен — удалим колонку.

# %%
data = data.drop("Cabin", axis=1)

# %% [markdown]
# Убедимся, что все пропуски устранены:

# %%
# выдает ошибку, если в данных остались пропуски
assert not data.isnull().values.any()

# %% [markdown]
# ### Перевод категориальных признаков в числа
#
# Модели машинного обучения (за редким исключением) умеют работать только с
# числовыми признаками. Еще раз выведем колонки и их типы:

# %%
print(data.columns)
print(data.dtypes)

# %% [markdown]
# Всего две категориальные колонки (Sex и Embarked).

# %%
data['Sex'].describe()

# %% [markdown]
# #### 1. Sex
#
# В колонке Sex всего два различных значения (male и female). Закодируем их
# цифрами 0 и 1:

# %%
data["Sex"] = data["Sex"].astype('category')
data["Sex"] = data["Sex"].cat.codes

# %%
data.head()

# %% [markdown]
# #### 2. Embarked

# %%
data['Embarked'].describe()

# %% [markdown]
# В колонке Embarked 3 уникальных значения. Заменить их на 0, 1, 2 было бы не
# очень хорошо, потому что мы ввели бы отношение "больше-меньше", которого на
# самом деле нет.
#
# Решение: создадим три столбца, каждый с названием одного из значений колонки.
# Каждый столбец будет содержать 0 и 1 — 1 для тех объектов, у которых значение
# Embarked совпадает с названием колонки, и 0 — если не совпадает.

# %%
# https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.get_dummies.html
data = pd.get_dummies(data, columns=["Embarked"])
data.head()

# %% [markdown]
# Предобработка признаков завершена. Осталось разбить данные на тренировочный
# и валидационный датасет и можно обучать модель.
#
# ### Разбиваем данные на train и val

# %%
from sklearn.model_selection import train_test_split
# https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.train_test_split.html
train_data, val_data, train_y, val_y = train_test_split(data, y, test_size=0.3)

# %% [markdown]
# ## Часть 2. Обучение модели

# %%
from sklearn.neighbors import KNeighborsClassifier
# модуль, где лежат различные метрики
from sklearn.metrics import accuracy_score

# %%
# https://scikit-learn.org/stable/modules/generated/sklearn.neighbors.KNeighborsClassifier.html
knn = KNeighborsClassifier(n_neighbors=3)

# %%
knn.fit(train_data, train_y)

# %%
predicted = knn.predict(val_data)
predicted

# %%
np.array(val_y)

# %%
accuracy_score(predicted, val_y)

# %% [markdown]
# ### Подбор гиперпараметра k
#
# Переберем k от 1 до 20 включительно, обучим для каждого значения k классификатор
# KNN и посчитаем метрику accuracy_score на валидационной выборке.

# %%
val_scores = []
for k in range(1, 21):
    knn = KNeighborsClassifier(n_neighbors=k)
    knn.fit(train_data, train_y)
    predicted = knn.predict(val_data)
    acc_score = accuracy_score(predicted, val_y)
    val_scores.append(acc_score)

# %%
plt.plot(list(range(1, 21)), val_scores)
plt.xticks(list(range(1, 21)))
plt.xlabel("количество соседей")
plt.ylabel("accuracy_score")
plt.show()

# %% [markdown]
# ## Часть 3. Получение ответов для тестового датасета

# %%
test_data = pd.read_csv("test_titanik.csv")
test_data.head()

# %% [markdown]
# Предобработаем тестовый датасет точно так же, как тренировочный:

# %%
# удаляем колонки
test_data = test_data.drop(["PassengerId", "Name", "Ticket"], axis=1)
# заполняем пропуски
test_data["Age"] = test_data["Age"].fillna(28)
test_data["Embarked"] = test_data["Embarked"].fillna('S')
test_data = test_data.drop("Cabin", axis=1)
# переводим категориальные признаки в числовые
test_data["Sex"] = test_data["Sex"].astype('category')
test_data["Sex"] = test_data["Sex"].cat.codes
test_data = pd.get_dummies(test_data, columns=["Embarked"])
test_data.head()

# %% [markdown]
# Посмотрим, нет ли в тестовых данных пропусков, которых не было в тренировочном датасете:

# %%
test_data.isna().any()

# %% [markdown]
# Заполним пропуски в колонке Fare медианой всех значений тренировочного датасета:

# %%
test_data["Fare"] = test_data["Fare"].fillna(train_data["Fare"].median())

# %% [markdown]
# Обучим KNN на всей тренировочной выборке с оптимальным параметром k (полученным
# после подбора параметров выше):

# %%
knn = KNeighborsClassifier(n_neighbors=3)
knn.fit(data, y)

# %%
test_predicted = knn.predict(test_data)

# %%
test_predicted

# %% [markdown]
# Сохраним ответы на тестовый датасет в нужном виде для отправки в соревнование:

# %%
# https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.html
test_predicted = pd.DataFrame({"Survived": test_predicted})
test_predicted["PassengerId"] = list(range(892, 892 + len(test_data)))
# https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.DataFrame.to_csv.html
test_predicted.to_csv("test_predicted.csv")
test_predicted

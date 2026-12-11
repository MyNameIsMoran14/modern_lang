"""Explore an existing FMA track or cluster a new numeric profile."""
from pathlib import Path
import json
import tkinter as tk
from tkinter import ttk, messagebox

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from scipy.cluster.hierarchy import linkage, cut_tree, dendrogram
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
LABELS = ["Акустичность", "Танцевальность", "Энергия", "Инструментальность",
          "Живое звучание", "Речевые фрагменты", "Темп, BPM", "Позитивность"]


def analyze(data, features, profile, groups):
    values = np.asarray(profile, dtype=float)
    if values.shape != (len(features),) or not np.isfinite(values).all():
        raise ValueError("Введите восемь конечных чисел.")
    for feature, value in zip(features, values):
        if feature == "tempo" and value <= 0:
            raise ValueError("Темп должен быть положительным.")
        if feature != "tempo" and not 0 <= value <= 1:
            raise ValueError("Все признаки, кроме темпа, должны быть от 0 до 1.")
    if not 2 <= groups <= 8:
        raise ValueError("Выберите от 2 до 8 групп.")
    scaler = StandardScaler().fit(data[features])
    known = scaler.transform(data[features])
    new = scaler.transform(pd.DataFrame([values], columns=features))[0]
    points = np.vstack([known, new])
    tree = linkage(points, method="ward")
    labels = cut_tree(tree, n_clusters=groups).ravel() + 1
    cluster = int(labels[-1])
    members = np.flatnonzero(labels[:-1] == cluster)
    distances = np.linalg.norm(known[members] - new, axis=1)
    nearest = members[np.argsort(distances, kind="stable")[:5]]
    return tree, labels, members, nearest, points


def render(figure, data, result):
    tree, labels, members, nearest, points = result
    figure.clear()
    axes = figure.subplots(2, 2)
    dendrogram(tree, truncate_mode="lastp", p=12, leaf_font_size=7, ax=axes[0, 0],
               color_threshold=0, above_threshold_color="#376994")
    axes[0, 0].set(title="Дендрограмма", ylabel="Высота объединения")
    groups, counts = np.unique(labels[:-1], return_counts=True)
    axes[0, 1].bar(groups, counts, color=["#bd633c" if g == labels[-1] else "#376994" for g in groups])
    axes[0, 1].set(title="Размеры групп в каталоге", xlabel="Группа", ylabel="Треков", xticks=groups)
    genres = data.iloc[members].genre.value_counts().sort_values()
    axes[1, 0].barh(genres.index, genres.values, color="#52867a")
    axes[1, 0].set(title="Жанры найденной группы", xlabel="Треков")
    axes[1, 1].scatter(data.tempo, data.energy, s=6, alpha=.19, color="#376994")
    axes[1, 1].scatter(data.iloc[members].tempo, data.iloc[members].energy, s=10, color="#376994")
    axes[1, 1].set(title="Треки найденной группы", xlabel="Темп, BPM", ylabel="Энергия")


def main():
    data = pd.read_csv(ROOT / "data/fma_tracks_1000.csv")
    features = json.loads((ROOT / "data/source.json").read_text(encoding="utf-8"))["features"]
    root = tk.Tk()
    root.title("FMA — поиск похожих треков")
    root.geometry("1160x790")
    panel = ttk.Frame(root, padding=12)
    panel.pack(fill="x")
    catalogue = ttk.Combobox(panel, state="readonly", width=63,
                             values=[f"{t.track_id} · {t.artist_name} — {t.track_title}"
                                     for t in data.itertuples()])
    catalogue.grid(row=0, column=0, columnspan=6, sticky="w")
    fields = []
    for index, label in enumerate(LABELS):
        row, col = 1 + index // 4, (index % 4) * 2
        ttk.Label(panel, text=label).grid(row=row, column=col, padx=(0, 4), pady=4, sticky="w")
        entry = ttk.Entry(panel, width=11)
        entry.grid(row=row, column=col + 1, padx=(0, 10), sticky="w")
        fields.append(entry)
    count = tk.StringVar(value="5")
    ttk.Label(panel, text="Число групп").grid(row=3, column=0, sticky="w")
    ttk.Spinbox(panel, from_=2, to=8, width=5, textvariable=count, state="readonly").grid(row=3, column=1, sticky="w")
    summary = ttk.Label(root, padding=(12, 3), wraplength=1100)
    summary.pack(fill="x")
    table = ttk.Treeview(root, columns=("title", "artist", "genre", "distance"), show="headings", height=5)
    for name, heading, width in zip(table["columns"], ["Трек", "Исполнитель", "Жанр", "Расстояние"], [340, 320, 130, 100]):
        table.heading(name, text=heading)
        table.column(name, width=width)
    table.pack(fill="x", padx=12)
    figure = Figure(figsize=(10, 5), dpi=100, layout="constrained")
    canvas = FigureCanvasTkAgg(figure, master=root)
    canvas.get_tk_widget().pack(fill="both", expand=True, padx=10, pady=8)

    def fill_example():
        row = data.iloc[catalogue.current()]
        for field, feature in zip(fields, features):
            field.delete(0, "end")
            field.insert(0, str(row[feature]))

    def run():
        try:
            profile = [float(field.get().strip().replace(",", ".")) for field in fields]
            result = analyze(data, features, profile, int(count.get()))
        except ValueError as exc:
            messagebox.showerror("Проверьте ввод", str(exc), parent=root)
            return
        tree, labels, members, nearest, points = result
        summary.config(text=f"Группа введённого профиля: {labels[-1]}. "
                            f"Треков каталога в группе: {len(members)}. "
                            "Группы пересчитаны с учётом введённого профиля.")
        table.delete(*table.get_children())
        # Skip identical profiles, including the selected example if it was copied.
        shown = 0
        for index in members[np.argsort(np.linalg.norm(points[members] - points[-1], axis=1))]:
            distance = np.linalg.norm(points[index] - points[-1])
            if distance < 1e-10:
                continue
            row = data.iloc[index]
            table.insert("", "end", values=(row.track_title, row.artist_name, row.genre, f"{distance:.3f}"))
            shown += 1
            if shown == 5:
                break
        render(figure, data, result)
        figure.axes[1].set_xticks(range(1, int(count.get()) + 1))
        figure.axes[3].scatter(profile[6], profile[2], marker="*", s=120, color="#bd633c", zorder=5)
        canvas.draw()

    ttk.Button(panel, text="Подставить трек", command=fill_example).grid(row=0, column=6, columnspan=2, sticky="w")
    ttk.Button(panel, text="Найти группу", command=run).grid(row=3, column=2, columnspan=2, sticky="w")
    catalogue.current(0)
    fill_example()
    run()
    root.mainloop()


if __name__ == "__main__":
    main()

"""Complex arithmetic in trigonometric form and its graphical demonstration."""
from dataclasses import dataclass
import math
import tkinter as tk
from tkinter import ttk, messagebox
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


@dataclass(frozen=True)
class ComplexNumber:
    real: float
    imag: float

    def __post_init__(self):
        if not math.isfinite(self.real) or not math.isfinite(self.imag):
            raise ValueError("Координаты должны быть конечными числами.")

    def modulus(self):
        return math.hypot(self.real, self.imag)

    def argument(self):
        if self.modulus() == 0:
            raise ValueError("Аргумент нуля не определён.")
        return math.atan2(self.imag, self.real)

    @classmethod
    def from_polar(cls, radius, angle):
        return cls(radius * math.cos(angle), radius * math.sin(angle))

    def __mul__(self, other):
        if self.modulus() == 0 or other.modulus() == 0:
            return ComplexNumber(0, 0)
        return self.from_polar(self.modulus() * other.modulus(),
                               self.argument() + other.argument())

    def __truediv__(self, other):
        if other.modulus() == 0:
            raise ZeroDivisionError("Деление на ноль.")
        if self.modulus() == 0:
            return ComplexNumber(0, 0)
        return self.from_polar(self.modulus() / other.modulus(),
                               self.argument() - other.argument())

    def __pow__(self, exponent):
        if not isinstance(exponent, int):
            raise TypeError("Показатель степени должен быть целым.")
        if self.modulus() == 0:
            if exponent <= 0:
                raise ValueError("Для нуля задайте положительную степень.")
            return ComplexNumber(0, 0)
        return self.from_polar(self.modulus() ** exponent, exponent * self.argument())

    def __str__(self):
        real = 0 if self.real == 0 else self.real
        imag = 0 if self.imag == 0 else self.imag
        return f"{real:.5g} {imag:+.5g}i"


def plot_operations(figure, z, w, exponent):
    results = [("Произведение", z * w), ("Частное", None if w.modulus() == 0 else z / w),
               (f"Степень {exponent}", None if z.modulus() == 0 and exponent <= 0 else z ** exponent)]
    figure.clear()
    axes = figure.subplots(1, 3)
    for ax, (title, result) in zip(axes, results):
        ax.set(title=title, xlabel="Re", ylabel="Im", aspect="equal")
        ax.axhline(0, lw=.7, color="#64748b")
        ax.axvline(0, lw=.7, color="#64748b")
        ax.grid(alpha=.25)
        vectors = [(z, "z", "#396d99"), (w, "w", "#598979")]
        if result is not None:
            vectors.append((result, "Результат", "#b55839"))
        extent = 1.2 * max(1, *(max(abs(v.real), abs(v.imag)) for v, _, _ in vectors))
        ax.set(xlim=(-extent, extent), ylim=(-extent, extent))
        for value, label, color in vectors:
            ax.plot([0, value.real], [0, value.imag], color=color, marker="o", label=label)
        ax.legend(loc="upper left", fontsize=8)
    return results


def main():
    root = tk.Tk()
    root.title("Комплексные числа — операции и графики")
    root.geometry("1050x590")
    panel = ttk.Frame(root, padding=12)
    panel.pack(fill="x")
    fields = []
    for i, (label, value) in enumerate(zip(("Re z", "Im z", "Re w", "Im w", "Степень"),
                                           ("1", "1", "0", "1", "3"))):
        ttk.Label(panel, text=label).grid(row=0, column=2*i)
        field = ttk.Entry(panel, width=9)
        field.insert(0, value)
        field.grid(row=0, column=2*i+1, padx=(4, 10))
        fields.append(field)
    summary = ttk.Label(root, padding=12, justify="left")
    summary.pack(fill="x")
    figure = Figure(figsize=(10, 4), layout="constrained")
    canvas = FigureCanvasTkAgg(figure, master=root)
    canvas.get_tk_widget().pack(fill="both", expand=True)

    def calculate():
        try:
            a, b, c, d = [float(field.get().strip().replace(",", ".")) for field in fields[:4]]
            z, w = ComplexNumber(a, b), ComplexNumber(c, d)
            results = plot_operations(figure, z, w, int(fields[4].get()))
        except (ValueError, OverflowError) as exc:
            messagebox.showerror("Проверьте ввод", str(exc), parent=root)
            return
        polar = []
        for label, value in [("z", z), ("w", w)]:
            angle = f"{value.argument():.5g} рад" if value.modulus() else "не определён"
            polar.append(f"|{label}| = {value.modulus():.5g}, аргумент {label} = {angle}")
        values = [f"{label} = {value if value is not None else 'не определено'}" for label, value in results]
        summary.config(text="   ·   ".join(polar) + "\n" + "   ·   ".join(values))
        canvas.draw()

    ttk.Button(panel, text="Вычислить", command=calculate).grid(row=0, column=10)
    calculate()
    root.mainloop()


if __name__ == "__main__":
    main()

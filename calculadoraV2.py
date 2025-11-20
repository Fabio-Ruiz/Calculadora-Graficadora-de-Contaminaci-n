import tkinter as tk
from tkinter import ttk, messagebox

from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


# ==========================================================
#  FUNCIONES DE MODELO
# ==========================================================

def rhs_dCdt(order, C, Q, V, Cin, params):
    """
    Calcula dC/dt = (Q/V)*(Cin - C) - r(C) para el orden indicado.

    order: str, uno de ["Sin reacción", "Orden 0", "Orden 1", "Orden 2", "Michaelis-Menten"]
    C: concentración actual (mg/L)
    Q: caudal (L/h)
    V: volumen (L)
    Cin: concentración de entrada (mg/L)
    params: diccionario con k0, k1, k2, Vmax, Km (según aplique)
    """
    base = (Q / V) * (Cin - C)

    if order == "Sin reacción":
        # En teoría r=0, pero este caso lo tratamos aparte en la interfaz
        r = 0.0
    elif order == "Orden 0":
        k0 = params.get("k0", 0.0)
        r = k0
    elif order == "Orden 1":
        k1 = params.get("k1", 0.0)
        r = k1 * C
    elif order == "Orden 2":
        k2 = params.get("k2", 0.0)
        r = k2 * C * C
    elif order == "Michaelis-Menten":
        Vmax = params.get("Vmax", 0.0)
        Km = params.get("Km", 1.0)
        r = Vmax * C / (Km + C)
    else:
        r = 0.0

    return base - r


def formula_text(order):
    """
    Devuelve un string con la fórmula usada para mostrar en la interfaz.
    """
    base = "dC/dt = (Q/V) * (Cin - C)"
    if order == "Sin reacción":
        return base
    elif order == "Orden 0":
        return base + " - k0   (pero se grafica C(t) constante)"
    elif order == "Orden 1":
        return base + " - k1 * C"
    elif order == "Orden 2":
        return base + " - k2 * C^2"
    elif order == "Michaelis-Menten":
        return base + " - (Vmax * C) / (Km + C)"
    return base


# ==========================================================
#  APLICACIÓN TKINTER
# ==========================================================

class ContaminacionApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("Calculadora de contaminación en río")
        self.geometry("1100x650")

        # --------- Panel izquierdo: controles ----------
        control_frame = ttk.Frame(self)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        # Orden de reacción
        ttk.Label(control_frame, text="Orden / tipo de contaminante:").grid(row=0, column=0, sticky="w")
        self.order_var = tk.StringVar(value="Sin reacción")
        order_combo = ttk.Combobox(
            control_frame,
            textvariable=self.order_var,
            values=["Sin reacción", "Orden 0", "Orden 1", "Orden 2", "Michaelis-Menten"],
            state="readonly",
            width=20
        )
        order_combo.grid(row=0, column=1, sticky="w", pady=2)
        order_combo.bind("<<ComboboxSelected>>", self.update_formula_label)

        # Entradas numéricas comunes
        row = 1
        self.entries = {}

        def add_entry(label_text, key, default=""):
            nonlocal row
            ttk.Label(control_frame, text=label_text).grid(row=row, column=0, sticky="w")
            e = ttk.Entry(control_frame, width=15)
            e.grid(row=row, column=1, sticky="w", pady=2)
            if default != "":
                e.insert(0, default)
            self.entries[key] = e
            row += 1

        # Todas las magnitudes en unidades coherentes:
        # C en mg/L, Q en L/h, V en L, t en h
        add_entry("C0 (mg/L):", "C0", "0.0")
        add_entry("Cin (mg/L):", "Cin", "10.0")
        add_entry("Q (L/h):", "Q", "1000.0")
        add_entry("V (L):", "V", "5000.0")
        add_entry("Tiempo total T (h):", "T", "24.0")
        add_entry("Paso de tiempo Δt (h):", "dt", "0.1")

        # Parámetros cinéticos
        ttk.Separator(control_frame).grid(row=row, columnspan=2, sticky="ew", pady=5)
        row += 1
        ttk.Label(control_frame, text="Parámetros cinéticos:").grid(row=row, column=0, sticky="w")
        row += 1

        add_entry("k0 (mg/(L·h)):", "k0", "0.0")
        add_entry("k1 (1/h):", "k1", "0.0")
        add_entry("k2 (L/(mg·h)):", "k2", "0.0")
        add_entry("Vmax (mg/(L·h)):", "Vmax", "0.0")
        add_entry("Km (mg/L):", "Km", "1.0")

        ttk.Separator(control_frame).grid(row=row, columnspan=2, sticky="ew", pady=5)
        row += 1

        add_entry("Umbral C_th (mg/L):", "Cth", "")

        # Botón calcular
        calc_button = ttk.Button(control_frame, text="Calcular y graficar", command=self.calcular_y_graficar)
        calc_button.grid(row=row, column=0, columnspan=2, pady=10, sticky="ew")
        row += 1

        # Etiqueta de fórmula
        ttk.Label(control_frame, text="Ecuación usada:").grid(row=row, column=0, sticky="w", pady=(10, 0))
        row += 1
        self.formula_label = ttk.Label(control_frame, text=formula_text(self.order_var.get()), wraplength=250)
        self.formula_label.grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1

        # Resultados
        ttk.Label(control_frame, text="Resultados:").grid(row=row, column=0, sticky="w", pady=(10, 0))
        row += 1
        self.result_label = ttk.Label(control_frame, text="", justify="left", wraplength=250)
        self.result_label.grid(row=row, column=0, columnspan=2, sticky="w")

        # --------- Panel derecho: gráfica ----------
        plot_frame = ttk.Frame(self)
        plot_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        self.fig = Figure(figsize=(6, 5), dpi=100)
        self.ax = self.fig.add_subplot(111)
        self.ax.set_xlabel("Tiempo t (h)")
        self.ax.set_ylabel("Concentración C(t) (mg/L)")
        self.ax.grid(True)

        self.canvas = FigureCanvasTkAgg(self.fig, master=plot_frame)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    # --------------------------------------------------

    def update_formula_label(self, event=None):
        self.formula_label.config(text=formula_text(self.order_var.get()))

    # --------------------------------------------------

    def leer_float(self, key, nombre, allow_empty=False, default=None):
        txt = self.entries[key].get().strip()
        if txt == "":
            if allow_empty:
                return default
            raise ValueError(f"El campo '{nombre}' no puede estar vacío.")
        try:
            return float(txt)
        except ValueError:
            raise ValueError(f"El campo '{nombre}' debe ser un número válido.")

    # --------------------------------------------------

    def calcular_y_graficar(self):
        try:
            order = self.order_var.get()
            C0 = self.leer_float("C0", "C0")
            Cin = self.leer_float("Cin", "Cin")
            Q = self.leer_float("Q", "Q")
            V = self.leer_float("V", "V")
            T = self.leer_float("T", "Tiempo total T")
            dt = self.leer_float("dt", "Paso de tiempo Δt")

            if Q <= 0 or V <= 0 or T <= 0 or dt <= 0:
                raise ValueError("Q, V, T y Δt deben ser positivos.")

            # Parámetros cinéticos
            params = {
                "k0": self.leer_float("k0", "k0", allow_empty=True, default=0.0),
                "k1": self.leer_float("k1", "k1", allow_empty=True, default=0.0),
                "k2": self.leer_float("k2", "k2", allow_empty=True, default=0.0),
                "Vmax": self.leer_float("Vmax", "Vmax", allow_empty=True, default=0.0),
                "Km": self.leer_float("Km", "Km", allow_empty=True, default=1.0),
            }

            Cth = self.leer_float("Cth", "C_th", allow_empty=True, default=None)

        except ValueError as e:
            messagebox.showerror("Error en datos", str(e))
            return

        # --------------------------------------------------
        #  INICIALIZACIÓN COMÚN
        # --------------------------------------------------
        t_values = [0.0]
        C_values = [C0]
        t = 0.0
        n_steps = max(1, int(T / dt))

        # --------------------------------------------------
        #  CASOS SEGÚN EL ORDEN
        # --------------------------------------------------

        if order == "Sin reacción":
            # NO GRAFICAR C(t): cumplimos tu resumen.
            # Pero podemos calcular litros contaminados si hay umbral usando
            # el modelo SIN reacción: dC/dt = (Q/V)(Cin - C)
            # Para mantenerlo simple, usamos Euler pero SIN dibujar curvas.

            C = C0
            for _ in range(n_steps):
                dCdt = (Q / V) * (Cin - C)  # r = 0
                C_new = C + dt * dCdt
                if C_new < 0:
                    C_new = 0.0
                t += dt
                t_values.append(t)
                C_values.append(C_new)
                C = C_new

            # Cálculo de volumen contaminado (si aplica)
            L_cont = None
            if Cth is not None:
                tiempo_cont = 0.0
                for i in range(1, len(t_values)):
                    if C_values[i] >= Cth:
                        tiempo_cont += dt
                L_cont = Q * tiempo_cont

            # Limpiar ejes SIN dibujar curva
            self.ax.clear()
            self.ax.set_xlabel("Tiempo t (h)")
            self.ax.set_ylabel("Concentración C(t) (mg/L)")
            self.ax.set_title("Caso sin reacción química (no se grafica C(t))")
            self.ax.grid(True)
            # Opcional: un texto explicativo dentro del gráfico
            self.ax.text(
                0.5, 0.5,
                "Sin reacción:\nNo se muestra la curva C(t)",
                transform=self.ax.transAxes,
                ha="center", va="center"
            )
            self.canvas.draw()

            C_final = C_values[-1]
            C_max = max(C_values)
            C_min = min(C_values)

            res_text = (
                "Caso SIN reacción química\n"
                f"C(0) = {C0:.4g} mg/L\n"
                f"C(T) = {C_final:.4g} mg/L\n"
                f"C_min = {C_min:.4g} mg/L,  C_max = {C_max:.4g} mg/L\n"
            )
            if L_cont is not None:
                res_text += f"Litros contaminados (C ≥ C_th): {L_cont:.4g} L\n"

            res_text += f"Modelo usado:\n{formula_text(order)}"
            self.result_label.config(text=res_text)
            self.update_formula_label()
            return

        elif order == "Orden 0":
            # Se pide que la gráfica sea CONSTANTE.
            # Por tanto, no usamos rhs_dCdt aquí; simplemente mantenemos C(t) = C0.
            t_values = [0.0]
            C_values = [C0]
            t = 0.0
            for _ in range(n_steps):
                t += dt
                t_values.append(t)
                C_values.append(C0)

            # Cálculo de volumen contaminado analítico para este caso:
            L_cont = None
            if Cth is not None:
                if C0 >= Cth:
                    tiempo_cont = T
                else:
                    tiempo_cont = 0.0
                L_cont = Q * tiempo_cont

        else:
            # Órdenes 1, 2 y Michaelis-Menten:
            # Usamos integración numérica (Euler) del modelo general.
            C = C0
            for _ in range(n_steps):
                dCdt = rhs_dCdt(order, C, Q, V, Cin, params)
                C_new = C + dt * dCdt
                # Evitar valores negativos por errores numéricos
                if C_new < 0:
                    C_new = 0.0
                t += dt
                t_values.append(t)
                C_values.append(C_new)
                C = C_new

            # Cálculo de volumen contaminado si hay umbral
            L_cont = None
            if Cth is not None:
                tiempo_cont = 0.0
                for i in range(1, len(t_values)):
                    if C_values[i] >= Cth:
                        tiempo_cont += dt
                L_cont = Q * tiempo_cont

        # --------------------------------------------------
        #  GRAFICAR (para todo excepto "Sin reacción")
        # --------------------------------------------------
        self.ax.clear()
        self.ax.plot(t_values, C_values)
        self.ax.set_xlabel("Tiempo t (h)")
        self.ax.set_ylabel("Concentración C(t) (mg/L)")
        self.ax.set_title("Evolución de la concentración en el río")
        self.ax.grid(True)

        if Cth is not None:
            self.ax.axhline(Cth, linestyle="--")
            self.ax.text(
                t_values[-1] * 0.6,
                Cth * 1.02,
                f"C_th = {Cth:.3g} mg/L",
            )

        self.canvas.draw()

        # Mostrar resultados numéricos
        C_final = C_values[-1]
        C_max = max(C_values)
        C_min = min(C_values)

        res_text = (
            f"C(0) = {C0:.4g} mg/L\n"
            f"C(T) = {C_final:.4g} mg/L\n"
            f"C_min = {C_min:.4g} mg/L,  C_max = {C_max:.4g} mg/L\n"
        )

        if L_cont is not None:
            res_text += f"Litros contaminados (C ≥ C_th): {L_cont:.4g} L\n"

        res_text += f"Modelo usado:\n{formula_text(order)}"

        self.result_label.config(text=res_text)
        self.update_formula_label()


# ==========================================================
#  MAIN
# ==========================================================

if __name__ == "__main__":
    app = ContaminacionApp()
    app.mainloop()

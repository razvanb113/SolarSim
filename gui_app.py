import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime
import matplotlib
matplotlib.use("TkAgg") # Ensure TkAgg backend is used
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from models import SystemConfig, SolarPanel, Inverter, Battery
from weather_service import get_coordinates, fetch_solar_and_weather_data
from simulator import simulate_system

# Theme colors (Catppuccin Mocha / Deep Slate theme)
COLOR_BG = "#1e1e2e"       # Window background
COLOR_CARD = "#252538"     # Section panel background
COLOR_TEXT = "#cdd6f4"     # Standard text
COLOR_ACCENT = "#89b4fa"   # Primary blue accent
COLOR_SUCCESS = "#a6e3a1"  # Success green accent
COLOR_WARNING = "#f9e2af"  # Warning yellow accent
COLOR_ERROR = "#f38ba8"    # Error red accent
COLOR_INPUT_BG = "#313244" # Text entry field background

class SolarApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Solar Simulator Dashboard PRO")
        self.geometry("1450x920")
        self.configure(bg=COLOR_BG)
        
        # Configure custom Tkinter styles
        style = ttk.Style()
        style.theme_use("clam")
        
        # General Widget Styles overrides
        style.configure("TFrame", background=COLOR_BG)
        style.configure("Card.TFrame", background=COLOR_CARD, relief="flat")
        style.configure("TLabel", background=COLOR_BG, foreground=COLOR_TEXT, font=("Segoe UI", 10))
        style.configure("Card.TLabel", background=COLOR_CARD, foreground=COLOR_TEXT, font=("Segoe UI", 10))
        style.configure("SectionHeader.TLabel", background=COLOR_CARD, foreground=COLOR_ACCENT, font=("Segoe UI", 11, "bold"))
        style.configure("Title.TLabel", background=COLOR_BG, foreground=COLOR_ACCENT, font=("Segoe UI", 16, "bold"))
        
        # Form field styling
        style.configure("TEntry", fieldbackground=COLOR_INPUT_BG, background=COLOR_INPUT_BG, foreground=COLOR_TEXT, borderwidth=0)
        style.configure("TCombobox", fieldbackground=COLOR_INPUT_BG, background=COLOR_INPUT_BG, foreground=COLOR_TEXT, borderwidth=0)
        
        # Buttons
        style.configure("Action.TButton", background=COLOR_ACCENT, foreground=COLOR_BG, font=("Segoe UI", 10, "bold"), borderwidth=0)
        style.map("Action.TButton", background=[("active", COLOR_SUCCESS)])
        
        # Small buttons (Add / Delete)
        style.configure("SmallAction.TButton", background=COLOR_INPUT_BG, foreground=COLOR_TEXT, font=("Segoe UI", 9), borderwidth=0)
        style.map("SmallAction.TButton", background=[("active", COLOR_SUCCESS)], foreground=[("active", COLOR_BG)])
        
        style.configure("SmallDelete.TButton", background=COLOR_INPUT_BG, foreground=COLOR_TEXT, font=("Segoe UI", 9), borderwidth=0)
        style.map("SmallDelete.TButton", background=[("active", COLOR_ERROR)], foreground=[("active", COLOR_BG)])
        
        # State variables for user-added equipment
        self.user_panels = {}
        self.user_inverters = {}
        self.user_batteries = {}
        
        self.current_location = None
        self.weather_data = None
        
        self.create_layout()
        
    def create_layout(self):
        # 1. Top Control Bar (Title + Geocoding + Simulate Button)
        top_bar = ttk.Frame(self, style="Card.TFrame", padding=10)
        top_bar.pack(fill="x", side="top", padx=15, pady=10)
        
        # Title in top bar
        title_lbl = ttk.Label(top_bar, text="☀️ Solar System Simulator PRO", style="Title.TLabel", background=COLOR_CARD)
        title_lbl.pack(side="left", padx=(10, 30))
        
        # Location inputs in top bar
        loc_frame = ttk.Frame(top_bar, style="Card.TFrame")
        loc_frame.pack(side="left")
        
        ttk.Label(loc_frame, text="Oraș / Regiune:", style="Card.TLabel").pack(side="left", padx=5)
        self.entry_city = ttk.Entry(loc_frame, width=20)
        self.entry_city.insert(0, "Bucharest")
        self.entry_city.pack(side="left", padx=5)
        
        # Run Simulation Button
        self.btn_simulate = ttk.Button(top_bar, text="Calculează & Simulează", style="Action.TButton", command=self.on_simulate_click)
        self.btn_simulate.pack(side="right", padx=10, ipady=4)
        
        # 2. Main split view (Left Side: Parameters form, Right Side: Results)
        main_view = ttk.Frame(self)
        main_view.pack(fill="both", expand=True, padx=15, pady=(0, 15))
        
        # Left Parameters panel
        left_panel = ttk.Frame(main_view, style="Card.TFrame", padding=10)
        left_panel.pack(side="left", fill="y", padx=(0, 10))
        
        # Add scrollable canvas inside Left Panel to manage vertical overflow gracefully
        canvas = tk.Canvas(left_panel, bg=COLOR_CARD, highlightthickness=0, width=430)
        scrollbar = ttk.Scrollbar(left_panel, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas, style="Card.TFrame")
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Build structured input groups inside scrollable frame
        self.build_grouped_input_form(scrollable_frame)
        
        # Right Output Dashboard panel
        right_panel = ttk.Frame(main_view)
        right_panel.pack(side="right", fill="both", expand=True)
        
        # Top section: Summary KPI Cards
        self.summary_frame = ttk.Frame(right_panel, style="Card.TFrame", padding=10)
        self.summary_frame.pack(fill="x", pady=(0, 10))
        self.build_summary_cards(self.summary_frame)
        
        # Bottom section: Visualizations (Split Side-by-Side)
        plots_container = ttk.Frame(right_panel)
        plots_container.pack(fill="both", expand=True)
        
        # Left half of plots: Primary Generation vs Consumption (Always visible)
        left_plot_frame = ttk.Frame(plots_container, style="Card.TFrame", padding=10)
        left_plot_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        self.fig_power = Figure(figsize=(5, 4), facecolor=COLOR_CARD)
        self.ax_power = self.fig_power.add_subplot(111, facecolor=COLOR_BG)
        self.canvas_power = FigureCanvasTkAgg(self.fig_power, master=left_plot_frame)
        self.canvas_power.get_tk_widget().pack(fill="both", expand=True)
        self.ax_power.set_title("Echilibru de Putere (Producție vs Consum)", color=COLOR_TEXT)
        self.style_axes(self.ax_power)
        
        # Right half of plots: Notebook containing weather and battery tabs
        right_plot_notebook_frame = ttk.Frame(plots_container, style="Card.TFrame", padding=5)
        right_plot_notebook_frame.pack(side="right", fill="both", expand=True, padx=(5, 0))
        
        self.plots_notebook = ttk.Notebook(right_plot_notebook_frame)
        self.plots_notebook.pack(fill="both", expand=True)
        
        # Tab 1: Weather conditions
        self.tab_weather = ttk.Frame(self.plots_notebook)
        self.plots_notebook.add(self.tab_weather, text="Radiatie & Temperatura")
        
        self.fig_weather = Figure(figsize=(5, 4), facecolor=COLOR_CARD)
        self.ax_weather = self.fig_weather.add_subplot(111, facecolor=COLOR_BG)
        self.canvas_weather = FigureCanvasTkAgg(self.fig_weather, master=self.tab_weather)
        self.canvas_weather.get_tk_widget().pack(fill="both", expand=True)
        self.ax_weather.set_title("Radiatie Solara vs Temperatura", color=COLOR_TEXT)
        self.style_axes(self.ax_weather)
        
        # Tab 2: Battery State of Charge
        self.tab_battery = ttk.Frame(self.plots_notebook)
        self.plots_notebook.add(self.tab_battery, text="Stare Incarcare Baterie (SoC)")
        
        self.fig_battery = Figure(figsize=(5, 4), facecolor=COLOR_CARD)
        self.ax_battery = self.fig_battery.add_subplot(111, facecolor=COLOR_BG)
        self.canvas_battery = FigureCanvasTkAgg(self.fig_battery, master=self.tab_battery)
        self.canvas_battery.get_tk_widget().pack(fill="both", expand=True)
        self.ax_battery.set_title("Nivel Incarcare Baterie (%)", color=COLOR_TEXT)
        self.style_axes(self.ax_battery)

    def build_grouped_input_form(self, parent):
        # Section A: Solar Panels Card (Dropdown starts empty, state='normal')
        card_panels = ttk.LabelFrame(parent, text=" ⚡ 1. Panouri Solare ", style="Card.TFrame", padding=10)
        card_panels.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(card_panels, text="Model/Nume:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.combo_panel = ttk.Combobox(card_panels, values=[], state="normal", width=15)
        self.combo_panel.bind("<<ComboboxSelected>>", self.on_panel_selection_change)
        self.combo_panel.grid(row=0, column=1, sticky="w", pady=2)
        
        # Add & Delete Buttons side by side
        btn_add_panel = ttk.Button(card_panels, text="Adaugă", style="SmallAction.TButton", command=self.save_custom_panel)
        btn_add_panel.grid(row=0, column=2, padx=(5, 0), pady=2)
        btn_del_panel = ttk.Button(card_panels, text="Șterge", style="SmallDelete.TButton", command=self.delete_custom_panel)
        btn_del_panel.grid(row=0, column=3, padx=(5, 0), pady=2)
        
        ttk.Label(card_panels, text="Putere Max Pmax (W):", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.entry_panel_pmax = ttk.Entry(card_panels, width=12)
        self.entry_panel_pmax.grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(card_panels, text="Tensiune Vmp (V):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.entry_panel_vmp = ttk.Entry(card_panels, width=12)
        self.entry_panel_vmp.grid(row=2, column=1, sticky="w", pady=2)
        
        ttk.Label(card_panels, text="Curent Imp (A):", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        self.entry_panel_imp = ttk.Entry(card_panels, width=12)
        self.entry_panel_imp.grid(row=3, column=1, sticky="w", pady=2)
        
        ttk.Label(card_panels, text="Tensiune Voc (V):", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        self.entry_panel_voc = ttk.Entry(card_panels, width=12)
        self.entry_panel_voc.grid(row=4, column=1, sticky="w", pady=2)
        
        ttk.Label(card_panels, text="Coef. Temp Pmax (%/°C):", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        self.entry_panel_tcoef = ttk.Entry(card_panels, width=12)
        self.entry_panel_tcoef.grid(row=5, column=1, sticky="w", pady=2)

        ttk.Label(card_panels, text="Coef. Temp Voc (%/°C):", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=2)
        self.entry_panel_tcoef_voc = ttk.Entry(card_panels, width=12)
        self.entry_panel_tcoef_voc.grid(row=6, column=1, sticky="w", pady=2)

        ttk.Label(card_panels, text="Temp. Celulă NOCT (°C):", style="Card.TLabel").grid(row=7, column=0, sticky="w", pady=2)
        self.entry_panel_noct = ttk.Entry(card_panels, width=12)
        self.entry_panel_noct.grid(row=7, column=1, sticky="w", pady=2)

        # Section B: Inverter Card
        card_inverter = ttk.LabelFrame(parent, text=" 🔄 2. Invertor ", style="Card.TFrame", padding=10)
        card_inverter.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(card_inverter, text="Model/Nume:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.combo_inv = ttk.Combobox(card_inverter, values=[], state="normal", width=15)
        self.combo_inv.bind("<<ComboboxSelected>>", self.on_inverter_selection_change)
        self.combo_inv.grid(row=0, column=1, sticky="w", pady=2)
        
        btn_add_inv = ttk.Button(card_inverter, text="Adaugă", style="SmallAction.TButton", command=self.save_custom_inverter)
        btn_add_inv.grid(row=0, column=2, padx=(5, 0), pady=2)
        btn_del_inv = ttk.Button(card_inverter, text="Șterge", style="SmallDelete.TButton", command=self.delete_custom_inverter)
        btn_del_inv.grid(row=0, column=3, padx=(5, 0), pady=2)
        
        ttk.Label(card_inverter, text="Putere AC (W):", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.entry_inv_ac = ttk.Entry(card_inverter, width=12)
        self.entry_inv_ac.grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(card_inverter, text="Tensiune Max (V):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.entry_inv_maxv = ttk.Entry(card_inverter, width=12)
        self.entry_inv_maxv.grid(row=2, column=1, sticky="w", pady=2)

        ttk.Label(card_inverter, text="Tensiune Pornire (V):", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        self.entry_inv_vstart = ttk.Entry(card_inverter, width=12)
        self.entry_inv_vstart.grid(row=3, column=1, sticky="w", pady=2)
        
        ttk.Label(card_inverter, text="MPPT Volts Range (V):", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        mppt_v_frame = ttk.Frame(card_inverter, style="Card.TFrame")
        mppt_v_frame.grid(row=4, column=1, sticky="w", pady=2)
        self.entry_inv_mppt_min = ttk.Entry(mppt_v_frame, width=5)
        self.entry_inv_mppt_min.pack(side="left")
        ttk.Label(mppt_v_frame, text="-", style="Card.TLabel").pack(side="left", padx=2)
        self.entry_inv_mppt_max = ttk.Entry(mppt_v_frame, width=5)
        self.entry_inv_mppt_max.pack(side="left")
        
        ttk.Label(card_inverter, text="Curent Max MPPT (A):", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        self.entry_inv_maxi = ttk.Entry(card_inverter, width=12)
        self.entry_inv_maxi.grid(row=5, column=1, sticky="w", pady=2)

        ttk.Label(card_inverter, text="Trackere MPPT (nr):", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=2)
        self.entry_inv_mppts = ttk.Entry(card_inverter, width=12)
        self.entry_inv_mppts.grid(row=6, column=1, sticky="w", pady=2)

        # Section C: Battery Card
        card_battery = ttk.LabelFrame(parent, text=" 🔋 3. Acumulator (Baterie) ", style="Card.TFrame", padding=10)
        card_battery.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(card_battery, text="Model/Nume:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.combo_bat = ttk.Combobox(card_battery, values=[], state="normal", width=15)
        self.combo_bat.bind("<<ComboboxSelected>>", self.on_battery_selection_change)
        self.combo_bat.grid(row=0, column=1, sticky="w", pady=2)
        
        btn_add_bat = ttk.Button(card_battery, text="Adaugă", style="SmallAction.TButton", command=self.save_custom_battery)
        btn_add_bat.grid(row=0, column=2, padx=(5, 0), pady=2)
        btn_del_bat = ttk.Button(card_battery, text="Șterge", style="SmallDelete.TButton", command=self.delete_custom_battery)
        btn_del_bat.grid(row=0, column=3, padx=(5, 0), pady=2)
        
        ttk.Label(card_battery, text="Capacitate (kWh):", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        self.entry_bat_cap = ttk.Entry(card_battery, width=12)
        self.entry_bat_cap.grid(row=1, column=1, sticky="w", pady=2)
        
        ttk.Label(card_battery, text="Putere Inc/Des (kW):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.entry_bat_power = ttk.Entry(card_battery, width=12)
        self.entry_bat_power.grid(row=2, column=1, sticky="w", pady=2)

        ttk.Label(card_battery, text="Limita Min SoC (%):", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        self.entry_bat_minsoc = ttk.Entry(card_battery, width=12)
        self.entry_bat_minsoc.grid(row=3, column=1, sticky="w", pady=2)

        # Section D: Configuration Layout Card
        card_layout = ttk.LabelFrame(parent, text=" 📐 4. Amplasare, Pierderi & Tarife ", style="Card.TFrame", padding=10)
        card_layout.pack(fill="x", padx=5, pady=5)
        
        ttk.Label(card_layout, text="Total Panouri:", style="Card.TLabel").grid(row=0, column=0, sticky="w", pady=2)
        self.entry_total_panels = ttk.Entry(card_layout, width=12)
        self.entry_total_panels.insert(0, "12")
        self.entry_total_panels.grid(row=0, column=1, sticky="w", pady=2)
        
        ttk.Label(card_layout, text="Stringuri / Panouri:", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=2)
        string_frame = ttk.Frame(card_layout, style="Card.TFrame")
        string_frame.grid(row=1, column=1, sticky="w", pady=2)
        self.entry_strings = ttk.Entry(string_frame, width=5)
        self.entry_strings.insert(0, "2")
        self.entry_strings.pack(side="left")
        ttk.Label(string_frame, text=" / ", style="Card.TLabel").pack(side="left", padx=2)
        self.entry_panels_per_string = ttk.Entry(string_frame, width=5)
        self.entry_panels_per_string.insert(0, "6")
        self.entry_panels_per_string.pack(side="left")
        
        ttk.Label(card_layout, text="Înclinație Roof (°):", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=2)
        self.entry_tilt = ttk.Entry(card_layout, width=12)
        self.entry_tilt.insert(0, "35")
        self.entry_tilt.grid(row=2, column=1, sticky="w", pady=2)
        
        ttk.Label(card_layout, text="Azimut (180=Sud):", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=2)
        self.entry_azimuth = ttk.Entry(card_layout, width=12)
        self.entry_azimuth.insert(0, "180")
        self.entry_azimuth.grid(row=3, column=1, sticky="w", pady=2)

        ttk.Label(card_layout, text="Albedo Sol (reflect.):", style="Card.TLabel").grid(row=4, column=0, sticky="w", pady=2)
        self.entry_albedo = ttk.Entry(card_layout, width=12)
        self.entry_albedo.insert(0, "0.20")
        self.entry_albedo.grid(row=4, column=1, sticky="w", pady=2)
        
        ttk.Label(card_layout, text="Pierderi Praf (%):", style="Card.TLabel").grid(row=5, column=0, sticky="w", pady=2)
        self.entry_soiling = ttk.Entry(card_layout, width=12)
        self.entry_soiling.insert(0, "3")
        self.entry_soiling.grid(row=5, column=1, sticky="w", pady=2)

        ttk.Label(card_layout, text="Pierderi Cablu (%):", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=2)
        self.entry_cabling = ttk.Entry(card_layout, width=12)
        self.entry_cabling.insert(0, "2")
        self.entry_cabling.grid(row=6, column=1, sticky="w", pady=2)

        ttk.Label(card_layout, text="Pierderi Mismatch (%):", style="Card.TLabel").grid(row=7, column=0, sticky="w", pady=2)
        self.entry_mismatch = ttk.Entry(card_layout, width=12)
        self.entry_mismatch.insert(0, "2")
        self.entry_mismatch.grid(row=7, column=1, sticky="w", pady=2)

        ttk.Label(card_layout, text="Preț Import (RON/kWh):", style="Card.TLabel").grid(row=8, column=0, sticky="w", pady=2)
        self.entry_buy_rate = ttk.Entry(card_layout, width=12)
        self.entry_buy_rate.insert(0, "0.80")
        self.entry_buy_rate.grid(row=8, column=1, sticky="w", pady=2)

        ttk.Label(card_layout, text="Preț Export (RON/kWh):", style="Card.TLabel").grid(row=9, column=0, sticky="w", pady=2)
        self.entry_sell_rate = ttk.Entry(card_layout, width=12)
        self.entry_sell_rate.insert(0, "0.20")
        self.entry_sell_rate.grid(row=9, column=1, sticky="w", pady=2)

        # Electrical validation label
        self.lbl_validation = ttk.Label(parent, text="", wraplength=380, justify="left", font=("Segoe UI", 9, "italic"))
        self.lbl_validation.pack(fill="x", padx=10, pady=10)

    def build_summary_cards(self, parent):
        parent.columnconfigure((0, 1, 2, 3), weight=1)
        
        self.card_gen = self.create_summary_box(parent, "⚡ Producție Totală", "0.0 kWh", 0, row=0)
        self.card_load = self.create_summary_box(parent, "🏠 Consum Total", "0.0 kWh", 1, row=0)
        self.card_import = self.create_summary_box(parent, "📥 Import Rețea", "0.0 kWh", 2, row=0)
        self.card_export = self.create_summary_box(parent, "📤 Export Rețea", "0.0 kWh", 3, row=0)
        self.card_selfc = self.create_summary_box(parent, "♻️ Rată Autoconsum", "0.0 %", 0, row=1)
        self.card_autarky = self.create_summary_box(parent, "🛡️ Grad Autarhie", "0.0 %", 1, row=1)
        
        self.card_cost = self.create_summary_box(parent, "💰 Factură Netă Estimată", "0.00 RON", 2, row=1)
        self.card_savings = self.create_summary_box(parent, "💵 Economii Generate", "0.00 RON", 3, row=1)

    def create_summary_box(self, parent, title, value, col, row=0):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=10)
        frame.grid(row=row, column=col, padx=5, pady=5, sticky="nsew")
        frame.configure(borderwidth=1, relief="solid")
        
        lbl_title = ttk.Label(frame, text=title, font=("Segoe UI", 9, "bold"), foreground=COLOR_ACCENT, background=COLOR_CARD)
        lbl_title.pack(anchor="w")
        
        lbl_val = ttk.Label(frame, text=value, font=("Segoe UI", 13, "bold"), foreground=COLOR_TEXT, background=COLOR_CARD)
        lbl_val.pack(anchor="w", pady=(5, 0))
        
        return lbl_val

    def style_axes(self, ax):
        ax.tick_params(colors=COLOR_TEXT, which='both')
        ax.xaxis.label.set_color(COLOR_TEXT)
        ax.yaxis.label.set_color(COLOR_TEXT)
        ax.title.set_color(COLOR_TEXT)
        ax.grid(True, color="#313244", linestyle="--")
        for spine in ax.spines.values():
            spine.set_color("#313244")

    # Functions to save custom inputs
    def save_custom_panel(self):
        name = self.combo_panel.get().strip()
        if not name:
            messagebox.showwarning("Atenție", "Introduceți un nume pentru modelul panoului în câmpul de text!")
            return
        try:
            panel = SolarPanel(
                model_name=name,
                p_max=float(self.entry_panel_pmax.get()),
                v_mp=float(self.entry_panel_vmp.get()),
                i_mp=float(self.entry_panel_imp.get()),
                v_oc=float(self.entry_panel_voc.get()),
                i_sc=float(self.entry_panel_voc.get()) * 1.08, # Approximate Isc
                temp_coeff_pmax=float(self.entry_panel_tcoef.get()),
                temp_coeff_voc=float(self.entry_panel_tcoef_voc.get()),
                noct=float(self.entry_panel_noct.get()),
                efficiency=0.21
            )
            self.user_panels[name] = panel
            self.combo_panel['values'] = list(self.user_panels.keys())
            self.combo_panel.set(name)
            messagebox.showinfo("Succes", f"Panoul solar '{name}' a fost adăugat în listă!")
        except Exception as ex:
            messagebox.showerror("Eroare", f"Verificați valorile introduse: {ex}")

    def save_custom_inverter(self):
        name = self.combo_inv.get().strip()
        if not name:
            messagebox.showwarning("Atenție", "Introduceți un nume pentru modelul invertorului în câmpul de text!")
            return
        try:
            inv = Inverter(
                model_name=name,
                max_dc_power=float(self.entry_inv_ac.get()) * 1.3,
                max_dc_voltage=float(self.entry_inv_maxv.get()),
                mppt_voltage_start=float(self.entry_inv_vstart.get()),
                mppt_voltage_min=float(self.entry_inv_mppt_min.get()),
                mppt_voltage_max=float(self.entry_inv_mppt_max.get()),
                max_dc_current=float(self.entry_inv_maxi.get()),
                num_mppts=int(self.entry_inv_mppts.get()),
                ac_nominal_power=float(self.entry_inv_ac.get()),
                efficiency=0.98
            )
            self.user_inverters[name] = inv
            self.combo_inv['values'] = list(self.user_inverters.keys())
            self.combo_inv.set(name)
            messagebox.showinfo("Succes", f"Invertorul '{name}' a fost adăugat în listă!")
        except Exception as ex:
            messagebox.showerror("Eroare", f"Verificați valorile introduse: {ex}")

    def save_custom_battery(self):
        name = self.combo_bat.get().strip()
        if not name or name == "Fara Baterie":
            messagebox.showwarning("Atenție", "Introduceți un nume valid pentru modelul bateriei în câmpul de text!")
            return
        try:
            bat = Battery(
                model_name=name,
                capacity_kwh=float(self.entry_bat_cap.get()),
                voltage=360.0,
                max_charge_power=float(self.entry_bat_power.get()),
                max_discharge_power=float(self.entry_bat_power.get()),
                efficiency=0.95,
                min_soc=float(self.entry_bat_minsoc.get()) / 100.0,
                initial_soc=0.50
            )
            self.user_batteries[name] = bat
            self.combo_bat['values'] = ["Fara Baterie"] + list(self.user_batteries.keys())
            self.combo_bat.set(name)
            messagebox.showinfo("Succes", f"Acumulatorul '{name}' a fost adăugat în listă!")
        except Exception as ex:
            messagebox.showerror("Eroare", f"Verificați valorile introduse: {ex}")

    # Functions to delete custom inputs from list
    def delete_custom_panel(self):
        name = self.combo_panel.get().strip()
        if name in self.user_panels:
            del self.user_panels[name]
            self.combo_panel['values'] = list(self.user_panels.keys())
            self.combo_panel.set("")
            self.clear_panel_fields()
            messagebox.showinfo("Șters", f"Panoul solar '{name}' a fost șters din listă.")
        else:
            messagebox.showwarning("Atenție", f"Modelul '{name}' nu se află în baza de date salvată!")

    def delete_custom_inverter(self):
        name = self.combo_inv.get().strip()
        if name in self.user_inverters:
            del self.user_inverters[name]
            self.combo_inv['values'] = list(self.user_inverters.keys())
            self.combo_inv.set("")
            self.clear_inverter_fields()
            messagebox.showinfo("Șters", f"Invertorul '{name}' a fost șters din listă.")
        else:
            messagebox.showwarning("Atenție", f"Modelul '{name}' nu se află în baza de date salvată!")

    def delete_custom_battery(self):
        name = self.combo_bat.get().strip()
        if name == "Fara Baterie" or not name:
            messagebox.showwarning("Atenție", "Nu puteți șterge opțiunea 'Fara Baterie'!")
            return
        if name in self.user_batteries:
            del self.user_batteries[name]
            self.combo_bat['values'] = ["Fara Baterie"] + list(self.user_batteries.keys())
            self.combo_bat.set("Fara Baterie")
            self.clear_battery_fields()
            messagebox.showinfo("Șters", f"Acumulatorul '{name}' a fost șters din listă.")
        else:
            messagebox.showwarning("Atenție", f"Modelul '{name}' nu se află în baza de date salvată!")

    # Clearing individual form sub-sections
    def clear_panel_fields(self):
        self.set_entry_val(self.entry_panel_pmax, "")
        self.set_entry_val(self.entry_panel_vmp, "")
        self.set_entry_val(self.entry_panel_imp, "")
        self.set_entry_val(self.entry_panel_voc, "")
        self.set_entry_val(self.entry_panel_tcoef, "")
        self.set_entry_val(self.entry_panel_tcoef_voc, "")
        self.set_entry_val(self.entry_panel_noct, "")

    def clear_inverter_fields(self):
        self.set_entry_val(self.entry_inv_ac, "")
        self.set_entry_val(self.entry_inv_maxv, "")
        self.set_entry_val(self.entry_inv_vstart, "")
        self.set_entry_val(self.entry_inv_mppt_min, "")
        self.set_entry_val(self.entry_inv_mppt_max, "")
        self.set_entry_val(self.entry_inv_maxi, "")
        self.set_entry_val(self.entry_inv_mppts, "")

    def clear_battery_fields(self):
        self.set_entry_val(self.entry_bat_cap, "0.0")
        self.set_entry_val(self.entry_bat_power, "0.0")
        self.set_entry_val(self.entry_bat_minsoc, "0")

    # Selection change bindings
    def on_panel_selection_change(self, event):
        val = self.combo_panel.get()
        if val in self.user_panels:
            panel = self.user_panels[val]
            self.set_entry_val(self.entry_panel_pmax, panel.p_max)
            self.set_entry_val(self.entry_panel_vmp, panel.v_mp)
            self.set_entry_val(self.entry_panel_imp, panel.i_mp)
            self.set_entry_val(self.entry_panel_voc, panel.v_oc)
            self.set_entry_val(self.entry_panel_tcoef, panel.temp_coeff_pmax)
            self.set_entry_val(self.entry_panel_tcoef_voc, panel.temp_coeff_voc)
            self.set_entry_val(self.entry_panel_noct, panel.noct)

    def on_inverter_selection_change(self, event):
        val = self.combo_inv.get()
        if val in self.user_inverters:
            inv = self.user_inverters[val]
            self.set_entry_val(self.entry_inv_ac, inv.ac_nominal_power)
            self.set_entry_val(self.entry_inv_maxv, inv.max_dc_voltage)
            self.set_entry_val(self.entry_inv_vstart, inv.mppt_voltage_start)
            self.set_entry_val(self.entry_inv_mppt_min, inv.mppt_voltage_min)
            self.set_entry_val(self.entry_inv_mppt_max, inv.mppt_voltage_max)
            self.set_entry_val(self.entry_inv_maxi, inv.max_dc_current)
            self.set_entry_val(self.entry_inv_mppts, inv.num_mppts)

    def on_battery_selection_change(self, event):
        val = self.combo_bat.get()
        if val == "Fara Baterie":
            self.clear_battery_fields()
            return
        if val in self.user_batteries:
            bat = self.user_batteries[val]
            self.set_entry_val(self.entry_bat_cap, bat.capacity_kwh)
            self.set_entry_val(self.entry_bat_power, bat.max_charge_power)
            self.set_entry_val(self.entry_bat_minsoc, int(bat.min_soc * 100))

    def set_entry_val(self, widget, value):
        widget.delete(0, tk.END)
        widget.insert(0, str(value))

    def load_preset_defaults(self):
        self.combo_panel.set("")
        self.combo_inv.set("")
        self.combo_bat.set("Fara Baterie")
        self.combo_bat['values'] = ["Fara Baterie"]
        
        self.clear_panel_fields()
        self.clear_inverter_fields()
        self.clear_battery_fields()

    def read_config_from_form(self) -> SystemConfig:
        panel_name = self.combo_panel.get().strip() or "Custom Panel"
        panel = SolarPanel(
            model_name=panel_name,
            p_max=float(self.entry_panel_pmax.get()),
            v_mp=float(self.entry_panel_vmp.get()),
            i_mp=float(self.entry_panel_imp.get()),
            v_oc=float(self.entry_panel_voc.get()),
            i_sc=float(self.entry_panel_voc.get()) * 1.08, # Approximate Isc
            temp_coeff_pmax=float(self.entry_panel_tcoef.get()),
            temp_coeff_voc=float(self.entry_panel_tcoef_voc.get()),
            noct=float(self.entry_panel_noct.get()),
            efficiency=0.21
        )
        
        inverter_name = self.combo_inv.get().strip() or "Custom Inverter"
        inverter = Inverter(
            model_name=inverter_name,
            max_dc_power=float(self.entry_inv_ac.get()) * 1.3,
            max_dc_voltage=float(self.entry_inv_maxv.get()),
            mppt_voltage_start=float(self.entry_inv_vstart.get()),
            mppt_voltage_min=float(self.entry_inv_mppt_min.get()),
            mppt_voltage_max=float(self.entry_inv_mppt_max.get()),
            max_dc_current=float(self.entry_inv_maxi.get()),
            num_mppts=int(self.entry_inv_mppts.get()),
            ac_nominal_power=float(self.entry_inv_ac.get()),
            efficiency=0.98
        )
        
        battery = None
        bat_name = self.combo_bat.get().strip()
        if bat_name != "Fara Baterie" and bat_name != "":
            cap = float(self.entry_bat_cap.get())
            power = float(self.entry_bat_power.get())
            min_soc_val = float(self.entry_bat_minsoc.get()) / 100.0
            if cap > 0:
                battery = Battery(
                    model_name=bat_name,
                    capacity_kwh=cap,
                    voltage=360.0,
                    max_charge_power=power,
                    max_discharge_power=power,
                    efficiency=0.95,
                    min_soc=min_soc_val,
                    initial_soc=0.50
                )

        return SystemConfig(
            panel=panel,
            inverter=inverter,
            num_panels=int(self.entry_total_panels.get()),
            strings_count=int(self.entry_strings.get()),
            panels_per_string=int(self.entry_panels_per_string.get()),
            tilt=float(self.entry_tilt.get()),
            azimuth=float(self.entry_azimuth.get()),
            albedo=float(self.entry_albedo.get()),
            soiling_loss=float(self.entry_soiling.get()) / 100.0,
            cable_loss=float(self.entry_cabling.get()) / 100.0,
            mismatch_loss=float(self.entry_mismatch.get()) / 100.0,
            buy_rate_ron=float(self.entry_buy_rate.get()),
            sell_rate_ron=float(self.entry_sell_rate.get()),
            battery=battery
        )

    def on_simulate_click(self):
        city = self.entry_city.get().strip()
        if not city:
            messagebox.showerror("Eroare", "Introduceti numele unui oras!")
            return
            
        self.btn_simulate.config(state="disabled", text="Se incarca...")
        self.update()
        
        # Geocode City
        loc = get_coordinates(city)
        if not loc:
            messagebox.showwarning("Atentie", f"Orasul '{city}' nu a fost gasit. Folosim date fallback pentru Bucuresti.")
            loc = {
                "latitude": 44.4323,
                "longitude": 26.1063,
                "name": "Bucuresti (Fallback)",
                "country": "Romania",
                "timezone": "Europe/Bucharest"
            }
        
        self.current_location = loc
        
        # Fetch data
        self.weather_data = fetch_solar_and_weather_data(loc['latitude'], loc['longitude'], loc['timezone'])
        
        if not self.weather_data:
            messagebox.showerror("Eroare", "Nu s-au putut descarca datele meteo.")
            self.btn_simulate.config(state="normal", text="Calculează & Simulează")
            return
            
        try:
            config = self.read_config_from_form()
            
            # Electrical Validations
            is_valid, warnings = config.validate_configuration()
            if not is_valid:
                self.lbl_validation.config(text="⚠️ DESIGN ERRONAT:\n" + "\n".join(warnings), foreground=COLOR_ERROR)
            elif warnings:
                self.lbl_validation.config(text="⚠️ ATENȚIE METRICE:\n" + "\n".join(warnings), foreground=COLOR_WARNING)
            else:
                self.lbl_validation.config(text="✅ Configurație electrică validată!", foreground=COLOR_SUCCESS)
            
            results = simulate_system(config, self.weather_data, loc['latitude'])
            
            # Update summary metrics
            summary = results["summary"]
            self.card_gen.config(text=f"{summary['total_generation_kwh']:.1f} kWh")
            self.card_load.config(text=f"{summary['total_load_kwh']:.1f} kWh")
            self.card_import.config(text=f"{summary['total_imported_kwh']:.1f} kWh")
            self.card_export.config(text=f"{summary['total_exported_kwh']:.1f} kWh")
            self.card_selfc.config(text=f"{summary['self_consumption_ratio']:.1f} %")
            self.card_autarky.config(text=f"{summary['autarky_ratio']:.1f} %")
            
            # Financial KPIs
            self.card_cost.config(text=f"{summary['cost_with_solar_ron']:.2f} RON")
            self.card_savings.config(text=f"{summary['total_savings_ron']:.2f} RON")
            
            # Draw charts
            self.plot_results(results, config)
            
        except Exception as ex:
            messagebox.showerror("Eroare", f"Eroare in timpul simularii: {ex}")
            import traceback
            traceback.print_exc()
            
        finally:
            self.btn_simulate.config(state="normal", text="Calculează & Simulează")

    def plot_results(self, results, config):
        hourly = results["hourly"]
        raw_times = hourly["time"]
        dates = [datetime.fromisoformat(t) for t in raw_times]

        # ------------------ Plot 1: Power vs Load (Primary - Left Panel) ------------------
        self.ax_power.clear()
        self.style_axes(self.ax_power)
        self.ax_power.plot(dates, hourly["ac_power"], label="Gen PV AC (kW)", color=COLOR_SUCCESS, linewidth=1.5)
        self.ax_power.plot(dates, hourly["load"], label="Consum Casa (kW)", color=COLOR_ERROR, linewidth=1.2, linestyle="--")
        
        if config.battery:
            self.ax_power.fill_between(dates, hourly["grid_import"], step="pre", alpha=0.15, label="Import Retea", color=COLOR_WARNING)
            self.ax_power.fill_between(dates, hourly["grid_export"], step="pre", alpha=0.15, label="Export Retea", color=COLOR_ACCENT)
            
        self.ax_power.set_ylabel("Putere (kW)")
        self.ax_power.legend(loc="upper right", facecolor=COLOR_CARD, edgecolor=COLOR_INPUT_BG, labelcolor=COLOR_TEXT)
        self.ax_power.set_title("Echilibru de Putere orara pe 7 zile (kW)", color=COLOR_TEXT)
        self.fig_power.autofmt_xdate()
        self.canvas_power.draw()

        # ------------------ Plot 2: Weather & Radiation (Right Panel Tab 1) ------------------
        self.ax_weather.clear()
        self.style_axes(self.ax_weather)
        
        ax_temp = self.ax_weather.twinx()
        line_irr = self.ax_weather.plot(dates, hourly["irradiance"], label="Radiatie pe acoperis (W/m²)", color=COLOR_ACCENT, linewidth=1.2)
        self.ax_weather.set_ylabel("Radiatie (W/m²)", color=COLOR_ACCENT)
        self.ax_weather.tick_params(axis='y', labelcolor=COLOR_ACCENT)
        
        line_t = ax_temp.plot(dates, hourly["ambient_temp"], label="Temp Ambientala (°C)", color=COLOR_WARNING, linewidth=1.2, linestyle="-.")
        ax_temp.set_ylabel("Temperatura (°C)", color=COLOR_WARNING)
        ax_temp.tick_params(axis='y', labelcolor=COLOR_WARNING)
        
        ax_temp.spines['right'].set_color("#313244")
        ax_temp.spines['left'].set_color("#313244")
        ax_temp.spines['top'].set_color("#313244")
        ax_temp.spines['bottom'].set_color("#313244")
        
        lines = line_irr + line_t
        labels = [l.get_label() for l in lines]
        self.ax_weather.legend(lines, labels, loc="upper right", facecolor=COLOR_CARD, edgecolor=COLOR_INPUT_BG, labelcolor=COLOR_TEXT)
        self.ax_weather.set_title("Conditiile Meteo locale estimate", color=COLOR_TEXT)
        self.fig_weather.autofmt_xdate()
        self.canvas_weather.draw()

        # ------------------ Plot 3: Battery SoC (Right Panel Tab 2) ------------------
        self.ax_battery.clear()
        self.style_axes(self.ax_battery)
        
        if config.battery:
            self.ax_battery.plot(dates, hourly["battery_soc"], label="State of Charge (%)", color="#cba6f7", linewidth=2.0)
            self.ax_battery.set_ylabel("Nivel Incarcare (%)")
            self.ax_battery.set_ylim(-5, 105)
            self.ax_battery.legend(loc="upper right", facecolor=COLOR_CARD, edgecolor=COLOR_INPUT_BG, labelcolor=COLOR_TEXT)
            self.ax_battery.set_title("Nivelul de incarcare a bateriei (SoC %)", color=COLOR_TEXT)
        else:
            self.ax_battery.text(0.5, 0.5, "Baterie neconfigurata", 
                                 horizontalalignment='center', verticalalignment='center',
                                 transform=self.ax_battery.transAxes, color=COLOR_TEXT, fontsize=12)
            self.ax_battery.set_title("Incarcare Baterie - Indisponibil", color=COLOR_TEXT)
            
        self.fig_battery.autofmt_xdate()
        self.canvas_battery.draw()

if __name__ == "__main__":
    app = SolarApp()
    app.mainloop()

import sys
from models import SystemConfig, SolarPanel, Inverter, Battery
from weather_service import get_coordinates, fetch_solar_and_weather_data
from simulator import simulate_system

def input_panel() -> SolarPanel:
    print("\n--- Introducere Panou Solar ---")
    name = input("Nume model panou: ").strip() or "Custom Panel"
    p_max = float(input("Putere maxima Pmax (W) [implicit 410]: ") or "410")
    v_mp = float(input("Tensiune Vmp (V) [implicit 34.4]: ") or "34.4")
    i_mp = float(input("Curent Imp (A) [implicit 11.92]: ") or "11.92")
    v_oc = float(input("Tensiune Voc (V) [implicit 41.5]: ") or "41.5")
    i_sc = float(input("Curent Isc (A) [implicit 12.78]: ") or "12.78")
    temp_coeff_pmax = float(input("Coef. temp Pmax (%/C) [implicit -0.34]: ") or "-0.34")
    temp_coeff_voc = float(input("Coef. temp Voc (%/C) [implicit -0.27]: ") or "-0.27")
    noct = float(input("Temperatura NOCT (C) [implicit 45.0]: ") or "45.0")
    eff = float(input("Eficienta celulelor [implicit 0.21]: ") or "0.21")
    return SolarPanel(name, p_max, v_mp, i_mp, v_oc, i_sc, temp_coeff_pmax, temp_coeff_voc, noct, eff)

def input_inverter() -> Inverter:
    print("\n--- Introducere Invertor ---")
    name = input("Nume model invertor: ").strip() or "Custom Inverter"
    ac_nom = float(input("Putere nominala AC (W) [implicit 5000]: ") or "5000")
    max_dc = float(input("Putere max DC admisa (W) [implicit 7500]: ") or "7500")
    max_v = float(input("Tensiune max DC (V) [implicit 600]: ") or "600")
    v_start = float(input("Tensiune pornire MPPT Vstart (V) [implicit 100]: ") or "100")
    mppt_min = float(input("MPPT min V [implicit 90]: ") or "90")
    mppt_max = float(input("MPPT max V [implicit 560]: ") or "560")
    max_i = float(input("Curent max DC per MPPT (A) [implicit 12.5]: ") or "12.5")
    num_mppts = int(input("Numar trackere MPPT [implicit 2]: ") or "2")
    eff = float(input("Eficienta invertor [implicit 0.984]: ") or "0.984")
    return Inverter(name, max_dc, max_v, v_start, mppt_min, mppt_max, max_i, num_mppts, ac_nom, eff)

def input_battery() -> Battery:
    print("\n--- Introducere Baterie (Apasati Enter pentru Fara Baterie) ---")
    name = input("Nume model baterie (gol pentru Fara Baterie): ").strip()
    if not name:
        return None
    cap = float(input("Capacitate stocare (kWh) [implicit 10.0]: ") or "10.0")
    v = float(input("Tensiune nominala (V) [implicit 360.0]: ") or "360.0")
    max_chg = float(input("Putere max incarcare (kW) [implicit 5.0]: ") or "5.0")
    max_dischg = float(input("Putere max descarcare (kW) [implicit 5.0]: ") or "5.0")
    eff = float(input("Eficienta round-trip [implicit 0.95]: ") or "0.95")
    min_soc = float(input("Limita descarcare Min SoC (ex: 0.10) [implicit 0.10]: ") or "0.10")
    return Battery(name, cap, v, max_chg, max_dischg, eff, min_soc)

def run_cli():
    print("====================================================")
    print("      SOLAR SIMULATOR PRO - CS Advanced Project     ")
    print("====================================================")
    
    # 1. City / Geolocation
    city = input("Oras pentru simulare (implicit: Bucharest): ").strip() or "Bucharest"
    loc = get_coordinates(city)
    if not loc:
        print("[Warning] Orasul nu a fost gasit. Se ruleaza cu date fallback pentru Bucuresti.")
        loc = {
            "latitude": 44.4323,
            "longitude": 26.1063,
            "name": "Bucuresti (Fallback)",
            "country": "Romania",
            "timezone": "Europe/Bucharest"
        }
    else:
        print(f"Coordonate: Lat {loc['latitude']:.4f}, Lon {loc['longitude']:.4f} ({loc['timezone']})")
    
    # 2. Equipment Inputs (All values are customized by the user)
    panel = input_panel()
    inverter = input_inverter()
    battery = input_battery()
    
    # 3. Sizing and Advanced Constants
    print("\n--- Configuratie Structura & Sizing ---")
    num_panels = int(input("Numar total de panouri [implicit 12]: ") or "12")
    strings = int(input("Numar string-uri in paralel [implicit 2]: ") or "2")
    panels_per_string = int(input("Panouri per string [implicit 6]: ") or "6")
    
    tilt = float(input("Inclinatie acoperis (grade) [implicit 35]: ") or "35")
    azimuth = float(input("Azimut (180 = Sud, 90 = Est, 270 = Vest) [implicit 180]: ") or "180")
    
    print("\n--- Parametri Fizici & Economici Avansati ---")
    albedo = float(input("Albedo sol (reflectivitate) [implicit 0.20]: ") or "0.20")
    soiling = float(input("Pierderi depunere praf/murdarie (%) [implicit 3]: ") or "3") / 100.0
    cabling = float(input("Pierderi cabluri DC/AC (%) [implicit 2]: ") or "2") / 100.0
    mismatch = float(input("Pierderi mismatch panouri (%) [implicit 2]: ") or "2") / 100.0
    
    buy_rate = float(input("Tarif import retea (RON/kWh) [implicit 0.80]: ") or "0.80")
    sell_rate = float(input("Tarif export retea (RON/kWh) [implicit 0.20]: ") or "0.20")

    config = SystemConfig(
        panel=panel,
        inverter=inverter,
        num_panels=num_panels,
        strings_count=strings,
        panels_per_string=panels_per_string,
        tilt=tilt,
        azimuth=azimuth,
        albedo=albedo,
        soiling_loss=soiling,
        cable_loss=cabling,
        mismatch_loss=mismatch,
        buy_rate_ron=buy_rate,
        sell_rate_ron=sell_rate,
        battery=battery
    )
    
    # 4. Rigorous Electrical Validations
    is_valid, warnings = config.validate_configuration()
    print("\n--- RAPORT VALIDARE ELECTRICA ---")
    if is_valid:
        print("[OK] Toate limitele electrice sunt respectate.")
    else:
        print("[CRITICAL ERROR] Configuratia incalca siguranta sistemului:")
        
    for w in warnings:
        print(f" - {w}")
        
    if not is_valid:
        cont = input("\nFortati rularea simularii in ciuda erorilor? (d/n, implicit d): ").lower()
        if cont == 'n':
            print("Simulare abandonata.")
            sys.exit(0)

    # 5. Fetch weather and run
    print(f"\nDescarcare date meteo Open-Meteo pentru {loc['name']}...")
    weather = fetch_solar_and_weather_data(loc['latitude'], loc['longitude'], loc['timezone'])
    if not weather:
        print("[Error] Nu s-au putut descarca datele de radiatie solara.")
        sys.exit(1)
        
    print("Simulare orara pe 168 ore (7 zile)...")
    results = simulate_system(config, weather, loc['latitude'])
    summary = results["summary"]
    
    # 6. Technical & Economic Summary
    print("\n" + "="*60)
    print(f"      REZULTATE METRICE SI ECONOMICE - {loc['name']}")
    print("="*60)
    print(f"Sistem: {num_panels} panouri x {panel.p_max}W = {num_panels * panel.p_max / 1000:.2f} kWp DC")
    print(f"Invertor: {inverter.model_name} | Baterie: {battery.model_name if battery else 'Niciuna'}")
    print("-"*60)
    print(f"Productie Totala Generata:     {summary['total_generation_kwh']:.2f} kWh")
    print(f"Consum Total Casa:             {summary['total_load_kwh']:.2f} kWh")
    print(f"Energie Importata din Grid:    {summary['total_imported_kwh']:.2f} kWh")
    print(f"Energie Exportata (Surplus):   {summary['total_exported_kwh']:.2f} kWh")
    print(f"Clipped Power (Limitare AC):   {summary['total_clipped_kwh']:.2f} kWh")
    print("-"*60)
    print(f"Rata de Autoconsum (PV):       {summary['self_consumption_ratio']:.1f} %")
    print(f"Grad de Autarhie (Suficienta): {summary['autarky_ratio']:.1f} %")
    print("-"*60)
    print(f"Cost electricitate FARA Solar: {summary['cost_without_solar_ron']:.2f} RON")
    print(f"Cost electricitate CU Solar:   {summary['cost_with_solar_ron']:.2f} RON")
    print(f"ECONOMII FINANCIARE (7 Zile):   {summary['total_savings_ron']:.2f} RON")
    print("="*60)

if __name__ == "__main__":
    run_cli()

import math
from datetime import datetime
from typing import Dict, Any, List
from models import SystemConfig

# Solar Simulator module containing geometric transposition, cell thermal, and economic models

def get_household_load(hour: int) -> float:
    """
    Returns simulated typical household load (kW) for a given hour of the day.
    """
    if 7 <= hour < 9:
        return 1.5  # Morning routine
    elif 17 <= hour < 22:
        return 2.2  # Evening activities
    elif 9 <= hour < 17:
        return 0.8  # Daytime baseline
    else:
        return 0.4  # Night baseline

def simulate_system(config: SystemConfig, weather_data: Dict[str, Any], latitude: float) -> Dict[str, Any]:
    """
    Runs an hourly simulation of the PV system over the weather forecast period.
    Calculates solar position, tilted irradiance, temperature losses (NOCT), inverter clipping, battery SoC, and financial savings.
    """
    hourly = weather_data.get("hourly", {})
    times = hourly.get("time", [])
    temps = hourly.get("temperature_2m", [])
    clouds = hourly.get("cloud_cover", [])
    ghi = hourly.get("shortwave_radiation", [])
    dir_hor = hourly.get("direct_radiation", [])
    dif_hor = hourly.get("diffuse_radiation", [])

    num_hours = len(times)
    
    # Output arrays
    out_irradiance: List[float] = [] # W/m2 on tilted surface
    out_dc_power: List[float] = []   # kW DC generated
    out_ac_power: List[float] = []   # kW AC output
    out_load: List[float] = []       # kW household consumption
    out_battery_soc: List[float] = [] # % State of charge
    out_grid_export: List[float] = [] # kW sent to grid
    out_grid_import: List[float] = [] # kW taken from grid
    out_clipping: List[float] = []    # kW clipped by inverter limit

    # Constants & Parameters
    albedo = config.albedo
    phi = math.radians(latitude)
    beta = math.radians(config.tilt)
    gamma = math.radians(config.azimuth)

    # Battery State initialization
    bat_soc = config.battery.initial_soc if config.battery else 0.0
    bat_capacity = config.battery.capacity_kwh if config.battery else 0.0
    min_soc = config.battery.min_soc if config.battery else 0.10

    # Totals
    total_generation = 0.0
    total_load = 0.0
    total_clipped = 0.0
    total_imported = 0.0
    total_exported = 0.0

    # Financial accounts
    total_cost_without_solar = 0.0
    total_cost_with_solar = 0.0

    # Combined system loss multiplier
    # e.g. soiling (3%), cabling (2%), mismatch (2%)
    dc_loss_factor = (1.0 - config.soiling_loss) * (1.0 - config.mismatch_loss)
    ac_loss_factor = (1.0 - config.cable_loss)

    for i in range(num_hours):
        # 1. Parse time
        time_str = times[i]
        dt = datetime.fromisoformat(time_str)
        day_of_year = dt.timetuple().tm_yday
        hour = dt.hour

        # 2. Get hourly weather inputs
        t_amb = temps[i]
        g_h = ghi[i]
        g_dir_h = dir_hor[i]
        g_dif_h = dif_hor[i]

        # 3. Calculate solar geometry
        declination = math.radians(23.45 * math.sin(math.radians(360.0 / 365.0 * (284 + day_of_year))))
        hour_angle = math.radians(15.0 * (hour - 12.0))

        # Solar elevation angle
        sin_alpha = math.sin(phi) * math.sin(declination) + math.cos(phi) * math.cos(declination) * math.cos(hour_angle)
        alpha = math.asin(max(-1.0, min(1.0, sin_alpha)))

        # Solar azimuth angle
        cos_alpha = math.cos(alpha)
        if cos_alpha > 0.01:
            cos_theta_s = (math.sin(declination) * math.cos(phi) - math.cos(declination) * math.sin(phi) * math.cos(hour_angle)) / cos_alpha
            sun_azimuth = math.acos(max(-1.0, min(1.0, cos_theta_s)))
            if hour_angle > 0:  # Afternoon
                sun_azimuth = 2.0 * math.pi - sun_azimuth
        else:
            sun_azimuth = math.pi # Default to South

        # 4. Angle of Incidence (theta) on tilted surface
        cos_theta = cos_alpha * math.sin(beta) * math.cos(sun_azimuth - gamma) + sin_alpha * math.cos(beta)
        
        g_t = 0.0
        if alpha > 0.0 and cos_theta > 0.0:
            divisor = max(0.087, sin_alpha)  # 5 degrees elevation limit
            g_direct_tilted = g_dir_h * (cos_theta / divisor)
            g_diffuse_tilted = g_dif_h * (1.0 + math.cos(beta)) / 2.0
            g_reflected_tilted = g_h * albedo * (1.0 - math.cos(beta)) / 2.0
            g_t = max(0.0, g_direct_tilted) + g_diffuse_tilted + g_reflected_tilted
        else:
            g_t = 0.0

        # 5. Cell Temperature and Thermal Losses (Standard IEC NOCT model)
        # Formula: T_cell = T_amb + G_t * ((NOCT - 20) / 800)
        t_cell = t_amb + g_t * ((config.panel.noct - 20.0) / 800.0)
        
        temp_loss_factor = 1.0 + (config.panel.temp_coeff_pmax / 100.0) * (t_cell - 25.0)
        temp_loss_factor = max(0.1, temp_loss_factor)

        # 6. Electrical generation calculations
        # DC Power of a single panel under STC (1000 W/m2)
        p_dc_panel = config.panel.p_max * (g_t / 1000.0) * temp_loss_factor
        
        # Total DC power applying DC losses (soiling & mismatch)
        p_dc_system = p_dc_panel * config.num_panels * dc_loss_factor
        p_dc_kw = p_dc_system / 1000.0

        # AC power before clipping (applying inverter and AC cable efficiency)
        p_ac_ideal = p_dc_kw * config.inverter.efficiency * ac_loss_factor
        
        # Apply inverter nominal AC output limit (clipping)
        p_ac_limit = config.inverter.ac_nominal_power / 1000.0
        p_ac_kw = min(p_ac_ideal, p_ac_limit)
        clipping_kw = max(0.0, p_ac_ideal - p_ac_limit)

        # 7. Household load and battery charging/discharging
        load_kw = get_household_load(hour)
        net_power = p_ac_kw - load_kw 
        
        grid_export = 0.0
        grid_import = 0.0

        if config.battery:
            if net_power > 0.0:
                # Surplus: Charge
                free_cap = bat_capacity * (1.0 - bat_soc)
                charge_power = min(net_power, config.battery.max_charge_power)
                stored_energy = min(charge_power * 1.0 * config.battery.efficiency, free_cap)
                
                if bat_capacity > 0.0:
                    bat_soc += stored_energy / bat_capacity
                
                actual_charge_draw = stored_energy / config.battery.efficiency if config.battery.efficiency > 0 else 0
                grid_export = max(0.0, net_power - actual_charge_draw)
            else:
                # Deficit: Discharge
                deficit = abs(net_power)
                available_energy = max(0.0, (bat_soc - min_soc) * bat_capacity)
                discharge_power = min(deficit, config.battery.max_discharge_power)
                discharged_energy = min(discharge_power * 1.0, available_energy * config.battery.efficiency)
                
                if bat_capacity > 0.0:
                    bat_soc -= (discharged_energy / config.battery.efficiency) / bat_capacity
                
                grid_import = max(0.0, deficit - discharged_energy)
        else:
            if net_power > 0.0:
                grid_export = net_power
            else:
                grid_import = abs(net_power)

        # Record values
        out_irradiance.append(g_t)
        out_dc_power.append(p_dc_kw)
        out_ac_power.append(p_ac_kw)
        out_load.append(load_kw)
        out_battery_soc.append(bat_soc * 100.0)
        out_grid_export.append(grid_export)
        out_grid_import.append(grid_import)
        out_clipping.append(clipping_kw)

        # Update totals
        total_generation += p_ac_kw
        total_load += load_kw
        total_clipped += clipping_kw
        total_imported += grid_import
        total_exported += grid_export

        # 8. Financial simulations
        # Cost if we imported all required electricity at buy rate
        total_cost_without_solar += load_kw * config.buy_rate_ron
        # Cost with solar: Import costs minus feed-in tariff revenues
        total_cost_with_solar += (grid_import * config.buy_rate_ron) - (grid_export * config.sell_rate_ron)

    # Compile simulation results
    total_savings = total_cost_without_solar - total_cost_with_solar
    
    return {
        "summary": {
            "total_generation_kwh": total_generation,
            "total_load_kwh": total_load,
            "total_clipped_kwh": total_clipped,
            "total_imported_kwh": total_imported,
            "total_exported_kwh": total_exported,
            "self_consumption_ratio": ((total_generation - total_exported) / total_generation * 100.0) if total_generation > 0 else 0.0,
            "autarky_ratio": ((total_load - total_imported) / total_load * 100.0) if total_load > 0 else 0.0,
            "cost_without_solar_ron": total_cost_without_solar,
            "cost_with_solar_ron": total_cost_with_solar,
            "total_savings_ron": total_savings
        },
        "hourly": {
            "time": times,
            "irradiance": out_irradiance,
            "dc_power": out_dc_power,
            "ac_power": out_ac_power,
            "load": out_load,
            "battery_soc": out_battery_soc,
            "grid_export": out_grid_export,
            "grid_import": out_grid_import,
            "clipping": out_clipping,
            "ambient_temp": temps
        }
    }

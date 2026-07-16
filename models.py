from dataclasses import dataclass
from typing import Tuple, List, Dict, Any

@dataclass
class SolarPanel:
    model_name: str
    p_max: float           # Peak Power (Watts, e.g., 410W)
    v_mp: float            # Voltage at Maximum Power (Volts, e.g., 34.4V)
    i_mp: float            # Current at Maximum Power (Amps, e.g., 11.92A)
    v_oc: float            # Open Circuit Voltage (Volts, e.g., 41.5V)
    i_sc: float            # Short Circuit Current (Amps, e.g., 12.78A)
    temp_coeff_pmax: float # Temperature coefficient of Pmax (%/°C, e.g., -0.34)
    temp_coeff_voc: float  # Temperature coefficient of Voc (%/°C, e.g., -0.28)
    noct: float            # Nominal Operating Cell Temperature (°C, e.g., 45.0)
    efficiency: float      # Cell efficiency (fraction, e.g., 0.21)

@dataclass
class Inverter:
    model_name: str
    max_dc_power: float        # Max allowable DC input power (Watts, e.g., 7500W)
    max_dc_voltage: float      # Max DC input voltage (Volts, e.g., 600V)
    mppt_voltage_start: float  # MPPT startup/activation voltage (Volts, e.g., 120V)
    mppt_voltage_min: float    # Minimum voltage for MPPT range (Volts, e.g., 90V)
    mppt_voltage_max: float    # Maximum voltage for MPPT range (Volts, e.g., 500V)
    max_dc_current: float      # Max input current per MPPT input (Amps, e.g., 12.5A)
    num_mppts: int             # Number of independent MPPT trackers (e.g., 2)
    ac_nominal_power: float    # Rated AC output power (Watts, e.g., 5000W)
    efficiency: float          # Inverter conversion efficiency (fraction, e.g., 0.984)

@dataclass
class Battery:
    model_name: str
    capacity_kwh: float        # Nominal capacity (kWh, e.g., 10.0)
    voltage: float             # Nominal system voltage (Volts, e.g., 360V)
    max_charge_power: float    # Max charge rate (kW, e.g., 5.0)
    max_discharge_power: float  # Max discharge rate (kW, e.g., 5.0)
    efficiency: float          # Round-trip efficiency (fraction, e.g., 0.95)
    min_soc: float = 0.10      # Minimum allowable State of Charge (fraction, e.g., 0.10)
    initial_soc: float = 0.50  # Initial State of Charge (fraction, e.g., 0.50)

class SystemConfig:
    def __init__(
        self,
        panel: SolarPanel,
        inverter: Inverter,
        num_panels: int,
        strings_count: int,
        panels_per_string: int,
        tilt: float,
        azimuth: float,
        albedo: float = 0.20,         # Ground reflectivity factor
        soiling_loss: float = 0.03,    # Dust and environmental loss (fraction)
        cable_loss: float = 0.02,      # DC/AC cabling losses (fraction)
        mismatch_loss: float = 0.02,   # Module manufacturing mismatch losses (fraction)
        buy_rate_ron: float = 0.80,    # Cost of electricity imported from grid (RON/kWh)
        sell_rate_ron: float = 0.20,   # Feed-in tariff price exported to grid (RON/kWh)
        battery: Battery = None
    ):
        self.panel = panel
        self.inverter = inverter
        self.num_panels = num_panels
        self.strings_count = strings_count
        self.panels_per_string = panels_per_string
        self.tilt = tilt
        self.azimuth = azimuth
        self.albedo = albedo
        self.soiling_loss = soiling_loss
        self.cable_loss = cable_loss
        self.mismatch_loss = mismatch_loss
        self.buy_rate_ron = buy_rate_ron
        self.sell_rate_ron = sell_rate_ron
        self.battery = battery

    def validate_configuration(self) -> Tuple[bool, List[str]]:
        """
        Runs rigorous electrical validation for string configurations against inverter design constraints.
        Returns (is_valid, list_of_warning_or_error_messages).
        """
        errors_warnings = []
        is_valid = True

        # 1. Total panel count layout check
        total_panels_calc = self.strings_count * self.panels_per_string
        if total_panels_calc != self.num_panels:
            errors_warnings.append(
                f"Error: Panel layout mismatch! Declared panels ({self.num_panels}) "
                f"does not equal layout allocation: {self.strings_count} strings * {self.panels_per_string} panels = {total_panels_calc}."
            )
            is_valid = False

        # 2. Maximum string Voc at cold design temperature (-15°C standard for Romania/Central Europe)
        t_design_min = -15.0
        voc_temp_coef = self.panel.temp_coeff_voc  # typically -0.28 %/°C
        temp_delta = t_design_min - 25.0  # relative to STC 25°C
        voc_cold_panel = self.panel.v_oc * (1.0 + (voc_temp_coef / 100.0) * temp_delta)
        string_v_oc_cold = self.panels_per_string * voc_cold_panel
        
        if string_v_oc_cold > self.inverter.max_dc_voltage:
            errors_warnings.append(
                f"Error: String Open Circuit Voltage at cold design temperature -15°C ({string_v_oc_cold:.1f} V) "
                f"exceeds Inverter Max DC Voltage limit ({self.inverter.max_dc_voltage:.1f} V)! High risk of component destruction."
            )
            is_valid = False
        elif string_v_oc_cold > self.inverter.max_dc_voltage * 0.90:
            errors_warnings.append(
                f"Warning: Cold design string voltage ({string_v_oc_cold:.1f} V) is within 10% of the "
                f"Inverter Max DC limit ({self.inverter.max_dc_voltage:.1f} V). Tight safety margin."
            )

        # 3. Startup Voltage check
        string_v_mp = self.panels_per_string * self.panel.v_mp
        if string_v_mp < self.inverter.mppt_voltage_start:
            errors_warnings.append(
                f"Error: String MPPT Voltage ({string_v_mp:.1f} V) is lower than Inverter Startup "
                f"Activation Voltage ({self.inverter.mppt_voltage_start:.1f} V). Inverter will fail to initialize."
            )
            is_valid = False

        # 4. MPPT Voltage range check
        if string_v_mp < self.inverter.mppt_voltage_min:
            errors_warnings.append(
                f"Warning: String MPPT Operating Voltage ({string_v_mp:.1f} V) is below Inverter "
                f"minimum MPPT tracking window ({self.inverter.mppt_voltage_min:.1f} V). Low efficiency operation."
            )
        elif string_v_mp > self.inverter.mppt_voltage_max:
            errors_warnings.append(
                f"Warning: String MPPT Operating Voltage ({string_v_mp:.1f} V) exceeds Inverter "
                f"maximum MPPT tracking window ({self.inverter.mppt_voltage_max:.1f} V)."
            )

        # 5. String Current check per MPPT input channel
        if self.panel.i_mp > self.inverter.max_dc_current:
            errors_warnings.append(
                f"Warning: String operating current Imp ({self.panel.i_mp:.1f} A) exceeds "
                f"Inverter Max MPPT input current limit ({self.inverter.max_dc_current:.1f} A). Current clipping will occur."
            )

        # 6. MPPT Tracker Allocations
        if self.strings_count > self.inverter.num_mppts:
            errors_warnings.append(
                f"Warning: String count ({self.strings_count}) exceeds available Inverter MPPT "
                f"trackers ({self.inverter.num_mppts}). You will need to parallel strings, which increases current."
            )

        # 7. Sizing Ratio (DC/AC oversizing check)
        total_dc_power = self.num_panels * self.panel.p_max
        dc_ac_ratio = total_dc_power / self.inverter.ac_nominal_power
        if dc_ac_ratio > 1.50:
            errors_warnings.append(
                f"Warning: Sizing DC/AC ratio is extremely high ({dc_ac_ratio:.2f}). Inverter will experience "
                f"massive power clipping. Check inverter maximum DC input limit."
            )
        elif dc_ac_ratio < 0.80:
            errors_warnings.append(
                f"Warning: DC/AC ratio is low ({dc_ac_ratio:.2f}). Inverter capacity is underutilized."
            )

        return is_valid, errors_warnings

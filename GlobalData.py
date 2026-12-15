import numpy as np
import pandas as pd

# Cache variable to ensure we only read Excel and generate data ONCE
_CACHED_GLOBAL_DATA = None

def GlobalData():
    global _CACHED_GLOBAL_DATA
    
    # If the data has already been generated, return it immediately
    if _CACHED_GLOBAL_DATA is not None:
        return _CACHED_GLOBAL_DATA

    No_days = 1
    No_slot = 4  # 15-min steps
    T_TOTAL = 24 * No_slot * No_days
    
    # FCR-N Market Data (5-min steps)
    No_slot_fcr = 12 # 5-min steps per hour = 60/5
    T_TOTAL_fcr = 24 * No_slot_fcr
    
    PmaxGrid = np.random.uniform(2000, 4000, (1, T_TOTAL))
    MaxCh = 2500/5
    MaxDch = 2500/5
    MaxSoC = 5000/5

    BESS_INITIAL_SOE = 0.2*MaxSoC 

    ETA_BESS = 0.95
    MaxChTruck = 300
    TruckCap = 600
    
    PmaxCharger = {1:250, 2:250, 3:250, 4:250, 5:250, 6:250, 7:250, 8:150, 9:150, 10:150, 11:150, 12:150}
    #, 13:250, 14:150, 15:150}
    No_Charger = len(PmaxCharger)
    
    # --- GENERATE PV DATA (Typical June day in Sweden, Max 200 kW) ---
    PV_max = 200  # kW
    time_hours_arr = np.array([t / No_slot for t in range(T_TOTAL)])
    daylight_fraction = np.cos((time_hours_arr - 13) * np.pi / 10)
    daylight_fraction = np.clip(daylight_fraction, 0, 1)
    np.random.seed(99) 
    cloud_factor = np.random.uniform(0.80, 1.0, T_TOTAL)
    PV_array = PV_max * daylight_fraction * cloud_factor
    PVgen = {t: 1*PV_array[t] for t in range(T_TOTAL)}

    # --- FCR-N Parameters ---
    # Read FCR-N Capacity Prices from Excel
    try:
        # Assumes the file is named 'FCR_N_24hr.xlsx' in the same directory
        df_fcr = pd.read_excel('FCR_N_24hr.xlsx', sheet_name='5_min_resolution')
        df_IDM = pd.read_excel('FCR_N_24hr.xlsx', sheet_name='IDM')
        # Extract the price column as a numpy array
        FCR_prices = df_fcr['Average Price (EUR/MW)'].values
        IDM_prices = df_IDM['Price (EUR/MW)'].values
        # Ensure the array is exactly 288 steps long
        if len(FCR_prices) != T_TOTAL_fcr:
            print(f"Warning: Excel FCR prices length is {len(FCR_prices)}, expected {T_TOTAL_fcr}. Truncating/Padding.")
            # Pad with the last value or truncate to fit exactly 288 steps
            if len(FCR_prices) > T_TOTAL_fcr:
                FCR_prices = FCR_prices[:T_TOTAL_fcr]
            else:
                FCR_prices = np.pad(FCR_prices, (0, T_TOTAL_fcr - len(FCR_prices)), 'edge')
                
        print("Successfully loaded FCR-N prices from Excel.")
        
    except Exception as e:
        print(f"Warning: Could not read 'FCR_N_24hr.xlsx'. Using fallback random prices. Error: {e}")
        np.random.seed(123)
        FCR_prices = np.random.uniform(20, 50, T_TOTAL_fcr)
        
    max_fcr_price = np.max(FCR_prices)
    price_NU = 80  # Energy price for upwards (euro/MWh)
    price_ND = 80  # Energy price for downwards (euro/MWh)
    
    # Random Frequency Deviation for Day D

    # Random Frequency Deviation for Day D
    np.random.seed(456)
    f_dev = 50 + np.random.normal(0, 0.05, T_TOTAL_fcr)
    f_dev = np.clip(f_dev, 49.9, 50.1)

    # Gamma factors (linear proportion of usage, 0 to 1)
    # If f = 49.9, (50 - 49.9)/0.1 = 1.0 (100% activated)
    # If f = 50.0, (50 - 50.0)/0.1 = 0.0 (0% activated)
    gamma_up = {t: max(0, (50 - f_dev[t]) / 0.1) * (1/No_slot_fcr) for t in range(T_TOTAL_fcr)}
    gamma_down = {t: max(0, (f_dev[t] - 50) / 0.1) * (1/No_slot_fcr) for t in range(T_TOTAL_fcr)}

    # Save to cache
    _CACHED_GLOBAL_DATA = [No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS, BESS_INITIAL_SOE, 
                           MaxChTruck, TruckCap, PmaxCharger, PVgen, 
                           No_slot_fcr, T_TOTAL_fcr, FCR_prices, IDM_prices, max_fcr_price, price_NU, price_ND, gamma_up, gamma_down]

    return _CACHED_GLOBAL_DATA
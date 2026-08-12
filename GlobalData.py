def GlobalData():

    import numpy as np
    No_days = 1
    No_slot = 4
    T_TOTAL = 24 * No_slot * No_days
    
    PmaxGrid = np.random.uniform(2000, 4000, (1, T_TOTAL))
    MaxCh = 2500/5
    MaxDch = 2500/5
    MaxSoC = 5000/5

    BESS_INITIAL_SOE = 0.2*MaxSoC 

    ETA_BESS = 0.95
    MaxChTruck = 300
    TruckCap = 600
    
    PmaxCharger = {1:250, 2:250, 3:250, 4:250, 5:250, 6:250, 7:250, 8:150, 9:150, 10:150, 11:150, 12:150, 13:250, 14:150, 15:150}
    No_Charger = len(PmaxCharger)
    
    # --- GENERATE PV DATA (Typical June day in Sweden, Max 300 kW) ---
    PV_max = 200  # kW
    time_hours_arr = np.array([t / No_slot for t in range(T_TOTAL)])
    
    # Sunlight from 03:00 to 23:00 (20 hours), peaking at 13:00
    daylight_fraction = np.cos((time_hours_arr - 13) * np.pi / 10)
    daylight_fraction = np.clip(daylight_fraction, 0, 1) # No negative generation at night
    
    # Add slight random cloud cover variation (between 80% and 100% of clear sky)
    np.random.seed(99) 
    cloud_factor = np.random.uniform(0.80, 1.0, T_TOTAL)
    
    PV_array = PV_max * daylight_fraction * cloud_factor
    PVgen = {t: 1*PV_array[t] for t in range(T_TOTAL)}

    return No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger, PVgen
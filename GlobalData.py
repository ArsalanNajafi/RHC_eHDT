def GlobalData():

    import numpy as np
    No_days = 1
    No_slot = 4
    PmaxGrid = np.random.uniform(1000, 2000, (1, 24*No_slot*No_days))
    MaxCh = 500
    MaxDch = 500
    MaxSoC = 1000
    ETA_BESS = 0.95
    BESS_INITIAL_SOE = 100.0 
    MaxChTruck = 300
    TruckCap = 600
    #PmaxCharger = {1:150, 2:150, 3:100, 4:100}
    PmaxCharger = {1:150, 2:150}

    No_Charger = len(PmaxCharger)
    



    return No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger
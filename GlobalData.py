def GlobalData():

    import numpy as np
    No_days = 1
    No_slot = 4
    PmaxGrid = np.random.uniform(10000, 20000, (1, 24*No_slot*No_days))
    MaxCh = 2500
    MaxDch = 2500
    MaxSoC = 5000
    ETA_BESS = 0.95
    BESS_INITIAL_SOE = 1000.0 
    MaxChTruck = 300
    TruckCap = 600
    #PmaxCharger = {1:250, 2:250, 3:100, 4:100}
    PmaxCharger = {1:250, 2:250, 3:250, 4:250, 5:250, 6:250, 7:250, 8:250, 9:250, 10:250, 11:250, 12:250, 13:250, 14:150, 15:150, 16:150,
                   17:150, 18:150, 19:150, 20:150, 21:150, 22:150}  
    No_Charger = len(PmaxCharger)
    
    PVgen = {i:0 for i in range(0,No_days*No_slot*24)}


    return No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger, PVgen
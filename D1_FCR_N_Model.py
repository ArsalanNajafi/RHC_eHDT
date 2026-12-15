import pyomo.environ as pyo

def D1_FCR_N_Model(AllTrucks, prices, PmaxGrid, PVgen, FCR_prices):
    from GlobalData import GlobalData
    [No_days, No_slot, No_Charger, PmaxGrid0, MaxCh, MaxDch, MaxSoC, ETA_BESS, BESS_INITIAL_SOE, 
     MaxChTruck, TruckCap, PmaxCharger, PVgen0, No_slot_fcr, T_TOTAL_fcr, FCR_prices, IDM_prices, 
     max_fcr_price, price_NU, price_ND, gamma_up, gamma_down] = GlobalData()
    
    model = pyo.ConcreteModel()
    model.TotTime = 24*No_days*No_slot
    model.TotTimeFcr = T_TOTAL_fcr
    model.NoCharger = No_Charger
    FCRmaxContribution = 1000 #kW
    model.T = pyo.RangeSet(0, model.TotTime-1)
    model.T_fcr = pyo.RangeSet(0, model.TotTimeFcr-1)
    model.J = pyo.Set(initialize=[x + 1 for x in range(model.NoCharger)])
    model.I = pyo.Set(initialize=AllTrucks.keys())

    # --- Variables ---
    model.p_grid = pyo.Var(model.T, within=pyo.NonNegativeReals)
    model.chBESS = pyo.Var(model.T, within=(0, MaxCh))
    model.DchBESS = pyo.Var(model.T, within=(0, MaxDch))
    model.SOCBess = pyo.Var(model.T, within=(0.09*MaxSoC, 0.99*MaxSoC))
    model.IBess = pyo.Var(model.T, within=pyo.Binary)  
    model.chTruck = pyo.Var(model.I, model.J, model.T, within=pyo.NonNegativeReals)
    model.SOCTruck = pyo.Var(model.I, model.T, within=(0, TruckCap))
    model.y_assign = pyo.Var(model.I, model.J, model.T, within=pyo.Binary)
    model.slack = pyo.Var(model.I, within=pyo.NonNegativeReals)

    # FCR-N Variables
    model.H = pyo.RangeSet(0, 23) # 24 1-hour blocks
    model.P_N_bid_hour = pyo.Var(model.H, within=pyo.NonNegativeReals)
    model.z_bid_hour = pyo.Var(model.H, within=pyo.Binary) # 1 if capacity > 0 in this hour

    # --- Constraints ---
    def Grid_balance(model, t):
        return model.p_grid[t] + PVgen[t] >= model.chBESS[t] + sum(model.chTruck[i, j, t] for j in model.J for i in model.I)
    model.ConGrid_balance = pyo.Constraint(model.T, rule=Grid_balance)

    def GridMaxLimit(model, t):
        return model.p_grid[t] <= PmaxGrid[0, t]
    model.ConGridMaxLimit = pyo.Constraint(model.T, rule=GridMaxLimit)

    def bess_SOCbalance(model, t):
        if t == 0: return model.SOCBess[t] == BESS_INITIAL_SOE
        return model.SOCBess[t] == model.SOCBess[t-1] + (model.chBESS[t]*ETA_BESS - model.DchBESS[t]/ETA_BESS) / No_slot
    model.Conbess_SOCbalance = pyo.Constraint(model.T, rule=bess_SOCbalance)

    # --- BESS Charge/Discharge Exclusion ---
    def BESSch_Dch_exclusion1(model, t):
        return model.DchBESS[t] <= MaxDch * model.IBess[t]
    model.ConBESSch_Dch_exclusion1 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion1)

    def BESSch_Dch_exclusion2(model, t):
        return model.chBESS[t] <= MaxCh * (1 - model.IBess[t])
    model.ConBESSch_Dch_exclusion2 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion2)


    # --- BESS ENERGY ENDURANCE FOR FCR-N (1 Hour) ---
    def BESS_up_endurance(model, t):
        # BESS must have enough energy to discharge at DchBESS for 1 hour
        return model.SOCBess[t] >= model.DchBESS[t]
    model.ConBESS_up_endurance = pyo.Constraint(model.T, rule=BESS_up_endurance)

    def BESS_down_endurance(model, t):
        # BESS must have enough free space to charge at chBESS for 1 hour
        return (MaxSoC - model.SOCBess[t]) >= model.chBESS[t]
    model.ConBESS_down_endurance = pyo.Constraint(model.T, rule=BESS_down_endurance)


    def Truck_one_charger(model, i, t): 
        return sum(model.y_assign[i, j, t] for j in model.J) <= 1
    model.ConTruck_one_charger = pyo.Constraint(model.I, model.T, rule=Truck_one_charger)

    def Charger_one_truck(model, j, t): 
        return sum(model.y_assign[i, j, t] for i in model.I) <= 1
    model.ConCharger_one_truck = pyo.Constraint(model.J, model.T, rule=Charger_one_truck)

    def Link_power(model, i, j, t): 
        return model.chTruck[i, j, t] <= PmaxCharger[j] * model.y_assign[i, j, t] 
    model.ConLink_power = pyo.Constraint(model.I, model.J, model.T, rule=Link_power)

    def Truck_assign_logic(model, i, j, t):
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: 
            return model.y_assign[i, j, t] == 0
        return pyo.Constraint.Skip
    model.ConTruck_assign_logic = pyo.Constraint(model.I, model.J, model.T, rule=Truck_assign_logic)

    def Truck_soc_Balance(model, i, t):
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: 
            return pyo.Constraint.Skip
        if t == AllTrucks[i]['arr']: 
            return model.SOCTruck[i, t] == AllTrucks[i]['cap'] * AllTrucks[i]['init_soc']
        return model.SOCTruck[i, t] == model.SOCTruck[i, t-1] + ( sum(model.chTruck[i, j, t] for j in model.J) / No_slot )
    model.ConTruck_soc_Balance = pyo.Constraint(model.I, model.T, rule=Truck_soc_Balance)
    
    def Truck_target(model, i):
        return model.SOCTruck[i, AllTrucks[i]['dep'] - 1] + model.slack[i] >= AllTrucks[i]['cap']*AllTrucks[i]['req_soc']
    model.ConTruck_target = pyo.Constraint(model.I, rule=Truck_target)

    # --- FCR-N Constraints ---
    # --- FCR-N Constraints ---
    def bid_limit_hour(model, h):
        return model.P_N_bid_hour[h] <= 1000 * model.z_bid_hour[h] # Max 1000 kW
    model.Con_bid_limit_hour = pyo.Constraint(model.H, rule=bid_limit_hour)
    
    
    def up_limit_hour(model, t_f):
        h = t_f // 12  # Map 5-min step to 1-hour block
        t_15 = t_f // 3
        # The hourly bid must be physically available at EVERY 5-min step in that hour
        return model.P_N_bid_hour[h] <= model.DchBESS[t_15] + sum(model.chTruck[i, j, t_15] for i in model.I for j in model.J)
    model.Con_up_limit_hour = pyo.Constraint(model.T_fcr, rule=up_limit_hour)

    def down_limit_hour(model, t_f):
        h = t_f // 12
        t_15 = t_f // 3
        return model.P_N_bid_hour[h] <= model.chBESS[t_15] + sum(PmaxCharger[j]*model.y_assign[i, j, t_15] - model.chTruck[i, j, t_15] for i in model.I for j in model.J)
    model.Con_down_limit_hour = pyo.Constraint(model.T_fcr, rule=down_limit_hour)

    # --- Objective ---
    def obj_fun(model):
        fcr_rev = 0
        for h in model.H:
            # Sum the 12 5-min prices for this hour
            hour_price = sum(FCR_prices[h*12 + s] for s in range(12)) 
            fcr_rev += model.P_N_bid_hour[h] * hour_price / 1000.0 * (1/No_slot_fcr)
            
        grid_cost = sum((prices[t] / 1000.0) * model.p_grid[t] * (1/No_slot) for t in model.T)
        penalty = 5000.0 * sum(model.slack[i] for i in model.I)
        return grid_cost + penalty - fcr_rev
    model.obj = pyo.Objective(rule=obj_fun)

    return model
import pyomo.environ as pyo

def Truck_Grid_model(AllTrucks, history, active_trucks, prices, PmaxGrid, PVgen, k, P_N_bid, FCR_prices, gamma_up, gamma_down, max_fcr_price, price_NU, price_ND):
    from GlobalData import GlobalData
    [No_days, No_slot, No_Charger, PmaxGrid0, MaxCh, MaxDch, MaxSoC, ETA_BESS, BESS_INITIAL_SOE, 
     MaxChTruck, TruckCap, PmaxCharger, PVgen0, No_slot_fcr, T_TOTAL_fcr, FCR_prices0, IDM_prices,
     max_fcr_price0, price_NU0, price_ND0, gamma_up0, gamma_down0] = GlobalData()
    
    model = pyo.ConcreteModel()
    model.TotTime = 24*No_days*No_slot
    model.TotTimeFcr = T_TOTAL_fcr
    model.NoCharger = No_Charger

    model.T = pyo.RangeSet(0, model.TotTime-1)
    model.T_fcr = pyo.RangeSet(0, model.TotTimeFcr-1)
    model.J = pyo.Set(initialize=[x + 1 for x in range(model.NoCharger)])
    model.I = pyo.Set(initialize=AllTrucks.keys())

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
    model.P_N_act = pyo.Var(model.T_fcr, within=pyo.NonNegativeReals)
    model.P_penalty = pyo.Var(model.T_fcr, within=pyo.NonNegativeReals)

    # --- Fix History Constraints ---
    def Fix_psat_pGrid(model, t):
        if t < k: return model.p_grid[t] == history['p_grid'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_pGrid = pyo.Constraint(model.T, rule=Fix_psat_pGrid)  

    def Fix_psat_SOCBess(model, t):
        if t < k: return model.SOCBess[t] == history['SOCBess'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_SOCBess = pyo.Constraint(model.T, rule=Fix_psat_SOCBess)

    def Fix_psat_chBESS(model, t):
        if t < k: return model.chBESS[t] == history['chBESS'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_chBESS = pyo.Constraint(model.T, rule=Fix_psat_chBESS)

    def Fix_psat_DchBESS(model, t):
        if t < k: return model.DchBESS[t] == history['DchBESS'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_DchBESS = pyo.Constraint(model.T, rule=Fix_psat_DchBESS)

    def Fix_psat_chTruck(model, i, j, t):
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            return model.chTruck[i, j, t] == history['chTruck'].get((i,j, t),0)
        return pyo.Constraint.Skip
    model.ConFix_psat_chTruck = pyo.Constraint(model.I, model.J, model.T, rule=Fix_psat_chTruck)

    def Fix_psat_SOCTruck(model, i, t):
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            fallback_soc = AllTrucks[i]['cap'] * AllTrucks[i]['init_soc']
            return model.SOCTruck[i,t] == history['SOCTruck'].get((i,t),fallback_soc)
        return pyo.Constraint.Skip
    model.ConFix_psat_SOCTruck = pyo.Constraint(model.I, model.T, rule=Fix_psat_SOCTruck)

    def Fix_psat_y_assign(model, i, j, t):
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            return model.y_assign[i, j, t] == history['y_assign'].get((i, j, t), 0)
        return pyo.Constraint.Skip
    model.ConFix_psat_y_assign = pyo.Constraint(model.I, model.J, model.T, rule=Fix_psat_y_assign)

    # --- Grid & BESS Physics ---
    # --- Grid & BESS Physics ---
    def Grid_balance(model, t):
        E_up = sum(model.P_N_act[3*t + s] * gamma_up[3*t + s] for s in range(3))
        E_down = sum(model.P_N_act[3*t + s] * gamma_down[3*t + s] for s in range(3))
        # Convert 15-min energy (E_up) back to average power (kW) for the power balance
        P_up = E_up * No_slot
        P_down = E_down * No_slot
        
        # When E_up > 0, BESS discharges to grid, so grid import (p_grid) decreases
        return model.p_grid[t] + PVgen[t] + P_up - P_down >= model.chBESS[t] + sum(model.chTruck[i, j, t] for j in model.J for i in model.I)
    model.ConGrid_balance = pyo.Constraint(model.T, rule=Grid_balance)

    # --- BESS Charge/Discharge Exclusion ---
    def BESSch_Dch_exclusion1(model, t):
        return model.DchBESS[t] <= MaxDch * model.IBess[t]
    model.ConBESSch_Dch_exclusion1 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion1)

    def BESSch_Dch_exclusion2(model, t):
        return model.chBESS[t] <= MaxCh * (1 - model.IBess[t])
    model.ConBESSch_Dch_exclusion2 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion2)

    def GridMaxLimit(model, t):
        return model.p_grid[t] <= PmaxGrid[0, t]
    model.ConGridMaxLimit = pyo.Constraint(model.T, rule=GridMaxLimit)

    # --- FCR-N Rolling Horizon Constraints ---
    def FCR_N_bid_limit(model, t_f):
        return model.P_N_act[t_f] <= P_N_bid[t_f]
    model.ConFCR_N_bid_limit = pyo.Constraint(model.T_fcr, rule=FCR_N_bid_limit)

    def FCR_N_penalty_logic(model, t_f):
        k_f = k * 3  # map 15-min step to 5-min step
        if t_f >= k_f and t_f - k_f < 12: # Less than 60 mins to delivery
            return model.P_penalty[t_f] >= P_N_bid[t_f] - model.P_N_act[t_f]
        else:
            return model.P_penalty[t_f] == 0
    model.ConFCR_N_penalty = pyo.Constraint(model.T_fcr, rule=FCR_N_penalty_logic)

    def FCR_N_up_limit(model, t_f):
        t_15 = t_f // 3
        # Upward: BESS Discharge + Truck Curtailment (NO V2G)
        return model.P_N_act[t_f] <= model.DchBESS[t_15] + sum(model.chTruck[i, j, t_15] for i in model.I for j in model.J)
    model.ConFCR_N_up_limit = pyo.Constraint(model.T_fcr, rule=FCR_N_up_limit)

    def FCR_N_down_limit(model, t_f):
        t_15 = t_f // 3
        return model.P_N_act[t_f] <= model.chBESS[t_15] + sum(PmaxCharger[j]*model.y_assign[i, j, t_15] - model.chTruck[i, j, t_15] for i in model.I for j in model.J)
    model.ConFCR_N_down_limit = pyo.Constraint(model.T_fcr, rule=FCR_N_down_limit)

    # --- SoC Balances with FCR-N Activated Energy ---
    def bess_SOCbalance(model, t):
        if t < k: return pyo.Constraint.Skip
        E_up = sum(model.P_N_act[3*t + s] * gamma_up[3*t + s] for s in range(3))
        E_down = sum(model.P_N_act[3*t + s] * gamma_down[3*t + s] for s in range(3))
        if t == 0: return model.SOCBess[t] == BESS_INITIAL_SOE + (model.chBESS[t]*ETA_BESS - model.DchBESS[t]/ETA_BESS)/No_slot + E_down*ETA_BESS - E_up/ETA_BESS
        return model.SOCBess[t] == model.SOCBess[t-1] + (model.chBESS[t]*ETA_BESS - model.DchBESS[t]/ETA_BESS)/No_slot + E_down*ETA_BESS - E_up/ETA_BESS
    model.Conbess_SOCbalance = pyo.Constraint(model.T, rule=bess_SOCbalance)


    # --- BESS ENERGY ENDURANCE FOR FCR-N (1 Hour) ---
    def BESS_up_endurance(model, t):
        # BESS must have enough energy to discharge at DchBESS for 1 hour
        return model.SOCBess[t] >= model.DchBESS[t]
    model.ConBESS_up_endurance = pyo.Constraint(model.T, rule=BESS_up_endurance)

    def BESS_down_endurance(model, t):
        # BESS must have enough free space to charge at chBESS for 1 hour
        return (MaxSoC - model.SOCBess[t]) >= model.chBESS[t]
    model.ConBESS_down_endurance = pyo.Constraint(model.T, rule=BESS_down_endurance)



    def Truck_soc_Balance(model, i, t):
        # 1. Skip if time step is in the past (already fixed in history)
        if t < k: 
            return pyo.Constraint.Skip
        
        # 2. Skip if truck is not at the depot
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: 
            return pyo.Constraint.Skip
        
        # 3. Initialize SoC at arrival
        if t == AllTrucks[i]['arr']: 
            return model.SOCTruck[i, t] == AllTrucks[i]['cap'] * AllTrucks[i]['init_soc']
        
        # 4. Dynamic SoC balance: Previous SoC + Scheduled Charge ONLY (NO V2G, NO FCR-N drain)
        return model.SOCTruck[i, t] == model.SOCTruck[i, t-1] + ( 
            sum(model.chTruck[i, j, t] for j in model.J) / No_slot 
        )
    model.ConTruck_soc_Balance = pyo.Constraint(model.I, model.T, rule=Truck_soc_Balance)
    
    # --- Truck Assignment Logic ---
    def Truck_one_charger(model, i, t): return sum(model.y_assign[i, j, t] for j in model.J) <= 1
    model.ConTruck_one_charger = pyo.Constraint(model.I, model.T, rule=Truck_one_charger)
    def Charger_one_truck(model, j, t): return sum(model.y_assign[i, j, t] for i in model.I) <= 1
    model.ConCharger_one_truck = pyo.Constraint(model.J, model.T, rule=Charger_one_truck)
    def Link_power(model, i, j, t): return model.chTruck[i, j, t] <= PmaxCharger[j] * model.y_assign[i, j, t] 
    model.ConLink_power = pyo.Constraint(model.I, model.J, model.T, rule=Link_power)

    def Truck_No_Switching(model, i, j, t):
        if t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep'] - 1: return model.y_assign[i, j, t] >= model.y_assign[i, j, t+1]
        return pyo.Constraint.Skip
    model.ConTruck_No_Switching = pyo.Constraint(model.I, model.J, model.T, rule=Truck_No_Switching)
    
    def Truck_assign_logic(model, i, j, t):
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: return model.y_assign[i, j, t] == 0
        return pyo.Constraint.Skip
    model.ConTruck_assign_logic = pyo.Constraint(model.I, model.J, model.T, rule=Truck_assign_logic)
    
    def Truck_target(model, i):
        if i not in active_trucks: return model.slack[i] == 0.0
        return model.SOCTruck[i, AllTrucks[i]['dep'] - 1] + model.slack[i] >= AllTrucks[i]['cap']*AllTrucks[i]['req_soc']
    model.ConTruck_target = pyo.Constraint(model.I, rule=Truck_target)
    
    def MaxTruckSOC(model, i,t): return model.SOCTruck[i, t] <= AllTrucks[i]['cap']
    model.ConMaxTruckSOC = pyo.Constraint(model.I, model.T, rule=MaxTruckSOC)





    # --- Objective ---
    def obj_fun(model):
        k_f = k * 3
        fcr_rev = sum(model.P_N_act[t_f] * FCR_prices[t_f] / 1000.0 * (1/No_slot_fcr) for t_f in range(k_f, model.TotTimeFcr))
        fcr_energy_rev = sum(model.P_N_act[t_f] * gamma_up[t_f] * price_NU / 1000.0 for t_f in range(k_f, model.TotTimeFcr)) - sum(model.P_N_act[t_f] * gamma_down[t_f] * price_ND / 1000.0 for t_f in range(k_f, model.TotTimeFcr))      
        fcr_penalty = sum(model.P_penalty[t_f] * 1.5 * max_fcr_price / 1000.0 for t_f in range(k_f, model.TotTimeFcr))
        grid_cost = sum((prices[t] / 1000.0) * model.p_grid[t] * (1/No_slot) for t in range(k, model.TotTime))
        penalty = 5000.0 * sum(model.slack[i] for i in active_trucks.keys())
        return grid_cost + penalty - fcr_rev - fcr_energy_rev + fcr_penalty
    model.obj = pyo.Objective(rule=obj_fun)
    return model
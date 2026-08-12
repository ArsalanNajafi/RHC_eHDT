import pyomo.environ as pyo

def Truck_Grid_model(AllTrucks, history, active_trucks, prices, PmaxGrid, PVgen, k):
    from GlobalData import GlobalData
    [No_days, No_slot, No_Charger, PmaxGrid0, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger, PVgen0] = GlobalData()
    model = pyo.ConcreteModel()
 
 

    model.TotTime = 24*No_days*No_slot
    model.NoCharger = No_Charger

    model.T = pyo.RangeSet(0, model.TotTime-1)
    model.J = pyo.Set(initialize = [x + 1 for x in range(model.NoCharger)])
    model.I = pyo.Set(initialize = AllTrucks.keys())

    model.p_grid = pyo.Var(model.T, within=pyo.NonNegativeReals)
    model.p_grid2BESS = pyo.Var(model.T, within=pyo.NonNegativeReals)
    model.p_grid2Truck = pyo.Var(model.T, within=pyo.NonNegativeReals)
    model.chBESS = pyo.Var(model.T, within = (0, MaxCh))
    model.DchBESS = pyo.Var(model.T, within = (0, MaxDch))
    model.SOCBess = pyo.Var(model.T, within = (0.09*MaxSoC, 0.99*MaxSoC))
    model.IBess = pyo.Var(model.T, within = pyo.Binary)



    model.chTruck = pyo.Var(model.I, model.J, model.T, within = pyo.NonNegativeReals)
    model.SOCTruck = pyo.Var(model.I, model.T, within = (0*TruckCap,TruckCap))
    model.y_assign = pyo.Var(model.I, model.J, model.T, within = pyo.Binary)
    model.slack = pyo.Var(model.I, within=pyo.NonNegativeReals)


    model.PV2Truck = pyo.Var(model.T, within = pyo.NonNegativeReals)
    model.PV2Bess = pyo.Var(model.T, within = pyo.NonNegativeReals)

    #model.reject_truck = pyo.Var(model.I, within = pyo.Binary)

    def Fix_psat_pGrid(model,t):
        # if time t is before the start of horizon, we consider it as history
        if t < k:
            return model.p_grid[t] == history['p_grid'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_pGrid = pyo.Constraint(model.T, rule = Fix_psat_pGrid)  

    def Fix_psat_chBESS(model,t):
        # if time t is before the start of horizon, we consider it as history
        if t < k:
            return model.chBESS[t] == history['chBESS'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_chBESS = pyo.Constraint(model.T, rule = Fix_psat_chBESS)  

    def Fix_psat_DchBESS(model,t):
        # if time t is before the start of horizon, we consider it as history
        if t < k:
            return model.DchBESS[t] == history['DchBESS'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_DchBESS = pyo.Constraint(model.T, rule = Fix_psat_DchBESS)  

    def Fix_psat_SOCBess(model,t):
        # if time t is before the start of horizon, we consider it as history
        if t < k:
            return model.SOCBess[t] == history['SOCBess'][t]
        return pyo.Constraint.Skip
    model.ConFix_psat_SOCBess = pyo.Constraint(model.T, rule = Fix_psat_SOCBess)


    def Fix_psat_chTruck(model,i, j, t):
        # if time t is before the start of horizon, we consider it as history
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            return  model.chTruck[i, j, t] == history['chTruck'].get((i,j, t),0)
        return pyo.Constraint.Skip
    model.ConFix_psat_chTruck = pyo.Constraint(model.I, model.J, model.T, rule = Fix_psat_chTruck)  



    def Fix_psat_SOCTruck(model,i, t):
        # if time t is before the start of horizon, we consider it as history
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            fallback_soc = AllTrucks[i]['cap'] * AllTrucks[i]['init_soc']
            return model.SOCTruck[i,t] == history['SOCTruck'].get((i,t),fallback_soc)
        return pyo.Constraint.Skip
    model.ConFix_psat_SOCTruck = pyo.Constraint(model.I, model.T, rule = Fix_psat_SOCTruck) 


    def Fix_psat_y_assign(model, i, j, t):
        if t < k and t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
            return model.y_assign[i, j, t] == history['y_assign'].get((i, j, t), 0)
        return pyo.Constraint.Skip
    model.ConFix_psat_y_assign = pyo.Constraint(model.I, model.J, model.T, rule = Fix_psat_y_assign)

#----------------------------------------------------------------------

##### Physics

    def Grid_balance(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.p_grid[t] + PVgen[t] >= model.p_grid2Truck[t] + model.p_grid2BESS[t]
    model.ConGrid_balance = pyo.Constraint(model.T, rule=Grid_balance)



    def GridMaxLimit(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.p_grid[t] <= PmaxGrid[0, t]
    model.ConGridMaxLimit = pyo.Constraint(model.T, rule=GridMaxLimit)


    def Power_balance(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.p_grid2Truck[t] + model.DchBESS[t] + 0*model.PV2Truck[t] == sum(model.chTruck[i, j, t] for j in model.J for i in model.I) 
    model.ConPower_balance = pyo.Constraint(model.T, rule=Power_balance)

    def PVbalance(model, t):
        # Now safely includes departed trucks in the past steps!
        return PVgen[t] >= model.PV2Truck[t] + model.PV2Bess[t] 
    #model.ConPVbalance = pyo.Constraint(model.T, rule=PVbalance)


    def BESSchBalance(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.chBESS[t] == model.p_grid2BESS[t] + 0*model.PV2Bess[t]
    model.ConBESSchBalance = pyo.Constraint(model.T, rule=BESSchBalance)


    def BESSch_Dch_exclusion1(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.DchBESS[t] <= MaxDch*model.IBess[t]
    model.ConBESSch_Dch_exclusion1 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion1)

    def BESSch_Dch_exclusion2(model, t):
        # Now safely includes departed trucks in the past steps!
        return model.chBESS[t] <= MaxCh*(1 - model.IBess[t])
    model.ConBESSch_Dch_exclusion2 = pyo.Constraint(model.T, rule=BESSch_Dch_exclusion2)


    def bess_SOCbalance(model, t):
        if t < k: return pyo.Constraint.Skip
        if t == 0: return model.SOCBess[t] == BESS_INITIAL_SOE
        return model.SOCBess[t] == model.SOCBess[t-1] + (model.chBESS[t]*ETA_BESS - model.DchBESS[t]/ETA_BESS) / No_slot
    model.Conbess_SOCbalance = pyo.Constraint(model.T, rule=bess_SOCbalance)


    def Truck_one_charger(model, i, t): 
        return sum(model.y_assign[i, j, t] for j in model.J) <= 1
    model.ConTruck_one_charger = pyo.Constraint(model.I, model.T, rule = Truck_one_charger)


    def Charger_one_truck(model, j, t): 
        return sum(model.y_assign[i, j, t] for i in model.I) <= 1
    model.ConCharger_one_truck = pyo.Constraint(model.J, model.T, rule = Charger_one_truck)

    def Link_power(model, i, j, t): 
        return model.chTruck[i, j, t] <= PmaxCharger[j] * model.y_assign[i, j, t] 
    model.ConLink_power = pyo.Constraint(model.I, model.J, model.T, rule = Link_power)

    def Truck_No_Switching(model, i, j, t):
        # Only apply this if the truck is plugged in AND won't leave in the very next step
        if t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep'] - 1:
            # If y_assign is 1 now, it must be 1 next step. (1 >= 1 is True)
            # If y_assign is 0 now, it can be 0 next step. (0 >= 0 is True)
            return model.y_assign[i, j, t] >= model.y_assign[i, j, t+1]
        return pyo.Constraint.Skip
    model.ConTruck_No_Switching = pyo.Constraint(model.I, model.J, model.T, rule=Truck_No_Switching)


 #   def Truck_Reject_Logic_Assign(model, i, j, t):
 #       if t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
 #           # If reject_truck is 1, y_assign MUST be 0
 #           return model.y_assign[i, j, t] <= 1 - model.reject_truck[i]
 #       return pyo.Constraint.Skip
 #   model.ConTruck_Reject_Assign = pyo.Constraint(model.I, model.J, model.T, rule=Truck_Reject_Logic_Assign)

 #   def Truck_Reject_Logic_Power(model, i, j, t):
 #       if t >= AllTrucks[i]['arr'] and t < AllTrucks[i]['dep']:
 #           # If reject_truck is 1, chTruck MUST be 0
 #           return model.chTruck[i, j, t] <= PmaxCharger[j] * (1 - model.reject_truck[i])
 #       return pyo.Constraint.Skip
 #   model.ConTruck_Reject_Power = pyo.Constraint(model.I, model.J, model.T, rule=Truck_Reject_Logic_Power)



###### TRUCK part
    def Truck_assign_logic(model, i, j, t):
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: 
            return model.y_assign[i, j, t] == 0
        return pyo.Constraint.Skip
    model.ConTruck_assign_logic = pyo.Constraint(model.I, model.J, model.T, rule=Truck_assign_logic)


    def Truck_soc_Balance(model, i, t):
        if t < k: return pyo.Constraint.Skip
        if t < AllTrucks[i]['arr'] or t >= AllTrucks[i]['dep']: return pyo.Constraint.Skip
        if t == AllTrucks[i]['arr']: return model.SOCTruck[i, t] == AllTrucks[i]['cap']*AllTrucks[i]['init_soc']
        return model.SOCTruck[i, t] == model.SOCTruck[i, t-1] + ( ( sum(model.chTruck[i, j, t] for j in model.J) /No_slot) )
    model.ConTruck_soc_Balance = pyo.Constraint(model.I, model.T, rule = Truck_soc_Balance)
    
    def Truck_target(model, i):
        # FIX 2: Explicitly lock slack to 0 for departed trucks so they aren't "ghost" variables
        if i not in active_trucks:
            return model.slack[i] == 0.0
        return model.SOCTruck[i, AllTrucks[i]['dep'] - 1] + model.slack[i] >= AllTrucks[i]['cap']*AllTrucks[i]['req_soc']
    model.ConTruck_target = pyo.Constraint(model.I, rule=Truck_target)


    def MaxTruckSOC(model, i,t):
        return model.SOCTruck[i, t] <= AllTrucks[i]['cap']
    model.ConMaxTruckSOC = pyo.Constraint(model.I, model.T, rule = MaxTruckSOC)
    
    def obj_fun(model):
            grid_cost = sum((prices[t] / 1000.0) * model.p_grid[t] * (1/No_slot) for t in range(k, 24*No_days*No_slot))
            bess_wear_cost = 0.02 * sum((model.chBESS[t] + model.DchBESS[t]) * (1/No_slot) for t in range(k, 24*No_days*No_slot))
            penalty = 5000.0 * sum(model.slack[i] for i in active_trucks.keys())
            return grid_cost + 0*bess_wear_cost + 1*penalty
    model.obj = pyo.Objective(rule=obj_fun)
    return model

'''
    def Truck_Strict_Target(model, i):
        if i not in active_trucks:
            # Departed trucks are forced to be "rejected" so this constraint is ignored
            return model.reject_truck[i] == 1.0
            
        # Big_M needs to be larger than the maximum possible SoC (TruckCap)
        Big_M = TruckCap * 1.1 
        
        target_kwh = AllTrucks[i]['cap'] * AllTrucks[i]['req_soc']
        departure_step = AllTrucks[i]['dep'] - 1
        
        # MAGIC HAPPENS HERE:
        # If reject_truck = 0 (Accepted): BigM * 0 = 0. Constraint is strictly: SOCTruck >= target
        # If reject_truck = 1 (Rejected): BigM * 1 = BigM. Constraint is: SOCTruck >= target - BigM (Always satisfied)
        return model.SOCTruck[i, departure_step] >= target_kwh - (Big_M * model.reject_truck[i])
        
    model.ConTruck_Strict_Target = pyo.Constraint(model.I, rule=Truck_Strict_Target)
 ################# --- OBJECTIVE ---

    def obj_fun(model):
        grid_cost = sum((prices[t] / 1000.0) * model.p_grid[t] * (1/No_slot) for t in range(k, 24*No_days*No_slot))
        
        # Fixed fee for turning a truck away (e.g., $200 fine for bad customer service)
        # If you set this to 0, the model will reject EVERY truck to save grid costs!
        rejection_fee = 200.0 * sum(model.reject_truck[i] for i in active_trucks.keys())
        
        return grid_cost + rejection_fee
    model.obj = pyo.Objective(rule=obj_fun)


'''
 ################# --- OBJECTIVE ---

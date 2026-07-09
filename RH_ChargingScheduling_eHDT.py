import pyomo.environ as pyo
import numpy as np

# ==========================================
# 1. SYSTEM PARAMETERS & MOCK DATA
# ==========================================
DT = 0.25 
NUM_CHARGERS = 20
P_CHARGER_MAX = 150 
P_GRID_MAX = 2500 
E_BESS_MAX = 1000 
P_BESS_MAX = 500 
ETA_BESS = 0.95

# Mock Grid Prices ($/MWh)
np.random.seed(42)
base_prices = np.array([10]*24 + [50]*12 + [20]*32 + [60]*12 + [10]*16)
grid_prices_24h = base_prices + np.random.uniform(0, 5, 96)

# Actual truck data updates
trucks_actual = {
    1: {'cap': 500, 'req_soc': 0.90, 'arr': 0, 'dep': 8, 'init_soc': 0.25},
    2: {'cap': 600, 'req_soc': 0.80, 'arr': 2, 'dep': 10, 'init_soc': 0.30},
    3: {'cap': 550, 'req_soc': 1.00, 'arr': 6, 'dep': 16, 'init_soc': 0.15} 
}

# ==========================================
# 2. PYOMO MODEL (CLEAN FORMULATION)
# ==========================================
def build_model(trucks, prices_window, bess_soe_init, horizon):
    m = pyo.ConcreteModel()
    
    # Sets
    m.T = pyo.RangeSet(0, horizon - 1)
    m.V = pyo.Set(initialize=trucks.keys())
    m.C = pyo.RangeSet(0, NUM_CHARGERS - 1)
    
    # Variables
    m.p_grid = pyo.Var(m.T, bounds=(0, P_GRID_MAX))
    m.p_bess_ch = pyo.Var(m.T, bounds=(0, P_BESS_MAX))
    m.p_bess_dis = pyo.Var(m.T, bounds=(0, P_BESS_MAX))
    m.e_bess = pyo.Var(m.T, bounds=(0.1*E_BESS_MAX, E_BESS_MAX))
    
    m.p_truck_ch = pyo.Var(m.V, m.T, bounds=(0, P_CHARGER_MAX))
    m.soc_truck = pyo.Var(m.V, m.T, bounds=(0, 1.0))
    m.y_assign = pyo.Var(m.V, m.C, m.T, domain=pyo.Binary)
    m.slack = pyo.Var(m.V, bounds=(0, None))
    
    # Objective: Minimize cost ($/kWh) + heavy penalty for unmet demand
    def obj_rule(m):
        grid_cost = sum((prices_window[t] / 1000.0) * m.p_grid[t] * DT for t in m.T)
        penalty = 5000.0 * sum(m.slack[i] for i in m.V)
        return grid_cost + penalty
    m.obj = pyo.Objective(rule=obj_rule)
    
    # 1. Power Balance
    def power_balance(m, t):
        return m.p_grid[t] + m.p_bess_dis[t] == sum(m.p_truck_ch[i, t] for i in m.V) + m.p_bess_ch[t]
    m.power_balance_con = pyo.Constraint(m.T, rule=power_balance)
    
    # 2. BESS Dynamics
    def bess_dyn(m, t):
        if t == 0:
            return m.e_bess[t] == bess_soe_init + (m.p_bess_ch[t]*ETA_BESS - m.p_bess_dis[t]/ETA_BESS) * DT
        return m.e_bess[t] == m.e_bess[t-1] + (m.p_bess_ch[t]*ETA_BESS - m.p_bess_dis[t]/ETA_BESS) * DT
    m.bess_dyn_con = pyo.Constraint(m.T, rule=bess_dyn)
    
    # 3. Assignment: Each truck uses at most 1 charger
    def truck_one_charger(m, i, t):
        return sum(m.y_assign[i, j, t] for j in m.C) <= 1
    m.truck_one_charger_con = pyo.Constraint(m.V, m.T, rule=truck_one_charger)
    
    # 4. Assignment: Each charger serves at most 1 truck
    def charger_one_truck(m, j, t):
        return sum(m.y_assign[i, j, t] for i in m.V) <= 1
    m.charger_one_truck_con = pyo.Constraint(m.C, m.T, rule=charger_one_truck)
    
    # 5. Link charging power to binary assignment
    def link_ch_power(m, i, t):
        return m.p_truck_ch[i, t] <= P_CHARGER_MAX * sum(m.y_assign[i, j, t] for j in m.C)
    m.link_ch_power_con = pyo.Constraint(m.V, m.T, rule=link_ch_power)
    
    # 6. Truck Constraints (Cleaned up using standard Pyo Skip)
    # Note: 'start', 'end', and 'init_soc' are pre-calculated relative to window t=0
    def truck_presence(m, i, t):
        if t < trucks[i]['start'] or t >= trucks[i]['end']:
            return pyo.Constraint.Skip
        return pyo.Constraint.Skip # Power is linked to y_assign, which is limited by presence logic below
    
    def truck_assign_presence(m, i, j, t):
        # Force assignment variable to 0 if truck is not physically present
        if t < trucks[i]['start'] or t >= trucks[i]['end']:
            return m.y_assign[i, j, t] == 0
        return pyo.Constraint.Skip
    m.truck_assign_con = pyo.Constraint(m.V, m.C, m.T, rule=truck_assign_presence)

    def truck_soc_init(m, i, t):
        if t == trucks[i]['start']:
            return m.soc_truck[i, t] == trucks[i]['init_soc']
        return pyo.Constraint.Skip
    m.truck_soc_init_con = pyo.Constraint(m.V, m.T, rule=truck_soc_init)
    
    def truck_soc_dyn(m, i, t):
        if t > trucks[i]['start'] and t < trucks[i]['end']:
            return m.soc_truck[i, t] == m.soc_truck[i, t-1] + (m.p_truck_ch[i, t] * DT / trucks[i]['cap'])
        return pyo.Constraint.Skip
    m.truck_soc_dyn_con = pyo.Constraint(m.V, m.T, rule=truck_soc_dyn)
    
    def truck_target(m, i):
        dep_idx = trucks[i]['end'] - 1
        # Only enforce target if the truck depits INSIDE this current horizon
        if 0 <= dep_idx < horizon:
            return m.soc_truck[i, dep_idx] + m.slack[i] >= trucks[i]['req_soc']
        return pyo.Constraint.Skip
    m.truck_target_con = pyo.Constraint(m.V, rule=truck_target)
    
    return m

# ==========================================
# 3. ROLLING HORIZON EXECUTION LOOP
# ==========================================
HORIZON = 16
SIM_STEPS = 8
bess_actual_soe = 500.0 
truck_actual_soc = {} # Tracks real-world SoC across rolling windows

solver = pyo.SolverFactory('gurobi') 

print("Starting Rolling Horizon Simulation...")
for k in range(SIM_STEPS):
    print(f"\n{'='*60}")
    print(f"--- TIME STEP k = {k} (Absolute Hour: {k*DT:.2f}) ---")
    print(f"{'='*60}")
    
    # --- DATA PREPARATION (Done in Python, not Pyomo) ---
    active_trucks = {}
    for tid, t_data in trucks_actual.items():
        if not (t_data['dep'] <= k or t_data['arr'] >= k + HORIZON):
            # Calculate relative times inside the 0 to HORIZON-1 window
            start = max(0, t_data['arr'] - k)
            end = min(HORIZON, t_data['dep'] - k)
            
            # Determine what the SoC is right now for trucks
            if t_data['arr'] < k:
                # Truck arrived in a PAST rolling window, use tracked real SoC
                cur_soc = truck_actual_soc[tid] 
            else:
                # Truck arrives NOW or in the FUTURE, use the known initial SoC
                cur_soc = t_data['init_soc'] 
            
            active_trucks[tid] = {
                'cap': t_data['cap'], 
                'req_soc': t_data['req_soc'],
                'start': start, 
                'end': end, 
                'init_soc': cur_soc
            }
            
    # --- SOLVE ---
    price_window = [grid_prices_24h[(k + t) % 96] for t in range(HORIZON)]
    model = build_model(active_trucks, price_window, bess_actual_soe, HORIZON)
    results = solver.solve(model, tee=False)
    
    if results.solver.termination_condition != pyo.TerminationCondition.optimal:
        print(f"*** SOLVER FAILED: {results.solver.termination_condition} ***")
        continue
        
    # --- PRINT ALL VARIABLES ---
    print("\n--- PLANNED SCHEDULE FOR THIS HORIZON ---")
    for t in model.T:
        grid = pyo.value(model.p_grid[t])
        bess_ch = pyo.value(model.p_bess_ch[t])
        bess_dis = pyo.value(model.p_bess_dis[t])
        bess_soe = pyo.value(model.e_bess[t])
        
        print(f"t={t:02d} | Grid: {grid:6.1f} kW | BESS Ch: {bess_ch:5.1f} | BESS Dis: {bess_dis:5.1f} | BESS SoE: {bess_soe:6.1f} kWh")
        
        for i in model.V:
            p_ch = pyo.value(model.p_truck_ch[i, t])
            
            # Only print and evaluate SoC if the truck is actually drawing power
            if p_ch > 0.1:
                soc = pyo.value(model.soc_truck[i, t])  # Moved inside the 'if' block!
                
                # Find which charger it's assigned to for printing
                assigned_charger = [j for j in model.C if pyo.value(model.y_assign[i, j, t]) > 0.5]
                ch_str = f"Charger {assigned_charger[0]}" if assigned_charger else "Unassigned"
                print(f"       -> Truck {i} on {ch_str}: {p_ch:5.1f} kW (SoC: {soc:.2f})")
            
    print("\n--- TRUCK DEPARTURE TARGETS ---")
    for i in model.V:
        slack = pyo.value(model.slack[i])
        req = active_trucks[i]['req_soc']
        dep_idx = active_trucks[i]['end'] - 1
        if 0 <= dep_idx < HORIZON:
            final_soc = pyo.value(model.soc_truck[i, dep_idx])
            status = "MET" if slack < 0.01 else "MISSED"
            print(f"Truck {i}: Target {req:.2f} | Planned Final SoC {final_soc:.2f} | Slack {slack:.3f} [{status}]")
        else:
            print(f"Truck {i}: Departs beyond this horizon.")

    # --- UPDATE STATES FOR NEXT 15 MIN PHYSICAL STEP (t=0 only) ---
    bess_actual_soe += (pyo.value(model.p_bess_ch[0])*ETA_BESS - pyo.value(model.p_bess_dis[0])/ETA_BESS) * DT
    bess_actual_soe = max(0.1*E_BESS_MAX, min(E_BESS_MAX, bess_actual_soe))
    
    for i, info in active_trucks.items():
        if info['start'] == 0: # If truck is currently plugged in, update its real SoC
            p = pyo.value(model.p_truck_ch[i, 0])
            truck_actual_soc[i] = info['init_soc'] + (p * DT / info['cap'])

print("\n" + "="*60)
print("Simulation Complete.")
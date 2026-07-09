import pyomo.environ as pyo
import numpy as np
import matplotlib.pyplot as plt

# ==========================================
# 1. SYSTEM PARAMETERS & MOCK DATA
# ==========================================
DT = 0.25 
T_TOTAL = 96       
NUM_CHARGERS = 20
P_CHARGER_MAX = 150 
P_GRID_MAX = 2500 
E_BESS_MAX = 1000 
P_BESS_MAX = 500 
ETA_BESS = 0.95
BESS_INITIAL_SOE = 500.0 

np.random.seed(42)
base_prices = np.array([10]*24 + [50]*12 + [20]*32 + [60]*12 + [10]*16)
grid_prices_24h = base_prices + np.random.uniform(0, 5, 96)

trucks_actual = {
    1: {'cap': 500, 'req_soc': 0.90, 'arr': 0,  'dep': 16, 'init_soc': 0.20},
    2: {'cap': 600, 'req_soc': 0.80, 'arr': 10, 'dep': 24, 'init_soc': 0.30},
    3: {'cap': 550, 'req_soc': 1.00, 'arr': 40, 'dep': 56, 'init_soc': 0.10},
    4: {'cap': 500, 'req_soc': 0.90, 'arr': 60, 'dep': 80, 'init_soc': 0.15},
    5: {'cap': 600, 'req_soc': 0.85, 'arr': 70, 'dep': 96, 'init_soc': 0.25}
}

# ==========================================
# 2. PYOMO MODEL (FIXED GHOST TRUCK BUG)
# ==========================================
def build_model(all_trucks, active_trucks, prices, history, k):
    m = pyo.ConcreteModel()
    
    m.T = pyo.RangeSet(0, T_TOTAL - 1)
    # FIX 1: Define V over ALL trucks so past power balance sums correctly
    m.V = pyo.Set(initialize=all_trucks.keys()) 
    m.C = pyo.RangeSet(0, NUM_CHARGERS - 1)
    
    m.p_grid = pyo.Var(m.T, bounds=(0, P_GRID_MAX))
    m.p_bess_ch = pyo.Var(m.T, bounds=(0, P_BESS_MAX))
    m.p_bess_dis = pyo.Var(m.T, bounds=(0, P_BESS_MAX))
    m.e_bess = pyo.Var(m.T, bounds=(0.1*E_BESS_MAX, E_BESS_MAX))
    
    m.p_truck_ch = pyo.Var(m.V, m.T, bounds=(0, P_CHARGER_MAX))
    m.soc_truck = pyo.Var(m.V, m.T, bounds=(0, 1.0))
    m.y_assign = pyo.Var(m.V, m.C, m.T, domain=pyo.Binary)
    m.slack = pyo.Var(m.V, bounds=(0, 1.0))
    
    # --- OBJECTIVE ---
    def obj_rule(m):
        grid_cost = sum((prices[t] / 1000.0) * m.p_grid[t] * DT for t in range(k, T_TOTAL))
        bess_wear_cost = 0.002 * sum((m.p_bess_ch[t] + m.p_bess_dis[t]) * DT for t in range(k, T_TOTAL))
        penalty = 5000.0 * sum(m.slack[i] for i in active_trucks.keys())
        return grid_cost + bess_wear_cost + penalty
    m.obj = pyo.Objective(rule=obj_rule)
    
    # --- FIX THE PAST (Uses all_trucks to properly lock departed trucks) ---
    def fix_past_grid(m, t):
        if t < k: return m.p_grid[t] == history['p_grid'][t]
        return pyo.Constraint.Skip
    m.fix_grid_con = pyo.Constraint(m.T, rule=fix_past_grid)

    def fix_past_bess_ch(m, t):
        if t < k: return m.p_bess_ch[t] == history['p_bess_ch'][t]
        return pyo.Constraint.Skip
    m.fix_bess_ch_con = pyo.Constraint(m.T, rule=fix_past_bess_ch)

    def fix_past_bess_dis(m, t):
        if t < k: return m.p_bess_dis[t] == history['p_bess_dis'][t]
        return pyo.Constraint.Skip
    m.fix_bess_dis_con = pyo.Constraint(m.T, rule=fix_past_bess_dis)

    def fix_past_bess_soe(m, t):
        if t < k: return m.e_bess[t] == history['e_bess'][t]
        return pyo.Constraint.Skip
    m.fix_bess_soe_con = pyo.Constraint(m.T, rule=fix_past_bess_soe)

    def fix_past_truck_p(m, i, t):
        if t < k and t >= all_trucks[i]['arr'] and t < all_trucks[i]['dep']:
            return m.p_truck_ch[i, t] == history['p_truck_ch'].get((i,t), 0.0)
        return pyo.Constraint.Skip
    m.fix_truck_p_con = pyo.Constraint(m.V, m.T, rule=fix_past_truck_p)

    def fix_past_truck_soc(m, i, t):
        if t < k and t >= all_trucks[i]['arr'] and t < all_trucks[i]['dep']:
            return m.soc_truck[i, t] == history['soc_truck'].get((i,t), all_trucks[i]['init_soc'])
        return pyo.Constraint.Skip
    m.fix_truck_soc_con = pyo.Constraint(m.V, m.T, rule=fix_past_truck_soc)
    
    # --- PHYSICS ---
    def power_balance(m, t):
        # Now safely includes departed trucks in the past steps!
        return m.p_grid[t] + m.p_bess_dis[t] == sum(m.p_truck_ch[i, t] for i in m.V) + m.p_bess_ch[t]
    m.power_balance_con = pyo.Constraint(m.T, rule=power_balance)
    
    def bess_dyn(m, t):
        if t < k: return pyo.Constraint.Skip
        if t == 0: return m.e_bess[t] == BESS_INITIAL_SOE
        return m.e_bess[t] == m.e_bess[t-1] + (m.p_bess_ch[t-1]*ETA_BESS - m.p_bess_dis[t-1]/ETA_BESS) * DT
    m.bess_dyn_con = pyo.Constraint(m.T, rule=bess_dyn)
    
    def truck_one_charger(m, i, t): return sum(m.y_assign[i, j, t] for j in m.C) <= 1
    def charger_one_truck(m, j, t): return sum(m.y_assign[i, j, t] for i in m.V) <= 1
    def link_power(m, i, t): return m.p_truck_ch[i, t] <= P_CHARGER_MAX * sum(m.y_assign[i, j, t] for j in m.C)
    
    m.truck_one_con = pyo.Constraint(m.V, m.T, rule=truck_one_charger)
    m.charger_one_con = pyo.Constraint(m.C, m.T, rule=charger_one_truck)
    m.link_con = pyo.Constraint(m.V, m.T, rule=link_power)
    
    # --- TRUCK LOGIC ---
    def truck_assign_logic(m, i, j, t):
        if t < all_trucks[i]['arr'] or t >= all_trucks[i]['dep']: return m.y_assign[i, j, t] == 0
        return pyo.Constraint.Skip
    m.assign_logic_con = pyo.Constraint(m.V, m.C, m.T, rule=truck_assign_logic)

    def truck_soc_logic(m, i, t):
        if t < k: return pyo.Constraint.Skip
        if t < all_trucks[i]['arr'] or t >= all_trucks[i]['dep']: return pyo.Constraint.Skip
        if t == all_trucks[i]['arr']: return m.soc_truck[i, t] == all_trucks[i]['init_soc']
        return m.soc_truck[i, t] == m.soc_truck[i, t-1] + (m.p_truck_ch[i, t-1] * DT / all_trucks[i]['cap'])
    m.truck_soc_con = pyo.Constraint(m.V, m.T, rule=truck_soc_logic)
    
    def truck_target(m, i):
        # FIX 2: Explicitly lock slack to 0 for departed trucks so they aren't "ghost" variables
        if i not in active_trucks:
            return m.slack[i] == 0.0
        return m.soc_truck[i, all_trucks[i]['dep'] - 1] + m.slack[i] >= all_trucks[i]['req_soc']
    m.truck_target_con = pyo.Constraint(m.V, rule=truck_target)
    
    return m

# ==========================================
# 3. ROLLING HORIZON LOOP
# ==========================================
history = {
    'p_grid': {t: 0.0 for t in range(T_TOTAL)},
    'p_bess_ch': {t: 0.0 for t in range(T_TOTAL)},
    'p_bess_dis': {t: 0.0 for t in range(T_TOTAL)},
    'e_bess': {t: BESS_INITIAL_SOE for t in range(T_TOTAL)},
    'p_truck_ch': {},
    'soc_truck': {}
}

solver = pyo.SolverFactory('gurobi') 
SIM_STEPS = range(0, T_TOTAL, 1) 

print("Running 24-Hour Rolling Horizon Simulation...")
for k in SIM_STEPS:

# sample update
    if k == 10:
        print("\n*** UPDATE RECEIVED: Truck 2 is delayed! New arrival: step 14 ***")
        trucks_actual[2]['arr'] = 45  
        trucks_actual[2]['dep'] = 96  

        # Because it arrives later, it might need a higher initial SoC when it gets here
        trucks_actual[2]['init_soc'] = 0.40




    if k % 10 == 0: print(f"  Solving step k={k}/96...")
    
    active_trucks = {tid: data for tid, data in trucks_actual.items() if data['dep'] > k}
    
    # Notice we now pass trucks_actual as 'all_trucks', AND active_trucks separately
    model = build_model(trucks_actual, active_trucks, grid_prices_24h, history, k)
    results = solver.solve(model, tee=False)
    
    # FIX 4: Changed 'break' to 'continue'. If one step fails, skip it, don't destroy the whole day!
    if results.solver.termination_condition != pyo.TerminationCondition.optimal:
        print(f"*** SOLVER WARNING AT k={k}: {results.solver.termination_condition} ***")
        continue
        
    # Save states
    history['p_grid'][k] = pyo.value(model.p_grid[k])
    history['p_bess_ch'][k] = pyo.value(model.p_bess_ch[k])
    history['p_bess_dis'][k] = pyo.value(model.p_bess_dis[k])
    history['e_bess'][k] = pyo.value(model.e_bess[k])
    
    # Only save truck states for trucks that are actually plugged in right now
    for i, info in active_trucks.items():
        if info['arr'] <= k < info['dep']:
            history['p_truck_ch'][(i, k)] = pyo.value(model.p_truck_ch[i, k])
            history['soc_truck'][(i, k)] = pyo.value(model.soc_truck[i, k])

print("Simulation Complete. Generating Figures...")

# ==========================================
# 4. PLOTTING THE RESULTS
# ==========================================
time_hours = np.array([i * DT for i in range(T_TOTAL)])

fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 10), sharex=True)

ax1.step(time_hours, [history['p_grid'][t] for t in range(T_TOTAL)], where='post', label='Grid Import', color='blue', linewidth=2)
ax1.step(time_hours, [history['p_bess_ch'][t] for t in range(T_TOTAL)], where='post', label='BESS Charge', color='green', linestyle='--')
ax1.step(time_hours, [-history['p_bess_dis'][t] for t in range(T_TOTAL)], where='post', label='BESS Discharge', color='red', linestyle='--')
ax1.set_ylabel('Power (kW)', fontsize=12)
ax1.set_title('24-Hour Rolling Horizon: Grid & BESS Scheduling vs Market Price', fontsize=14, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left')

ax1_twin = ax1.twinx()
ax1_twin.plot(time_hours, grid_prices_24h, color='grey', alpha=0.6, label='Grid Price ($/MWh)', drawstyle='steps-post')
ax1_twin.set_ylabel('Price ($/MWh)', color='grey', fontsize=12)
ax1_twin.tick_params(axis='y', labelcolor='grey')
ax1_twin.legend(loc='upper right')

ax2.fill_between(time_hours, [history['e_bess'][t] for t in range(T_TOTAL)], color='purple', alpha=0.2)
ax2.step(time_hours, [history['e_bess'][t] for t in range(T_TOTAL)], where='post', color='purple', linewidth=2, label='BESS SoE')
ax2.axhline(y=E_BESS_MAX, color='purple', linestyle=':', alpha=0.5, label='Max Capacity')
ax2.axhline(y=0.1*E_BESS_MAX, color='purple', linestyle=':', alpha=0.5, label='Min Capacity')
ax2.set_ylabel('Energy (kWh)', fontsize=12)
ax2.set_ylim(0, E_BESS_MAX * 1.1)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper right')

colors = ['black', 'orange', 'cyan', 'magenta', 'brown']
for idx, (tid, info) in enumerate(trucks_actual.items()):
    soc_profile = [history['soc_truck'].get((tid, t), np.nan) for t in range(info['arr'], info['dep'])]
    time_profile = [t * DT for t in range(info['arr'], info['dep'])]
    ax3.plot(time_profile, soc_profile, color=colors[idx], linewidth=2, label=f'Truck {tid}')
    ax3.axhline(y=info['req_soc'], color=colors[idx], linestyle='--', alpha=0.5)

ax3.set_ylabel('Truck SoC (%)', fontsize=12)
ax3.set_xlabel('Time (Hours)', fontsize=12)
ax3.set_ylim(0, 1.05)
ax3.grid(True, alpha=0.3)
ax3.legend(loc='upper right', ncol=2)

plt.tight_layout()
plt.show()
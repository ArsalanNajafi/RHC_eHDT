import pyomo.environ as pyo
import numpy as np
import matplotlib.pyplot as plt
from GlobalData import GlobalData
from Truck_Grid_model import Truck_Grid_model

[No_days, No_slot, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger] = GlobalData()

T_TOTAL = 24*No_days*No_slot


np.random.seed(42)
base_prices = np.array([10]*24 + [50]*12 + [20]*32 + [60]*12 + [10]*16)
grid_prices_24h = base_prices + np.random.uniform(0, 5, 96)

trucks_actual = {
    1: {'cap': 500, 'req_soc': 0.90, 'arr': 0,  'dep': 16, 'init_soc': 0.40},
    2: {'cap': 600, 'req_soc': 0.80, 'arr': 20, 'dep': 34, 'init_soc': 0.30},
    3: {'cap': 550, 'req_soc': 1.00, 'arr': 40, 'dep': 56, 'init_soc': 0.20},
    4: {'cap': 500, 'req_soc': 0.90, 'arr': 60, 'dep': 80, 'init_soc': 0.25},
    5: {'cap': 600, 'req_soc': 0.85, 'arr': 70, 'dep': 96, 'init_soc': 0.25}
}


history = {
    'p_grid': {t: 0.0 for t in range(T_TOTAL)},
    'chBESS': {t: 0.0 for t in range(T_TOTAL)},
    'DchBESS': {t: 0.0 for t in range(T_TOTAL)},
    'SOCBess': {t: BESS_INITIAL_SOE for t in range(T_TOTAL)},
    'chTruck': {},
    'SOCTruck': {}
}

SIM_STEPS = range(0, T_TOTAL, 1) 

print("Running 24-Hour Rolling Horizon Simulation...")
for k in SIM_STEPS:

# sample update
    if k == 10:
        print("\n*** UPDATE RECEIVED: Truck 2 is delayed! New arrival: step 14 ***")
        trucks_actual[2]['arr'] = 45  
        trucks_actual[2]['dep'] = 96  

    #    # Because it arrives later, it might need a higher initial SoC when it gets here
    #    trucks_actual[2]['init_soc'] = 0.40




    if k % 10 == 0: print(f"  Solving step k={k}/96...")
    
    active_trucks = {tid: data for tid, data in trucks_actual.items() if data['dep'] > k}
    
    # Notice we now pass trucks_actual as 'all_trucks', AND active_trucks separately
    model = Truck_Grid_model(trucks_actual, history, active_trucks, grid_prices_24h,  k)
    solver = pyo.SolverFactory('gurobi') 
    results = solver.solve(model, tee=False)
    
    # FIX 4: Changed 'break' to 'continue'. If one step fails, skip it, don't destroy the whole day!
    if results.solver.termination_condition != pyo.TerminationCondition.optimal:
        print(f"*** SOLVER WARNING AT k={k}: {results.solver.termination_condition} ***")
        continue
        
    # Save states
    history['p_grid'][k] = pyo.value(model.p_grid[k])
    history['chBESS'][k] = pyo.value(model.chBESS[k])
    history['DchBESS'][k] = pyo.value(model.DchBESS[k])
    history['SOCBess'][k] = pyo.value(model.SOCBess[k])
    
    # Only save truck states for trucks that are actually plugged in right now
    for i, info in active_trucks.items():
        if info['arr'] <= k < info['dep']:
            history['chTruck'][(i, k)] = pyo.value(model.chTruck[i, k])
            history['SOCTruck'][(i, k)] = pyo.value(model.SOCTruck[i, k])

print("Simulation Complete. Generating Figures...")

# ==========================================
# 4. PLOTTING THE RESULTS
# ==========================================
DT = 1/No_slot
time_hours = np.array([i * DT for i in range(T_TOTAL)])

fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(14, 10), sharex=True)

ax1.step(time_hours, [history['p_grid'][t] for t in range(T_TOTAL)], where='post', label='Grid Import', color='blue', linewidth=2)
ax1.step(time_hours, [history['chBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Charge', color='green', linestyle='--')
ax1.step(time_hours, [-history['DchBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Discharge', color='red', linestyle='--')
ax1.set_ylabel('Power (kW)', fontsize=12)
ax1.set_title('24-Hour Rolling Horizon: Grid & BESS Scheduling vs Market Price', fontsize=14, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left')

ax1_twin = ax1.twinx()
ax1_twin.plot(time_hours, grid_prices_24h, color='grey', alpha=0.6, label='Grid Price ($/MWh)', drawstyle='steps-post')
ax1_twin.set_ylabel('Price ($/MWh)', color='grey', fontsize=12)
ax1_twin.tick_params(axis='y', labelcolor='grey')
ax1_twin.legend(loc='upper right')

ax2.fill_between(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], color='purple', alpha=0.2)
ax2.step(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], where='post', color='purple', linewidth=2, label='BESS SoE')
# FIX: Changed SOCBess_MAX to MaxSoC
ax2.axhline(y=MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Max Capacity')
ax2.axhline(y=0.1*MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Min Capacity')
ax2.set_ylabel('Energy (kWh)', fontsize=12)
ax2.set_ylim(0, MaxSoC * 1.1)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper right')

colors = ['black', 'orange', 'cyan', 'magenta', 'brown']
for idx, (tid, info) in enumerate(trucks_actual.items()):
    soc_profile = [history['SOCTruck'].get((tid, t), np.nan) for t in range(info['arr'], info['dep'])]
    time_profile = [t * DT for t in range(info['arr'], info['dep'])]
    ax3.plot(time_profile, soc_profile, color=colors[idx], linewidth=2, label=f'Truck {tid}')
    # FIX: Multiply req_soc by TruckCap so the dashed target line aligns with kWh
    ax3.axhline(y=info['req_soc'] * TruckCap, color=colors[idx], linestyle='--', alpha=0.5)

ax3.set_ylabel('Truck Energy (kWh)', fontsize=12)
ax3.set_xlabel('Time (Hours)', fontsize=12)
ax3.set_ylim(0, TruckCap * 1.1) # Scales Y-axis to 0-660 kWh
ax3.grid(True, alpha=0.3)
ax3.legend(loc='upper right', ncol=2)

plt.tight_layout()
plt.show()
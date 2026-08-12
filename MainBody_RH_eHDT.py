import pyomo.environ as pyo
import numpy as np
import matplotlib.pyplot as plt
from GlobalData import GlobalData
from Truck_Grid_model import Truck_Grid_model
from CheckUpdates import CheckUpdates
from TruckData import TruckData
import time
import matplotlib.patches as mpatches

start = time.perf_counter()

[No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS, BESS_INITIAL_SOE, MaxChTruck, TruckCap, PmaxCharger, PVgen] = GlobalData()

T_TOTAL = 24*No_days*No_slot

print('MaxGrid limit (first 5 steps):', PmaxGrid[0][:5])
np.random.seed(42)
base_prices = np.array([10]*24 + [50]*12 + [20]*32 + [60]*12 + [10]*16)
grid_prices_24h = base_prices + np.random.uniform(0, 5, 96)

trucks_actual = TruckData()

history = {
    'p_grid': {t: 0.0 for t in range(T_TOTAL)},
    'chBESS': {t: 0.0 for t in range(T_TOTAL)},
    'DchBESS': {t: 0.0 for t in range(T_TOTAL)},
    'SOCBess': {t: BESS_INITIAL_SOE for t in range(T_TOTAL)},
    'chTruck': {},  
    'SOCTruck': {},  
    'y_assign': {}
}

# Variables to store the INITIAL plans at k=0 for comparison
initial_prices = None
initial_p_grid_plan = {}
initial_trucks = {}

SIM_STEPS = range(0, T_TOTAL, 1) 

print("Running 24-Hour Rolling Horizon Simulation...")
for k in SIM_STEPS:
    # Check for updates (Returns 4 variables)
    [grid_prices_24h, trucks_actual, PmaxGrid, PVgen] = CheckUpdates(grid_prices_24h, trucks_actual, PmaxGrid, PVgen, k)

    if k % 10 == 0: print(f"  Solving step k={k}/{T_TOTAL}...")
    
    active_trucks = {tid: data for tid, data in trucks_actual.items() if data['dep'] > k}
    
    model = Truck_Grid_model(trucks_actual, history, active_trucks, grid_prices_24h, PmaxGrid, PVgen, k)
    solver = pyo.SolverFactory('gurobi') 
    results = solver.solve(model, tee=False)
    
    if results.solver.termination_condition != pyo.TerminationCondition.optimal:
        print(f"*** SOLVER WARNING AT k={k}: {results.solver.termination_condition} ***")
        continue
        
    # --- CAPTURE INITIAL PLAN AT k=0 ---
    if k == 0:
        initial_prices = grid_prices_24h.copy()
        initial_trucks = {tid: info.copy() for tid, info in trucks_actual.items()}
        for t in range(T_TOTAL):
            initial_p_grid_plan[t] = pyo.value(model.p_grid[t])

    # Save BESS & Grid states (Executed)
    history['p_grid'][k] = pyo.value(model.p_grid[k])
    history['chBESS'][k] = pyo.value(model.chBESS[k])
    history['DchBESS'][k] = pyo.value(model.DchBESS[k])
    history['SOCBess'][k] = pyo.value(model.SOCBess[k])
    
    # Save Truck states
    for i, info in active_trucks.items():
        if info['arr'] <= k < info['dep']:
            for j in model.J:
                history['chTruck'][(i, j, k)] = pyo.value(model.chTruck[i, j, k])
                history['y_assign'][(i, j, k)] = pyo.value(model.y_assign[i, j, k])
            history['SOCTruck'][(i, k)] = pyo.value(model.SOCTruck[i, k])        

print("Simulation Complete. Generating Figures...")

end = time.perf_counter()
print(f"Execution time: {end - start:.6f} seconds")

# ==========================================
# PLOTTING THE RESULTS
# ==========================================
DT = 1/No_slot
time_hours = np.array([i * DT for i in range(T_TOTAL)])

# --- DYNAMIC COLOR GENERATION ---
num_trucks = len(trucks_actual)
cmap = plt.get_cmap('tab20', num_trucks if num_trucks > 0 else 1)
truck_colors = {tid: cmap(i) for i, tid in enumerate(trucks_actual.keys())}


# ==========================================
# FIGURE 1: INITIAL vs. UPDATED (PRICES & PURCHASES)
# ==========================================
fig1, (ax_p1, ax_p2) = plt.subplots(2, 1, figsize=(10, 10))

# --- Subplot 1: Electricity Prices ---
if initial_prices is not None:
    ax_p1.step(time_hours, initial_prices, where='post', label='Initial Price', color='blue', linewidth=2)
ax_p1.step(time_hours, grid_prices_24h, where='post', label='Updated Price', color='red', linestyle='--', linewidth=2)
ax_p1.set_ylabel('Price (euro/MWh)', fontsize=16)
ax_p1.set_xlabel('Time (Hours)', fontsize=16)
#ax_p1.set_title('Electricity Prices: Initial vs. Updated', fontsize=12, fontweight='bold')
ax_p1.grid(True, alpha=0.3)
ax_p1.legend(loc='upper left', fontsize=14)
ax_p1.tick_params(axis='both', which='major', labelsize=16)
# --- Subplot 2: Purchased Electricity (Grid Import) ---
if initial_p_grid_plan:
    ax_p2.step(time_hours, [initial_p_grid_plan[t] for t in range(T_TOTAL)], where='post', label='Initial Planned Grid Import', color='blue', linewidth=2)
ax_p2.step(time_hours, [history['p_grid'][t] for t in range(T_TOTAL)], where='post', label='Updated Executed Grid Import', color='red', linestyle='--', linewidth=2)
ax_p2.fill_between(time_hours, PmaxGrid[0], color='blue', alpha=0.05, label='Grid Limit')
ax_p2.set_ylabel('Power (kW)', fontsize=16)
ax_p2.set_xlabel('Time (Hours)', fontsize=16)
#ax_p2.set_title('Purchased Electricity: Initial vs. Updated', fontsize=12, fontweight='bold')
ax_p2.grid(True, alpha=0.3)
ax_p2.legend(loc='upper left', fontsize=14)
ax_p2.tick_params(axis='both', which='major', labelsize=16)

plt.tight_layout()
plt.savefig('Electricity.png',dpi = 300)


# ==========================================
# FIGURE 2: LEFT COLUMN PLOTS (GRID & BESS)
# ==========================================
fig2, (ax1, ax2) = plt.subplots(2, 1, figsize=(10, 8))

# --- Plot 1: Power (Top) ---
ax1.step(time_hours, [history['p_grid'][t] for t in range(T_TOTAL)], where='post', label='Grid Import', color='blue', linewidth=2)
ax1.step(time_hours, [history['chBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Charge', color='green', linestyle='--')
ax1.step(time_hours, [-history['DchBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Discharge', color='red', linestyle='--')
ax1.fill_between(time_hours, PmaxGrid[0], color='blue', alpha=0.05, label='Grid Limit')
ax1.set_ylabel('Power (kW)', fontsize=16)
#ax1.set_title('Grid & BESS Power', fontsize=12, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left', fontsize=14)
ax1.tick_params(axis='both', which='major', labelsize=16)

# --- Plot 2: BESS (Bottom) ---
ax2.fill_between(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], color='purple', alpha=0.2)
ax2.step(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], where='post', color='purple', linewidth=2, label='BESS SoE')
ax2.axhline(y=MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Max Capacity')
ax2.axhline(y=0.1*MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Min Capacity')
ax2.set_ylabel('Energy (kWh)', fontsize=16)
ax2.set_xlabel('Time (Hours)', fontsize=16)
ax2.set_ylim(0, MaxSoC * 1.1)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper right', fontsize=14)
ax2.tick_params(axis='both', which='major', labelsize=16)

plt.tight_layout()
plt.savefig('BESS.png',dpi = 300)


# ==========================================
# FIGURE 3: RIGHT COLUMN PLOTS (GANTT & TRUCK SOC)
# ==========================================
fig3, (ax4, ax3) = plt.subplots(2, 1, figsize=(12, 8))

# --- Plot 3: CHARGER ASSIGNMENT GANTT CHART (Top) ---
for j in range(1, No_Charger + 1):
    current_truck = None
    start_time = None
    
    for t in range(T_TOTAL):
        truck_on_charger = None
        
        for i in trucks_actual.keys():
            if history['y_assign'].get((i, j, t), 0) > 0.5:
                truck_on_charger = i
                break
                
        if truck_on_charger != current_truck:
            if current_truck is not None:
                end_time = t * DT
                duration = end_time - start_time
                ax4.broken_barh([(start_time, duration)], (j - 0.4, 0.8), 
                                facecolors=truck_colors[current_truck], edgecolor='black', linewidth=0.5)
                if duration > 0.5: 
                    ax4.text(start_time + duration/2, j, f'T{current_truck}', 
                             ha='center', va='center', color='white', fontweight='bold', fontsize=7)
                             
            current_truck = truck_on_charger
            start_time = t * DT
            
    if current_truck is not None:
        end_time = T_TOTAL * DT
        duration = end_time - start_time
        ax4.broken_barh([(start_time, duration)], (j - 0.4, 0.8), 
                        facecolors=truck_colors[current_truck], edgecolor='black', linewidth=0.5)
        if duration > 0.5: 
            ax4.text(start_time + duration/2, j, f'T{current_truck}', 
                     ha='center', va='center', color='white', fontweight='bold', fontsize=7)

ax4.set_yticks(range(1, No_Charger + 1))
ax4.set_yticklabels([f'Ch {j} ({PmaxCharger[j]}kW)' for j in range(1, No_Charger + 1)])
ax4.set_ylabel('Chargers', fontsize=16)
ax4.set_title('Truck-to-Charger Assignment', fontsize=12, fontweight='bold')
ax4.grid(True, axis='x', alpha=0.3)

legend_patches = [mpatches.Patch(color=truck_colors[i], label=f'T{i}') for i in trucks_actual.keys()]
ax4.legend(handles=legend_patches, loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol=12, fontsize=7)

# --- Plot 4: Trucks (Bottom) ---
max_truck_cap = max(t['cap'] for t in trucks_actual.values()) if trucks_actual else 600

for idx, (tid, info) in enumerate(trucks_actual.items()):
    soc_profile = [history['SOCTruck'].get((tid, t), np.nan) for t in range(info['arr'], info['dep'])]
    time_profile = [t * DT for t in range(info['arr'], info['dep'])]
    
    ax3.plot(time_profile, soc_profile, color=truck_colors[tid], linewidth=2, label=f'Truck {tid}')
    ax3.axhline(y=info['req_soc'] * info['cap'], color=truck_colors[tid], linestyle='--', alpha=0.5)

ax3.set_ylabel('Truck Energy (kWh)', fontsize=16)
ax3.set_xlabel('Time (Hours)', fontsize=16)
ax3.set_ylim(0, max_truck_cap * 1.1)
ax3.grid(True, alpha=0.3)
ax3.legend(loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol=12, fontsize=7)

plt.tight_layout(rect=[0, 0, 1, 0.93])
plt.savefig('TruckScheduling.png',dpi = 300)


# ==========================================
# FIGURE 4: INITIAL vs. UPDATED ARRIVAL & DEPARTURE
# ==========================================
fig4, ax_arr = plt.subplots(1, 1, figsize=(14, 8))

for i in trucks_actual.keys():
    init_info = initial_trucks.get(i, {})
    upd_info = trucks_actual[i]
    
    # Plot initial window (slightly offset below)
    init_arr = init_info.get('arr', 0)
    init_dep = init_info.get('dep', 0)
    ax_arr.hlines(y=i - 0.2, xmin=init_arr, xmax=init_dep, color='blue', linewidth=4, alpha=0.6, label='Initial' if i == 1 else "")
    ax_arr.plot(init_arr, i - 0.2, 'bo', markersize=6)
    ax_arr.plot(init_dep, i - 0.2, 'bo', markersize=6)

    # Plot updated window (slightly offset above)
    upd_arr = upd_info['arr']
    upd_dep = upd_info['dep']
    ax_arr.hlines(y=i + 0.2, xmin=upd_arr, xmax=upd_dep, color='red', linewidth=4, linestyle='--', alpha=0.8, label='Updated' if i == 1 else "")
    ax_arr.plot(upd_arr, i + 0.2, 'ro', markersize=6)
    ax_arr.plot(upd_dep, i + 0.2, 'ro', markersize=6)

ax_arr.set_yticks(list(trucks_actual.keys()))
ax_arr.set_xlabel('Time Step', fontsize=16)
ax_arr.set_ylabel('Truck ID', fontsize=16)
ax_arr.set_title('Initial vs. Updated Arrival & Departure Windows', fontsize=14, fontweight='bold')
ax_arr.grid(True, axis='x', alpha=0.3)
ax_arr.legend(loc='upper right', fontsize=14)
ax_arr.set_xlim(-1, T_TOTAL + 1)
ax_arr.tick_params(axis='both', which='major', labelsize=16)

plt.tight_layout()
plt.savefig('TruckAT_DT.png',dpi = 300)



# ==========================================
# FIGURE 5: PV GENERATION PROFILE
# ==========================================
fig5, ax_pv = plt.subplots(figsize=(10, 4))

# Extract PV values in chronological order
pv_values = [PVgen.get(t, 0) for t in range(T_TOTAL)]

# Plot as a filled area and a step line
ax_pv.fill_between(time_hours, pv_values, color='orange', alpha=0.3, step='post')
ax_pv.step(time_hours, pv_values, where='post', color='orange', linewidth=2, label='PV Generation')

ax_pv.set_xlabel('Time (Hours)', fontsize=12)
ax_pv.set_ylabel('Power (kW)', fontsize=12)
ax_pv.set_title('PV Generation Profile (Typical June Day in Sweden)', fontsize=12, fontweight='bold')
ax_pv.set_xlim(0, 24)
# Dynamically set y-limit based on max PV, fallback to 350 if all zeros
ax_pv.set_ylim(0, max(pv_values) * 1.15 if max(pv_values) > 0 else 350) 
ax_pv.grid(True, alpha=0.3)
ax_pv.legend(loc='upper right', fontsize=10)

plt.tight_layout()
plt.savefig('PVgen.png',dpi = 300)

plt.show()
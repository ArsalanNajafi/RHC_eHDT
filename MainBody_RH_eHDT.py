import pyomo.environ as pyo
import numpy as np
import matplotlib.pyplot as plt
from GlobalData import GlobalData
from Truck_Grid_model import Truck_Grid_model
from CheckUpdates import CheckUpdates
from TruckData import TruckData

[No_days, No_slot, No_Charger, PmaxGrid, MaxCh, MaxDch, MaxSoC, ETA_BESS,  BESS_INITIAL_SOE, MaxChTruck, TruckCap,  PmaxCharger, PVgen] = GlobalData()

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
    'chTruck': {},  # Will store tuples like (i, j, t)
    'SOCTruck': {},  # Will store tuples like (i, t)
    'y_assign': {}
}

SIM_STEPS = range(0, T_TOTAL, 1) 

print("Running 24-Hour Rolling Horizon Simulation...")
for k in SIM_STEPS:
    # we check if any input is updated
    [grid_prices_24h, trucks_actual, PmaxGrid] = CheckUpdates(grid_prices_24h, trucks_actual, PmaxGrid, PVgen, k)

    if k % 10 == 0: print(f"  Solving step k={k}/{T_TOTAL}...")
    
    active_trucks = {tid: data for tid, data in trucks_actual.items() if data['dep'] > k}
    
    model = Truck_Grid_model(trucks_actual, history, active_trucks, grid_prices_24h,  k)
    solver = pyo.SolverFactory('gurobi') 
    results = solver.solve(model, tee=False)
    
    if results.solver.termination_condition != pyo.TerminationCondition.optimal:
        print(f"*** SOLVER WARNING AT k={k}: {results.solver.termination_condition} ***")
        continue
        
    # Save BESS & Grid states
    history['p_grid'][k] = pyo.value(model.p_grid[k])
    history['chBESS'][k] = pyo.value(model.chBESS[k])
    history['DchBESS'][k] = pyo.value(model.DchBESS[k])
    history['SOCBess'][k] = pyo.value(model.SOCBess[k])
    
    # FIX 1: Save Truck states (Iterate over all chargers j for the new chTruck[i,j,t] variable)
        # Save Truck states
    for i, info in active_trucks.items():
        if info['arr'] <= k < info['dep']:
            for j in model.J:
                history['chTruck'][(i, j, k)] = pyo.value(model.chTruck[i, j, k])
                history['y_assign'][(i, j, k)] = pyo.value(model.y_assign[i, j, k]) # <--- ADD THIS
            history['SOCTruck'][(i, k)] = pyo.value(model.SOCTruck[i, k])        

print("Simulation Complete. Generating Figures...")

# ==========================================
# 4. PLOTTING THE RESULTS
# ==========================================
import matplotlib.patches as mpatches
import matplotlib.cm as cm

DT = 1/No_slot
time_hours = np.array([i * DT for i in range(T_TOTAL)])

# Changed to a 2x2 grid for better layout
fig, axes = plt.subplots(2, 2, figsize=(16, 10))
ax1 = axes[0, 0]  # Power
ax4 = axes[0, 1]  # Gantt Chart
ax2 = axes[1, 0]  # BESS
ax3 = axes[1, 1]  # Truck SoC

# --- DYNAMIC COLOR GENERATION ---
num_trucks = len(trucks_actual)
cmap = plt.get_cmap('tab20', num_trucks if num_trucks > 0 else 1)
truck_colors = {tid: cmap(i) for i, tid in enumerate(trucks_actual.keys())}

# --- Plot 1: Power (Top Left) ---
ax1.step(time_hours, [history['p_grid'][t] for t in range(T_TOTAL)], where='post', label='Grid Import', color='blue', linewidth=2)
ax1.step(time_hours, [history['chBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Charge', color='green', linestyle='--')
ax1.step(time_hours, [-history['DchBESS'][t] for t in range(T_TOTAL)], where='post', label='BESS Discharge', color='red', linestyle='--')
ax1.fill_between(time_hours, PmaxGrid[0], color='blue', alpha=0.05, label='Grid Limit')
ax1.set_ylabel('Power (kW)', fontsize=12)
ax1.set_title('Grid & BESS Power', fontsize=12, fontweight='bold')
ax1.grid(True, alpha=0.3)
ax1.legend(loc='upper left', fontsize=8)

# --- Plot 4: CHARGER ASSIGNMENT GANTT CHART (Top Right) ---
for j in range(1, No_Charger + 1):
    current_truck = None
    start_time = None
    
    for t in range(T_TOTAL):
        truck_on_charger = None
        
        # Find which truck is on charger j at time t
        for i in trucks_actual.keys():
            if history['y_assign'].get((i, j, t), 0) > 0.5:
                truck_on_charger = i
                break
                
        # If the truck assignment changes, draw the previous block
        if truck_on_charger != current_truck:
            if current_truck is not None:
                end_time = t * DT
                duration = end_time - start_time
                ax4.broken_barh([(start_time, duration)], (j - 0.4, 0.8), 
                                facecolors=truck_colors[current_truck], edgecolor='black', linewidth=0.5)
                # Add Truck ID text inside the block if it's long enough
                if duration > 0.5: 
                    ax4.text(start_time + duration/2, j, f'T{current_truck}', 
                             ha='center', va='center', color='white', fontweight='bold', fontsize=7)
                             
            # Start tracking the new truck
            current_truck = truck_on_charger
            start_time = t * DT
            
    # Draw the final block if the charger was occupied at the very last step
    if current_truck is not None:
        end_time = T_TOTAL * DT
        duration = end_time - start_time
        ax4.broken_barh([(start_time, duration)], (j - 0.4, 0.8), 
                        facecolors=truck_colors[current_truck], edgecolor='black', linewidth=0.5)
        if duration > 0.5: 
            ax4.text(start_time + duration/2, j, f'T{current_truck}', 
                     ha='center', va='center', color='white', fontweight='bold', fontsize=7)

ax4.set_yticks(range(1, No_Charger + 1))
# Label chargers with their heterogeneous max powers
ax4.set_yticklabels([f'Ch {j} ({PmaxCharger[j]}kW)' for j in range(1, No_Charger + 1)])
ax4.set_ylabel('Chargers', fontsize=12)
ax4.set_title('Truck-to-Charger Assignment', fontsize=12, fontweight='bold')
ax4.grid(True, axis='x', alpha=0.3)

# Create custom legend for the Gantt chart (placed outside top right)
legend_patches = [mpatches.Patch(color=truck_colors[i], label=f'Truck {i}') for i in trucks_actual.keys()]
ax4.legend(handles=legend_patches, loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol=10, fontsize=7)


# --- Plot 2: BESS (Bottom Left) ---
ax2.fill_between(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], color='purple', alpha=0.2)
ax2.step(time_hours, [history['SOCBess'][t] for t in range(T_TOTAL)], where='post', color='purple', linewidth=2, label='BESS SoE')
ax2.axhline(y=MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Max Capacity')
ax2.axhline(y=0.1*MaxSoC, color='purple', linestyle=':', alpha=0.5, label='Min Capacity')
ax2.set_ylabel('Energy (kWh)', fontsize=12)
ax2.set_xlabel('Time (Hours)', fontsize=12)
ax2.set_ylim(0, MaxSoC * 1.1)
ax2.grid(True, alpha=0.3)
ax2.legend(loc='upper right', fontsize=8)

# --- Plot 3: Trucks (Bottom Right) ---
# Find the maximum capacity dynamically to set the Y-limit
max_truck_cap = max(t['cap'] for t in trucks_actual.values()) if trucks_actual else 600

for idx, (tid, info) in enumerate(trucks_actual.items()):
    soc_profile = [history['SOCTruck'].get((tid, t), np.nan) for t in range(info['arr'], info['dep'])]
    time_profile = [t * DT for t in range(info['arr'], info['dep'])]
    
    # Use dynamically generated colors
    ax3.plot(time_profile, soc_profile, color=truck_colors[tid], linewidth=2, label=f'Truck {tid}')
    ax3.axhline(y=info['req_soc'] * info['cap'], color=truck_colors[tid], linestyle='--', alpha=0.5)

ax3.set_ylabel('Truck Energy (kWh)', fontsize=12)
ax3.set_xlabel('Time (Hours)', fontsize=12)
ax3.set_ylim(0, max_truck_cap * 1.1)  # Dynamically scale Y-axis
ax3.grid(True, alpha=0.3)

# Place legend outside to prevent covering the lines
ax3.legend(loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol=10, fontsize=7)

# Adjust layout to make room for the legends placed above the plots
plt.tight_layout(rect=[0, 0, 1, 0.93])
plt.show()
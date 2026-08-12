def CheckUpdates(prices, trucks_actual, PmaxGrid, PVgen, k):
    
    # --- UPDATE 1 at k=2 ---
    if k == 2:
        print("\n*** UPDATE RECEIVED at k=2: Truck 16 delayed! ***")
        trucks_actual[16]['arr'] = 12      # Was 4, delayed to 12
        trucks_actual[16]['dep'] = 30      # Was 24, extended to 30
        trucks_actual[16]['init_soc'] = 0.35  # Slightly lower SoC due to detour

    # --- UPDATE 2 at k=5 ---
    if k == 5:
        print("\n*** UPDATE RECEIVED at k=5: Truck 1 delayed & Truck 2 departs earlier! ***")
        trucks_actual[1]['arr'] = 14       # Was 8, delayed to 14
        trucks_actual[1]['dep'] = 36       # Extended deadline slightly
        trucks_actual[2]['dep'] = 26       # Was 28, needs to leave earlier

    # --- UPDATE 3 at k=12 ---
    if k == 12:
        print("\n*** UPDATE RECEIVED at k=12: Truck 4 departure extended! ***")
        trucks_actual[4]['dep'] = 48       # Was 44, given more time to charge

    # --- UPDATE 4 at k=15 (Market Price Spike) ---
    if k == 15:
        print("\n*** UPDATE RECEIVED at k=15: Market price spike expected between steps 40-60! ***")
        # Increase prices for a specific future window
        prices[40:61] = prices[40:61] + 10.0 
        
    # --- UPDATE 5 at k=18 ---
    if k == 18:
        print("\n*** UPDATE RECEIVED at k=18: Truck 18 delayed! ***")
        trucks_actual[18]['arr'] = 24      # Was 18
        trucks_actual[18]['dep'] = 54      # Was 50
        trucks_actual[18]['init_soc'] = 0.20  # Lower SoC

    # --- UPDATE 6 at k=20 ---
    if k == 20:
        print("\n*** UPDATE RECEIVED at k=20: Truck 5 delayed! ***")
        trucks_actual[5]['arr'] = 26       # Was 20
        trucks_actual[5]['dep'] = 56       # Was 52
        trucks_actual[5]['init_soc'] = 0.25   # Lower SoC

    # --- UPDATE 7 at k=30 (Market Price Drop) ---
    if k == 30:
        print("\n*** UPDATE RECEIVED at k=30: Market prices drop between steps 60-80! ***")
        # Decrease prices for a specific future window
        prices[60:81] = prices[60:81] - 15.0
        
    # --- UPDATE 8 at k=34 ---
    if k == 34:
        print("\n*** UPDATE RECEIVED at k=34: Truck 20 delayed! ***")
        trucks_actual[20]['arr'] = 40      # Was 34
        trucks_actual[20]['dep'] = 70      # Was 66

    # --- UPDATE 9 at k=36 ---
 #   if k == 36:
 #       print("\n*** UPDATE RECEIVED at k=36: Truck 8 delayed! ***")
 #       trucks_actual[8]['arr'] = 42       # Was 32, significantly delayed
  #      trucks_actual[8]['dep'] = 74       # Extended deadline
  #      trucks_actual[8]['init_soc'] = 0.30   # Lower SoC

    # --- UPDATE 10 at k=48 ---
 #   if k == 48:
 #       print("\n*** UPDATE RECEIVED at k=48: Truck 12 delayed! ***")
 #       trucks_actual[12]['arr'] = 54      # Was 48
 #       trucks_actual[12]['dep'] = 88      # Was 84

    # --- UPDATE 11 at k=55 (Grid Limit Reduction) ---
    if k == 55:
        print("\n*** UPDATE RECEIVED at k=55: Grid capacity reduced for maintenance! ***")
        # Reduce grid limit by 20% for the rest of the day
        PmaxGrid[0, 55:] = PmaxGrid[0, 55:] * 0.80

    # Return the updated values
    return prices, trucks_actual, PmaxGrid, PVgen
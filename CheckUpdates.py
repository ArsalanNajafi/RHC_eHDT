def CheckUpdates(prices, trucks_actual, PmaxGrid, PVgen, k):
    # sample update
    if k == 10:
       print("\n*** UPDATE RECEIVED: Truck 2 is delayed! New arrival: step 14 ***")
       trucks_actual[2]['arr'] = 45  
       trucks_actual[2]['dep'] = 96  

    #    # Because it arrives later, it might need a higher initial SoC when it gets here
    #    trucks_actual[2]['init_soc'] = 0.40
    prices = prices
    PmaxGrid = PmaxGrid
    PVgen = PVgen

    return prices, trucks_actual, PmaxGrid
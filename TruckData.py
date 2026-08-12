def TruckData():
    '''
    trucks_actual = {
    1: {'cap': 500, 'req_soc': 0.90, 'arr': 0,  'dep': 16, 'init_soc': 0.40},
    2: {'cap': 600, 'req_soc': 0.80, 'arr': 20, 'dep': 34, 'init_soc': 0.30},
    3: {'cap': 550, 'req_soc': 1.00, 'arr': 40, 'dep': 56, 'init_soc': 0.20},
    4: {'cap': 500, 'req_soc': 0.90, 'arr': 60, 'dep': 80, 'init_soc': 0.25},
    5: {'cap': 600, 'req_soc': 0.85, 'arr': 70, 'dep': 96, 'init_soc': 0.25}
    }
    '''

    trucks_actual = {

    1: {'cap':500, 'req_soc':0.90, 'arr':8,  'dep':32, 'init_soc':0.35},
    2: {'cap':600, 'req_soc':0.85, 'arr':6,  'dep':28, 'init_soc':0.30},
    3: {'cap':550, 'req_soc':1.00, 'arr':12, 'dep':40, 'init_soc':0.25},
    4: {'cap':500, 'req_soc':0.90, 'arr':16, 'dep':44, 'init_soc':0.40},
    5: {'cap':600, 'req_soc':0.90, 'arr':20, 'dep':52, 'init_soc':0.30},

    6: {'cap':550, 'req_soc':0.85, 'arr':24, 'dep':56, 'init_soc':0.25},
    7: {'cap':500, 'req_soc':0.95, 'arr':28, 'dep':60, 'init_soc':0.30},
    8: {'cap':600, 'req_soc':0.90, 'arr':32, 'dep':68, 'init_soc':0.35},
    9: {'cap':550, 'req_soc':0.80, 'arr':36, 'dep':72, 'init_soc':0.25},
    10:{'cap':500, 'req_soc':0.90, 'arr':40, 'dep':76, 'init_soc':0.30},
    

    11:{'cap':600, 'req_soc':1.00, 'arr':44, 'dep':80, 'init_soc':0.25},
    12:{'cap':550, 'req_soc':0.90, 'arr':48, 'dep':84, 'init_soc':0.35},
    13:{'cap':500, 'req_soc':0.85, 'arr':52, 'dep':88, 'init_soc':0.30},
    14:{'cap':600, 'req_soc':0.95, 'arr':56, 'dep':92, 'init_soc':0.25},
    15:{'cap':550, 'req_soc':0.90, 'arr':60, 'dep':96, 'init_soc':0.30},
    
    16:{'cap':500, 'req_soc':0.90, 'arr':4,  'dep':24, 'init_soc':0.40},
    17:{'cap':600, 'req_soc':0.85, 'arr':10, 'dep':34, 'init_soc':0.30},
    18:{'cap':550, 'req_soc':1.00, 'arr':18, 'dep':50, 'init_soc':0.25},
    19:{'cap':500, 'req_soc':0.90, 'arr':26, 'dep':58, 'init_soc':0.35},
    20:{'cap':600, 'req_soc':0.80, 'arr':34, 'dep':66, 'init_soc':0.25},

    21:{'cap':550, 'req_soc':0.90, 'arr':42, 'dep':74, 'init_soc':0.30},
    22:{'cap':500, 'req_soc':0.95, 'arr':50, 'dep':82, 'init_soc':0.25},
    23:{'cap':600, 'req_soc':0.90, 'arr':58, 'dep':90, 'init_soc':0.35},
    24:{'cap':550, 'req_soc':0.85, 'arr':66, 'dep':96, 'init_soc':0.30},
    25:{'cap':500, 'req_soc':1.00, 'arr':70, 'dep':96, 'init_soc':0.25}
    
    }
    '''
    
    26:{'cap':600, 'req_soc':0.90, 'arr':0,  'dep':20, 'init_soc':0.35},
    27:{'cap':550, 'req_soc':0.80, 'arr':14, 'dep':38, 'init_soc':0.30},
    28:{'cap':500, 'req_soc':0.90, 'arr':22, 'dep':46, 'init_soc':0.25},
    29:{'cap':600, 'req_soc':0.95, 'arr':30, 'dep':54, 'init_soc':0.30},
    30:{'cap':550, 'req_soc':0.90, 'arr':38, 'dep':62, 'init_soc':0.35},

    31:{'cap':500, 'req_soc':0.85, 'arr':46, 'dep':70, 'init_soc':0.25},
    32:{'cap':600, 'req_soc':1.00, 'arr':54, 'dep':78, 'init_soc':0.30},
    33:{'cap':550, 'req_soc':0.90, 'arr':62, 'dep':86, 'init_soc':0.35},
    34:{'cap':500, 'req_soc':0.80, 'arr':70, 'dep':94, 'init_soc':0.25},
    35:{'cap':600, 'req_soc':0.90, 'arr':74, 'dep':96, 'init_soc':0.30},

    36:{'cap':550, 'req_soc':0.95, 'arr':2,  'dep':26, 'init_soc':0.35},
    37:{'cap':500, 'req_soc':0.90, 'arr':18, 'dep':42, 'init_soc':0.25},
    38:{'cap':600, 'req_soc':0.85, 'arr':36, 'dep':60, 'init_soc':0.30},
    39:{'cap':550, 'req_soc':1.00, 'arr':54, 'dep':78, 'init_soc':0.25},
    40:{'cap':500, 'req_soc':0.90, 'arr':72, 'dep':96, 'init_soc':0.35}
    

    41:{'cap':600, 'req_soc':0.85, 'arr':8,  'dep':36, 'init_soc':0.30},
    42:{'cap':550, 'req_soc':0.90, 'arr':24, 'dep':52, 'init_soc':0.25},
    43:{'cap':500, 'req_soc':0.95, 'arr':40, 'dep':68, 'init_soc':0.30},
    44:{'cap':600, 'req_soc':0.90, 'arr':56, 'dep':84, 'init_soc':0.35},
    45:{'cap':550, 'req_soc':0.80, 'arr':68, 'dep':96, 'init_soc':0.25},

    46:{'cap':500, 'req_soc':0.90, 'arr':12, 'dep':36, 'init_soc':0.30},
    47:{'cap':600, 'req_soc':1.00, 'arr':28, 'dep':56, 'init_soc':0.25},
    48:{'cap':550, 'req_soc':0.85, 'arr':44, 'dep':72, 'init_soc':0.35},
    49:{'cap':500, 'req_soc':0.90, 'arr':60, 'dep':88, 'init_soc':0.30},
    50:{'cap':600, 'req_soc':0.95, 'arr':76, 'dep':96, 'init_soc':0.25}
    }
    '''
    return trucks_actual
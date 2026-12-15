import pandas as pd
import numpy as np

def process_fcr_excel():
    # 1. Read from Excel file
    try:
        # engine='openpyxl' is required for modern .xlsx files
        df = pd.read_excel('FCR.xlsx', engine='openpyxl')
    except FileNotFoundError:
        print("Error: 'FCR.xlsx' not found. Please ensure the file is in the same directory.")
        return
    except ImportError:
        print("Error: 'openpyxl' is not installed. Run 'pip install openpyxl' in your terminal.")
        return

    # Clean column names
    df.columns = df.columns.str.strip()

    # Ensure the required columns exist
    cols_to_keep = ['Datum', 'FCR-N Pris (EUR/MW)']
    if not all(col in df.columns for col in cols_to_keep):
        print(f"Error: Expected columns {cols_to_keep}. Found: {list(df.columns)}")
        return
        
    df = df[cols_to_keep].copy()

    # 2. Convert to proper data types
    df['Datum'] = pd.to_datetime(df['Datum'], errors='coerce')
    df['FCR-N Pris (EUR/MW)'] = pd.to_numeric(df['FCR-N Pris (EUR/MW)'], errors='coerce')

    # Drop any rows that failed to parse
    df.dropna(subset=['Datum', 'FCR-N Pris (EUR/MW)'], inplace=True)
    
    # --- VERIFICATION STEP ---
    true_yearly_avg = df['FCR-N Pris (EUR/MW)'].mean()
    print(f"Verified Yearly Average: {true_yearly_avg:.2f} EUR/MW")
    print(f"Total valid rows processed: {len(df)}\n")

    # ==========================================
    # 3. Average the Year into a Single 24-Hour Profile
    # ==========================================
    # Extract just the time of day (HH:MM:SS)
    df['Time_Only'] = df['Datum'].dt.strftime('%H:%M:%S')
    
    # Group by the time of day to get the average profile across the entire year
    daily_profile = df.groupby('Time_Only')['FCR-N Pris (EUR/MW)'].mean()

    # ==========================================
    # 4. Create 1-Minute Resolution (1440 rows)
    # ==========================================
    # Create a complete 24-hour timeline at 1-minute intervals
    full_day_index = pd.date_range("2025-01-01 00:00:00", "2025-01-01 23:59:00", freq="1min")
    
    # Convert daily_profile index to datetime to align with full_day_index
    daily_profile.index = pd.to_datetime("2025-01-01 " + daily_profile.index)
    
    # Reindex to 1-minute intervals. Hours with data will be kept, missing minutes become NaN.
    df_1min = daily_profile.reindex(full_day_index)
    
    # Interpolate the missing minutes smoothly
    df_1min = df_1min.interpolate(method='time')
    
    # Format the 1-minute DataFrame for output
    df_1min_out = pd.DataFrame({
        'Time of Day': df_1min.index.strftime('%H:%M:%S'),
        'Average Price (EUR/MW)': df_1min.values
    })

    # ==========================================
    # 5. Create 5-Minute Resolution (288 rows)
    # ==========================================
    # Resample the 1440 1-minute rows into 5-minute chunks and calculate the mean
    df_5min = df_1min.resample('5min').mean()
    
    # Format the 5-minute DataFrame for output
    df_5min_out = pd.DataFrame({
        'Time of Day': df_5min.index.strftime('%H:%M:%S'),
        'Average Price (EUR/MW)': df_5min.values
    })

    # ==========================================
    # 6. Export to Excel
    # ==========================================
    output_filename = 'FCR_N_24hr.xlsx'
    
    with pd.ExcelWriter(output_filename, engine='openpyxl') as writer:
        df_1min_out.to_excel(writer, sheet_name='1_min_resolution', index=False)
        df_5min_out.to_excel(writer, sheet_name='5_min_resolution', index=False)

    print(f"Processing complete! Data successfully saved to '{output_filename}'.")
    print(f"1-min sheet has {len(df_1min_out)} rows. (Expected: 1440)")
    print(f"5-min sheet has {len(df_5min_out)} rows. (Expected: 288)")

if __name__ == "__main__":
    process_fcr_excel()
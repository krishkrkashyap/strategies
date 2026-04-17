# -*- coding: utf-8 -*-

import pandas as pd
import numpy as np
from ta.volatility import AverageTrueRange
import os
from api_call import *

api_spot = ApiCall(data_type='Equity')
dee = api_spot.get_data(['NIFTY_50'],start_date ='01-01-2019',till_today=True,resample_bool=False,resample_freq='1min',label='left')


bnf = dee[['Datetime', 'Open', 'High', 'Low', 'Close']]



df=bnf.copy()


# Parameters
itm_percentage = 0.005  # 0.5%
target_time = '09:34:00'
ex_date_time = '09:29:00'

# Get unique dates
unique_dates = df['Datetime'].dt.date.unique()

# Process each unique date
result_data = []
for i, current_date in enumerate(unique_dates):
    # Filter data for the current date
    current_df = df[df['Datetime'].dt.date == current_date]
    
    # Target datetime for 09:34
    target_datetime = pd.to_datetime(f"{current_date} 09:34:00")
    
    # Try to find the exact close price at 09:34
    exact_row = current_df[current_df['Datetime'] == target_datetime]
    
    if not exact_row.empty:
        close_price = exact_row['Close'].iloc[0]
    else:
        # Fall back to the closest time if 09:34 is missing
        current_df['time_diff'] = (current_df['Datetime'] - target_datetime).abs()
        closest_row = current_df[current_df['time_diff'] == current_df['time_diff'].min()]
        close_price = closest_row['Close'].iloc[0] if not closest_row.empty else None
    
    # Skip if no close price is found
    if close_price is None:
        continue
    
    # Calculate ITM strike prices
    ce_strike = close_price - (close_price * itm_percentage)  # Close - (Close * 0.5%)
    pe_strike = close_price + (close_price * itm_percentage)  # Close + (Close * 0.5%)
    
    # Round to nearest 50
    ce_strike = np.round(ce_strike / 50) * 50
    pe_strike = np.round(pe_strike / 50) * 50
    
    # Determine Ex. date using index
    ex_date = None
    if i + 1 < len(unique_dates):  # Check if there’s a next date
        ex_date = unique_dates[i + 1]
    
    # If no next date is found, skip the row (or handle as needed)
    if ex_date is None:
        continue  # Skip this date since no valid ex_date is available
    
    ex_datetime = pd.to_datetime(f"{ex_date} {ex_date_time}")
    
    # Append CE and PE rows
    result_data.append({
        'Datetime': target_datetime,
        'Close': close_price,
        'Strikeprice': ce_strike,
        'CE/PE': 'CE',
        'Ex. date': ex_datetime
    })
    result_data.append({
        'Datetime': target_datetime,
        'Close': close_price,
        'Strikeprice': pe_strike,
        'CE/PE': 'PE',
        'Ex. date': ex_datetime
    })

# Create final DataFrame
result_df = pd.DataFrame(result_data)


# # Parameters
# itm_percentage = 0.005  # 0.5%
# target_time = '09:34:00'
# ex_date_time = '09:29:00'

# # Get unique dates
# unique_dates = df['Datetime'].dt.date.unique()

# # Process each unique date
# result_data = []  # Ensure result_data is initialized
# for i, current_date in enumerate(unique_dates):
#     # Filter data for the current date
#     current_df = df[df['Datetime'].dt.date == current_date]
    
#     # Target datetime for 09:34
#     target_datetime = pd.to_datetime(f"{current_date} 09:34:00")
    
#     # Try to find the exact close price at 09:34
#     exact_row = current_df[current_df['Datetime'] == target_datetime]
    
#     if not exact_row.empty:
#         close_price = exact_row['Close'].iloc[0]
#     else:
#         # Fall back to the closest time if 09:34 is missing
#         current_df['time_diff'] = (current_df['Datetime'] - target_datetime).abs()
#         closest_row = current_df[current_df['time_diff'] == current_df['time_diff'].min()]
#         close_price = closest_row['Close'].iloc[0] if not closest_row.empty else None
    
#     # Skip if no close price is found
#     if close_price is None:
#         continue
    
#     # Calculate ITM strike prices
#     ce_strike = close_price - (close_price * itm_percentage)  # Close - (Close * 0.5%)
#     pe_strike = close_price + (close_price * itm_percentage)  # Close + (Close * 0.5%)
    
#     # Round to nearest 100 (Excel MROUND equivalent)
#     ce_strike = np.round(ce_strike / 50) * 50
#     pe_strike = np.round(pe_strike / 50) * 50
    
#     # Determine Ex. date (next unique date or next day if last date)
#     ex_date = unique_dates[i + 1] if i + 1 < len(unique_dates) else (pd.to_datetime(current_date) + pd.Timedelta(days=1)).date()
#     ex_datetime = pd.to_datetime(f"{ex_date} {ex_date_time}")
    
#     # Append CE and PE rows
#     result_data.append({
#         'Datetime': target_datetime,
#         'Close': close_price,
#         'Strikeprice': ce_strike,
#         'CE/PE': 'CE',
#         'Ex. date': ex_datetime
#     })
#     result_data.append({
#         'Datetime': target_datetime,
#         'Close': close_price,
#         'Strikeprice': pe_strike,
#         'CE/PE': 'PE',
#         'Ex. date': ex_datetime
#     })

# # Create final DataFrame
# result_df = pd.DataFrame(result_data)

# Drop temporary column if it exists
df = df.drop(columns=['time_diff'], errors='ignore')


result_df['Datetime'] = pd.to_datetime(result_df['Datetime'], format="%d-%m-%Y %H:%M")
result_df['Ex. date'] = pd.to_datetime(result_df['Ex. date'], format="%d-%m-%Y %H:%M")




# Fetch expiry dates
# =========================
# Fetch Expiry Dates
# =========================
api_expiry = ApiCall(data_type='ExpiryDates')

x = api_expiry.get_data(symbol='NIFTY', segment='O') \
              .sort_values(by='Date') \
              .reset_index(drop=True)

# Ensure datetime
x['Date'] = pd.to_datetime(x['Date'])
result_df['Datetime'] = pd.to_datetime(result_df['Datetime'])

# Expiry list
expiry_dates = x['Date'].tolist()

# Trading dates (from your dataframe)
trading_dates = sorted(result_df['Datetime'].dt.normalize().unique())

# =========================
# Expiry Logic Function
# =========================
def get_expiry(d):
    d = pd.to_datetime(d).normalize()  # remove time

    # Step 1: nearest expiry
    future_exp = [e for e in expiry_dates if e >= d]
    if not future_exp:
        return None

    nearest = future_exp[0]
    idx = expiry_dates.index(nearest)

    # Step 2: previous trading day of expiry
    prev_trading_day = None
    if nearest in trading_dates:
        exp_idx = trading_dates.index(nearest)
        if exp_idx > 0:
            prev_trading_day = trading_dates[exp_idx - 1]

    # Step 3: shift to next expiry if condition met
    if d == nearest or d == prev_trading_day:
        if idx + 1 < len(expiry_dates):
            return expiry_dates[idx + 1]

    return nearest


# =========================
# Apply to result_df
# =========================
result_df['Expiry_date'] = result_df['Datetime'].apply(get_expiry)


    
def resampleopt(dee,freq):
        agg_func={'Open': 'first',
                              'High': 'max',
                              'Low': 'min',
                              'Close': 'last','StrikePrice':'first','Expiry_date':'first'}
        origin = '09:15:00'
        #dee1 = dee[dee['Time']]
        dee['Datetime'] = pd.to_datetime(dee['Date'].dt.strftime('%d-%m-%Y') + " " + dee['Time'],format= '%d-%m-%Y %H:%M:%S')
        dee.set_index('Datetime',inplace = True)
        tdf = dee.groupby([dee.index.date, dee['Expiry_date'], dee['StrikePrice']]) \
                .apply(lambda d : d
                       .resample(rule = freq,  origin = str(d.index[0]) + ' ' + origin) \
                       .agg(agg_func) \
                       .reset_index()) \
                    .dropna(subset = ['Datetime', 'Expiry_date', 'Open', 'High', 'Low', 'Close']) \
                    .reset_index(drop=True)
        tdf["Date"] = pd.to_datetime(tdf['Datetime'].dt.date,format = '%Y-%m-%d')
        tdf["Time"] = pd.to_datetime(tdf['Datetime'].dt.time,format = '%H:%M:%S')
        tdf = tdf.sort_values(by=['Datetime'],ascending = True)
        tdf = tdf.reset_index(drop = True)
        return tdf
    
    
    
def datapreprae(ticker, datetime, date, end, enddt, expiry, sp, side, freq, skipped, strike_price, option_type, ex_date):
    api_options = ApiCall(data_type='Options')
    checkdfce = pd.DataFrame()
    try:
        checkdfce = api_options.get_data(
            symbol=[ticker],
            start_date=date,
            end_date=end,
            start_expiry=expiry,
            strike_price=[sp],
            option_type=side,
            resample_bool=True,
            resample_freq=freq,
            label='left'
        )
        checkdfce['Index'] = datetime
        checkdfce = checkdfce.loc[(checkdfce["Datetime"] >= datetime) & (checkdfce["Datetime"] <= enddt)].reset_index(drop=True)
        checkdfce = checkdfce.set_index('Index')
        return checkdfce
    except:
        skipped.loc[len(skipped)] = ['Data not found', datetime, strike_price, option_type, ex_date, start_expiry]
        return checkdfce
    
    
    
    

# Initialize tradesheet and skipped DataFrames
tradesheet = pd.DataFrame(columns=[
    'entrytime', 'entryprice', 'exittime', 'exitprice',
    'expiry', ,   # ✅ added
    'strikeprice', 'CE/PE',
    '10%_range_value', 'SL', 'remark', 'reentry_ce_pe'
])

skipped = pd.DataFrame(columns=[
    'Reason', 'Datetime', 'Strikeprice', 'CE/PE', 'Ex. date', 'expiry'
])



# Parameters
ticker = 'NIFTY'
freq = '1min'
downside_momentum = 0.1  # 10% downside
stop_loss = 0.2  # 20% upside


# ================= BACKTEST =================

for i, row in result_df.iterrows():

    datetime = row['Datetime']
    strike_price = row['Strikeprice']
    option_type = row['CE/PE']
    ex_date = row['Ex. date']

    # ✅ actual contract expiry
    expiry_date = row.get('Expiry_date', ex_date)

    date = datetime
    end = ex_date

    try:
        option_data = datapreprae(
            ticker, datetime, date, end, ex_date, expiry_date,
            strike_price, option_type, freq, skipped,
            strike_price, option_type, ex_date
        )
    except Exception as e:
        skipped.loc[len(skipped)] = [
            f'Error: {str(e)}', datetime, strike_price,
            option_type, ex_date, expiry_date
        ]
        continue

    if option_data.empty:
        skipped.loc[len(skipped)] = [
            'Data not found', datetime, strike_price,
            option_type, ex_date, expiry_date
        ]
        continue

    option_data = option_data.sort_values('Datetime').drop_duplicates('Datetime')

    exact_time = datetime.replace(hour=9, minute=34, second=0, microsecond=0)
    exact_row = option_data[option_data['Datetime'] == exact_time]

    if exact_row.empty:
        skipped.loc[len(skipped)] = [
            'No exact option price at 09:34',
            datetime, strike_price, option_type, ex_date, expiry_date
        ]
        continue

    option_close = exact_row['Close'].iloc[0]
    threshold = option_close * (1 - downside_momentum)

    # ================= TRADE STATE =================
    entry_made = False
    breakout_count = 0
    datetime_trade_count = 0

    entry_time = None
    entry_price = None
    sl_price = None
    exit_time = None
    exit_price = None
    remark = None
    reentry_ce_pe = None

    # First candle of next day
    first_candle_ex_date = None
    if not option_data[option_data['Datetime'].dt.date == ex_date.date()].empty:
        first_candle_ex_date = option_data[
            option_data['Datetime'].dt.date == ex_date.date()
        ]['Datetime'].min()

    # ================= LOOP =================
    for j, opt_row in option_data.iterrows():

        opt_time = opt_row['Datetime']
        opt_low = opt_row['Low']
        opt_high = opt_row['High']
        opt_close = opt_row['Close']

        if opt_time > ex_date:
            break

        in_initial_window = (
            opt_time.date() == datetime.date() and
            pd.Timestamp('09:34:00').time() < opt_time.time() <= pd.Timestamp('15:29:00').time()
        )

        is_first_candle_ex_date = (
            first_candle_ex_date is not None and opt_time == first_candle_ex_date
        )

        # ================= ENTRY =================
        if (not entry_made and breakout_count == 0 and
            opt_low < threshold and in_initial_window and datetime_trade_count == 0):

            entry_made = True
            entry_time = opt_time
            entry_price = threshold
            sl_price = entry_price * 1.20

            exit_time = ex_date
            exit_price = opt_close

            remark = 'Entered'
            reentry_ce_pe = None
            datetime_trade_count += 1
            continue

        # ================= SL =================
        if entry_made:

            if is_first_candle_ex_date and opt_close >= sl_price:

                exit_time = opt_time
                exit_price = opt_close

                tradesheet.loc[len(tradesheet)] = [
                    entry_time, entry_price, exit_time, exit_price,
                    ex_date, expiry_date,   # ✅ FIXED
                    strike_price, option_type,
                    threshold, sl_price,
                    'SL Hit on Close (First Candle)', reentry_ce_pe
                ]

                entry_made = False
                continue

            elif not is_first_candle_ex_date and opt_high >= sl_price:

                exit_time = opt_time
                exit_price = sl_price

                tradesheet.loc[len(tradesheet)] = [
                    entry_time, entry_price, exit_time, exit_price,
                    ex_date, expiry_date,   # ✅ FIXED
                    strike_price, option_type,
                    threshold, sl_price,
                    'SL Hit', reentry_ce_pe
                ]

                entry_made = False
                continue

        # ================= RE-ENTRY =================
        if (not entry_made and breakout_count < 1 and
            opt_low < threshold and datetime_trade_count == 1):

            entry_made = True
            entry_time = opt_time
            entry_price = threshold
            sl_price = entry_price * 1.20

            exit_time = ex_date
            exit_price = opt_close

            remark = 'Re-entered'
            reentry_ce_pe = option_type
            breakout_count += 1
            continue

        # ================= TRAILING =================
        if entry_made:
            exit_price = opt_close

    # ================= FINAL EXIT =================
    if entry_made:

        if first_candle_ex_date is not None and exit_time == ex_date:

            first_row = option_data[option_data['Datetime'] == first_candle_ex_date]

            if not first_row.empty and first_row['Close'].iloc[0] >= sl_price:
                exit_time = first_candle_ex_date
                exit_price = first_row['Close'].iloc[0]
                remark = 'SL Hit on Close (First Candle)'
            else:
                remark = 'Expired'
        else:
            remark = 'Expired'

        tradesheet.loc[len(tradesheet)] = [
            entry_time, entry_price, exit_time, exit_price,
            ex_date, expiry_date,   # ✅ FIXED
            strike_price, option_type,
            threshold, sl_price,
            remark, reentry_ce_pe
        ]


# ================= CLEANUP =================

option_data = option_data.drop(columns=['time_diff'], errors='ignore')

tradesheet['Profit'] = tradesheet['entryprice'] - tradesheet['exitprice']    


tradesheet.to_excel(r"D:\All System Update\Amritansh\NIFTY_0.5_ITM_SELL_09_35\NIFTY_ATM_SELL_CHECK_Exp_NEXT.xlsx",index=False)



# base_dir = os.path.expanduser(r"D:\All System Update\Amritansh\NIFTY_0.5_ITM_SELL_09_35",)
# file_name = f"NIFTY_ATM_SELL.xlsx"
# output_excel_path = os.path.join(base_dir, file_name)

def generate_pivot_tables(tradesheet, output_folder):
    # Prepare data for pivot tables
    df = tradesheet.copy()
    df['exittime'] = pd.to_datetime(df['exittime'], dayfirst=True)
    df['Year'] = df['exittime'].dt.year
    df['Month'] = df['exittime'].dt.strftime('%b')
    df['Month_Num'] = df['exittime'].dt.month
    df = df.sort_values(by='Month_Num')

    month_order = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

    # Create base pivot for sum and count
    def create_base_pivot(data):
        sum_pivot = pd.pivot_table(data, values='Profit', index='Month', columns='Year', aggfunc='sum')
        count_pivot = pd.pivot_table(data, values='Profit', index='Month', columns='Year', aggfunc='count')
        sum_pivot = sum_pivot.reindex(month_order).fillna(0)
        count_pivot = count_pivot.reindex(month_order).fillna(0)
        sum_pivot['Total'] = sum_pivot.sum(axis=1)
        sum_pivot.loc['Total'] = sum_pivot.sum(numeric_only=True)
        count_pivot['Total'] = count_pivot.sum(axis=1)
        count_pivot.loc['Total'] = count_pivot.sum(numeric_only=True)
        return sum_pivot.round(2), count_pivot

    # Accurate average pivot = sum / count
    def create_average_pivot(sum_pivot, count_pivot):
        avg_pivot = sum_pivot.div(count_pivot).round(2)
        return avg_pivot

    # MDD Calculation
    def calculate_mdd(data, month_order, initial_capital=150000, lot_size=25):
        month_order = month_order.copy()
        data = data.copy()
        data = data.sort_values(by='exittime')
        equity_curve = (data['Profit'] * lot_size).cumsum() + initial_capital
        max_equity = equity_curve.cummax()
        drawdowns = max_equity - equity_curve
        month_order = month_order + ['Total']
        data['ROI'] = (data['Profit'] * lot_size) / initial_capital
        data['CUMROI'] = data['ROI'].cumsum() + 0.01
        data['ROI_DD'] = data['CUMROI'] - data['CUMROI'].cummax()
        dd_pivot = pd.pivot_table(data, values='ROI_DD', index='Month', columns='Year', aggfunc='min', margins=True, margins_name='Total')
        dd_pivot = dd_pivot.reindex(month_order).fillna(0)
        return dd_pivot

    # Generate all pivots
    sum_pivot, count_pivot = create_base_pivot(df)
    avg_pivot = create_average_pivot(sum_pivot, count_pivot)
    long_pivot, _ = create_base_pivot(df[df['CE/PE'] == 'CE'])
    short_pivot, _ = create_base_pivot(df[df['CE/PE'] == 'PE'])
    reduced_20_pivot = (sum_pivot * 0.8).round(2)
    roi_pivot = ((reduced_20_pivot * 25) / 150000).round(4)
    mdd_df = calculate_mdd(df, month_order)

    # Create output folder and file for pivot tables
    os.makedirs(output_folder, exist_ok=True)
    output_file = os.path.join(output_folder, f"Pivot_NIFTY_0_5_ITM_SELL_09_35.xlsx")

    # Write pivot tables to Excel
    with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
        workbook = writer.book
        sheet_name = 'NIFTY'
        writer.book.use_zip64()
        worksheet = workbook.add_worksheet(sheet_name)
        writer.sheets[sheet_name] = worksheet

        # Formats
        green_format = workbook.add_format({'bg_color': '#C6EFCE', 'font_color': '#006100'})
        red_format = workbook.add_format({'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
        percent_format_green = workbook.add_format({'num_format': '0.00%', 'bg_color': '#C6EFCE', 'font_color': '#006100'})
        percent_format_red = workbook.add_format({'num_format': '0.00%', 'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
        black_format = workbook.add_format({'font_color': '#000000', 'num_format': '0.00%'})

        def write_pivot(pivot, title, start_row, start_col, is_percent=False, is_mdd=False):
            worksheet.write(start_row, start_col, title)
            pivot.to_excel(writer, sheet_name=sheet_name, startrow=start_row + 1, startcol=start_col)
            rows, cols = pivot.shape
            data_start_row = start_row + 2
            data_end_row = data_start_row + rows
            data_start_col = start_col + 1
            data_end_col = data_start_col + cols

            # Apply conditional formatting
            if is_mdd:
                # Apply red-to-white color scale for MDD
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': '3_color_scale',
                    'min_color': '#FF0000',  # Red for lowest values (most negative)
                    'mid_color': '#FF9999',  # Light red for mid values
                    'max_color': '#FFFFFF',  # White for highest values (zero)
                    'min_type': 'num',
                    'mid_type': 'num',
                    'max_type': 'num',
                    'min_value': pivot.min().min(),  # Most negative drawdown
                    'mid_value': pivot.min().min() / 2,  # Midpoint
                    'max_value': 0  # Zero drawdown
                })
                # Apply black font color
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': 'cell',
                    'criteria': '!=',
                    'value': '"NaN"',
                    'format': black_format
                })
            elif is_percent:
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': 'cell', 'criteria': '>', 'value': 0, 'format': percent_format_green
                })
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': 'cell', 'criteria': '<', 'value': 0, 'format': percent_format_red
                })
            else:
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': 'cell', 'criteria': '>', 'value': 0, 'format': green_format
                })
                worksheet.conditional_format(data_start_row, data_start_col, data_end_row, data_end_col, {
                    'type': 'cell', 'criteria': '<', 'value': 0, 'format': red_format
                })

        # Layout control
        row_gap = 16
        col_gap = 18

        write_pivot(sum_pivot, "Sum of Points", 0, 0)
        write_pivot(long_pivot, "CE Trades Pivot", 0, col_gap)
        write_pivot(avg_pivot, "Average of Points", row_gap, 0)
        write_pivot(short_pivot, "PE Trades Pivot", row_gap, col_gap)
        write_pivot(count_pivot, "Count of Trades", row_gap * 2, 0)
        write_pivot(mdd_df, "Maximum Drawdown %", row_gap * 2 + count_pivot.shape[0] + 3, 0, is_percent=True, is_mdd=True)
        write_pivot(reduced_20_pivot, "Reduced 20% Pivot", row_gap * 2, col_gap)
        write_pivot(roi_pivot, "ROI Pivot (%)", row_gap * 3, col_gap, is_percent=True)

    print(f"Pivot tables saved to: {output_file}")    
    
output_folder = r"D:\All System Update\Amritansh\NIFTY_0.5_ITM_SELL_09_35\Pivots"
generate_pivot_tables(tradesheet, output_folder)





##########################################Pivot two

tradesheet_copy = tradesheet.copy()


tradesheet_copy["CE_PL"] = 0.0
tradesheet_copy["PE_PL"] = 0.0


tradesheet_copy.loc[tradesheet_copy["CE/PE"] == "CE", "CE_PL"] = tradesheet_copy["Profit"]
tradesheet_copy.loc[tradesheet_copy["CE/PE"] == "PE", "PE_PL"] = tradesheet_copy["Profit"]

tradesheet_copy["Total_PL"] = tradesheet_copy["CE_PL"] + tradesheet_copy["PE_PL"]
tradesheet_copy = tradesheet_copy.rename(columns={"exittime": "Entry_Date"})
tradesheet_copy = tradesheet_copy.drop(columns=["Profit"])


def Pivot(df, output_file, margin, lot_size, no_of_strike):
    # df=pd.read_excel(file_path)
 
    # -----------------------------------
    # Prepare the data
    # -----------------------------------
    df['Entry_Date'] = pd.to_datetime(df['Entry_Date'], errors='coerce', dayfirst=True)
    df = df.dropna(subset=['Entry_Date'])
    df.rename(columns={'Total_PL': 'Profit'}, inplace=True)
    df['Year'] = df['Entry_Date'].dt.year
 
    # --- Columns for Monthly Analysis ---
    df['Month'] = df['Entry_Date'].dt.strftime('%b')
    df['Month_Num'] = df['Entry_Date'].dt.month
    df = df.sort_values(by=['Year', 'Month_Num'])
    month_order = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
 
    # --- Columns for Weekly/Daily Summary ---
    df['Week_of_Month'] = (df['Entry_Date'].dt.day - 1) // 7 + 1
    df['Day_Name'] = df['Entry_Date'].dt.strftime('%a')
    day_order = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']
    week_order = [1, 2, 3, 4, 5]
 
    # -----------------------------------
    # Capital Settings
    # -----------------------------------
    initial_capital = margin
    lot_size = lot_size
    num_strikes = no_of_strike
    total_capital = initial_capital * num_strikes
 
    # -----------------------------------
    # FUNCTIONS FOR PIVOTS
    # -----------------------------------
    def create_base_pivot(data, value_col):
        if value_col not in data.columns or data.empty: return pd.DataFrame(), pd.DataFrame()
        sum_pivot = pd.pivot_table(data, values=value_col, index='Month', columns='Year', aggfunc='sum')
        count_pivot = pd.pivot_table(data, values=value_col, index='Month', columns='Year', aggfunc='count')
        sum_pivot = sum_pivot.reindex(month_order).fillna(0)
        count_pivot = count_pivot.reindex(month_order).fillna(0)
        sum_pivot['Total'] = sum_pivot.sum(axis=1)
        sum_pivot.loc['Total'] = sum_pivot.sum(numeric_only=True)
        count_pivot['Total'] = count_pivot.sum(axis=1)
        count_pivot.loc['Total'] = count_pivot.sum(numeric_only=True)
        return sum_pivot, count_pivot # Returned raw, rounding happens in Excel
 
    def create_average_pivot(sum_pivot, count_pivot):
        if sum_pivot.empty or count_pivot.empty: return pd.DataFrame()
        return sum_pivot.div(count_pivot.replace(0, pd.NA)).fillna(0)
 
    def calculate_mdd(data, total_capital, lot_size):
        if data.empty or 'Profit' not in data.columns: return pd.DataFrame()
        data = data.sort_values(by='Entry_Date').copy()
        data['ROI'] = (data['Profit'] * lot_size) / total_capital
        data['CUMROI'] = data['ROI'].cumsum()
        data['ROI_DD'] = data['CUMROI'] - data['CUMROI'].cummax()
       
        dd_pivot = pd.pivot_table(data, values='ROI_DD', index='Month', columns='Year', aggfunc='min')
        dd_pivot = dd_pivot.reindex(month_order).fillna(0)
        dd_pivot['Total'] = dd_pivot.min(axis=1)
        dd_pivot.loc['Total'] = dd_pivot.min(numeric_only=True)
        return dd_pivot
 
    def create_summary_pivot(data, value_col, index_col, index_order):
        if data.empty or value_col not in data.columns: return pd.DataFrame()
        pivot = pd.pivot_table(data, values=value_col, index=index_col, columns='Year', aggfunc='sum')
        pivot = pivot.reindex(index_order).fillna(0)
        pivot['Grand Total'] = pivot.sum(axis=1)
        pivot.loc['Grand Total'] = pivot.sum(numeric_only=True)
        return pivot
 
    # -----------------------------------
    # Generate ALL pivots
    # -----------------------------------
    sum_pivot, count_pivot = create_base_pivot(df, 'Profit')
    avg_pivot = create_average_pivot(sum_pivot, count_pivot)
    reduced_20_pivot = (sum_pivot * 0.8)
    roi_pivot = ((reduced_20_pivot * lot_size) / total_capital)
    mdd_df = calculate_mdd(df, total_capital, lot_size)
   
    sum_ce, count_ce = create_base_pivot(df, 'CE_PL')
    avg_ce = create_average_pivot(sum_ce, count_ce)
    reduced_20_ce = (sum_ce * 0.8)
    roi_ce = ((reduced_20_ce * lot_size) / total_capital)
   
    sum_pe, count_pe = create_base_pivot(df, 'PE_PL')
    avg_pe = create_average_pivot(sum_pe, count_pe)
    reduced_20_pe = (sum_pe * 0.8)
    roi_pe = ((reduced_20_pe * lot_size) / total_capital)
 
    # Weekly/Daily Summary Pivots
    weekly_profit_pivot = create_summary_pivot(df, 'Profit', 'Week_of_Month', week_order)
    daily_profit_pivot = create_summary_pivot(df, 'Profit', 'Day_Name', day_order)
    weekly_ce_pivot = create_summary_pivot(df, 'CE_PL', 'Week_of_Month', week_order)
    daily_ce_pivot = create_summary_pivot(df, 'CE_PL', 'Day_Name', day_order)
    weekly_pe_pivot = create_summary_pivot(df, 'PE_PL', 'Week_of_Month', week_order)
    daily_pe_pivot = create_summary_pivot(df, 'PE_PL', 'Day_Name', day_order)
 
    # -----------------------------------
    # Output file setup
    # -----------------------------------
    # output_folder = folder_path
    # os.makedirs(output_folder, exist_ok=True)
    # output_file = os.path.join(output_folder, file_name)
 
    with pd.ExcelWriter(output_file, engine='xlsxwriter') as writer:
        workbook = writer.book
        sheet_name = 'COMBINED_ANALYSIS'
        worksheet = workbook.add_worksheet(sheet_name)
 
        # --- Define Formats ---
       
        # 1. Base number formats (used if conditional formatting doesn't trigger, e.g. 0 values)
        base_2dec_fmt = workbook.add_format({'num_format': '#,##0.00'})
        base_int_fmt = workbook.add_format({'num_format': '0'})
       
        # 2. Conditional Formats for VALUES (2 decimals)
        green_format_2dec = workbook.add_format({'num_format': '#,##0.00', 'bg_color': '#C6EFCE', 'font_color': '#006100'})
        red_format_2dec = workbook.add_format({'num_format': '#,##0.00', 'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
 
        # 3. Conditional Formats for COUNTS (Integers)
        green_format_int = workbook.add_format({'num_format': '0', 'bg_color': '#C6EFCE', 'font_color': '#006100'})
        red_format_int = workbook.add_format({'num_format': '0', 'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
 
        # 4. Percent Formats
        percent_format_green = workbook.add_format({'num_format': '0.00%', 'bg_color': '#C6EFCE', 'font_color': '#006100'})
        percent_format_red = workbook.add_format({'num_format': '0.00%', 'bg_color': '#FFC7CE', 'font_color': '#9C0006'})
       
        # 5. MDD Format
        mdd_percent_format = workbook.add_format({'num_format': '0.00%'})
 
        section_header_format = workbook.add_format({'bold': True, 'font_size': 16, 'bg_color': '#DDEBF7', 'border': 1, 'align': 'center', 'valign': 'vcenter'})
 
        # ---------------------------------------------------------
        # WRITE PIVOT FUNCTION
        # ---------------------------------------------------------
        def write_pivot(pivot, title, start_row, start_col, is_percent=False, color_scale=False, custom_format=None, is_count=False):
            if pivot.empty:
                return 0
 
            # Write Dataframe
            pivot_copy = pivot.copy()
            pivot_copy.index.name = title
            pivot_copy.to_excel(writer, sheet_name=sheet_name, startrow=start_row, startcol=start_col)
 
            rows, cols = pivot_copy.shape
            data_start_row, data_end_row = start_row + 1, start_row + rows
            data_start_col, data_end_col = start_col + 1, start_col + cols
 
            # Apply Base Formatting (Ensures 0.00 or 0 for all cells)
            # We iterate to apply the base format to every cell in the data range
            base_fmt = base_int_fmt if is_count else base_2dec_fmt
           
            # If a custom format (like %) is provided, use that instead of base logic
            final_base_fmt = custom_format if custom_format else base_fmt
 
            for r in range(rows):
                for c in range(cols):
                    val = pivot_copy.iloc[r, c]
                    # If value is NA/NaN, write empty, else write value with format
                    if pd.isna(val):
                        worksheet.write_blank(data_start_row + r, data_start_col + c, None)
                    else:
                        worksheet.write(data_start_row + r, data_start_col + c, val, final_base_fmt)
 
            # Apply Conditional Formatting
            if color_scale:
                worksheet.conditional_format(
                    data_start_row, data_start_col, data_end_row, data_end_col,
                    {'type': '3_color_scale',
                    'min_color': "#F8696B", 'mid_color': "#FFEB84", 'max_color': "#63BE7B"}
                )
            elif is_percent:
                worksheet.conditional_format(
                    data_start_row, data_start_col, data_end_row, data_end_col,
                    {'type': 'cell', 'criteria': '>', 'value': 0, 'format': percent_format_green}
                )
                worksheet.conditional_format(
                    data_start_row, data_start_col, data_end_row, data_end_col,
                    {'type': 'cell', 'criteria': '<', 'value': 0, 'format': percent_format_red}
                )
            else:
                # Select Green/Red formats based on is_count
                g_fmt = green_format_int if is_count else green_format_2dec
                r_fmt = red_format_int if is_count else red_format_2dec
               
                worksheet.conditional_format(
                    data_start_row, data_start_col, data_end_row, data_end_col,
                    {'type': 'cell', 'criteria': '>', 'value': 0, 'format': g_fmt}
                )
                worksheet.conditional_format(
                    data_start_row, data_start_col, data_end_row, data_end_col,
                    {'type': 'cell', 'criteria': '<', 'value': 0, 'format': r_fmt}
                )
 
            return rows + 1
 
        # --- DYNAMIC LAYOUT SETTINGS ---
        main_row_offset = 0
        COL_GAP = 2
        SECTION_GAP = 3
 
        # ==================================================================
        # SECTION 1: DETAILED MONTHLY ANALYSIS
        # ==================================================================
        worksheet.merge_range(main_row_offset, 0, main_row_offset + 1, 20, 'DETAILED MONTHLY ANALYSIS', section_header_format)
        main_row_offset += 2
 
        # --- TOTAL (MONTHLY) ---
        h1 = write_pivot(sum_pivot, "Total Sum of Points", main_row_offset, 0, is_count=False)
        col_offset = 0 if sum_pivot.empty else sum_pivot.shape[1] + COL_GAP
        h2 = write_pivot(avg_pivot, "Total Average of Points", main_row_offset, col_offset, is_count=False)
        main_row_offset += max(h1, h2) + 2
 
        # NOTE: is_count=True here
        h3 = write_pivot(count_pivot, "Total Count of Trades", main_row_offset, 0, is_count=True)
        col_offset = 0 if count_pivot.empty else count_pivot.shape[1] + COL_GAP
        h4 = write_pivot(reduced_20_pivot, "Total Reduced 20%", main_row_offset, col_offset, is_count=False)
        main_row_offset += max(h3, h4) + 2
 
        h5 = write_pivot(mdd_df, "Maximum Drawdown %", main_row_offset, 0, color_scale=True, custom_format=mdd_percent_format)
        col_offset = 0 if mdd_df.empty else mdd_df.shape[1] + COL_GAP
        h6 = write_pivot(roi_pivot, "Total ROI Pivot (%)", main_row_offset, col_offset, is_percent=True)
        main_row_offset += max(h5, h6) + SECTION_GAP
 
        # --- CE (MONTHLY) ---
        h1 = write_pivot(sum_ce, "CE Sum of Points", main_row_offset, 0, is_count=False)
        col_offset = 0 if sum_ce.empty else sum_ce.shape[1] + COL_GAP
        h2 = write_pivot(avg_ce, "CE Average of Points", main_row_offset, col_offset, is_count=False)
        main_row_offset += max(h1, h2) + 2
 
        # NOTE: is_count=True here
        # h3 = write_pivot(count_ce, "CE Count of Trades", main_row_offset, 0, is_count=True)
        # col_offset = 0 if count_ce.empty else count_ce.shape[1] + COL_GAP
        # h4 = write_pivot(reduced_20_ce, "CE Reduced 20%", main_row_offset, col_offset, is_count=False)
        # h5 = write_pivot(roi_ce, "CE ROI Pivot (%)", main_row_offset + max(h3, h4) + 1, col_offset, is_percent=True)
        # main_row_offset += max(h3, h4) + h5 + SECTION_GAP
 
        # --- PE (MONTHLY) ---
        h1 = write_pivot(sum_pe, "PE Sum of Points", main_row_offset, 0, is_count=False)
        col_offset = 0 if sum_pe.empty else sum_pe.shape[1] + COL_GAP
        h2 = write_pivot(avg_pe, "PE Average of Points", main_row_offset, col_offset, is_count=False)
        main_row_offset += max(h1, h2) + 2
 
        # NOTE: is_count=True here
        # h3 = write_pivot(count_pe, "PE Count of Trades", main_row_offset, 0, is_count=True)
        # col_offset = 0 if count_pe.empty else count_pe.shape[1] + COL_GAP
        # h4 = write_pivot(reduced_20_pe, "PE Reduced 20%", main_row_offset, col_offset, is_count=False)
        # h5 = write_pivot(roi_pe, "PE ROI Pivot (%)", main_row_offset + max(h3, h4) + 1, col_offset, is_percent=True)
        # main_row_offset += max(h3, h4) + h5 + SECTION_GAP
 
        # ==================================================================
        # SECTION 2: WEEKLY/DAILY SUMMARY
        # ==================================================================
        worksheet.merge_range(main_row_offset, 0, main_row_offset + 1, 20, 'WEEKLY & DAILY SUMMARY', section_header_format)
        main_row_offset += 3
 
        # These are all profit/loss values, so is_count=False (default) -> 2 decimals
        h1 = write_pivot(weekly_profit_pivot, "TOTAL P/L BY WEEK OF MONTH", main_row_offset, 0)
        col_offset = 0 if weekly_profit_pivot.empty else weekly_profit_pivot.shape[1] + COL_GAP
        h2 = write_pivot(daily_profit_pivot, "TOTAL P/L BY DAY OF WEEK", main_row_offset, col_offset)
        main_row_offset += max(h1, h2) + 2
 
        h1 = write_pivot(weekly_ce_pivot, "CE P/L BY WEEK OF MONTH", main_row_offset, 0)
        col_offset = 0 if weekly_ce_pivot.empty else weekly_ce_pivot.shape[1] + COL_GAP
        h2 = write_pivot(daily_ce_pivot, "CE P/L BY DAY OF WEEK", main_row_offset, col_offset)
        main_row_offset += max(h1, h2) + 2
 
        h1 = write_pivot(weekly_pe_pivot, "PE P/L BY WEEK OF MONTH", main_row_offset, 0)
        col_offset = 0 if weekly_pe_pivot.empty else weekly_pe_pivot.shape[1] + COL_GAP
        h2 = write_pivot(daily_pe_pivot, "PE P/L BY DAY OF WEEK", main_row_offset, col_offset)
        main_row_offset += max(h1, h2) + 2
       
        worksheet.autofit()

    
    print(f"✅ All analyses successfully created: {output_file}")

# Save output file
base_dir_1 = os.path.expanduser(r"D:\All System Update\Amritansh\NIFTY_0.5_ITM_SELL_09_35\Pivot_CE_PE")
file_name_1 = f"NIFTY_0.5_ITM_SELL_09_35_NEXT.xlsx"
output_excel_path_1 = os.path.join(base_dir_1, file_name_1)

Pivot(tradesheet_copy, output_excel_path_1, 150000, 25, 1)


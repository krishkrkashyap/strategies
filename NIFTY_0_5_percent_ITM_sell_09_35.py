# -*- coding: utf-8 -*-
"""
Created on Mon Aug 18 10:53:48 2025

@author: Saurav.Senjaliya
"""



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
api_expiry = ApiCall(data_type='ExpiryDates')
y = api_expiry.get_data(symbol='NIFTY', segment='O')

result_df['Expiry_date'] = result_df['Datetime'].apply(lambda d: (
    y.loc[y['Date'].dt.date >= d.date()].sort_values(by=['Date']).reset_index(drop=True).iloc[1]['Date']
    if len(y.loc[y['Date'].dt.date >= d.date()].sort_values(by=['Date'])) > 1 and 
       y.loc[y['Date'].dt.date >= d.date()].sort_values(by=['Date']).reset_index(drop=True).iloc[0]['Date'].date() == d.date()
    else y.loc[y['Date'].dt.date >= d.date()].sort_values(by=['Date']).reset_index(drop=True).iloc[0]['Date']
))



    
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
tradesheet = pd.DataFrame(columns=['entrytime', 'entryprice', 'exittime', 'exitprice', 'expiry', 'strikeprice', 'CE/PE', '10%_range_value', 'SL', 'remark', 'reentry_ce_pe'])
skipped = pd.DataFrame(columns=['Reason', 'Datetime', 'Strikeprice', 'CE/PE', 'Ex. date','expiry'])

# Parameters
ticker = 'NIFTY'
freq = '1min'
downside_momentum = 0.1  # 10% downside
stop_loss = 0.2  # 20% upside




# Backtest for each row in result_df
for i, row in result_df.iterrows():
    datetime = row['Datetime']
    strike_price = row['Strikeprice']
    option_type = row['CE/PE']
    ex_date = row['Ex. date']
    expiry_date = row.get('Expiry_date', ex_date)  # Fallback to ex_date
    date = datetime  # Start of range: Datetime
    end = ex_date    # End of range: Ex. date



    try:
        option_data = datapreprae(ticker, datetime, date, end, ex_date, expiry_date, 
                                  strike_price, option_type, freq, skipped, 
                                  strike_price, option_type, ex_date)
    except Exception as e:
        skipped.loc[len(skipped)] = [f'Error: {str(e)}', datetime, strike_price, option_type, ex_date, expiry_date]
     
        continue

    if option_data.empty:
        skipped.loc[len(skipped)] = ['Data not found', datetime, strike_price, option_type, ex_date, expiry_date]
 
        continue

    # Ensure option_data is sorted and has unique timestamps
    option_data = option_data.sort_values('Datetime').drop_duplicates('Datetime')


    exact_time = datetime.replace(hour=9, minute=34, second=0, microsecond=0)
    exact_row = option_data[option_data['Datetime'] == exact_time]

    if exact_row.empty:
        skipped.loc[len(skipped)] = ['No exact option price at 09:34', datetime, strike_price, option_type, ex_date, expiry_date]

        continue

    option_close = exact_row['Close'].iloc[0]
    threshold = option_close * (1 - downside_momentum)


    # Trade state
    entry_made = False
    breakout_count = 0  # Tracks the number of re-entries (max 1)
    datetime_trade_count = 0  # Tracks initial entries on Datetime day
    entry_time = None
    entry_price = None
    sl_price = None
    exit_time = None
    exit_price = None
    remark = None
    reentry_ce_pe = None

    # Define the end of the initial entry window (15:29 on Datetime day)
    initial_entry_end = datetime.replace(hour=15, minute=29, second=0, microsecond=0)

    # Track the first candle on ex_date
    first_candle_ex_date = None
    if not option_data[option_data['Datetime'].dt.date == ex_date.date()].empty:
        first_candle_ex_date = option_data[option_data['Datetime'].dt.date == ex_date.date()]['Datetime'].min()

    for j, opt_row in option_data.iterrows():
        opt_time = opt_row['Datetime']
        opt_low = opt_row['Low']  # Use Low for entry/re-entry condition
        opt_high = opt_row['High']  # Use High for SL check (except first candle on ex_date)
        opt_close = opt_row['Close']  # Use Close for SL check on first candle of ex_date and updating exit price

        # Stop processing after expiry date
        if opt_time > ex_date:
            
            break

        # Helper flag: Is current time in the initial entry window (09:34–15:29 on Datetime day)?
        in_initial_window = (opt_time.date() == datetime.date() and 
                             pd.Timestamp('09:34:00').time() < opt_time.time() <= pd.Timestamp('15:29:00').time())

        # Helper flag: Is this the first candle on ex_date?
        is_first_candle_ex_date = (first_candle_ex_date is not None and opt_time == first_candle_ex_date)

        # Initial entry: Allowed only in the initial entry window, no entry made, no re-entries yet, Low price < threshold
        if not entry_made and breakout_count == 0 and opt_low < threshold and in_initial_window and datetime_trade_count == 0:
            entry_made = True
            entry_time = opt_time
            entry_price = threshold  # Entry price set to 10%_range_value (threshold)
            sl_price = entry_price * 1.20  # SL set to 10% above entry price
            exit_time = ex_date
            exit_price = opt_close  # Initialize with Close price
            remark = 'Entered'
            reentry_ce_pe = None
            datetime_trade_count += 1  # Increment trade count on Datetime day
            
            continue
        elif in_initial_window and datetime_trade_count > 0 and opt_low < threshold:
            print(f"Row {i}: Initial entry blocked at {opt_time}, price={opt_low}, threshold={threshold}, breakout_count={breakout_count}, datetime_trade_count={datetime_trade_count} (initial entry already made)")

        # Check stop-loss hit
        if entry_made:
            if is_first_candle_ex_date and opt_close >= sl_price:
                # SL hit on first candle of ex_date based on Close
                exit_time = opt_time
                exit_price = opt_close  # Exit at Close price
                tradesheet.loc[len(tradesheet)] = [
                    entry_time, entry_price, exit_time, exit_price, ex_date,
                    strike_price, option_type, threshold, sl_price, 'SL Hit on Close (First Candle)', reentry_ce_pe
                ]
                entry_made = False
                
                continue
            elif not is_first_candle_ex_date and opt_high >= sl_price:
                # SL hit on other candles based on High
                exit_time = opt_time
                exit_price = sl_price  # Exit at SL price
                tradesheet.loc[len(tradesheet)] = [
                    entry_time, entry_price, exit_time, exit_price, ex_date,
                    strike_price, option_type, threshold, sl_price, 'SL Hit', reentry_ce_pe
                ]
                entry_made = False
                
                continue

        # Re-entry logic: Allowed only once (breakout_count < 1), after SL hit, if Low price < threshold, and exactly one trade on Datetime day
        if not entry_made and breakout_count < 1 and opt_low < threshold and datetime_trade_count == 1:
            
            entry_made = True
            entry_time = opt_time
            entry_price = threshold  # Re-entry price set to 10%_range_value (threshold)
            sl_price = entry_price * 1.20  # SL set to 10% above entry price
            exit_time = ex_date
            exit_price = opt_close  # Initialize with Close price
            remark = 'Re-entered'
            reentry_ce_pe = option_type
            breakout_count += 1  # Increment to prevent further re-entries
            
            continue
        elif not entry_made and breakout_count >= 1 and opt_low < threshold and datetime_trade_count == 1:
            print(f"Row {i}: Re-entry blocked at {opt_time}, price={opt_low}, threshold={threshold}, breakout_count={breakout_count}, datetime_trade_count={datetime_trade_count} (max re-entries reached)")

        # If trade still open, update exit price to latest Close
        if entry_made:
            exit_price = opt_close
            

    # Finalize open trade at expiry
    if entry_made:
        # Check SL on first candle of ex_date for open trades
        if first_candle_ex_date is not None and exit_time == ex_date:
            first_candle_row = option_data[option_data['Datetime'] == first_candle_ex_date]
            if not first_candle_row.empty and first_candle_row['Close'].iloc[0] >= sl_price:
                exit_time = first_candle_ex_date
                exit_price = first_candle_row['Close'].iloc[0]
                remark = 'SL Hit on Close (First Candle)'
            else:
                remark = remark if remark else 'Expired'
        else:
            remark = remark if remark else 'Expired'

        tradesheet.loc[len(tradesheet)] = [
            entry_time, entry_price, exit_time, exit_price, ex_date,expiry_date,
            strike_price, option_type, threshold, sl_price, remark, reentry_ce_pe
        ]
        

option_data = option_data.drop(columns=['time_diff'], errors='ignore')


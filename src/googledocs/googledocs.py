import gspread
import time
from ..api.steam.enums import AppIds
from google.auth.exceptions import RefreshError
from gspread.cell import Cell
from gspread.utils import ValueInputOption


# credentials are located at ~/.config/gspread/
# GC = gspread.oauth()
GC = gspread.service_account()

spreadsheets = {}

def open_spreadsheet(sh_name: str):
    open_count = 0 
    # if spreadsheets.get(sh_name) is not None:
    #     return spreadsheets[sh_name]

    while open_count <= 5:
        try:
            open_count += 1
            sh = GC.open(sh_name)
            spreadsheets[sh_name] = sh
            return sh
        except Exception as e:
            print(e)
            if 'invalid_grant' in str(e):
                raise Exception('Refresh the token for google spreadsheets')
            print('Error happened while opening a spreadsheet. Trying to open again...')
            time.sleep(10)


def update_trading_item(hash_name: str, app_id: AppIds, buy_price: str, buy_place_url: str,
                        sell_price: str, sell_place_url: str, tracking_id: str = '',
                        account_name: str = ''):
    """
    Update or add a new trading item
    """
    sh = open_spreadsheet('steam investment')
    if sh is None:
        return 

    # sometimes an error appears during an opening of a worksheet 
    while True:
        try:
            wh = sh.worksheet('trading')
            break
        except Exception as e:
            print('error while getting a worksheet, trying again')
            time.sleep(3)

    values = list(map(lambda entry: entry[0], wh.get_values('A1:A999')))
    # if a hash name wasn't found, add the item to the end of the table
    row_number = len(values) + 1
    for index, value in enumerate(values):
        if value == hash_name:
            row_number = index + 1
            break

    hash_name_cell = Cell(row_number, 1, hash_name)
    app_id_cell = Cell(row_number, 3, app_id.name.lower())
    account_cell = Cell(row_number, 4, account_name)
    buy_price_cell = Cell(row_number, 5, buy_price)
    buy_place_url_cell = Cell(row_number, 7, buy_place_url)
    sell_price_cell = Cell(row_number, 8, sell_price)
    sell_place_url_cell = Cell(row_number, 10, sell_place_url)
    tracking_id_cell = Cell(row_number, 13, tracking_id)
    cells_list = [hash_name_cell, account_cell, app_id_cell, buy_price_cell, buy_place_url_cell, 
                  sell_price_cell, sell_place_url_cell, tracking_id_cell]
    wh.update_cells(cells_list, ValueInputOption.user_entered)
    

def get_trading_items(tracking_id: str = ''):
    """
    Get all items bought for trading and their information

    Params:
        `tracking_id (str)`: if this id is given, get only items with this tracking_id

    Returns:
        items (dict): dictionary with hash names as keys and an item's information as a value
    """
    global GC


    sh = open_spreadsheet('steam investment')
    if sh is None:
        return 

    # sometimes an error appears during an opening of a worksheet 
    while True:
        try:
            wh = sh.worksheet('trading')
            wh_items = wh.get(f'A2:M999')
            break
        except Exception as e:
            print('error while getting a worksheet, trying again')
            time.sleep(3)


    items = {}
    for row in wh_items:
        if len(row) == 0:
            continue

        hash_name = row[0]
        
        quantity = row[1]
        
        platform = row[2]

        account = row[3]
        
        buy_price = row[4].replace(',', '').split()[0]
        buy_price = int(float(buy_price) * 100)
        # buy_price_currency = row[4].split()[1]
        buy_place = row[6]
        
        sell_price = row[7].replace(',', '').split()[0]
        sell_price = int(float(sell_price) * 100)
        # sell_price_currency = row[7].split()[1]
        sell_place = row[9]

        item_tracking_id = row[12] if len(row) >= 13 else None

        if hash_name == '':
            continue

        if tracking_id != '' and item_tracking_id != tracking_id:
            continue

        if hash_name not in items:
            items[hash_name] = {
                'hash_name': hash_name,
                'quantity': quantity,
                'platform': platform,
                'account': account,
                'buy_price': buy_price,
                # 'buy_price_currency': buy_price_currency,
                'buy_place': buy_place,
                'sell_price': sell_price,
                # 'sell_price_currency': sell_price_currency,
                'sell_place': sell_place,
                'tracking_id': item_tracking_id,
            }
        else:
            print(f'Duplicate in worksheet: {hash_name}')
    return items


def add_trading_item(hash_name: str, buy_price: str, sell_price: str, 
                     sell_price_with_fees: str,
                     quantity: int, platform: str, 
                     buy_service_name: str, buy_service_url: str, 
                     sell_service_name: str, sell_service_url: str):
    """
    Add an item bought for trading to the sheet
    """
    global GC

    sh = open_spreadsheet('steam investment')
    if sh is None:
        return 
    wh = sh.worksheet('donate trading')


    values = wh.get_values('A1:A999')
    last_row_count = len(values)
    row_count = last_row_count + 1

    hash_name_cell = Cell(row_count, 1, hash_name)
    quantity_cell = Cell(row_count, 2, quantity)
    platform_cell = Cell(row_count, 3, platform)
    buy_price_cell = Cell(row_count, 4, buy_price)
    
    overall_price = f'=D{row_count}*B{row_count}'
    overall_price_cell = Cell(row_count, 5, overall_price)

    buy_service_hyperlink = f'=HYPERLINK("{buy_service_url}", "{buy_service_name}")'
    buy_link_cell = Cell(row_count, 6, buy_service_hyperlink)

    sell_price_cell = Cell(row_count, 7, sell_price)
    sell_price_with_fees_cell = Cell(row_count, 8, sell_price_with_fees)

    sell_service_hyperlink = f'=HYPERLINK("{sell_service_url}", "{sell_service_name}")'
    sell_serivce_link_cell = Cell(row_count, 9, sell_service_hyperlink)

    roi = f'=DIVIDE(H{row_count} - D{row_count} * N10, D{row_count} * N10)'
    roi_cell = Cell(row_count, 10, roi)
    
    profit = f'=(H{row_count} - D{row_count} * N10) * B{row_count}'
    profit_cell = Cell(row_count, 11, profit)

    cells_list = [
        hash_name_cell, quantity_cell, platform_cell, buy_price_cell, overall_price_cell,
        buy_link_cell, sell_price_cell, sell_price_with_fees_cell, sell_serivce_link_cell,
        roi_cell, profit_cell
    ]

    # wh.update(f'A{row_count}:K{row_count}', [[hash_name, quantity, platform, buy_price, overall_price,
                                    #    buy_service_hyperlink, sell_price, sell_price_with_fees,
                                    #    sell_service_hyperlink, roi, profit]])
    
    wh.update_cells(cells_list, ValueInputOption.user_entered) # 0 0 0


def get_in_game_items(worksheet_name: str) -> list:
    sh = open_spreadsheet('steam investment')
    wh = sh.worksheet(worksheet_name)
    
    items = []
    wh_items = wh.get(f'A2:K999')
    for row in wh_items:
        hash_name = row[0]
        if hash_name == '':
            continue
        item_id = int(row[1])
        in_game_price = int(row[3]) * 100
        steam_monthly_sale_volume = int(row[7])
        steam_monthly_avg_price = float(row[9])
        steam_roi = float(row[10])
        items.append({
            'hash_name': hash_name,
            'item_id': item_id,
            'price': in_game_price,
            'steam_monthly_sale_volume': steam_monthly_sale_volume,
            'steam_monthly_avg_price': steam_monthly_avg_price,
            'steam_roi': steam_roi,
        })
    return items

def update_in_game_item_sale_volume(worksheet_name: str, row: int, sale_volume: int):
    sh = open_spreadsheet('steam investment')
    if sh is None:
        return
    wh = sh.worksheet(worksheet_name)

    wh.update(f'H{row}', sale_volume)

def update_in_game_item_avg_price(worksheet_name: str, row: int, avg_price: int):
    sh = open_spreadsheet('steam investment')
    if sh is None:
        return
    wh = sh.worksheet(worksheet_name)

    wh.update(f'I{row}', avg_price)

def add_in_game_item(worksheet_name: str, app_id: int, hash_name: str, item_id: int, price: int, currency: str,
                     steam_url: str, tm_url: str, tm_montly_sale_volume: int = 0):
    sh = open_spreadsheet('steam investment')
    if sh is None:
        return

    wh = sh.worksheet(worksheet_name)

    values = wh.get_values('A1:A999')
    last_row_count = len(values)
    row_count = last_row_count + 1
    
    hash_name_cell = Cell(row_count, 1, hash_name)
    item_id_cell = Cell(row_count, 2, item_id)
    price_cell = Cell(row_count, 3, f'{price} {currency}')
    raw_price_cell = Cell(row_count, 4, f'{price}')

    steam_url_hyperlink = f'=HYPERLINK("{steam_url}", "steam")'
    steam_url_cell = Cell(row_count, 5, steam_url_hyperlink)

    tm_url_hyperlink = f'=HYPERLINK("{tm_url}", "tm market")'
    tm_url_cell = Cell(row_count, 6, tm_url_hyperlink)

    buy_url = f'https://store.steampowered.com/buyitem/{app_id}/{item_id}/1'
    buy_url_hyperlink = f'=HYPERLINK("{buy_url}", "buy")'
    buy_url_cell = Cell(row_count, 7, buy_url_hyperlink)

    tm_montly_sale_volume_cell = Cell(row_count, 8, tm_montly_sale_volume)

    cells_list = [hash_name_cell, item_id_cell, price_cell, raw_price_cell, steam_url_cell, tm_url_cell,
                  buy_url_cell, tm_montly_sale_volume_cell]

    wh.update_cells(cells_list, ValueInputOption.user_entered) 

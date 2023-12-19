import gspread
from gspread.cell import Cell
from gspread.utils import ValueInputOption


# credentials in ~/.config/gspread/
GC = gspread.oauth()


def get_buy_prices_trading():
    """
    Get buy prices (in kopecks) for skins that I sell on tm market

    Returns:
        buy_prices (dict): dictionary with market_hash_names as keys
    """
    global GC

    sh = GC.open('steam investment')
    wh = sh.worksheet('trading')

    wh_items = wh.get(f'A2:D100')

    buy_prices = {}
    for row in wh_items:
        if row[0] == '':
            continue
        
        if not buy_prices.get(row[0]):
            buy_price = row[3].split()[0]
            buy_price = int(float(buy_price) * 100)
            buy_prices[row[0]] = buy_price
        else:
            print(f'Duplicate in worksheet: {row[0]}')

    return buy_prices

def get_sell_prices_trading():
    """
    Get minimum sell price of items that I use for trading

    Returns:
        sell_prices (dict): dict with market hash names as keys
    """
    global GC

    sh = GC.open('steam investment')
    wh = sh.worksheet('trading')

    wh_items = wh.get(f'A2:G100')

    sell_prices = {}
    for row in wh_items:
        if row[0] == '':
            continue

        if not sell_prices.get(row[0]):
            sell_price = row[6].split()[0]
            sell_price = int(float(sell_price) * 100)
            sell_prices[row[0]] = {
                'price': sell_price,
                'platform': row[2],
            }
        else:
            print(f'Duplicate in worksheet: {row[0]}')

    return sell_prices

def add_trading_item(hash_name: str, buy_price: str, sell_price: str, 
                     sell_price_with_fees: str,
                     quantity: int, platform: str, 
                     buy_service_name: str, buy_service_url: str, 
                     sell_service_name: str, sell_service_url: str):
    """
    Add an item bought for trading to the sheet
    """
    global GC

    sh = GC.open('steam investment')
    wh = sh.worksheet('donate trading')


    values = wh.get_values('A1:A100')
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
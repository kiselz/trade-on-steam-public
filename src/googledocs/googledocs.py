import gspread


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
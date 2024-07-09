"""
Solve the backpack task with dynamic programming 
(see here: https://neerc.ifmo.ru/wiki/index.php?title=%D0%97%D0%B0%D0%B4%D0%B0%D1%87%D0%B0_%D0%BE_%D1%80%D1%8E%D0%BA%D0%B7%D0%B0%D0%BA%D0%B5)
"""

def make_table(item_prices: list, item_worthness: list, item_ammount: list, available_money: int):
    """
    Generate a table using dynamic programming

    Params:
        items_prices (list): prices of every item
        item_worthness (list): worthness of every item
        item_ammount (list): amount of every item
        available_money (int): available money for buying (cents)

    Returns:
        table (list[list]): table where table[i][j] = max worthness of backpack with size j using only first i items
    """

    items_count = len(item_prices)
    table = [[0] * (available_money+1) for _ in range(items_count+1)]

    for i in range(1, items_count+1):
        for j in range(1, available_money+1):
            table[i][j] = table[i-1][j]
            
            # choose how much of the item to take
            for k in range(1, item_ammount[i-1]+1):
                old_price = j - item_prices[i-1] * k
                if old_price < 0:
                    break
                table[i][j] = max(table[i][j], 
                                  table[i-1][old_price] + k * item_worthness[i-1])
    return table

def get_items(item_prices: list, item_worthness: list, item_ammount: list, available_money: int):
    """
    Get bought items

    Params:
        items_prices (list): prices of every item
        item_worthness (list): worthness of every item
        item_ammount (list): ammount of every item
        available_money (int): available money for buying

    Returns:
        bought_items (list[tuple]): index and ammount of bought items 
    """

    items_count = len(item_prices)
    table = make_table(item_prices, item_worthness, item_ammount, available_money)
    bought_items = []

    i, j = items_count, available_money
    while i != 0 and j != 0:
        current_worthness = table[i][j]
        if current_worthness == table[i-1][j]:
            bought_items.append((i-1, 0))
            i -= 1
        else:
            for k in range(1, item_ammount[i-1]+1):
                previous_price = j - item_prices[i-1] * k
                previous_worthness = table[i-1][previous_price]
                if current_worthness == previous_worthness + k * item_worthness[i-1]:
                    bought_items.append((i-1, k))
                    i -= 1
                    j = previous_price
                    break

    # filter to return only items which should be bought 
    bought_items = list(filter(lambda entry: entry[1] > 0, bought_items))
    return bought_items

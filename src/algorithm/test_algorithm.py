from . import algorithm

balance = 681
item_prices = [11, 12]
item_ammount = [16, 3537]
item_worthness = [10, 10]

table = algorithm.make_table(item_prices, item_worthness, item_ammount, balance)
print(table)
bought_items = algorithm.get_items(table, balance, item_prices, item_worthness, item_ammount)

print(bought_items)
print(f'Expected profit: {table[2][balance]}')
money_spent = 0
for item in bought_items:
    money_spent += item_prices[item[0]] * item[1]
print(f'Money spent: {money_spent}')
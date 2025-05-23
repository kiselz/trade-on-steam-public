Steps for finding good items on lis skins for selling them on tm market

The idea is actually the same as with steam-tm_market - find such items that will soon have a price peak on tm market. For such items I check the price on lis-skins: if a discount relative to a steam price is equal or greater than 30%, the program should buy such item. That's it

Steps:
1. uv run -m 'src.api.steam.scripts.refresh_db' - refresh steam db for the 3rd step
2. uv run -m 'src.api.tm_market.scripts.refresh_db' - refresh tm db for the 3rd step
3. uv run -m 'src.api.steam.scripts.find_good_items' - finds items that soon will have a price peak on tm market and saves them under the path 'src/api/steam/info/falling_items.json'
4. uv run -m 'src.api.lis_skins.scripts.auto_buying_for_tm' - iteratve over items obtained from 3rd step and check a discount relative to the steam price: if it's greater or equal than 30%, buy such item
5. REPEAT UNTIL DEATH

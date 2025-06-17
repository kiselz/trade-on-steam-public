WELCOME_NEW_USER = """
Welcome to Steam Trade Bot!

Available commands:
/refresh_steam_db - Refresh Steam database
/find_steam_low_valued_skins - Find Steam Low Valued Skins
/find_steam_good_items - Find Steam Good Items
/auto_buy_lis_skins_tm - Buy Skins On Lis-Skins To Sell Them On TM
/restart_tm_auto_selling - Restart Tm Market Auto Selling Script
/restart_tm_auto_selling - Restart Tm Market Auto Selling Script
/supplies_overview - Get overview of supplies
"""

WELCOME = """
Welcome back to Steam Trade Bot!

Available commands:
/refresh_steam_db - Refresh Steam Database
/find_steam_low_valued_skins - Find Steam Low Valued Skins
/find_steam_good_items - Find Steam Good Items
/auto_buy_lis_skins_tm - Buy Skins On Lis-Skins To Sell Them On TM
/restart_tm_auto_selling - Restart Tm Market Auto Selling Script
/supplies_overview - Get overview of supplies
"""

UNAUTHORIZED_ACCESS = """
Unauthorized access.
"""

GOOD_STEAM_SKIN_INFO = """
This Item Is Good One `{market_hash_name}`

Steam Last Week Avg Price: {steam_market_last_week_avg_price} 1/100₽
Steam Last Month Avg Price: {steam_market_last_month_avg_price} 1/100₽

Tm Market Supply 24h: {tm_market_supply_24h}
Tm Market Supply 72h: {tm_market_supply_72h}
Tm Market Supply 7d: {tm_market_supply_7d}

Steam Url: {steam_market_url}
Tm Market Url: {tm_market_url}
"""

BOUGHT_LIS_SKIN_INFO = """
Bought `{hash_name}`

Avg Buy Price: {avg_buy_price}
Tm Target Sell Price: {tm_sell_target_price}

Steam Url: {steam_url}
Tm Market Url: {tm_url}
Lis-Skins Url: {lis_skins_url}
"""

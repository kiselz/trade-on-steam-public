from ..info_handler.info_handler import set_tm_market_info
from ..info_handler.info_handler import filter_items_info
from ..info_handler.info_handler import choose_skins_for_buying
from ..info_handler.info_handler import calculate_overall_info
from ..info_handler.info_handler import get_items_from_steam_to_tm_market
from ..info_handler.info_handler import get_items_from_tm_to_steam
from ..utils import open_json, save_json, get_last_modification_date
from datetime import datetime
import os


def buy_list_gamerpay_to_tm(balance: int, game: str):
    """
    Get list of skins to buy on gamerpay to sale on tm    
    """
    items_info = open_json('api/gamerpay/items_info.json')
    last_modif_date = get_last_modification_date('src/api/gamerpay/items_info.json')

    print(f'Last update of items_info: {last_modif_date}')
    set_tm_market_info(items_info, game, 'gamerpay_to_tm.json')

    gamerpay_to_tm = open_json('info_handler/gamerpay_to_tm.json')
    filter_items_info(gamerpay_to_tm, False, 50, 999, 1, 10000, 'filtered_gamerpay_to_tm.json')

    filtered_gamerpay_to_tm = open_json('info_handler/filtered_gamerpay_to_tm.json')
    choose_skins_for_buying(balance, 'filtered_gamerpay_to_tm.json', [])
    calculate_overall_info()

def buy_list_steam_to_tm(balance: int, game: str):
    """
    Get list of skins to buy on steam to sale on tm
    """
    # collect info from both steam and tm market
    start_time = datetime.now()
    
    # get_items_from_steam_to_tm_market(game)

    end_time = datetime.now()
    work_time_seconds = (end_time - start_time).total_seconds()
    work_time_hours = int(work_time_seconds / 3600) 
    work_time_minutes = int((work_time_seconds % 3600) / 60)
    work_time_seconds =  (work_time_seconds % 3600) % 60
    print(f'Method worked for {work_time_hours} hours {work_time_minutes} mins and {work_time_seconds} seconds')


    # steam_to_tm = open_json(f'info_handler/{game}_steam_to_tm.json')
    # filter_items_info(steam_to_tm,
    #                   False, 0, 999, 500, 100000, f'filtered_{game}_steam_to_tm.json', 10)
    
    filtered_gamerpay_to_tm = open_json(f'info_handler/filtered_{game}_steam_to_tm.json')
    choose_skins_for_buying(balance, f'filtered_{game}_steam_to_tm.json', 
                            [
                                # "MP9 | Slide (Well-Worn)",
                                # "PP-Bizon | Urban Dashed (Well-Worn)",
                                "R8 Revolver | Bone Mask (Factory New)",
                                "Souvenir Five-SeveN | Withered Vine (Field-Tested)",
                                "P250 | Valence (Field-Tested)",
                                "M4A4 | Poly Mag (Well-Worn)",
                                "Sealed Graffiti | 1G (Dust Brown)",
                                "Tec-9 | Ice Cap (Field-Tested)",
                                "CZ75-Auto | Imprint (Battle-Scarred)",
                                "R8 Revolver | Crimson Web (Field-Tested)",
                            ])
    calculate_overall_info()

def buy_list_tm_to_steam(balance: int, game: str):
    """
    Get list of skins to buy on steam to sale on tm
    """
    # get_items_from_tm_to_steam(game)

    steam_to_tm = open_json('info_handler/tm_to_steam.json')
    filter_items_info(steam_to_tm,
                      False, 30, 999, 1000, 100000, 'filtered_tm_to_steam.json')
    
    filtered_tm_to_steam = open_json('info_handler/filtered_tm_to_steam.json')
    choose_skins_for_buying(balance, 'filtered_tm_to_steam.json', [
        
    ])
    calculate_overall_info()
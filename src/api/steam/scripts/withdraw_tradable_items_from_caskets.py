"""
This script is used to withdraw tradable items from caskets.

It's better to run it every day at 7:10 am (UTC+0), 
because trade ban expires every day at 7:00 am UTC+0.
"""
from api.steam.csgo_inventory_manager import CsgoInventoryManager
from argparse import ArgumentParser


def withdraw_tradable_items_from_caskets(nickname: str):
    inventory_manager = CsgoInventoryManager(nickname)
    inventory_manager.withdraw_tradable_items_from_caskets()


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--nickname', default='chatthong', type=str)
    args = parser.parse_args()

    withdraw_tradable_items_from_caskets(args.nickname)

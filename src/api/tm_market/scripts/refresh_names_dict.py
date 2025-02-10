from ..tm_market_api import TmMarketApi


def refresh_names_dict():
    tm = TmMarketApi()
    tm.save_names_dict()
    print(f'done, saved nameid dictionary to api/tm_market/info/names.json')

if __name__ == '__main__':
    refresh_names_dict()

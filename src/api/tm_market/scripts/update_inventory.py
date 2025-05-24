from ..tm_market_api import TmMarketApi
from ...steam.enums import AppIds


def update_inventory(username: str, app_id: AppIds):
    tm = TmMarketApi(username)
    tm.update_inventory(app_id.name.lower())


if __name__ == '__main__':
    update_inventory('chatthong', AppIds.CSGO)

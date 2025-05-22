from ..lis_skins import Lis_Skins
from ...steam.enums import AppIds
from ....utils import save_json, open_json
import time


def save_market_export():
    lis_skins = Lis_Skins()
    lis_skins.save_market_export(AppIds.CSGO, 'unlocked')

if __name__ == "__main__":
    save_market_export()

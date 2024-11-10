from ..lis_skins import Lis_Skins
from ...steam.enums import AppIds
from ....utils import save_json, open_json
import time


def collect_info():
    lis_skins = Lis_Skins()
    lis_skins.get_market_export(AppIds.CSGO, 'unlocked')

if __name__ == "__main__":
    collect_info()

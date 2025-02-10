from enum import Enum


class Currency(Enum):
    """
    based on this: https://partner.steamgames.com/doc/store/pricing/currencies
    i will add more if it will be needed
    """
    USD = 1
    GBP = 2
    EUR = 3
    CHF = 4
    RUB = 5


class AppIds(Enum):
    """
    steam app ids
    """
    TF2 = 440
    DOTA2 = 570
    CSGO = 730
    RUST = 252490
    UNTURNED = 304930
    PUBG = 578080
    BLOCKPOST_LEGACY = 706990
    WARFRAME = 230410
    NARAKA_BLADEPOINT = 1203220
    KILLING_FLOOR2 = 232090


class ContextIds(Enum):
    """
    default context ids for each app id
    NOTE: game names should be the same as in the AppIds enum
    """
    TF2 = 2
    DOTA2 = 2
    CSGO = 2
    RUST = 2

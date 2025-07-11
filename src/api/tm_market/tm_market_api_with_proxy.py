from .tm_market_api import TmMarketApi
from ...mixins.proxy_request import ProxyRequestsMixin

class TmMarketApiWithProxy(ProxyRequestsMixin, TmMarketApi):
    pass

from .tm_market_api import TmMarketApi
from ...mixins.proxy_request import ProxyRequestMixin

class TmMarketApiWithProxy(ProxyRequestMixin, TmMarketApi):
    pass

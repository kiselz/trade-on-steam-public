from .csfloat import Csfloat
from ...mixins.proxy_request import ProxyRequestsMixin

class CsfloatProxyRequest(ProxyRequestsMixin, Csfloat):
    pass

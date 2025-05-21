from ..proxies_handler.proxies_handler import ProxiesHandler
from requests.exceptions import HTTPError
from typing import Literal
import time


SUPPORTED_REQUEST_LIBRARIES = Literal['requests', 'httpx', 'cloudscraper']


class ProxyRequestMixin:
    """
    Pass all requests through the proxy handled by the ProxiesHandler class
    The parent class should have the method `make_request()`.

    To add the functionality into a class, write the following (The order is important! The mixin should be at the first place):
    class TmMarketApiWithProxy(ProxyRequestMixin, TmMarketApi):
        pass
    """

    def __init__(self, request_library: SUPPORTED_REQUEST_LIBRARIES, *args, **kwargs):
        self.request_library = request_library
        self.proxy_handler = ProxiesHandler()
        super().__init__(*args, **kwargs)

    def get_proxy_dict(self, proxy: str) -> dict:
        proxy_dict = {}
        if self.request_library == 'requests' or self.request_library == 'cloudscraper':
            proxy_dict['proxies'] = {
                    'http': proxy,
                    'https': proxy.replace('http', 'https'),
            }
            proxy_dict['verify'] = False
        elif self.request_library == 'httpx':
            proxy_dict['proxies'] = proxy
            proxy_dict['verify'] = False
        else:
            raise Exception(f'Request library "{self.request_library}" is not supported by ProxyRequestMixin!')

        return proxy_dict


    def make_request(self, *args, **kwargs):
        proxy = self.proxy_handler.get_current_proxy()
        proxy_dict = self.get_proxy_dict(proxy)
        kwargs.update(proxy_dict)

        curr_count, try_count = 0, 3
        last_exception = None
        while curr_count < try_count:
            try:
                r = super().make_request(*args, **kwargs)
                return r
            except HTTPError as e:
                try_count += 1
                last_exception = e
                if e.response.status_code == 429:
                    print(f'[ProxyHandlerMixin] Too much requests to {kwargs["url"]}, switching proxy...')
                    proxy = self.proxy_handler.get_next_proxy()
                    proxy_dict = self.get_proxy_dict(proxy)
                    kwargs.update(proxy_dict)
                else:
                    time.sleep(3)

        # still no return? Raise the exception
        raise last_exception

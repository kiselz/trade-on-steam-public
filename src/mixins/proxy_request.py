from ..proxies_handler.proxies_handler import ProxiesHandler
from requests.exceptions import HTTPError
from httpx import HTTPStatusError, Client
from typing import Literal, get_args
import time


SUPPORTED_REQUEST_LIBRARIES = Literal['requests', 'cloudscraper', 'httpx']


class ProxyRequestsMixin:
    """
    Pass all requests through the proxy handled by the ProxiesHandler class
    The child class should have the method `make_request()`.

    To add the functionality into a class, write the following (The order is important! The mixin should be at the first place):
    class TmMarketApiWithProxy(ProxyRequestMixin, TmMarketApi):
        pass
    """

    def __init__(self, req_library: SUPPORTED_REQUEST_LIBRARIES, *args, **kwargs):
        assert req_library in get_args(SUPPORTED_REQUEST_LIBRARIES)

        self.proxy_handler = ProxiesHandler()
        self.req_library = req_library
        super().__init__(*args, **kwargs)

        if self.req_library == 'httpx':
            # make sure the child has this attribute. if it doesnt, this will throw exception
            self._client: Client
            self.req_exception = HTTPStatusError
        else:
            self.req_exception = HTTPError

    def get_proxy_dict(self, proxy_url: str) -> dict:
        """
        Get proxy dict to unpack into `.request` method (like that `requests.request(**proxy_dict)`)
        """
        proxy_dict = {}
        proxy_dict['proxies'] = {
            'http': proxy_url,
            'https': proxy_url.replace('http', 'https'),
        }
        proxy_dict['verify'] = False

        return proxy_dict

    def switch_to_next_proxy(self, *req_args, **req_kwargs):
        proxy_url = self.proxy_handler.get_next_proxy()
        if self.req_library != 'httpx':
            proxy_dict = self.get_proxy_dict(proxy_url)
            req_kwargs.update(proxy_dict)
        else:
            self._client = Client(proxy=proxy_url)
    
    def make_request(self, *args, **kwargs):
        curr_count, try_count = 0, 3
        last_exception = None
        while curr_count < try_count:
            try:
                r = super().make_request(*args, **kwargs)
                return r
            except self.req_exception as e:
                print(f'[ProxyHandlerMixin] catched exception: {e}')
                try_count += 1
                last_exception = e
                if e.response.status_code == 429: 
                    print(f'[ProxyHandlerMixin] Too much requests to {kwargs["url"]}, switching proxy...')
                    self.switch_to_next_proxy(*args, **kwargs)
                else:
                    time.sleep(3)

        # still no return? Raise the exception
        raise last_exception

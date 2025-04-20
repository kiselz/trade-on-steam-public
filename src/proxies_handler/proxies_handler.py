from itertools import cycle


PROXIES_FILEPATH = 'src/proxies_handler/working_proxies.txt'


class ProxiesHandler:
    def __init__(self):
        self._proxies = []

        with open(PROXIES_FILEPATH, 'r') as file:
            proxies = file.readlines()

        self.proxies_count = len(proxies)

        for proxy in proxies:
            proxy = proxy.strip()

            # if line is empty then don't use proxy (use local ip address instead)

            # for requests library
            # proxy_dict = {
            #         'https': proxy if proxy != '' else None,
            #         'http': proxy.replace('https', 'http') if proxy != '' else None
            # }

            # for httpx library
            proxy_dict = proxy
            self._proxies.append(proxy_dict)

        self._proxies_pool = cycle(self._proxies)
        self._current_proxy = None

    def get_current_proxy(self) -> str:
        if not self._current_proxy:
            self._current_proxy = next(self._proxies_pool)
        return self._current_proxy

    def get_next_proxy(self) -> str:
        self._current_proxy = next(self._proxies_pool)
        return self._current_proxy
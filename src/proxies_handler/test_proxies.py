import requests
import time

def test_proxy(proxy_url: str) -> bool:
    """
    Tests if a proxy is functioning by making a request through it.
    
    Args:
        proxy_url (str): The proxy URL in format 'http://username:password@host:port' or 'http://host:port'
        
    Returns:
        bool: True if the proxy is working, False otherwise
    """
    while True:
        try:
            # Test URL - using a reliable and fast endpoint
            test_url = "http://httpbin.org/ip"
            
            # Set up proxy configuration
            proxies = {
                "http": proxy_url,
                "https": proxy_url.replace('http', 'https')
            }
            
            # Make request with timeout to avoid hanging
            _ = requests.get(test_url, proxies=proxies, timeout=30)
            print(f'Proxy {proxy_url} is working')
            return True
        except Exception as e:
            print(f'Proxy {proxy_url} is not working. Error: {e}')
            if 'Cannot connect to proxy' in str(e):
                print(f'proxy is not running, waiting...')
                time.sleep(10)
                continue
            else:
                return False

if __name__ == '__main__':
    with open ('src/proxies_handler/proxies.txt', 'r') as file:
        proxies = file.readlines()

    proxies = [proxy.strip() for proxy in proxies]

    working_proxies = list(filter(test_proxy, proxies))
    print(working_proxies)

    with open ('src/proxies_handler/working_proxies.txt', 'w') as file:
        for proxy in working_proxies:
            file.write(proxy + '\n')

    print(f'wrote {len(working_proxies)} working proxies to file src/proxies_handler/working_proxies.txt')

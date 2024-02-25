from playwright.sync_api import sync_playwright
from playwright.sync_api._context_manager import PlaywrightContextManager
from playwright.sync_api._generated import Playwright as SyncPlaywright
from playwright.sync_api._generated import BrowserType
from playwright.sync_api._generated import BrowserContext
from playwright.sync_api._generated import Page
from ..config import get_config
import json

class Browser:
    def __init__(self, site_name: str = None, headless: bool = False, chrome_user_data_dir: str = None) -> None:
        """
        Params:
            `site_name (str)`: for which site use browser (needed for cookies) \n
            `headless (str)`: use browser in headless mode or not
        """
        
        self.playwright: SyncPlaywright = None
        self.browser: BrowserType = None
        self.context: BrowserContext = None
        self.page: Page = None

        self.headless: bool = headless

        config = get_config()
        self.chrome_exec_path = config['chrome_exec_path']
        if chrome_user_data_dir is not None:
            self.chrome_user_data_dir = chrome_user_data_dir
        else:
            self.chrome_user_data_dir = config['chrome_user_data_dir']
        
        if site_name:
            cookies_str = config[site_name]['cookies']
            self.cookies = json.loads(cookies_str)

    def __enter__(self):
        self.playwright = sync_playwright().start()
        # cookies does not work for now
        # self.browser = self.playwright.chromium.launch(headless=False)
        # self.context = self.browser.new_context()
        # self.context.add_cookies = self.cookies
        
        # port = '62400'
        # ws_endpoint = '/devtools/browser/8ff803ac-2611-4feb-addd-79dda0a193bf'
        # self.browser = self.playwright.chromium.connect_over_cdp(
        #     f'ws://127.0.0.1:{port}{ws_endpoint}'
        # )

        self.context = self.playwright.chromium.launch_persistent_context(
            self.chrome_user_data_dir, headless=self.headless,
            # executable_path=self.chrome_exec_path,
            args=[], timeout=120000,
            # viewport={'width': 1366, 'height': 768}
        )
        return self
    
    def __exit__(self, *args: any):
        if self.browser:
            self.browser.close()
        # self.context.close()
        self.playwright.stop()
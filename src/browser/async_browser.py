from playwright.async_api import async_playwright
from playwright.async_api._context_manager import PlaywrightContextManager
from playwright.async_api._generated import Playwright
from playwright.async_api._generated import BrowserType
from playwright.async_api._generated import BrowserContext
from playwright.async_api._generated import Page
from ..config import get_config
import json

class AsyncBrowser:
    def __init__(self, site_name: str = None, headless: bool = False, chrome_user_data_dir: str = None) -> None:
        """
        Params:
            `site_name (str)`: for which site use browser (needed for cookies) \n
            `headless (str)`: use browser in headless mode or not
        """
        
        self.playwright: Playwright = None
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

    async def __aenter__(self):
        self.playwright = await async_playwright().start()
        # cookies does not work for now
        # self.browser = self.playwright.chromium.launch(headless=False)
        # self.context = self.browser.new_context()
        # self.context.add_cookies = self.cookies
        self.context = await self.playwright.chromium.launch_persistent_context(
            self.chrome_user_data_dir, headless=self.headless,
            args=['--mute-audio'], timeout=120000
        )
        return self
    
    async def __aexit__(self, *args: any):
        if self.browser:
            await self.browser.close()
        await self.context.close()
        await self.playwright.stop()
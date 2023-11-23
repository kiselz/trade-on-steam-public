from playwright.sync_api import sync_playwright
from playwright.sync_api._context_manager import PlaywrightContextManager
from playwright.sync_api._generated import Playwright as SyncPlaywright
from playwright.sync_api._generated import BrowserType
from playwright.sync_api._generated import BrowserContext
from playwright.sync_api._generated import Page
import json
import time
from ...config import get_config
from ...browser.browser import Browser


LAST_WEEK_FILTER_SELECTOR = '#more-filters'
LAST_WEEK_FILTER_CLOSE_SELECTOR = '.iziModal-button-close'
LAST_WEEK_FILTER_INPUT_SELECTOR = '.sales-filter'
LAST_WEEK_FILTER_STEAM_INPUT_SELECTOR = '.sales-filter[data-key="s"]'
LAST_WEEK_FILTER_TM_MARKET_INPUT_SELECTOR = '.sales-filter[data-key="t"]'
LAST_WEEK_SALE_AMOUNT_TM_MARKET_SELECTOR = '.field-link[data-link-key="tm"] > a > div'
LAST_WEEK_SALE_PRICES_TM_MARKET_SELECTOR = '.field-link[data-link-key="tm"] > div > div > div > span'
LAST_WEEK_SALE_AMOUNT_STEAM_SELECTOR = '.field-link[data-link-key="steamcommunity"] > a > div'
LAST_WEEK_SALE_PRICES_STEAM_SELECTOR = '.field-link[data-link-key="steamcommunity"] > div > div > div > span'


LOADING_ANIMATION_SELECTOR = '#table-loading'

SEARCH_ITEM_INPUT_SELECTOR = '#search-item'

TABLE_ROWS_SELECTOR = '#table-body > tr'
TABLE_ROWS_ITEM_NAME_SELECTOR = 'td.copy-name'


class Tradeback:
    def __init__(self, browser: Browser) -> None:
        self.browser = browser
    
    def get_sales_last_week(self, item_name: str, market_name: str):
        """
        Get amount of item's sales on market in last week

        Params:
            item_name (str): item's name \n
            market_name (str): name of a market
        Returns:
        """

        # steam -> steam
        URL = "https://tradeback.io/en/comparison#{%22app%22:%22all%22,%22services%22:[%22steamcommunity.com%22,%22steamcommunity.com%22],%22updated%22:[],%22categories%22:[[%22normal%22],[%22normal%22]],%22hold_time_range%22:[8,8],%22price%22:[[],[]],%22count%22:[[],[]],%22profit%22:[[],[]]}"

        page = self.browser.context.new_page()
        page.goto(URL, wait_until='domcontentloaded')
        
        # reset last week sale filters
        page.locator(LAST_WEEK_FILTER_SELECTOR).click()
        self.reset_last_week_sale_filters(page)
        page.locator(LAST_WEEK_FILTER_CLOSE_SELECTOR).first.click()

        # wait until rows are shown
        page.locator(LOADING_ANIMATION_SELECTOR).wait_for(state='hidden', timeout=5000)
        # type item name in search input
        page.locator(SEARCH_ITEM_INPUT_SELECTOR).fill(item_name)
        time.sleep(1)

        # get the right row if several results are shown
        item_row = None
        for row in page.locator(TABLE_ROWS_SELECTOR).all():
            name = row.locator(TABLE_ROWS_ITEM_NAME_SELECTOR).text_content()
            if name == item_name:
                item_row = row
                break

        if item_row is None:
            page.close()
            return (0, 0, 0, 0)
        
        if market_name == 'steam':
            sale_amount_selector = LAST_WEEK_SALE_AMOUNT_STEAM_SELECTOR
            prices_selector = LAST_WEEK_SALE_PRICES_STEAM_SELECTOR
        elif market_name == 'tm':
            sale_amount_selector = LAST_WEEK_SALE_AMOUNT_TM_MARKET_SELECTOR
            prices_selector = LAST_WEEK_SALE_PRICES_TM_MARKET_SELECTOR

        # get last week sale amount
        amount = min_price = avg_price = max_price = 0
        if item_row.locator(sale_amount_selector).is_visible():
            amount = int(item_row.locator(sale_amount_selector).text_content())
            # get min, avg and max prices
            spans = item_row.locator(prices_selector).all()[0::2]
            min_price = int(float(spans[0].locator('div').all()[1].text_content()[:-1]) * 100)
            avg_price = int(float(spans[1].locator('div').all()[1].text_content()[:-1]) * 100)
            max_price = int(float(spans[2].locator('div').all()[1].text_content()[:-1]) * 100)

        # print(f'Amount: {amount}')
        # print(f'Min Price: {min_price}')
        # print(f'Avg Price: {avg_price}')
        # print(f'Max Price: {max_price}')

        page.close()
        return (amount, min_price, avg_price, max_price)
    
    def get_tm_sales_last_week(self, item_name: str):
        """
        Get amount of item's sales on tm market in last week

        Params:
            item_name (str): item's name
        
        Returns:
        """
        return self.get_sales_last_week(item_name, 'tm')
    
    def get_steam_sales_last_week(self, item_name: str):
        """
        Get amount of item's sales on tm market in last week

        Params:
            item_name (str): item's name
        
        Returns:
        """
        return self.get_sales_last_week(item_name, 'steam')

    def set_last_week_sale_filters(self, page: Page, sales_steam: int, sales_tm_market: int):
        """
        Set last week sale amount on steam and tm market

        Params:
            `page (int)`: Playwright Page object
            `sales_steam (int)`: last week sales on steam \n
            `sales_tm_market (int)`: last week sales on tm market
        """
        self.reset_last_week_sale_filters(page)
        
        page.locator(LAST_WEEK_FILTER_STEAM_INPUT_SELECTOR).fill(str(sales_steam))
        page.locator(LAST_WEEK_FILTER_TM_MARKET_INPUT_SELECTOR).fill(str(sales_tm_market))


    def reset_last_week_sale_filters(self, page: Page) -> None:
        """
        Reset last week sales filters

        Last week filter modal window should be opened
        """

        for input in page.locator(LAST_WEEK_FILTER_INPUT_SELECTOR).all():
            input.fill("0")
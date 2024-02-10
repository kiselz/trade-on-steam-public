from ...browser.undetected_browser import UndetectedWedDriver 
from selenium import webdriver
from pyvirtualdisplay import Display
from undetected_chromedriver import Chrome
import undetected_chromedriver as uc
import time


class Marketplace:
    TF2_MARKET_URL = 'https://marketplace.tf/browse/tf2'

    def __init__(self):
        self.driver: Chrome = self.init_browser() 

    def init_browser(self) -> Chrome:
        options = webdriver.ChromeOptions()
        options.add_argument(f'--user-data-dir=./marketplace_data_dir')

        driver = uc.Chrome(headless=False, use_subprocess=False,
                           options=options)

        return driver

    def get_items(self, query: str, ):
        pass

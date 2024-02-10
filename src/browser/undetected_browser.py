from seleniumrequests.request import RequestsSessionMixin
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.firefox.webdriver import WebDriver as FirefoxWebDriver
import undetected_chromedriver as uc


class UndetectedWedDriver(RequestsSessionMixin, uc.Chrome):
    pass


# custom_webdriver = MyCustomWebDriver()
# response = custom_webdriver.request('GET', 'https://www.google.com/')
# print(response)
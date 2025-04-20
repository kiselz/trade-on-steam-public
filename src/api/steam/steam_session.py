from ...config import get_config
from ...utils import is_file_present
from subprocess import Popen, PIPE
from datetime import date, datetime
from http.cookiejar import FileCookieJar, LWPCookieJar, CookieJar, Cookie
import jwt
import time
import os
import pickle


CONFIG = get_config()
GET_COOKIES_CLI_APP_PATH = CONFIG['get_cookies_cli_app_path']

def decode_jwt_token(token: str) -> dict:
    payload = jwt.decode(token, algorithms='EdDSA', options={"verify_signature": False})
    return payload


def check_cookies_correctness(cookie_jar: CookieJar) -> bool:
    jwt_token = extract_jwt_token(cookie_jar)
    payload = decode_jwt_token(jwt_token)
    # aud should be 'web:community' and not something else
    aud = payload['aud']
    return aud == 'web:community'


def extract_jwt_token(cookie_jar: CookieJar) -> str:
    cookies = list(iter(cookie_jar))
    steam_login_secure = list(filter(lambda cookie: cookie.name == 'steamLoginSecure', cookies))
    steam_login_secure_val = steam_login_secure[0].value
    jwt_token = steam_login_secure_val.split('%7C%7C')[1]
    return jwt_token

def get_jwt_token_exp_date(jwt_token: str) -> datetime:
    payload = decode_jwt_token(jwt_token)
    exp_ts = payload['exp']

    exp_date = datetime.fromtimestamp(exp_ts)
    return exp_date

def get_cookies_exp_date(cookie_jar: CookieJar) -> datetime:
    jwt_token = extract_jwt_token(cookie_jar)
    return get_jwt_token_exp_date(jwt_token)


def get_new_cookies(refresh_token: str) -> FileCookieJar:
    process = Popen(['node', GET_COOKIES_CLI_APP_PATH, refresh_token], stdout=PIPE)
    stdout = process.communicate()
    all_cookies = stdout[0].decode('utf-8').split('\n')[1:]

    cookie_jar = LWPCookieJar()

    for index, cookies in enumerate(all_cookies):
        cookie_props = cookies.split(';')
        # the first cookie props is always `cookie_name=cookie_val`
        # print(f'cookie props: {cookie_props}')

        # NEEDED LINE, DONT REMOVE
        if len(cookie_props) == 1:
            continue

        cookie_name, cookie_value = cookie_props[0].split('=')[0:2]

        cookie_domain = cookie_domain_starts_with_dot = None
        for prop in cookie_props:
            if 'Domain' not in prop:
                continue
            cookie_domain = prop.split('=')[1]
            cookie_domain_starts_with_dot = cookie_domain[0] == '.'
            break

        cookie = Cookie(version=0, name=cookie_name, value=cookie_value,
                        port=None, port_specified=False,
                        domain=cookie_domain, domain_specified=True, domain_initial_dot=cookie_domain_starts_with_dot,
                        path='/', path_specified=True,
                        secure=False, expires=None, discard=False,
                        comment=None, comment_url=None, 
                        rest={}, 
                        rfc2109=True)
        cookie_jar.set_cookie(cookie)

    # remove a trailing space from cookies
    # otherwise httpx will throw an exception
    # see this: https://github.com/encode/httpx/issues/1640
    # domain_cookies = domain_cookies[:-1]

    return cookie_jar


def get_cookies(nickname: str, force: bool = False) -> FileCookieJar:
    try:
        refresh_token = CONFIG['steam-api']['refresh_tokens'][nickname]
    except KeyError:
        raise Exception(f'No refresh token was found in config for "{nickname}" account')


    is_cookies_file_present = is_file_present(f'api/steam/cookies/{nickname}')

    if not is_cookies_file_present:
        cookie_jar = get_new_cookies(refresh_token)
        cookie_jar.save(f'src/api/steam/cookies/{nickname}')

    else:
        cookie_jar = LWPCookieJar()
        # i dunno why i GET gookies with enabled ignore discard flag,
        # and dont get them when it's disabled
        cookie_jar.load(f'src/api/steam/cookies/{nickname}', ignore_discard=True)

        cookies = list(iter(cookie_jar))
        # print(f'cookies: {cookies}')
        steam_login_secure = list(filter(lambda cookie: cookie.name == 'steamLoginSecure', cookies))
        if force or len(steam_login_secure) == 0:
            exp_date = datetime.fromtimestamp(0)
        else:
            exp_date = get_cookies_exp_date(cookie_jar)
        # exp_date = datetime.fromtimestamp(0)
        # print(f'exp date: {exp_date}')

        curr_date = datetime.now()
        if curr_date >= exp_date:
            cookie_jar = get_new_cookies(refresh_token)
            cookie_jar.save(f'src/api/steam/cookies/{nickname}')
            # cookies = get_new_cookies(refresh_token, domain)
            # with open(f'src/api/steam/cookies/{nickname}', 'w') as file:
            #     file.write(cookies)

    return cookie_jar

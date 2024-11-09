from ...config import get_config
from ...utils import is_file_present
from subprocess import Popen, PIPE
from datetime import date, datetime
import jwt
import time
import os


CONFIG = get_config()
GET_COOKIES_CLI_APP_PATH = CONFIG['get_cookies_cli_app_path']

def decode_jwt_token(token: str) -> dict:
    payload = jwt.decode(token, algorithms='EdDSA', options={"verify_signature": False})
    return payload


def check_cookies_correctness(steam_cookies: str, cookies_delimeter: str = '; ') -> bool:
    jwt_token = extract_jwt_token(steam_cookies, cookies_delimeter)
    payload = decode_jwt_token(jwt_token)
    # aud should be 'web:community' and not something else
    aud = payload['aud']
    return aud == 'web:community'


def extract_jwt_token(steam_cookies: str, cookies_delimeter: str = '; ') -> str:
    steam_login_secure = list(filter(lambda cookie: 'steamLoginSecure' in cookie, steam_cookies.split(cookies_delimeter)))[0]
    steam_login_secure_val = steam_login_secure.split('=')[1]
    jwt_token = steam_login_secure_val.split('%7C%7C')[1]
    return jwt_token


def get_cookies_exp_date(cookies: str, cookies_delimeter: str = '; ') -> datetime:
    jwt_token = extract_jwt_token(cookies, cookies_delimeter)
    payload = decode_jwt_token(jwt_token)
    exp_ts = payload['exp']

    exp_date = datetime.fromtimestamp(exp_ts)
    return exp_date


def get_new_cookies(refresh_token: str, domain: str = 'steamcommunity.com'):
    process = Popen(['node', GET_COOKIES_CLI_APP_PATH, refresh_token], stdout=PIPE)
    stdout = process.communicate()
    all_cookies = stdout[0].decode('utf-8').split('\n')[1:]

    domain_cookies = ''
    for cookies in all_cookies:
        if domain not in cookies:
            continue

        cookie = cookies.split(';')[0]
        domain_cookies += f'{cookie}; '
    return domain_cookies


def get_cookies(nickname: str, force: bool = False) -> str:
    try:
        refresh_token = CONFIG['steam-api']['refresh_tokens'][nickname]
    except KeyError:
        raise Exception(f'No refresh token was found in config for "{nickname}" account')


    is_cookies_file_present = is_file_present(f'api/steam/cookies/{nickname}')

    if not is_cookies_file_present:
        cookies = get_new_cookies(refresh_token)
        with open(f'src/api/steam/cookies/{nickname}', 'w') as file:
            file.write(cookies)
    else:
        with open(f'src/api/steam/cookies/{nickname}', 'r') as file:
            cookies = file.readline().strip()

        if 'steamLoginSecure' not in cookies or force:
            exp_date = datetime.fromtimestamp(0)
        else:
            exp_date = get_cookies_exp_date(cookies)

        curr_date = datetime.now()
        if curr_date >= exp_date:
            cookies = get_new_cookies(refresh_token)
            with open(f'src/api/steam/cookies/{nickname}', 'w') as file:
                file.write(cookies)

    return cookies

from ...config import get_config
from subprocess import Popen, PIPE
from .steam_session import get_jwt_token_exp_date
from datetime import datetime
from .exceptions import RefreshTokenExpiredException, RefreshTokenNotFoundException
from typing import Literal, Optional
import requests


CsgoInventoryCommands = Literal['deposit', 'withdraw']

class CsgoInventoryManager:
    def __init__(self, nickname: str):
        config = get_config()
        try:
            self.refresh_token = config['steam-api']['refresh_tokens_steam_client'][nickname]
        except KeyError:
            raise RefreshTokenNotFoundException(f'Refresh token (Steam Client) for {nickname} not found')
        
        exp_date = get_jwt_token_exp_date(self.refresh_token)
        if exp_date < datetime.now():
            raise RefreshTokenExpiredException(f'Refresh token (Steam Client) for {nickname} expired')
    
    def _make_request(self, command: CsgoInventoryCommands, body: Optional[dict] = None) -> dict:
        if body is None:
            body = {}
        body['refreshToken'] = self.refresh_token
        response = requests.post(f'http://localhost:3000/api/inventory/{command}', json=body)
        js = response.json()

        if js.get('success') is None:
            raise Exception(f'CsgoInventoryManager: Failed to {command} Error Message: {js.get("error")}')
        return js

    def put_items_into_caskets(self, item_ids: list[str]):
        response = self._make_request('deposit', {'itemIds': item_ids})
        print(f'CsgoInventoryManager: deposit response: {response}')
        return response['count']

    def withdraw_tradable_items_from_caskets(self):
        response = self._make_request('withdraw')
        print(f'CsgoInventoryManager: withdraw response: {response}')
        return response['count']
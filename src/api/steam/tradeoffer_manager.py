from ...config import get_config
from subprocess import Popen, PIPE
from .steam_session import get_jwt_token_exp_date
from datetime import datetime
from .exceptions import RefreshTokenExpiredException, RefreshTokenNotFoundException
from typing import Literal, Optional, Union
import requests
import re

# Define the TradeOfferCommands type
TradeOfferCommands = Union[Literal['send'], Literal['status'], str]

def validate_trade_offer_command(command: TradeOfferCommands) -> bool:
    if command in ['send', 'status']:
        return True

    # accept/1234567890
    return bool(re.match(r'^accept/\d+$', command))

class TradeOfferManager:
    def __init__(self, nickname: str):
        config = get_config()
        try:
            self.refresh_token = config['steam-api']['refresh_tokens_steam_client'][nickname]
        except KeyError:
            raise RefreshTokenNotFoundException(f'Refresh token (Steam Client) for {nickname} not found')
        
        exp_date = get_jwt_token_exp_date(self.refresh_token)
        if exp_date < datetime.now():
            raise RefreshTokenExpiredException(f'Refresh token (Steam Client) for {nickname} expired')
    
    def _make_request(self, command: TradeOfferCommands, body: Optional[dict] = None) -> dict:
        if not validate_trade_offer_command(command):
            raise ValueError(f"Invalid trade offer command: {command}")
            
        if body is None:
            body = {}
        body['refreshToken'] = self.refresh_token
        response = requests.post(f'http://localhost:3000/api/trade/{command}', json=body)
        # text = response.text
        # print(f'TradeOfferManager: command {command}, reponse text: {text}')
        js = response.json()

        if js.get('success') is None:
            raise Exception(f'TradeOfferManager: Failed to {command}, response status code = {response.status_code} Error Message: {js.get("error")}')
        return js

    def send_trade_offer(self, partner_id: str, token: str, message: str, items: list[dict]):
        response = self._make_request('send', {'partner': partner_id, 'token': token, 'message': message, 'itemsToGive': items})
        print(f'TradeOfferManager: Sent trade offer to {partner_id}, response: {response}')
        return response

    def accept_trade_offer(self, trade_offer_id: str):
        response = self._make_request(f'accept/{trade_offer_id}')
        print(f'TradeOfferManager: Accepted trade offer, response: {response}')
        return response
    
    def get_trade_offer_status(self, trade_offer_id: str):
        response = self._make_request('status', {'tradeOfferId': trade_offer_id})
        print(f'TradeOfferManager: Got trade offer status, response: {response}')
        return response

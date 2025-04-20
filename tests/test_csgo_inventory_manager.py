import pytest
from unittest.mock import patch, MagicMock
from src.api.steam.csgo_inventory_manager import CsgoInventoryManager
from src.api.steam.exceptions import RefreshTokenExpiredException, RefreshTokenNotFoundException


@pytest.fixture
def mock_requests():
    with patch('src.api.steam.csgo_inventory_manager.requests') as mock:
        yield mock

def test_init_with_valid_token():
    CsgoInventoryManager('chatthong')

def test_init_with_not_found_token():
    with pytest.raises(RefreshTokenNotFoundException):
        CsgoInventoryManager('randomstringthatdoesnotexist')

def test_init_with_expired_token():
    with pytest.raises(RefreshTokenExpiredException):
        CsgoInventoryManager('expired_user')

def test_put_items_into_caskets(mock_requests):
    # Setup
    manager = CsgoInventoryManager('chatthong')
    mock_response = MagicMock()
    mock_response.json.return_value = {'success': True, 'count': 5}
    mock_requests.post.return_value = mock_response
    
    # Test
    result = manager.put_items_into_caskets(['itemId1', 'itemId2'])
    
    # Assert
    assert result == 5
    mock_requests.post.assert_called_once_with(
        'http://localhost:3000/api/inventory/deposit',
        json={'refreshToken': manager.refresh_token, 'itemIds': ['itemId1', 'itemId2']}
    )

def test_put_items_into_caskets_error(mock_requests):
    # Setup
    manager = CsgoInventoryManager('chatthong')
    mock_response = MagicMock()
    mock_response.json.return_value = {'error': 'Failed to deposit items'}
    mock_requests.post.return_value = mock_response
    
    # Test and Assert
    with pytest.raises(Exception) as exc_info:
        manager.put_items_into_caskets(['itemId1', 'itemId2'])
    assert 'Failed to deposit Error Message: Failed to deposit items' in str(exc_info.value)

def test_withdraw_tradable_items_from_caskets(mock_requests):
    # Setup
    manager = CsgoInventoryManager('chatthong')
    mock_response = MagicMock()
    mock_response.json.return_value = {'success': True, 'count': 3}
    mock_requests.post.return_value = mock_response
    
    # Test
    result = manager.withdraw_tradable_items_from_caskets()
    
    # Assert
    assert result == 3
    mock_requests.post.assert_called_once_with(
        'http://localhost:3000/api/inventory/withdraw',
        json={'refreshToken': manager.refresh_token}
    )

def test_withdraw_tradable_items_from_caskets_error(mock_requests):
    # Setup
    manager = CsgoInventoryManager('chatthong')
    mock_response = MagicMock()
    mock_response.json.return_value = {'error': 'Failed to withdraw items'}
    mock_requests.post.return_value = mock_response
    
    # Test and Assert
    with pytest.raises(Exception) as exc_info:
        manager.withdraw_tradable_items_from_caskets()
    assert 'Failed to withdraw Error Message: Failed to withdraw items' in str(exc_info.value)

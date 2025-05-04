import sys
from typing import Any
from pympler import asizeof
import psutil
import os
from src.api.tm_market.tm_market_api import TmMarketApi
from src.api.tm_market.tm_market_api import AppIds, Currency

def get_size_sys(obj: Any) -> int:
    """
    Get the size of a Python object in bytes using sys.getsizeof.
    This is a recursive function that will also count the size of nested objects.
    """
    size = sys.getsizeof(obj)
    
    # If the object is a container type, recursively get sizes of its elements
    if isinstance(obj, (list, tuple, set, frozenset)):
        size += sum(get_size_sys(item) for item in obj)
    elif isinstance(obj, dict):
        size += sum(get_size_sys(k) + get_size_sys(v) for k, v in obj.items())
    
    return size

def get_size_pympler(obj: Any) -> int:
    """
    Get the size of a Python object using pympler.asizeof.
    This is often more accurate than sys.getsizeof as it handles more edge cases.
    """
    return asizeof.asizeof(obj)

def get_process_memory() -> int:
    """
    Get the current process memory usage in bytes.
    """
    process = psutil.Process(os.getpid())
    return process.memory_info().rss

def format_size(size_bytes: float) -> str:
    """Convert bytes to human readable format"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"

def print_object_size(obj: Any, name: str = "Object") -> None:
    """Print the size of an object using different methods"""
    size_sys = get_size_sys(obj)
    size_pympler = get_size_pympler(obj)
    
    print(f"\n{name} size comparison:")
    print(f"sys.getsizeof: {format_size(size_sys)}")
    print(f"pympler.asizeof: {format_size(size_pympler)}")

if __name__ == "__main__":
    tm = TmMarketApi()
    tm_offer_keys_mapping, all_offers = tm.get_all_offers(AppIds.CSGO, Currency.RUB)
    print_object_size(all_offers, "Tm Market All Offers")

    offers = all_offers['Sticker | Into The Breach (Gold) | Paris 2023']
    print(offers)
    offers = list(map(lambda offer: {tm_offer_keys_mapping[index]: value for index, value in enumerate(offer)}, offers))
    print(offers)
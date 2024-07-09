# Trader Steam

This project is responsible for trading mostly on csgo tm market.

The idea was to make money by finding "good" (high roi) skins on first platform (gamerpay, bitskins, steam) to sell them on the second platform (tm market).

## Installation
```bash
# creating a virtual environment
python3 -m venv venv

# activating the virtual environment
source venv/bin/activate

# installing packages
pip3 install -r requirements.txt

# running different scripts
python3 -m src.main
python3 -m src.api.tm_market.scripts.auto_selling
...
```

## Project Structure

### src/algorithm
This module contains an algorithm for solving backpack task adjusted for trading items ([see here for more info about the algorithm](https://neerc.ifmo.ru/wiki/index.php?title=%D0%97%D0%B0%D0%B4%D0%B0%D1%87%D0%B0_%D0%BE_%D1%80%D1%8E%D0%BA%D0%B7%D0%B0%D0%BA%D0%B5))

### src/api
This module realizes apis of markets to interact with them. Initially I thought to make some interface for classes to have a defined list of methods. But this thought wasn't processed further.

For now there are 4 markets and 1 useless shit: `bitskins`, `gamerpay`, `steam`, `tm_market` and `tradeback`

I mostly use `steam`, `tm_market`. Don't know what is happening with other 2 markets. `tradeback` could be deleted as I wrote all methods by myself.

### src/browser
A little wrapper of playwright package to use in some cases when I cannot get needed information by a request.
`async_browser.py` doesn't work

### src/db
This module contains all methods related to postgres db. More information on db see in [this](#database) section

### src/googledocs
This module contains functions for retrieving an information about buy and minimum sell prices from google sheets (`steam investment` sheet). 

[Gspread auth guide](https://docs.gspread.org/en/latest/oauth2.html)

I'm using it only for statistics of how much profit was made.

### src/info_handler
This module takes information from both services and put it together in one file which then can be filtered.

### src/trading_schemes
Higher abstraction level of info_handler (2-3 functions from info_handler that are put together for more readability)

### src/utils.py
General functions needed everywhere in the project

## Database
I'm using postgres database.

I create only 1 database for csgo skins in which there are 3 tables:
1. `market_hash_names` – list of all market_hash_names
```sql
CREATE TABLE IF NOT EXISTS public.market_hash_names
(
    market_hash_name text NOT NULL,
    CONSTRAINT markets_info_pkey PRIMARY KEY (market_hash_name)
)
```
2. `tm_market` – tm market sale info of an item
```sql
CREATE TABLE IF NOT EXISTS public.tm_market
(
    market_hash_name text NOT NULL,
    sell_history json,
    last_updated integer NOT NULL,
    sell_rate real NOT NULL, 
    sell_price integer NOT NULL,
    url text NOT NULL,
    CONSTRAINT tm_market_pkey PRIMARY KEY (market_hash_name),
    CONSTRAINT tm_market_fk FOREIGN KEY (market_hash_name)
        REFERENCES public.market_hash_names (market_hash_name) MATCH SIMPLE
        ON UPDATE NO ACTION
        ON DELETE NO ACTION
)
```

3. `tm_market_sell_orders` – saved sell orders of an item on tm market for calculating a supply
```sql
CREATE TABLE IF NOT EXISTS public.tm_market_sell_orders
(
    market_hash_name text  NOT NULL,
    sell_order json NOT NULL,
    ts integer NOT NULL,
    sell_orders_id integer NOT NULL GENERATED ALWAYS AS IDENTITY ( INCREMENT 1 START 1 MINVALUE 1 MAXVALUE 2147483647 CACHE 1 ),
    CONSTRAINT tm_market_sell_orders_pk PRIMARY KEY (sell_orders_id),
    CONSTRAINT tm_market_sell_orders_fk FOREIGN KEY (market_hash_name)
        REFERENCES public.market_hash_names (market_hash_name) MATCH SIMPLE
        ON UPDATE NO ACTION
        ON DELETE NO ACTION
)
```

I expect it to grow even more. I'm thinking to add a sale info from at least steam market.

Steps to get items to buy on lis-skins to later sell them on skinport

1) Run the script 'src.api.lis_skins.scripts.save_market_export' - it saves all lis-skins listings under the path "src/api/lis_skins/info/formatted_api_{game}_{lock}.json"
2) Run the script 'src.api.lis_skins.scripts.add_skinport_info' - it adds to the saved in the 1st step file skinport market statistics and also saves the combined information under the path "src/api/lis_skins/info/formatted_skinport_api_{game}_{lock}.json".
After that it filters all items based on the minimal roi and saved filtered file under the path "src/api/lis_skins/info/filtered_skinport_api_{game}_{lock}.json".
Eventually, the list of items will be printed with the buy prices for every item.

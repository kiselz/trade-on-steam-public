#!/bin/bash

# this scripts is looking for the latest downloaded file
# named 'client_secret_*.json' in the '~/Downloads' folder
# and then move it to ~/.config/gspread directory

cd ~/Downloads/

# ls -t: list files sorted by date (modfication date? last accessed date? idk)
secret_files_str=$(ls -t | grep "steam-spy-on-items-.*json")

# https://stackoverflow.com/questions/918886/how-do-i-split-a-string-on-a-delimiter-in-bash/15988793#15988793
read -ra last_secret_file <<< "$secret_files_str"

rm -rf ~/.config/gspread/*

cp "$last_secret_file" ~/.config/gspread

cd ~/.config/gspread
mv "$last_secret_file" service_account.json

echo "Updated token"

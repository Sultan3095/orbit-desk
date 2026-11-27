#!/bin/bash
# usage: shoot.sh out.png "query" [width] [height]
google-chrome --headless=new --no-sandbox --disable-gpu --hide-scrollbars --window-size=${3:-1360},${4:-800} --virtual-time-budget=7000 --screenshot="$1" "file://$HOME/orbit_desk/preview/index.html?$2" >/dev/null 2>&1

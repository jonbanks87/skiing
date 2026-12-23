# skiing
Skiing related code

## Run List
This is an attempt to make a tool that takes CalTopo lines and generates a table with details about your runs to help with decision making on slope angles, aspects, etc.

## Snotel
This is a daily weather update presented in a form that I find useful for outdoor activities like backcountry skiing and alpine rock climbing. I have always used NOAA's forecast and it has great information, but I find the charts to be a bit hard to read and they are always spread out between multiple pages. This was an attempt to move everything into one big chart, displayed in a way that I find visually helpful, for my areas of interest. I have also found SNOTEL snowpack websites to be difficult to navigate, so I have included a chart of those snow depth readings for the nearest site to the area of interest.

Temperature is drawn as a thick, rounded brush stroke with smooth color transitions, colored blue below freezing and red above freezing. Sunrise/sunset markers and nighttime shading use each location's timezone, including daylight-saving changes, which I find useful for finding perfect spring corn.

Both brushstroke charts leave gaps across missing readings or time gaps longer than one hour. Gaps are measured in elapsed time, so daylight-saving clock changes do not create false gaps.

The accumulation chart displays total forecast snowfall as a thick, rounded brush stroke colored by the snowfall-to-precipitation rate ratio, with smooth color transitions between readings, and accumulated liquid-equivalent precipitation as a tab10 blue line labelled directly near its right end. The snowfall stroke is drawn over the other plotted data. The ratio palette runs from red at 1 or below through blue at the midpoint to light gray at 30 or above; the colors are based on the ratio, not directly on temperature. Intervals with undefined ratios (such as when precipitation is zero) are black. A compact color bar beside subplot 2 appears on each forecast figure, with space reserved across all four subplots so their widths stay aligned. The shared color key at the top of the web page is also retained. The right axis shows the snowfall accumulation rate as a light-orange line with a very transparent orange fill and no points. Precipitation and snowfall rate are labelled directly on their lines instead of using a subplot legend.

The skycover plot displays skycover as blue above the line and gray below to make it easy to interpret whether it's clear or cloudy. Precipitation potential is overlaid with a very transparent light-blue fill and hatch pattern. I specifically added precip potential for summer alpine rock as I have come to understand the difference between 30, 40, and 50% chance of precip for front range Colorado.

Wind speed is plotted with wind direction displayed as an arrow and wind magnitude displayed as the y axis as well as the arrow color. Wind direction is essential for understanding terrain variability for avalanche conditions.

### Web page
The same charts are published at https://jonbanks87.github.io/skiing/ so they can be checked from a phone. The workflow in `.github/workflows/forecast-page.yml` runs `python snotel_simple.py --no-show` every 3 hours and publishes the resulting `index.html` and images with GitHub Pages. It can also be run on demand from the repository's Actions tab.

All available locations are listed in `snotel/sites.csv`. Set a site's `include` value to `True` to publish its charts, or `False` to leave it off the page. To add a location, add a row with a unique name, latitude, longitude, and `include` value. Only included sites are fetched and plotted. Commit the CSV change to `main` to publish the updated page.

### Local preview
From the repository root, run:

```powershell
python .\snotel\snotel_simple.py
```

Or double-click `snotel/snotel_simple.bat` on Windows (Python must be on PATH). The script downloads the latest weather data, saves the page and chart images next to the script, and opens the generated page in your default browser. This displays the same charts as the website; no email is sent or email password required. To generate files without opening a browser, add `--no-show`. The sites and their publish selection come from `snotel/sites.csv`.

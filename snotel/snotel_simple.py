###### Imports ######
import pandas as pd
import requests
import urllib3
import argparse
import urllib3
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.collections import LineCollection
from labellines import labelLine, labelLines
pd.options.mode.chained_assignment = None
from datetime import datetime, timedelta
import re
import math
import webbrowser
import time
import matplotlib as mpl
from timezonefinder import TimezoneFinder
import pytz
from suntime import Sun
from pathlib import Path
import html
from urllib.parse import quote


tab10 = plt.get_cmap('tab10')

snow_ratio_colors = [
    '#d73027', '#2454a4', '#d3d3d3',
]
density_norm = plt.Normalize(1,30, clip = True)
density_cmap = mpl.colors.LinearSegmentedColormap.from_list('snow_ratio', snow_ratio_colors)
density_cmap.set_bad('black')

parser = argparse.ArgumentParser(description='Generate weather charts and preview the website locally.')
parser.add_argument('--no-show', action='store_true', help='Generate the website without opening a browser.')
args = parser.parse_args()
output_dir = Path(__file__).resolve().parent

##################### Functions #####################

aspect_dict = {'N':0,
     'NNE':22.5,
     'NE':45,
     'ENE':67.5,
     'E':90,
     'ESE':112.5,
     'SE':135,
     'SSE':157.5,
     'S':180,
     'SSW':202.5,
     'SW':225,
     'WSW':247.5,
     'W':270,
     'WNW':292.5,
     'NW':315,
     'NNW':337.5}

def human_aspect(deg):
    for aspect,aspect_deg in aspect_dict.items():
        if abs(deg-aspect_deg) < 22.5:
            final_aspect = aspect
            return final_aspect

def parse_time_period(time_string):
    time_list = time_string.split('/')
    start_time = pd.to_datetime(time_list[0]) - pd.Timedelta(time_list[1])
    end_time = pd.to_datetime(time_list[0])
    return start_time,end_time

def parse_time_period2(time_string):
    time_list = time_string.split('/')
    end_time = pd.to_datetime(time_list[0]) + pd.Timedelta(time_list[1])
    start_time = pd.to_datetime(time_list[0])
    return start_time,end_time

def get_hourly_accumulation(amount_df, column):
    hourly_values = []
    for _, row in amount_df.iterrows():
        duration_hours = (row['endTime'] - row['startTime']).total_seconds() / (60*60)
        amount_per_hour = row['value'] / duration_hours if pd.notna(row['value']) else np.nan
        for i in range(int(duration_hours)):
            hourly_values.append([row['startTime'] + timedelta(hours=i), amount_per_hour])
    hourly_df = pd.DataFrame(hourly_values, columns=['startTime', column])
    hourly_df['startTime'] = pd.to_datetime(hourly_df['startTime'], utc = True).dt.tz_localize(None)
    return hourly_df

def plot_brushstroke(axis, times, values, color_values, norm, cmap, label = None, utc_times = None):
    points = np.column_stack((mdates.date2num(times), values))
    color_values = np.asarray(color_values, dtype = float)
    interval_times = pd.DatetimeIndex(utc_times if utc_times is not None else times)
    gaps = interval_times[1:] - interval_times[:-1]
    valid_points = np.isfinite(points).all(axis = 1)
    valid_intervals = (gaps > pd.Timedelta(0)) & (gaps <= pd.Timedelta(hours = 1))
    valid_intervals &= valid_points[:-1] & valid_points[1:]
    # Subdivide each hourly interval for smooth color transitions along the stroke.
    path = np.linspace(points[:-1], points[1:], 33, axis = 1)[valid_intervals]
    segments = np.stack((path[:, :-1], path[:, 1:]), axis = 2).reshape(-1, 2, 2)
    stroke_colors = np.linspace(color_values[:-1], color_values[1:], 32, axis = 1)[valid_intervals]
    stroke_colors[~(np.isfinite(color_values[:-1]) & np.isfinite(color_values[1:]))[valid_intervals]] = np.nan
    stroke = LineCollection(segments, array = stroke_colors.ravel(), norm = norm, cmap = cmap, linewidths = 5, capstyle = 'round', joinstyle = 'round', label = label)
    stroke.update_scalarmappable()
    axis.add_collection(stroke)
    axis.xaxis_date()
    axis.autoscale_view()
    return stroke

def label_line_near_right(line, label, position = 0.9, ha = 'center'):
    values = line.get_ydata()
    label_segments = np.flatnonzero(np.isfinite(values[:-1]) & np.isfinite(values[1:]))
    if not label_segments.size:
        print(f'No valid line segment to label for {label}.')
        return
    label_index = label_segments[int(position * len(label_segments))]
    times = line.get_xdata(orig = False)
    label_time = (times[label_index] + times[label_index + 1]) / 2
    return labelLine(line, x = label_time, label = label, color = line.get_color(), fontsize = 8, align = True, ha = ha, zorder = 3)

def get_snotel_df(SiteName, years = 'recent'):
    SiteID = site_df.loc[SiteName]['snotel_sitenumber']
    snotel_site_name = site_df.loc[SiteName]['snotel_sitename']
    StateAbb = site_df.loc[SiteName]['state']
    ############## Snotel
    today_string = datetime.today().date().strftime('%Y-%m-%d')
    threedaysago_string = (datetime.today() - timedelta(days = 8)).date().strftime('%Y-%m-%d')
    if years == 'recent':
        StartDate = threedaysago_string
        EndDate = today_string
    else:
        yearsago_string = (datetime.today() - timedelta(days = years*365)).date().strftime('%Y-%m-%d')
        StartDate = yearsago_string
        EndDate = today_string
        

    # Example URL for Hourly snow report for bear lake
    #     https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customMultiTimeSeriesGroupByStationReport/hourly/start_of_period/322:CO:SNTL%257Cid=%2522%2522%257Cname/2025-01-07,2025-01-09/SNWD::value,WTEQ::value,TAVG::value,WDIRV::value,WSPDV::value?fitToScreen=false
    #     Basically all the column options:
    #     https://wcc.sc.egov.usda.gov/reportGenerator/view/customMultiTimeSeriesGroupByStationReport/hourly/start_of_period/322:CO:SNTL%257Cid=%2522%2522%257Cname/2025-02-14,2025-02-18/
    column_list = ['WTEQ','SNWD','PREC','TOBS','WDIRV','WSPDV','WSPDX']
    url1 = 'https://wcc.sc.egov.usda.gov/reportGenerator/view_csv/customMultiTimeSeriesGroupByStationReport/hourly/start_of_period/'
    url2 = f'{SiteID}:{StateAbb}:SNTL%257Cid=%2522%2522%257Cname/'
    url3 = f'{StartDate},{EndDate}/'
    column_list = ['WTEQ','SNWD','PREC','TOBS','WDIRV','WSPDV','WSPDX']
    url4 = ','.join([col + '::value' for col in column_list])
    url5 = '?fitToScreen=false'
    url = url1+url2+url3+url4+url5
    print('Snotel URL:',url)
    human_snotel_url = f'https://wcc.sc.egov.usda.gov/nwcc/site?sitenum={SiteID}'
    print(f'  (for humans): {human_snotel_url}')

    print(f'Start retrieving SNOTEL data for {snotel_site_name}, {SiteID}')

    http = urllib3.PoolManager()
    response = http.request('GET', url)
    data = response.data.decode('utf-8')
    print('     Received SNOTEL data')

    i=0
    for line in data.split("\n"):
        if line.startswith("#"):
            i=i+1
    data = data.split("\n")[i:]

    snotel_df = pd.DataFrame.from_dict(data)
    print('     Made dataframe')

    snotel_df = snotel_df[0].str.split(',', expand=True)
    
    for i in range(len(snotel_df.loc[0])):
        snotel_df.rename(columns = {i:snotel_df[i][0]}, inplace = True)

    snotel_df.rename(columns = {f'{snotel_site_name} ({SiteID}) Snow Depth (in)':'snow_depth_in',
                                f'{snotel_site_name} ({SiteID}) Snow Water Equivalent (in)':'swe_in',
                                f'{snotel_site_name} ({SiteID}) Air Temperature Average (degF)':'temperature_f',
                                f'{snotel_site_name} ({SiteID}) Wind Direction Average (degree)':'wind_dir',
                                f'{snotel_site_name} ({SiteID}) Wind Speed Average (mph)':'wind_speed',
                                f'{snotel_site_name} ({SiteID}) Precipitation Accumulation (in)':'precipitation_accumulation',
                                f'{snotel_site_name} ({SiteID}) Air Temperature Observed (degF)':'temperature_observed',
                                f'{snotel_site_name} ({SiteID}) Wind Speed Maximum (mph)':'wind_speed_max'}, inplace = True)
    snotel_df.drop(0, inplace=True)
    snotel_df.dropna(inplace=True)
    snotel_df.reset_index(inplace=True, drop=True)
    snotel_df["Date"] = pd.to_datetime(snotel_df["Date"])

    for col in snotel_df.columns:
        if col != 'Date':
            snotel_df[col] = pd.to_numeric(snotel_df[col])

    print('     Getting new snow totals')
    # snotel_df['snow_depth_in'] = snotel_df['snow_depth_in'].rolling(window=3).mean()
    snotel_df['new_snow'] = snotel_df['snow_depth_in'].diff()
    snotel_df['new_swe'] = snotel_df['swe_in'].diff()
    snotel_df['day'] = snotel_df['Date'].dt.dayofweek
    snotel_df['color'] = snotel_df['day'].apply(lambda x:tab10(x))

    
    print('     rolling average')
    # print(new_snow_24h)
    # snotel_df_24h.plot.bar(x = 'Date', y = 'snow_depth_in', ylim = (35,45))
    return snotel_df


def split_name_num(text):
    result = list(re.findall(r'(.+) \((\d+)\)',text)[0])
    return result





def get_nearest_snotel_site(name, lat, lon):
    # if name not in site_df.index:
    #     raise ValueError(f'Could not find {name} in sites.csv. Please add it to the file.')
    # lat = site_df.loc[name]['lat']
    # lon = site_df.loc[name]['lon']
    # print(name, lat, lon)


    snotel_sites_df['lat_dist'] = lat - snotel_sites_df['lat']
    snotel_sites_df['lon_dist'] = lon - snotel_sites_df['lon']
    def get_dist(row):
        return math.sqrt(row['lat_dist']**2 + row['lon_dist']**2)


    snotel_sites_df['dist'] = snotel_sites_df.apply(get_dist, axis=1)
    # display(snotel_sites_df[snotel_sites_df['dist'] == snotel_sites_df['dist'].min()])
    closest_snotel_site_df = snotel_sites_df[snotel_sites_df['dist'] == snotel_sites_df['dist'].min()]
    closest_snotel_site_lat = closest_snotel_site_df.reset_index().loc[0]['lat']
    closest_snotel_site_lon = closest_snotel_site_df.reset_index().loc[0]['lon']
    closest_snotel_site = closest_snotel_site_df.reset_index().loc[0]['name']
    sitenumber = closest_snotel_site_df.reset_index().loc[0]['number']
    state = closest_snotel_site_df.reset_index().loc[0]['state']
    # return closest_snotel_site
    return pd.Series({'snotel_sitename':closest_snotel_site,
                      'snotel_sitenumber':sitenumber,
                      'state':state,
                      'lat':closest_snotel_site_lat,
                      'lon':closest_snotel_site_lon})

def get_new_snow(snotel_df):
    yesterday_string = (datetime.today() - timedelta(days = 1)).date().strftime('%Y-%m-%d')
    snotel_df_24h = snotel_df[snotel_df['Date'] > yesterday_string]

    # new_snow_24h = snotel_df_24h[snotel_df_24h['new_snow'] >= 0]['new_snow'].sum()
    new_snow_24h = snotel_df_24h['snow_depth_in'].max() - snotel_df_24h['snow_depth_in'].min()
    return new_snow_24h

def get_new_snow_and_df(SiteName):
    snotel_df = get_snotel_df(SiteName)
    new_snow_24h = get_new_snow(snotel_df)
    return new_snow_24h

def get_noaa_json(url, site_name, required_properties, attempts = 3):
    headers = {'User-Agent': 'snotel-simple (https://github.com/jonbanks87/skiing)'}
    for attempt in range(attempts):
        try:
            response = requests.get(url, headers = headers, timeout = 30)
        except requests.RequestException as error:
            if attempt == attempts - 1:
                raise RuntimeError(f'NOAA request failed for {site_name} at {url}: {error}') from error
            print(f'NOAA request failed for {site_name}; retrying...')
            time.sleep(2 ** attempt)
            continue

        if response.status_code == 429 or response.status_code >= 500:
            if attempt == attempts - 1:
                raise RuntimeError(
                    f'NOAA request failed for {site_name} at {url} '
                    f'after {attempts} attempts (HTTP {response.status_code}): {response.text[:500]}'
                )
            print(f'NOAA returned HTTP {response.status_code} for {site_name}; retrying...')
            time.sleep(2 ** attempt)
            continue

        try:
            response.raise_for_status()
            data = response.json()
        except (requests.RequestException, ValueError) as error:
            raise RuntimeError(
                f'Invalid NOAA response for {site_name} at {url} '
                f'(HTTP {response.status_code}): {response.text[:500]}'
            ) from error

        properties = data.get('properties') if isinstance(data, dict) else None
        if not isinstance(properties, dict):
            if attempt < attempts - 1:
                print(f'NOAA returned an invalid response for {site_name}; retrying...')
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(
                f'NOAA response for {site_name} at {url} did not include properties '
                f'(HTTP {response.status_code}): {response.text[:500]}'
            )
        missing_properties = set(required_properties) - properties.keys()
        if missing_properties:
            missing = ', '.join(sorted(missing_properties))
            raise RuntimeError(
                f'NOAA response for {site_name} at {url} is missing properties: {missing}'
            )
        return data

def write_web_page(site_summaries, path = 'index.html'):
    # Writes a phone friendly page showing the saved plots. Published to GitHub Pages by .github/workflows/forecast-page.yml
    updated = datetime.now().astimezone()
    version = updated.strftime('%Y%m%d%H%M') # Added to image links so phones don't show a cached copy of the previous plots
    ratio_gradient = ', '.join(snow_ratio_colors)
    ratio_ticks = ''.join(
        f'<span style="left: {(value - density_norm.vmin) / (density_norm.vmax - density_norm.vmin) * 100:g}%">{value:g}</span>'
        for value in [density_norm.vmin, 5, 10, 15, 20, 25, density_norm.vmax]
    )
    nav = []
    sections = []
    for name, summary in site_summaries.items():
        anchor = re.sub(r'\W+', '-', name)
        nav.append(f'<a href="#{anchor}">{html.escape(name)}</a>')
        images = ''
        for filename, label in [(f'daily_forecast_{name}.png', 'Forecast'), (f'daily_snotel_report_{name}.png', 'Snotel report')]:
            image_url = f'{quote(filename)}?v={version}'
            images += f'<a href="{image_url}"><img src="{image_url}" alt="{label} for {html.escape(name)}"></a>\n'
        sections.append(f'''<section id="{anchor}">
<h2>{html.escape(name)}</h2>
<p>Next 24 hours: High {summary['high_temp']} F, Low {summary['low_temp']} F, Wind {summary['average_windspeed']} mph {summary['wind_direction']}<br>
Predicted Snowfall: {summary['total_snowfall']} inches<br>
New Snow since yesterday: {summary['new_snow_24h']} inches</p>
<p><a href="{html.escape(summary['noaa_url'])}">NOAA Forecast</a> | <a href="{html.escape(summary['snotel_url'])}">Snotel</a> | <a href="{html.escape(summary['caic_url'])}">CAIC</a></p>
{images}</section>''')
    page = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Snow Report</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 0 auto; max-width: 1100px; padding: 0 12px 40px; }}
img {{ width: 100%; height: auto; display: block; margin: 8px 0; }}
h2 {{ margin-top: 32px; }}
.ratio-key {{ max-width: 650px; margin: 12px 0 24px; }}
.ratio-gradient {{ height: 18px; border: 1px solid #777; background: linear-gradient(to right, {ratio_gradient}); }}
.ratio-ticks {{ position: relative; height: 1.5em; font-size: 0.85em; }}
.ratio-ticks span {{ position: absolute; transform: translateX(-50%); }}
.ratio-ticks span:first-child {{ transform: none; }}
.ratio-ticks span:last-child {{ transform: translateX(-100%); }}
</style>
</head>
<body>
<h1>Snow Report</h1>
<div class="ratio-key" role="img" aria-label="Snowfall to precipitation ratio, {density_norm.vmin:g} to {density_norm.vmax:g}">
<div>Snow / precipitation ratio</div>
<div class="ratio-gradient"></div>
<div class="ratio-ticks">{ratio_ticks}</div>
<small>Black: no precipitation or ratio unavailable</small>
</div>
<p>Updated {updated.strftime('%a %b %d, %I:%M %p %Z')}</p>
<p>{' | '.join(nav)}</p>
{chr(10).join(sections)}
</body>
</html>
'''
    with open(path, 'w', encoding = 'utf-8') as page_file:
        page_file.write(page)

site_summary_dict = {}
############## Import Sites ##############

snotel_sites_df = pd.read_csv(output_dir / 'snotel_sites.csv') # From https://wcc.sc.egov.usda.gov/nwcc/yearcount?network=sntl&state=&counttype=statelist
snotel_sites_df[['name','number']] = snotel_sites_df['site_name'].apply(lambda x: pd.Series(split_name_num(x)))
snotel_sites_df.set_index('name', inplace= True)

site_df = pd.read_csv(output_dir / 'sites.csv')
if 'include' not in site_df.columns:
    raise ValueError('sites.csv must have an include column with True or False for each site')
include_values = site_df['include'].astype('string').str.strip().str.lower()
if not include_values.isin(['true', 'false']).all():
    raise ValueError('The include column in sites.csv must contain only True or False')
site_df['include'] = include_values.eq('true')
site_df[['snotel_sitename','snotel_sitenumber','state','snotel_lat','snotel_lon']] = site_df.apply(lambda x: get_nearest_snotel_site(x['name'],x['lat'],x['lon']), axis = 1)
site_df.set_index('name', inplace = True)
if int(site_df.index.value_counts().max()) > 1:
    raise ValueError('Duplicate Entries in sites.csv file. All names must be unique')

########### Get Snotel Data and Plot ##############
all_sites = site_df.index[site_df['include']].tolist()
if not all_sites:
    raise ValueError('No sites are selected in sites.csv. Set include=True for at least one site.')
for SiteName in all_sites:
    SiteID = site_df.loc[SiteName]['snotel_sitenumber']
    human_snotel_url = f'https://wcc.sc.egov.usda.gov/nwcc/site?sitenum={SiteID}'
    lat = site_df.loc[SiteName]['lat']
    lon = site_df.loc[SiteName]['lon']

    co_sites_df = snotel_sites_df[snotel_sites_df['state'] == 'CO']

    snotel_df = get_snotel_df(SiteName)
    new_snow_24h = get_new_snow(snotel_df)


    ################ NOAA Forecast
    forecast_url = f'https://api.weather.gov/points/{lat},{lon}'
    print('Checking NOAA forecast landing page')
    print(f'    {forecast_url}')
    forecast_landing_json = get_noaa_json(
        forecast_url, SiteName, ['forecastHourly', 'forecastGridData']
    )
    hourly_forecast_url = forecast_landing_json['properties']['forecastHourly']
    print(f'Retrieving NOAA Forecast for {lat}, {lon}')
    print(f'      {hourly_forecast_url}')
    human_noaa_url = f'https://forecast.weather.gov/MapClick.php?lat={lat}&lon={lon}'
    print(f'      For Humans: {human_noaa_url}')
    hourly_forecast_json = get_noaa_json(hourly_forecast_url, SiteName, ['periods'])
    hourly_forecast_df = pd.json_normalize(hourly_forecast_json['properties']['periods'])
    # hourly_forecast_df['startTime'] = pd.to_datetime(hourly_forecast_df['startTime']) # This just quit working
    hourly_forecast_df['startTime'] = pd.to_datetime(hourly_forecast_df['startTime'], utc = True)
    hourly_forecast_df['startTime'] = hourly_forecast_df['startTime'].dt.tz_localize(None) # Remove time zone since snowfall data doesn't have a timezone
    hourly_forecast_df['endTime'] = pd.to_datetime(hourly_forecast_df['endTime'], utc = True)




    grid_data_url = forecast_landing_json['properties']['forecastGridData']
    print('Retrieving NOAA snowfall data')
    print(f'      {grid_data_url}')
    grid_data_json = get_noaa_json(
        grid_data_url,
        SiteName,
        ['snowfallAmount', 'quantitativePrecipitation', 'skyCover', 'probabilityOfPrecipitation'],
    )
    print('     Received snowfall and skycover data')
        
    snowfall_df = pd.json_normalize(grid_data_json['properties']['snowfallAmount']['values'])
    precipitation_df = pd.json_normalize(grid_data_json['properties']['quantitativePrecipitation']['values'])
    skycover_df = pd.json_normalize(grid_data_json['properties']['skyCover']['values'])
    precip_prob_df = pd.json_normalize(grid_data_json['properties']['probabilityOfPrecipitation']['values'])

    print('     Parsing snowfall data')
    snowfall_df['startTime'] = snowfall_df['validTime'].apply(lambda x: parse_time_period2(x)[0])
    snowfall_df['endTime'] = snowfall_df['validTime'].apply(lambda x: parse_time_period2(x)[1])

    print('     Parsing precipitation data')
    precipitation_df['startTime'] = precipitation_df['validTime'].apply(lambda x: parse_time_period2(x)[0])
    precipitation_df['endTime'] = precipitation_df['validTime'].apply(lambda x: parse_time_period2(x)[1])

    print('     Parsing skycover data')
    skycover_df['startTime'] = skycover_df['validTime'].apply(lambda x: parse_time_period2(x)[0])
    skycover_df['endTime'] = skycover_df['validTime'].apply(lambda x: parse_time_period2(x)[1])

    print('     Parsing precip prob data')
    precip_prob_df['startTime'] = precip_prob_df['validTime'].apply(lambda x: parse_time_period2(x)[0])
    precip_prob_df['endTime'] = precip_prob_df['validTime'].apply(lambda x: parse_time_period2(x)[1])



    # Getting hourly snowfall and merging with main df
    print("     Generating hourly snowfall data")
    hourly_snowfall_df = get_hourly_accumulation(snowfall_df, 'snowfall_mm')
    hourly_precipitation_df = get_hourly_accumulation(precipitation_df, 'precipitation_mm')

    noaa_df = hourly_snowfall_df.merge(hourly_forecast_df, on = 'startTime', how = 'inner')
    noaa_df = noaa_df.merge(hourly_precipitation_df, on = 'startTime', how = 'left')

    noaa_df['snowfall_in'] = noaa_df['snowfall_mm'] / 25.4
    noaa_df['total_snowfall_in'] = noaa_df['snowfall_in'].cumsum() # Sums all previous snowfall amounts to give total snowfall
    noaa_df['precipitation_in'] = noaa_df['precipitation_mm'] / 25.4
    noaa_df['total_precipitation_in'] = noaa_df['precipitation_in'].cumsum()
    noaa_df['snow_precip_ratio'] = noaa_df['snowfall_in'] / noaa_df['precipitation_in'].where(noaa_df['precipitation_in'] > 0)
    noaa_df['windSpeed_mph'] = noaa_df['windSpeed'].apply(lambda x: float(x.split(' ')[0]))

    print('Calculating Wind Direction')
    dir_list = ['N','NNW','NW','WNW','W','WSW','SW','SSW','S','SSE','SE','ESE','E','ENE','NE','NNE']
    direction_dict = {}

    noaa_df = noaa_df[noaa_df['windDirection'].isin(dir_list)]
    for i, dir in enumerate(dir_list):
        angle = 22.5*i
        scale = 0.1
        direction_dict[dir] = (scale*math.sin(angle*math.pi/180),-scale*math.cos(angle*math.pi/180))

    noaa_df['wind_x'] = noaa_df['windDirection'].apply(lambda x: direction_dict[x][0])
    noaa_df['wind_y'] = noaa_df['windDirection'].apply(lambda x: direction_dict[x][1])
    noaa_df['total_hours'] = (noaa_df['startTime']-noaa_df['startTime'].min()).dt.total_seconds()/(60*60)

    # Change timezones


    tf = TimezoneFinder()
    timezone_str = tf.timezone_at(lat=lat, lng=lon)
    timezone = pytz.timezone(timezone_str)

    for df in [noaa_df,skycover_df, precip_prob_df]:
        df['startTime_utc'] = pd.to_datetime(df['startTime'], utc = True)
        df['endTime_utc'] = pd.to_datetime(df['endTime'], utc = True)
        df['startTime_local'] = df['startTime_utc'].dt.tz_convert(timezone).dt.tz_localize(None)
        df['endTime_local'] = df['endTime_utc'].dt.tz_convert(timezone).dt.tz_localize(None)

    #Interpolating precip prob df
    precip_prob_df_simple = pd.DataFrame(columns = ['time_local','value'])
    for index, line in precip_prob_df.iterrows():
        current_time = line['startTime_local']
        end_time = line['endTime_local']
        while current_time <= end_time:
            precip_prob_df_simple.loc[len(precip_prob_df_simple)] = [current_time, line['value']]
            current_time += timedelta(hours = 1)

    ### Sunrise and Sunset ####
    sun_df = pd.DataFrame(columns = ['date','sunrise','sunset','next_sunrise'])
    sun = Sun(lat, lon)
    first_sun_date = noaa_df['startTime_local'].min().date() - timedelta(days = 1)
    last_sun_date = noaa_df['startTime_local'].max().date()
    for date in pd.date_range(first_sun_date, last_sun_date).date:
        sunrise = sun.get_sunrise_time(date).astimezone(timezone).replace(tzinfo = None)
        sunset = sun.get_sunset_time(date).astimezone(timezone).replace(tzinfo = None)
        next_sunrise = sun.get_sunrise_time(date + timedelta(days = 1)).astimezone(timezone).replace(tzinfo = None)
        sun_df.loc[len(sun_df)] = [date, sunrise, sunset, next_sunrise]

    today = datetime.now(timezone).replace(tzinfo = None)
    tomorrow = today + timedelta(days = 1)
    two_days = today + timedelta(days = 2)
    noaa_df_24h = noaa_df[noaa_df['startTime_local'].between(today,tomorrow)]
    high_temp = noaa_df_24h['temperature'].max()
    low_temp = noaa_df_24h['temperature'].min()
    average_windspeed = round(noaa_df_24h['windSpeed_mph'].mean())
    wind_direction = noaa_df_24h['windDirection'].mode()[0]
    total_snowfall = round(noaa_df_24h['total_snowfall_in'].max(),1)

    site_summary_dict[SiteName] = {'high_temp': high_temp,
                                   'low_temp': low_temp,
                                   'average_windspeed': average_windspeed,
                                   'wind_direction': wind_direction,
                                   'total_snowfall': total_snowfall,
                                   'new_snow_24h': new_snow_24h,
                                   'noaa_url': human_noaa_url,
                                   'snotel_url': human_snotel_url,
                                   'caic_url': f'https://avalanche.state.co.us/?lat={lat}&lng={lon}'}

    ########### Plotting ##################
    plot_me = True
    if plot_me == True:
        print("plotting")
        fig, ax = plt.subplots(4, sharex=True, figsize = (10, 7), layout = 'constrained', gridspec_kw = {'hspace': 0})

        min_time = noaa_df['startTime_local'].min()
        max_time = noaa_df['startTime_local'].max()

        temp_norm = plt.Normalize(22, 42)

        temp_plot = plot_brushstroke(ax[0], noaa_df['startTime_local'], noaa_df['temperature'], noaa_df['temperature'], temp_norm, 'coolwarm', utc_times = noaa_df['startTime_utc'])
        ax[0].set_xlim(min_time, max_time)
        ax[0].set_ylabel('Temperature (F)')
        ax[0].scatter(x = sun_df.sunrise, y = [noaa_df['temperature'].min()-5 for n in range(len(sun_df))], marker='$\u263C$', c = 'gold')
        ax[0].scatter(x = sun_df.sunset, y = [noaa_df['temperature'].min()-5 for n in range(len(sun_df))], marker='$\u263E$')



        snowfall_plot = plot_brushstroke(ax[1], noaa_df['startTime_local'], noaa_df['total_snowfall_in'], noaa_df['snow_precip_ratio'], density_norm, density_cmap, label = 'Accumulated snowfall', utc_times = noaa_df['startTime_utc'])
        snowfall_plot.set_zorder(4)
        precipitation_line, = ax[1].plot(noaa_df['startTime_local'], noaa_df['total_precipitation_in'], c = tab10(0), label = 'Accumulated precipitation')
        ax[1].set_xlim(min_time, max_time)
        ax[1].set_ylabel('Accumulation (in)')

        ax11 = ax[1].twinx()
        ax11.set_zorder(ax[1].get_zorder() + 1)
        ax11.patch.set_visible(False)
        # Draw snowfall above both lines while keeping its accumulation-axis scale.
        snowfall_plot.remove()
        snowfall_plot.set_transform(ax[1].transData)
        ax11.add_collection(snowfall_plot, autolim = False)
        snowfall_rate_line, = ax11.plot(noaa_df['startTime_local'], noaa_df['snowfall_in'], c = '#ffb366', label = 'Snowfall Rate')
        ax11.fill_between(noaa_df['startTime_local'], noaa_df['snowfall_in'], 0, color = '#ffb366', alpha = 0.12)
        ax11.set_ylabel('Snowfall Rate (in/h)', color = '#ffb366')
        ax11.tick_params(axis = 'y', labelcolor = '#ffb366')
        label_line_near_right(precipitation_line, 'Precipitation', position = 0.8, ha = 'right')
        label_line_near_right(snowfall_rate_line, 'Snowfall Rate')

        for axis in ax:
            plt.grid(True)
            axis.grid(which='major', color='#DDDDDD', linewidth=0.8)
            axis.grid(which='minor', color='#EEEEEE', linestyle=':', linewidth=0.5)

        skycover_df.plot(x = 'startTime_local', y = 'value', ax = ax[2], label = 'Skycover', c = '#a3a3a3', x_compat = True, legend = False)
        ax[2].fill_between(skycover_df['startTime_local'], skycover_df['value'], 0, color='#a3a3a3', alpha=0.3)
        ax[2].fill_between(skycover_df['startTime_local'], skycover_df['value'], 100, color='#6bc9ff', alpha=0.3)
        ax[2].set_ylabel('Skycover (%)')

        wind_norm = plt.Normalize(0,30)
        idx = mpl.dates.date2num(noaa_df['startTime_local'])
        ax[3].quiver(idx, noaa_df['windSpeed_mph'],noaa_df['wind_x'],noaa_df['wind_y'],noaa_df['windSpeed_mph'], norm = wind_norm)
        ax[3].set_ylabel('Wind Speed (mph)')
        ax[3].set_ylim(0,noaa_df['windSpeed_mph'].max()+ 5)

        date_format = mdates.DateFormatter("%a, %m-%d")
        ax[3].xaxis.set_major_formatter(date_format)

        ax22 = ax[2].twinx()
        # precip_prob_df_simple.plot(x = 'time_local', y = 'value', ax = ax[4], label = 'probabilityOfPrecipitation', c = '#a3a3a3', x_compat = True, legend = False)
        ax22.fill_between(precip_prob_df_simple['time_local'], precip_prob_df_simple['value'], 0, facecolor = '#6bc9ff', alpha = 0.12, hatch = 'OO', edgecolor='#005791')
        # ax[4].fill_between(precip_prob_df_simple['time_local'], precip_prob_df_simple['value'], 100, color='#6bc9ff', alpha=0.3)
        ax22.set_ylabel('Precip (%)')
        ax22.set_ylim(0,100)
        labelLines(ax22.get_lines(), zorder=2.5, align = True, xvals = [0.5], yoffsets=[0.15])

        for index, row in sun_df.iterrows():
            sunset = row['sunset']
            next_sunrise = row['next_sunrise']
            for axis in ax:
                axis.axvspan(sunset, next_sunrise, facecolor='gray', alpha=0.07)

        fig2, ax2 = plt.subplots()
        fig2.suptitle(f'Snotel Report for {SiteName}')
        fig2.set_figwidth(15)
        snotel_df.plot.bar(x = 'Date', y = 'snow_depth_in', 
                        ylim = (snotel_df['snow_depth_in'].min()-1,snotel_df['snow_depth_in'].max()+1),
                        ax = ax2,
                        color = list(snotel_df['color']), legend = False)
        ax2.set_ylabel('Snow Depth (in)')
        ax2.tick_params(axis='x', labelsize=6)

        fig2.tight_layout()


        

        print('CAIC:',f'https://avalanche.state.co.us/?lat={lat}&lng={lon}')
        print('High:',high_temp, 'F')
        print('Low:',low_temp, 'F')
        print('Wind:',average_windspeed, 'mph',wind_direction)
        print('Predicted Snowfall:',total_snowfall,'inches')
        print('New Snow since yesterday 12AM:',new_snow_24h, 'inches')

        fig.suptitle(f'Weather for {SiteName}')
        fig.colorbar(snowfall_plot, ax = ax, label = 'Snow / precip ratio', ticks = [1, 10, 20, 30], fraction = 0.025, pad = 0.08, shrink = 0.25, aspect = 10, anchor = (0, 2/3))
        plt.grid(True)
        date_format = mdates.DateFormatter('%Y-%m-%d')  # Specify the desired format

        caic_url = f'https://avalanche.state.co.us/?lat={lat}&lng={lon}'


        ########### Unique to Snotel_Simple.py ###########
        fig.savefig(output_dir / f'daily_forecast_{SiteName}.png',dpi = 300)
        fig2.savefig(output_dir / f'daily_snotel_report_{SiteName}.png',dpi = 300)
        plt.close(fig)
        plt.close(fig2)

page_path = output_dir / 'index.html'
write_web_page(site_summary_dict, page_path)

print(f'Website saved to {page_path}')
if not args.no_show:
    if not webbrowser.open(page_path.as_uri()):
        raise RuntimeError(f'Could not open a browser. Open {page_path} manually to view the charts.')

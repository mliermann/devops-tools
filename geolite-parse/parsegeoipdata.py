#!/usr/bin/python

import requests
import csv
from zipfile import ZipFile
import os
from shutil import copyfile, rmtree
import itertools
from operator import itemgetter
import sys

MM_BASEURL = "https://download.maxmind.com/app/geoip_download"
MM_EDITION_ID = "GeoLite2-City-CSV"
MM_LICENSE_KEY = "E8oaagqAhzNmzsQe"
MM_SUFFIX = "zip"

dir_path = os.path.dirname(os.path.realpath(__file__))

GEODATA_FILE = "geodata.zip"
GEODATA_DIR = "geodata"

if os.path.isfile(os.path.join(dir_path, GEODATA_FILE)):
    os.remove(os.path.join(dir_path, GEODATA_FILE))

reqPayload = {'edition_id': MM_EDITION_ID, 'license_key': MM_LICENSE_KEY, 'suffix': MM_SUFFIX}

geodataFile = requests.get(MM_BASEURL, params=reqPayload)

open(GEODATA_FILE, 'wb').write(geodataFile.content)

with ZipFile(GEODATA_FILE, 'r') as zipObj:
    zipObj.extractall(GEODATA_DIR)

dataSubdir = os.listdir(GEODATA_DIR)[0]

copyfile(os.path.join(dir_path, GEODATA_DIR, dataSubdir, 'GeoLite2-City-Locations-en.csv'), os.path.join(dir_path, 'GeoLite2-City-Locations-en.csv'))
copyfile(os.path.join(dir_path, GEODATA_DIR, dataSubdir, 'GeoLite2-City-Blocks-IPv4.csv'), os.path.join(dir_path, 'GeoLite2-City-Blocks-IPv4.csv'))

rmtree(os.path.join(dir_path, GEODATA_DIR))
os.remove(os.path.join(dir_path, GEODATA_FILE))

# we have input files and have cleaned up - now we can process

geoData = []
with open('GeoLite2-City-Locations-en.csv') as csv_file:
    csv_reader = csv.DictReader(csv_file)
    for row in csv_reader:
        myData = {'country_iso_code': row['country_iso_code'], 'geoname_id': row['geoname_id']}
        geoData.append(myData)

geoData = sorted(geoData, key=itemgetter('country_iso_code'))

geoDataProcessed = []

for key, value in itertools.groupby(geoData, key=itemgetter('country_iso_code')):
    myGeoData = {}
    myGeoData['country_iso_code'] = key
    geoNames = []
    for i in value:
        geoNames.append(i.get('geoname_id'))
    myGeoData['geo_name_ids'] = geoNames
    geoDataProcessed.append(myGeoData)

# now we have a sorted, iterable list of country ISO codes and the geoname_ids associated with each, which we can use
#   to drive a loop to generate the desired output files

# load networks data into dict
networkData = {}
with open('GeoLite2-City-Blocks-IPv4.csv') as csv_file:
    csv_reader = csv.DictReader(csv_file)
    for row in csv_reader:
        networkData[row['geoname_id']] = row['network']

try:
    os.makedirs('outputfiles')
except Exception, e:
    print e
    sys.exit()

for i in geoDataProcessed:
    if i['country_iso_code'] != "":
        thisCountry = i['country_iso_code']
        geonameList = i['geo_name_ids']
        thisOutfile = os.path.join(os.getcwd(),'outputfiles',str(thisCountry))
        netList = []
        for geoname in geonameList:
            if geoname in networkData:
                netBlock = networkData[geoname]
                netList.append(netBlock)
            else:
                print "Geoname %s not found - faulty data?" % geoname
        with open(thisOutfile, "wb") as outFile:
            for i in netList:
                outFile.write(i + "\n")
    else:
        print "Skipped faulty data set."

print "All done!"






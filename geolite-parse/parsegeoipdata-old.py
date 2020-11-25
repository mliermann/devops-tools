#!/usr/bin/python

from __future__ import print_function
import requests
import csv
from zipfile import ZipFile
import os
from shutil import copyfile, rmtree
import itertools
from operator import itemgetter
import sys
import logging

MM_BASEURL = "https://download.maxmind.com/app/geoip_download"
MM_EDITION_ID = "GeoLite2-City-CSV"
MM_LICENSE_KEY = "E8oaagqAhzNmzsQe"
MM_SUFFIX = "zip"
GEODATA_FILE = "geodata.zip"
GEODATA_DIR = "geodata"
OK = "OK"
ERR = "ERR"
NULL = "null"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"

dir_path = os.path.dirname(os.path.realpath(__file__))

def logWriter(logString, logLevel=INFO):
    """
    write logString to specified logLevel of configured log file
    :param logString: string to write to log
    :param logLevel: a log level (INFO, WARNING, ERROR) - defaults to INFO
    :return: OK or ERR
    """
    print(logLevel, logString)
    if logLevel == DEBUG:
        logging.debug(logString)
    if logLevel == INFO:
        logging.info(logString)
    if logLevel == WARNING:
        logging.warning(logString)
    if logLevel == ERROR:
        logging.error(logString)
    if logLevel == CRITICAL:
        logging.critical(logString)
    else:
        return ERR
    return OK


# set up logging
logBasename = str(os.path.basename(__file__)).rstrip(".py")
logFilename = logBasename + ".log"
logging.basicConfig(filename=logFilename, level=logging.INFO, format='%(asctime)s %(message)s')
logWriter("Program started", INFO)

# delete old geodata directory of it exists
if os.path.isfile(os.path.join(dir_path, GEODATA_FILE)):
    os.remove(os.path.join(dir_path, GEODATA_FILE))
    logWriter("Found & cleaned up old geodata file %s" % GEODATA_FILE)

# retrieve geodata zip from upstream, write to disk, and extract
reqPayload = {'edition_id': MM_EDITION_ID, 'license_key': MM_LICENSE_KEY, 'suffix': MM_SUFFIX}
try:
    geodataFile = requests.get(MM_BASEURL, params=reqPayload)
except Exception as e:
    logWriter("failed to retrieve data from URL: %s" % e, ERROR)
    sys.exit(1)
logWriter("retrieved geodata zip file from Maxmind")
logWriter("directory contents now: %s" % os.listdir(os.curdir))
open(GEODATA_FILE, 'wb').write(geodataFile.content)
try:
    with ZipFile(GEODATA_FILE, 'r') as zipObj:
        zipObj.extractall(GEODATA_DIR)
except Exception as e:
    logWriter("could not unzip geodata file: %s" % e, ERROR)
    sys.exit()
logWriter("extracted %s to %s" % (GEODATA_FILE, GEODATA_DIR))
logWriter("directory contents now: %s" % os.listdir(os.curdir))
# copy the two CSVs we actually need to process & clean up the rest
dataSubdir = os.listdir(GEODATA_DIR)[0]
copyfile(os.path.join(dir_path, GEODATA_DIR, dataSubdir, 'GeoLite2-City-Locations-en.csv'),
         os.path.join(dir_path, 'GeoLite2-City-Locations-en.csv'))
copyfile(os.path.join(dir_path, GEODATA_DIR, dataSubdir, 'GeoLite2-City-Blocks-IPv4.csv'),
         os.path.join(dir_path, 'GeoLite2-City-Blocks-IPv4.csv'))
rmtree(os.path.join(dir_path, GEODATA_DIR))
os.remove(os.path.join(dir_path, GEODATA_FILE))
logWriter("moved two required CSVs into working directory and deleted unneeded files...")
# we have input files and have cleaned up - now we can process
logWriter("processing file GeoLite2-City-Locations-en.csv to generate table of ISO codes and associated geoname IDs")
geoData = []
with open('GeoLite2-City-Locations-en.csv') as csv_file:
    csv_reader = csv.DictReader(csv_file)
    logWriter("step 1: extracting just ISO code / geoname ID pairs from GeoLite2-City-Locations-en.csv")
    count = 0
    ncCount = 0
    for row in csv_reader:
        if row['country_iso_code'] != "":
            myData = {'country_iso_code': row['country_iso_code'], 'geoname_id': row['geoname_id']}
            count += 1
        else:
            myData = {'country_iso_code': 'nocountry', 'geoname_id': row['geoname_id']}
            ncCount += 1
        geoData.append(myData)
logWriter("Found %s raw records with country ISO codes and %s raw records with no ISO code" % (count, ncCount))
logWriter("generated table with %s elements" % len(geoData))
logWriter("step 2: de-duplicating and aggregating raw data table")
geoData = sorted(geoData, key=itemgetter('country_iso_code'))
geoDataProcessed = []
for key, value in itertools.groupby(geoData, key=itemgetter('country_iso_code')):
    myGeoData = {}
    myGeoData['country_iso_code'] = key
    logWriter("aggregating entries for country ISO code %s" % key)
    geoNames = []
    for i in value:
        geoNames.append(i.get('geoname_id'))
    myGeoData['geo_name_ids'] = geoNames
    logWriter("found these geoname_ids for ISO code %s: %s" % (key, geoNames))
    logWriter("ISO code %s has %s geoname IDs associated with it." % (key, len(geoNames)))
    geoDataProcessed.append(myGeoData)
# now we have a sorted, iterable list of country ISO codes and the geoname_ids associated with each, which we can use
#   to drive a loop to generate the desired output files

# load networks data into dict
# NB - there is a one-to-many relationship between geoname_id and network in the below CSV file
#       so that needs to be catered for in the code
#   change 1: amended code to append IP network block to list rather than map to dict value
logWriter("loading networks data file %s" % 'GeoLite2-City-Blocks-IPv4.csv')
networkData = {}
with open('GeoLite2-City-Blocks-IPv4.csv') as csv_file:
    csv_reader = csv.DictReader(csv_file)
    rowCount = 0
    for row in csv_reader:
        if row['geoname_id'] in networkData:
            networkData[row['geoname_id']].append(row['network'])
        else:
            networkData[row['geoname_id']] = []
            networkData[row['geoname_id']].append(row['network'])
        rowCount += 1
    logWriter("processed %s rows of network ID data" % rowCount)

try:
    os.makedirs('outputfiles')
except Exception as e:
    logWriter("could not create output directory: %s" % e, ERROR)
    sys.exit(1)

# set up a container for data we could not process, for verification
couldNotProcess = []
for i in geoDataProcessed:
    if i['country_iso_code'] != "":
        thisCountry = i['country_iso_code']
        geonameList = i['geo_name_ids']
        thisOutfile = os.path.join(os.getcwd(),'outputfiles',("%s.txt" % str(thisCountry)))
        netList = []
        for geoname in geonameList:
            if geoname in networkData:
                netBlock = networkData[geoname]
                for k in netBlock:
                    netList.append(k)
            else:
                problemData = {}
                problemData['country_iso_code'] = i['country_iso_code']
                problemData['geoname_id'] = geoname
                couldNotProcess.append(problemData)
        with open(thisOutfile, "wb") as outFile:
            for j in netList:
                outFile.write(j + "\n")
    else:
        logWriter("Skipped faulty data set; raw data: %s" % i, ERROR)

# log the data we could not process
if len(couldNotProcess) > 0:
    logWriter("Could not find network ranges for the following geoname IDs:", ERROR)
    with open('unresolved.csv', 'wb') as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["country_iso_code", "geoname_id"])
        for i in sorted(couldNotProcess):
            logWriter("Country: %s - geoname ID %s" % (i['country_iso_code'], i['geoname_id']))
            writer.writerow([i['country_iso_code'], i['geoname_id']])

logWriter("program run complete.")






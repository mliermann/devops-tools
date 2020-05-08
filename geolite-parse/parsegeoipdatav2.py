#!/usr/bin/python

import requests
import csv
from zipfile import ZipFile
import os
from shutil import copyfile, rmtree
import itertools
from operator import itemgetter
import sys
import logging
import optparse
import pprint

MM_BASEURL = "https://download.maxmind.com/app/geoip_download"
MM_EDITION_ID = "GeoLite2-City-CSV"
MM_LICENSE_KEY = "E8oaagqAhzNmzsQe"
MM_SUFFIX = "zip"
GEODATA_DIR = "geodata"
OK = "OK"
ERR = "ERR"
NULL = "null"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"

# get current directory for later file & path operations
dir_path = os.path.dirname(os.path.realpath(__file__))


def makeParser():
    """
    create command-line parser instance
    :return: OptionParser instance
    """
    myParser = optparse.OptionParser(usage="Usage: parsegeoipdatav2.py [options]")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-u', '--url', action='store', dest="mmUrl", help="URL for Elasticsearch cluster",
                        default=MM_BASEURL)
    myParser.add_option('-e', '--edition', action='store', default=MM_EDITION_ID, dest="mmEdition",
                        help="edition ID for Maxmind data")
    myParser.add_option('-l', '--license', dest="mmLicense", action="store", default=MM_LICENSE_KEY,
                        help="license key for Maxmind")
    myParser.add_option('-s', '--suffix', dest="mmSuffix", action="store", default=MM_SUFFIX,
                        help="format suffix for download")
    myParser.add_option('-w', '--workdir', dest="mmWorkdir", action="store", default=GEODATA_DIR,
                        help="working directory to extract MM GeoData fileset")
    return myParser


def logWriter(logString, logLevel=INFO):
    """
    write logString to specified logLevel of configured log file
    :param logString: string to write to log
    :param logLevel: a log level (INFO, WARNING, ERROR) - defaults to INFO
    :return: OK or ERR
    """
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


def newLocParser(locationFile):
    """
    parse location file from CSV
    :param locationFile: CSV locations file from Maxmind
    :return:
    """
    logWriter("processing file %s to generate table of ISO codes and associated geoname IDs" % locationFile)
    # OMFG kludge warning - have to precreate list with enough elements so each geoname_id can serve as an index
    #   hopefully preinitialising with None means this will not blow away too much memory
    theData = [None]*20000000
    with open(locationFile) as csvFile:
        csvReader = csv.DictReader(csvFile)
        logWriter("step 1: extracting just ISO code / geoname ID pairs from %s" % locationFile)
        count = 0
        ncCount = 0
        for row in csvReader:
            if row['country_iso_code'] != "":
                if row['subdivision_1_iso_code'] != "":
                    myData = {'country_iso_code': row['country_iso_code'],
                              'state_iso_code': row['subdivision_1_iso_code']}
                    count += 1
                else:
                    myData = {'country_iso_code': row['country_iso_code'], 'state_iso_code': 'nostate'}
                    count += 1
            else:
                if row['subdivision_1_iso_code'] != "":
                    myData = {'country_iso_code': 'nocountry', 'state_iso_code': row['subdivision_1_iso_code']}
                    ncCount += 1
                else:
                    myData = {'country_iso_code': 'nocountry', 'state_iso_code': 'nostate'}
            theData[int(row['geoname_id'])] = myData
        logWriter("Found %s raw records with country ISO codes and %s raw records with no ISO code" % (count, ncCount))
        logWriter("generated table with %s elements" % (count + ncCount))
    return theData


def parseNetworkFile(networkFile):
    """
    parses IP blocks file from CSV
    :param networkFile: IP network blocks file from Maxmind
    :return: list of dicts {geoname ID, IP block}
    """
    logWriter("loading networks data file %s" % networkFile)
    networkData = []
    with open(networkFile) as csv_file:
        csv_reader = csv.DictReader(csv_file)
        rowCount = 0
        for row in csv_reader:
            geoBlock = {}
            if row['geoname_id'] != "":
                geoBlock['geoname_id'] = row['geoname_id']
                geoBlock['network'] = row['network']
                networkData.append(geoBlock)
                rowCount += 1
            else:
                if row['registered_country_geoname_id'] != "":
                    geoBlock['geoname_id'] = row['registered_country_geoname_id']
                    logWriter("found network dataset with no geoname_id", INFO)
                    logWriter("substituted: %s" % row['registered_country_geoname_id'], INFO)
                    geoBlock['network'] = row['network']
                    networkData.append(geoBlock)
                    rowCount += 1
                elif row['represented_country_geoname_id'] != "":
                    geoBlock['geoname_id'] = row['represented_country_geoname_id']
                    logWriter("found network dataset with no geoname_id", INFO)
                    logWriter("substituted: %s" % row['represented_country_geoname_id'], INFO)
                    geoBlock['network'] = row['network']
                    networkData.append(geoBlock)
                    rowCount += 1
                else:
                    logWriter("skipping network dataset with no parseable geoname_id", INFO)
                    logWriter("raw data: %s" % row)
        logWriter("processed %s rows of network ID data" % rowCount)
    return networkData


#parse command-line arguments
myParser = makeParser()
(myOpts, myArgs) = myParser.parse_args()
# set up logging
logBasename = str(os.path.basename(__file__)).rstrip(".py")
logFilename = logBasename + ".log"
logging.basicConfig(filename=logFilename, level=logging.INFO, format='%(asctime)s %(message)s')
logWriter("Program started", INFO)

geoFile=(myOpts.mmWorkdir + ".zip")
# delete old geodata directory of it exists
if os.path.isfile(os.path.join(dir_path, geoFile)):
    os.remove(os.path.join(dir_path, geoFile))
    logWriter("Found & cleaned up old geodata file %s" % geoFile)

# retrieve geodata zip from upstream, write to disk, and extract
reqPayload = {'edition_id': myOpts.mmEdition, 'license_key': myOpts.mmLicense, 'suffix': myOpts.mmSuffix}
try:
    geodataFile = requests.get(myOpts.mmUrl, params=reqPayload)
except Exception as e:
    logWriter("failed to retrieve data from URL: %s" % e, ERROR)
    sys.exit(1)
logWriter("retrieved geodata zip file from Maxmind")
logWriter("directory contents now: %s" % os.listdir(os.curdir))
open(geoFile, 'wb').write(geodataFile.content)
try:
    with ZipFile(geoFile, 'r') as zipObj:
        zipObj.extractall(myOpts.mmWorkdir)
except Exception as e:
    logWriter("could not unzip geodata file: %s" % e, ERROR)
    sys.exit()
logWriter("extracted %s to %s" % (geoFile, myOpts.mmWorkdir))
logWriter("directory contents now: %s" % os.listdir(os.curdir))
# copy the two CSVs we actually need to process & clean up the rest
dataSubdir = os.listdir(myOpts.mmWorkdir)[0]
copyfile(os.path.join(dir_path, myOpts.mmWorkdir, dataSubdir, 'GeoLite2-City-Locations-en.csv'),
         os.path.join(dir_path, 'GeoLite2-City-Locations-en.csv'))
copyfile(os.path.join(dir_path, myOpts.mmWorkdir, dataSubdir, 'GeoLite2-City-Blocks-IPv4.csv'),
         os.path.join(dir_path, 'GeoLite2-City-Blocks-IPv4.csv'))
rmtree(os.path.join(dir_path, myOpts.mmWorkdir))
os.remove(os.path.join(dir_path, geoFile))
logWriter("moved two required CSVs into working directory and deleted unneeded files...")
# we have input files and have cleaned up - now we can process
logWriter("processing file GeoLite2-City-Locations-en.csv to generate table of ISO codes and associated geoname IDs")
geoData = newLocParser('GeoLite2-City-Locations-en.csv')
# at this point, geoData is a list using geoname_id as list index, each list item is dict {country ISO, state ISO}
# when processing over IP blocks file, append IP block as list item to appropriate dict

networkData = parseNetworkFile('GeoLite2-City-Blocks-IPv4.csv')
# create output directories to hold results
try:
    os.makedirs('outputfiles')
except Exception, e:
    logWriter("could not create output directory: %s" % e, ERROR)
    sys.exit()

# set up a container for data we could not process, for verification
couldNotProcess = []

for i in networkData:
    if i['geoname_id'] != "":
        if "networks" in geoData[int(i['geoname_id'])].keys():
            geoData[int(i['geoname_id'])]['networks'].append(i['network'])
        else:
            geoData[int(i['geoname_id'])]['networks'] = []
            geoData[int(i['geoname_id'])]['networks'].append(i['network'])
    else:
        logWriter("found IP blocks record with no geoname_id", ERROR)
        logWriter("raw data: %s" % i)

# filter out nulls
geoData = filter(None, geoData)

for i in geoData:
    # remember we need to treat US differently here
    if i['country_iso_code'] != "" and i['country_iso_code'] != "US":
        thisCountry = i['country_iso_code']
        thisOutfile = os.path.join(os.getcwd(),'outputfiles',("%s.txt" % str(thisCountry)))
        netList = []
        if 'networks' in i:
            for network in i['networks']:
                netList.append(network)
        with open(thisOutfile, "ab") as outFile:
            for j in netList:
                outFile.write(j + "\n")
    elif i['country_iso_code'] != "" and i['country_iso_code'] == "US":
        # do per-state output files here
        thisCountry = i['country_iso_code']
        thisState = i['state_iso_code']
        if 'networks' in i:
            networkList = i['networks']
        else:
            networkList = []
        thisOutfile = os.path.join(os.getcwd(), 'outputfiles', ("%s-%s.txt" % (str(thisCountry), str(thisState))))
        netList = []
        for network in networkList:
            netList.append(network)
        with open(thisOutfile, "ab") as outFile:
            for j in netList:
                outFile.write(j + "\n")
    else:
        logWriter("Skipped faulty data set; raw data: %s" % i, ERROR)

logWriter("program run complete.")
sys.exit()






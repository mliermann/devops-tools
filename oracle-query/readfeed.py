#!/usr/bin/python
"""
readfeed.py:    script to consume Oracle XML-format data feed, parse data, and insert into Elasticsearch
                Michael Liermann (michael.liermann@playsafesa.com), April of the Plague Year
"""

# module imports
import logging
import argparse
import requests
import sys
import xmltodict
import json
from datetime import datetime
import urllib3
import os

# define some constants
DATA_URL = "http://info.pantelotteriet.net/grafana_data.xsql"
DATA_PW = "d345erNQW5"
ES_URL =  "cluster.cloud.donira.playsafetech.net"
ES_CERT = "elastic.crt"
ES_KEY = "elastic.key"
ES_PORT = 31200
OK = "OK"
ERR = "ERR"
LOGFILE = "readfeed.log"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"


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


def makeParser():
    """
    construct better command-line parser with subcommands
    :return: argparse instance
    """
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-v', '--verbose', action='store_true', dest="verbose", default=False, help="verbose mode")
    myParser.add_argument('-u', '--url', action='store', dest="dataUrl", help="URL for data feed")
    myParser.add_argument('-a', '--auth', action='store_true', dest="auth", default=False, help="use auth for data feed")
    myParser.add_argument('-P', '--password', action='store', dest="dataPass", help="password for data feed")
    myParser.add_argument('-e', '--esurl', action='store', dest="esUrl", help="URL of Elasticsearch instance")
    myParser.add_argument('-p', '--esport', action='store', dest="esPort", help="Elasticsearch port")
    myParser.add_argument('-c', '--cert', action='store', dest="sslCert", help="SSL client cert for Elasticsearch")
    myParser.add_argument('-k', '--key', action='store', dest="sslKey", help="key for above SSL cert")
    myParser.add_argument('-i', '--index', action='store', dest="esIndex", help="index to write data to in ES")
    return myParser


def curlQuery(esUrl, esPort, esClientCert, esClientKey):
    """
    connect to ES instance, run query, return result set
    uses Requests (libcurl) instead of ES client library due to SSL cert auth issues
    :param esUrl: URL of Elasticsearch server (may contain protocol & port)
    :param esPort: port of Elasticsearch instance
    :param esClientCert: client cert fro SSL auth
    :param esClientKey: keyfile for the above
    :return: result set, or ERR if query fails / connection fails / no results found
    """
    searchUrl = "https://%s:%s/_cat/indices?pretty=true" % (esUrl, esPort)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False)
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    results = response.text
    return results


def postData(esUrl, esPort, esClientCert, esClientKey, esIndex, esData, verbose=False):
    """
    POST data to specified ES endpoint
    :param esUrl: Elasticsearch server URL
    :param esPort: listening port for Elasticsearch
    :param esClientCert: client cert for SSL auth
    :param esClientKey: key file for client cert
    :param esIndex: index to post data to
    :param esData: data to write, in JSON format
    :return: OK or ERR
    """
    postUrl = "https://%s:%s/%s/plstats" % (esUrl, esPort, esIndex)
    try:
        result = requests.post(postUrl, cert=(esClientCert, esClientKey), verify=False, data=esData)
    except Exception as e:
        logWriter("error posting data to ES: %s" % e, CRITICAL)
        return ERR
    if verbose:
        logWriter("%s: %s" % (result.status_code, result.text), INFO)
    return OK


def main():
    """
    main function
    :return: OK or ERR
    """
    # suppress SSL verification warnings
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)
    # init command-line parser & parse args
    myParser = makeParser()
    myOpts = myParser.parse_args()
    if myOpts.esUrl is None or myOpts.dataUrl is None or myOpts.esUrl is None:
        myParser.print_help()
        return ERR
    if myOpts.auth and myOpts.dataPass is None:
        myParser.print_help()
        return ERR
    # assemble client cert and client key paths, check whether they exist & are reachable
    if not os.path.isfile(myOpts.sslCert) or not os.path.isfile(myOpts.sslKey):
        logWriter("path to client SSL certs does not exist - cannot continue, exiting!", CRITICAL)
        return ERR
    # verified that cert and key exist, now do the query
    reqPayload = {'pwd': myOpts.dataPass}
    try:
        r = requests.get(myOpts.dataUrl, params=reqPayload)
    except Exception as e:
        logWriter(("error retrieving data feed from URL %s: %s" % (myOpts.dataUrl, e)), CRITICAL)
        return ERR
    parsedData = xmltodict.parse(r.text)
    activeShops = int(parsedData['GRAFANA']['DATA']['ACTIVE_SHOPS'])
    ticketsSold = int(parsedData['GRAFANA']['DATA']['TICKETS_TODAY'])
    if myOpts.verbose:
        print("%s tickets sold at %s active shops" % (ticketsSold, activeShops))
        print("###################")
        print("Testing Elasticsearch connection using SSL client cert auth to write data...")
    myData = {}
    myData['timestamp'] = str(datetime.utcnow().replace(microsecond=0))
    myData['active_shops'] = activeShops
    myData['tickets_sold'] = ticketsSold
    if postData(myOpts.esUrl, myOpts.esPort, myOpts.sslCert, myOpts.sslKey, myOpts.esIndex, json.dumps(myData)) == ERR:
        logWriter("failed to index metrics to Elasticsearch", CRITICAL)
        return ERR
    return OK


if __name__ == '__main__':
    if main() == OK:
        print("OK")
        sys.exit(0)
    print("FAIL")
    sys.exit(1)


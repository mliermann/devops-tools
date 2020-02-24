#!/usr/bin/python2
"""
esquery-certauth.py:    script to perform Elasticsearch queries and return count of results
                        variant with client cert authentication
                        for use with Zabbix, Nagios, and similar
                        Michael Liermann, PSSA 2020
                        v1.1 - make path to SSL client cert a command-line parameter
"""

# module imports
import optparse
import sys
import logging
import os
import requests
import json
import urllib3

# define constants
OK="OK"
ERR="ERR"
LOGFILE = os.path.join(os.getcwd(), os.path.basename(__file__).rstrip(".py") + ".log")
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"


def logWriter(logString, logLevel):
    """
    write logString to specified logLevel of configured log file
    :param logString: string to write to log
    :param logLevel: a log level (INFO, WARNING, ERROR)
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
    create command-line parser instance
    :return: OptionParser instance
    """
    myParser = optparse.OptionParser(usage="Usage: esquery-certauth.py [options]")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-u', '--url', action='store', dest="esUrl", help="URL for Elasticsearch cluster")
    myParser.add_option('-p', '--port', action='store', default=9200, type=int, dest="esPort",
                        help="port for ES cluster (default 9200")
    myParser.add_option('-q', '--query', dest="esQuery", action="store", help="query string")
    myParser.add_option('-i', '--index', dest="esIndex", action="store", help="ES index to query")
    myParser.add_option('-f', '--field', dest="esField", action="store", help="field to search against")
    myParser.add_option('-c', '--certpath', action='store', dest='certPath', help='path to client SSL certificate')
    myParser.add_option('-C', '--certname', action='store', dest='certBaseName', help='base name of SSL cert chain')
    return myParser


def curlQuery(esUrl, esPort, esIndex, esField, esQuery, esClientCert, esClientKey):
    """
    connect to ES instance, run query, return result set
    uses Requests (libcurl) instead of ES client library due to SSL cert auth issues
    :param esUrl: URL of Elasticsearch server (may contain protocol & port)
    :param esPort: port of Elasticsearch instance
    :param esIndex: index to query
    :param esField: field to query
    :param esQuery: query string to search for
    :return: result set, or ERR if query fails / connection fails / no results found
    """
    query = json.dumps({
        "query": {
            "match_phrase": {
                "%s" % esField: esQuery
            }
        }
    })
    searchUrl = "https://%s:%s/%s/_search" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query)
    except Exception, e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    results=json.loads(response.text)
    return results


### main
# suppress SSL verification warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
# set up logging
logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
logWriter("Program started", INFO)
# init command-line parser & parse args
myParser = makeParser()
(myOpts, myArgs) = myParser.parse_args()
if myOpts.esUrl is None:
    myParser.print_help()
    sys.exit(1)
# assemble client cert and client key paths, check whether they exist & are reachable
if not os.path.isdir(myOpts.certPath):
    logWriter("path to client SSL certs does not exist - cannot continue, exiting!", CRITICAL)
    sys.exit(1)
esClientCert = os.path.join(myOpts.certPath, myOpts.certBaseName) + ".crt"
esClientKey = os.path.join(myOpts.certPath, myOpts.certBaseName) + ".key"
if not os.path.isfile(esClientCert) or not os.path.isfile(esClientKey):
    logWriter("client SSL cert and/or key does not exist - cannot continue, exiting!", CRITICAL)
    sys.exit(1)
# verified that cert and key exist, now do the query
resultSet = curlQuery(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esField, myOpts.esQuery,
                      esClientCert, esClientKey)
if resultSet == ERR:
    print "Query failed."
    sys.exit(1)
queryHits = resultSet['hits']['total']
print queryHits
sys.exit()



#!/usr/bin/python2
"""
esquery.py:     script to perform Elasticsearch queries and return count of results
                for use with Zabbix, Nagios, and similar
                Michael Liermann, PSSA 2020
"""

# module imports
import optparse
import elasticsearch
import datetime
import sys
import logging
import os

# define constants
OK="OK"
ERR="ERR"
LOGFILE = os.path.basename(__file__).rstrip(".py") + ".log"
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
    myParser = optparse.OptionParser(usage="Usage: esquery.py [options]")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-u', '--url', action='store', dest="esUrl", help="URL for Elasticsearch cluster")
    myParser.add_option('-p', '--port', action='store', default=9200, type=int, dest="esPort",
                        help="port for ES cluster (default 9200")
    myParser.add_option('-q', '--query', dest="esQuery", action="store", help="query string")
    myParser.add_option('-i', '--index', dest="esIndex", action="store", help="ES index to query")
    myParser.add_option('-f', '--field', dest="esField", action="store", help="field to search against")
    myParser.add_option('-n', '--namespace', dest='esNamespace', action='store',
                        help="namespace to query", default="all")
    return myParser


def doQuery(esUrl, esPort, esIndex, esField, esQuery):
    """
    connect to ES instance, run query, return result set
    :param esUrl: URL of Elasticsearch server (may contain protocol & port)
    :param esPort: port of Elasticsearch instance
    :param esIndex: index to query
    :param esField: field to query
    :param esQuery: query string to search for
    :return: result set, or ERR if query fails / connection fails / no results found
    """
    # sanitise esUrl parameter if required
    esUrl=str(esUrl)
    if esUrl.startswith("http://"):
        esUrl.lstrip("http://")
    if ":" in esUrl:
        tempStr=esUrl.split(":")
        esHost = tempStr[0]
    else:
        esHost = esUrl
    # create ES client instance
    try:
        esClient = elasticsearch.Elasticsearch(hosts=[{'host': esHost, 'port': esPort}])
    except Exception, e:
        logWriter("error connecting to Elasticsearch instance at http://%s:%s - error: %s" %
                  (esHost, esPort, e), CRITICAL)
        return ERR
    # we should now have a working ES client connection object and can now interact with ES
    try:
        esResults = esClient.search(index=esIndex, size=10000,
                                    body={"query":{"query_string":{"query":esQuery,"default_field": esField}}})
    except Exception, e:
        logWriter("query failed; error: %s" % e, ERROR)
        return ERR
    return esResults


# main
myParser = makeParser()
(myOpts, myArgs) = myParser.parse_args()
resultSet = doQuery(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esField, myOpts.esQuery)
if resultSet == ERR:
    print "Query failed."
    sys.exit()
if myOpts.esNamespace == "all":
    queryHits = resultSet['hits']['total']['value']
    print queryHits
    sys.exit()
else:
    queryHits = 0
    for thisResult in resultSet['hits']['hits']:
        if 'namespace_labels' in thisResult['_source']['kubernetes']:
            if thisResult['_source']['kubernetes']['namespace_labels']['name'] == myOpts.esNamespace:
                queryHits = queryHits + 1
        elif 'namespace_name' in thisResult['_source']['kubernetes']:
            if thisResult['_source']['kubernetes']['namespace_name'] == myOpts.esNamespace:
                queryHits = queryHits + 1
    print queryHits
sys.exit()



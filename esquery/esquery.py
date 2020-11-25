#!/usr/bin/python
"""
esquery-new.py:     script to perform Elasticsearch queries and return count of results
                    for use with Zabbix, Nagios, and similar
                    Michael Liermann, PSSA 2020
                    improved version:
                    * to support optional SSL client cert based auth
                    * to support filtering results by time
                    * USE PROPER FUCKING QUERIES THIS TIME zOMFG
                    * changed time range filter to express time in hours, not days, to avoid discrepancies between
                        this plugin and Kibana
                    * reworked all queries to use the scroll API so as to properly handle large result sets
"""

# module imports
from __future__ import print_function
import sys
import logging
import os
import requests
import json
import pprint
import argparse
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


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
    create better command-line parser with subcommands
    :return: ArgumentParser instance
    """
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help='verbose mode')
    myParser.add_argument('-S', '--ssl', action='store_true', default=False, help="use SSL for ES API call")
    sslGroup = myParser.add_argument_group('ssl')
    sslGroup.add_argument('-c', '--certpath', action='store', dest='sslCertPath', help='path to client SSL certificate')
    sslGroup.add_argument('-C', '--certname', action='store', dest='sslCertBasename',
                          help='base name of client SSL certificate')
    myParser.add_argument('-u', '--url', action='store', dest='esUrl', help="URL of Elasticsearch instance")
    myParser.add_argument('-p', '--port', action='store', dest='esPort', help="ES cluster port", default=9200)
    myParser.add_argument('-i', '--index', dest="esIndex", action="store", help="ES index to query")
    myParser.add_argument('-n', '--namespace', dest='esNamespace', action='store',help="namespace to query",
                          default="all")
    myParser.add_argument('-D', '--debug', action='store_true', default=False, help="debug mode")
    # implement subparsers for different modes of operation below
    # subcommands as follows:
    #   * simple (search for one term)                                              done
    #   * simple_date (search for one term & filter by date range)                  done
    #   * complex_and (do an AND query for two terms)                               done
    #   * complex_and_date (AND query for two terms, filtered by date range)        done
    #   * complex_or (do an OR query for two terms)                                 done
    #   * complex_or_date (OR query for two terms, filtered by date range)          done
    #   * complex_not (query for A NOT B)                                           done
    #   * complex_not_date (query for A NOT B, filtered by date range)              done
    cmdParser = myParser.add_subparsers(dest='command')
    simpleParser = cmdParser.add_parser('simple')
    simpleParser.add_argument('-f', '--field', dest="esFieldOne", action="store", help="field to search against")
    simpleParser.add_argument('-q', '--query', dest="esQueryOne", action="store", help="query string")
    ###
    simple15mParser = cmdParser.add_parser('simple_15m')
    simple15mParser.add_argument('-f', '--field', dest="esFieldOne", action="store", help="field to search against")
    simple15mParser.add_argument('-q', '--query', dest="esQueryOne", action="store", help="query string")
    ###
    simpleDateParser = cmdParser.add_parser('simple_date')
    simpleDateParser.add_argument('-f', '--field', dest="esFieldOne", action="store", help="field to search against")
    simpleDateParser.add_argument('-q', '--query', dest="esQueryOne", action="store", help="query string")
    simpleDateParser.add_argument('-d', '--days-back', dest='esDaysBack', action='store', type=int,
                                  help='days back to query')
    ###
    complexAndParser = cmdParser.add_parser('complex_and')
    complexAndParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store",
                                  help="field to search against")
    complexAndParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexAndParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexAndParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexAnd15mParser = cmdParser.add_parser('complex_and_15m')
    complexAnd15mParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store",
                                  help="field to search against")
    complexAnd15mParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexAnd15mParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexAnd15mParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexAndDateParser = cmdParser.add_parser('complex_and_date')
    complexAndDateParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store",
                                      help="field to search against")
    complexAndDateParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexAndDateParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store",
                                      help="field to search against")
    complexAndDateParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    complexAndDateParser.add_argument('-d', '--days-back', dest='esDaysBack', action='store', type=int,
                                      help='days back to query')
    ###
    complexOrParser = cmdParser.add_parser('complex_or')
    complexOrParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store", help="field to search against")
    complexOrParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexOrParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexOrParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexOr15mParser = cmdParser.add_parser('complex_or_15m')
    complexOr15mParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store", help="field to search against")
    complexOr15mParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexOr15mParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexOr15mParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexOrDateParser = cmdParser.add_parser('complex_or_date')
    complexOrDateParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store",
                                     help="field to search against")
    complexOrDateParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexOrDateParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store",
                                     help="field to search against")
    complexOrDateParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    complexOrDateParser.add_argument('-d', '--days-back', dest='esDaysBack', action='store', type=int,
                                     help='days back to query')
    ###
    complexNotParser = cmdParser.add_parser('complex_not')
    complexNotParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store", help="field to search against")
    complexNotParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexNotParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexNotParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexNot15mParser = cmdParser.add_parser('complex_not_15m')
    complexNot15mParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store", help="field to search against")
    complexNot15mParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexNot15mParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store", help="field to search against")
    complexNot15mParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    ###
    complexNotDateParser = cmdParser.add_parser('complex_not_date')
    complexNotDateParser.add_argument('-f', '--fieldone', dest="esFieldOne", action="store",
                                      help="field to search against")
    complexNotDateParser.add_argument('-q', '--queryone', dest="esQueryOne", action="store", help="query string")
    complexNotDateParser.add_argument('-F', '--fieldtwo', dest="esFieldTwo", action="store",
                                      help="field to search against")
    complexNotDateParser.add_argument('-Q', '--querytwo', dest="esQueryTwo", action="store", help="query string")
    complexNotDateParser.add_argument('-d', '--days-back', dest='esDaysBack', action='store', type=int,
                                      help='days back to query')
    return myParser


def querySingleTermSslAuth(esUrl, esPort, esIndex, esField, esQueryTerm, esClientCert, esClientKey, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param esClientCert: SSL client certificate
    :param esClientKey: SSL client cert key
    :param verbose:
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "match_phrase": {"%s" % esField: "%s" % esQueryTerm}}
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    if verbose:
        pprint.pprint(results)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def querySingleTermSslAuthDateRange(esUrl, esPort, esIndex, esField, esQueryTerm, esDaysBack, esClientCert, esClientKey, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param esDaysBack: number of days worth of records to retrieve
    :param esClientCert: SSL client certificate
    :param esClientKey: SSL client cert key
    :param verbose:
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esField: "%s" % esQueryTerm}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ]
                    }
                }
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results=json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def querySingleTermSslAuth15m(esUrl, esPort, esIndex, esField, esQueryTerm, esClientCert, esClientKey, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param esClientCert: SSL client certificate
    :param esClientKey: SSL client cert key
    :param verbose:
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esField: "%s" % esQueryTerm}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ]
                    }
                }
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query,
                                headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def querySingleTermNoSslDateRange(esUrl, esPort, esIndex, esField, esQueryTerm, esDaysBack, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param esDaysBack: number of days worth of records to retrieve
    :param verbose:
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esField: "%s" % esQueryTerm}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ]
                    }
                }
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def querySingleTermNoSsl15m(esUrl, esPort, esIndex, esField, esQueryTerm, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param verbose:
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esField: "%s" % esQueryTerm}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ]
                    }
                }
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsSslAuth(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo, esQueryOperator,
                         esClientCert, esClientKey, verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param esClientCert: SSL client cert for client authentication
    :param esClientKey: key file for abocve client cert
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": {
                            "match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}
                        },
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(json.loads(response.text)['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsSslAuthDateRange(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo,
                                  esQueryOperator, esDaysBack, esClientCert, esClientKey, verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param esDaysBack: number of days to search back in time (for range part of query)
    :param esClientCert: SSL client cert for client authentication
    :param esClientKey: key file for abocve client cert
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ],
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ],
                        "must": [
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ],
                        "minimum_should_match": 1
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query,
                                headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsSslAuth15m(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo,
                            esQueryOperator, esClientCert, esClientKey, verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param esClientCert: SSL client cert for client authentication
    :param esClientKey: key file for abocve client cert
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ],
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ],
                        "must": [
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ],
                        "minimum_should_match": 1
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit()
    searchUrl = "https://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, cert=(esClientCert, esClientKey), verify=False, data=query,
                                headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "https://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, cert=(esClientCert, esClientKey), verify=False, data=scrollQuery,
                                headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def querySingleTermNoSsl(esUrl, esPort, esIndex, esField, esQueryTerm, verbose=False):
    """
    query Elasticsearch for a single term using SSL client authentication
    :param esUrl: URL of Elasticsearch server
    :param esPort: port for Elasticsearch search API
    :param esIndex: index to query
    :param esField: field to search
    :param esQueryTerm: string to query for
    :param verbose
    :return:
    """
    try:
        query = json.dumps({
                "query": {
                    "match_phrase": {"%s" % esField: "%s" % esQueryTerm}}
            })
    except Exception as e:
        print(e)
        sys.exit(1)
    if verbose:
        print(query)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsNoSsl(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo, esQueryOperator,
                       verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param esClientCert: SSL client cert for client authentication
    :param esClientKey: key file for abocve client cert
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": {
                            "match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}
                        },
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsNoSslDateRange(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo,
                                esQueryOperator, esDaysBack, verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param esDaysBack: number of days to search back in time (for range part of query)
    :param esClientCert: SSL client cert for client authentication
    :param esClientKey: key file for abocve client cert
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ],
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ],
                        "must": [
                            {"range": {"@timestamp": {"gte": "now-%sh/h" % (esDaysBack * 24), "lt": "now"}}}
                        ],
                        "minimum_should_match": 1
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


def queryTwoTermsNoSslLast15m(esUrl, esPort, esIndex, esFieldOne, esQueryTermOne, esFieldTwo, esQueryTermTwo,
                              esQueryOperator, verbose=False):
    """
    perform search on two terms (AND, NOT or OR based on esQueryOperator
    :param esUrl: ES server URL
    :param esPort: ES query port
    :param esIndex: index to query
    :param esFieldOne: field for first query
    :param esQueryTermOne: term for first query
    :param esFieldTwo: field for second query
    :param esQueryTermTwo: term for second query
    :param esQueryOperator: query operator; one of AND, NOT or OR
    :param verbose:
    :return: data set
    """
    if esQueryOperator == "AND":
        # construct compound query with bool "must" operator
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ]
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "NOT":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "must": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ],
                        "must_not": {
                            "match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}
                        }
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    elif esQueryOperator == "OR":
        try:
            query = json.dumps({
                "query": {
                    "bool": {
                        "should": [
                            {"match_phrase": {"%s" % esFieldOne: "%s" % esQueryTermOne}},
                            {"match_phrase": {"%s" % esFieldTwo: "%s" % esQueryTermTwo}}
                        ],
                        "must": [
                            {"range": {"@timestamp": {"gte": "now-15m/m", "lt": "now"}}}
                        ],
                        "minimum_should_match": 1
                    }
                }
            })
        except Exception as e:
            print(e)
            sys.exit(1)
    searchUrl = "http://%s:%s/%s/_search?scroll=10m&size=10000" % (esUrl, esPort, esIndex)
    try:
        response = requests.get(searchUrl, data=query, headers={'Content-Type': 'application/json'})
    except Exception as e:
        logWriter("query failed: error %s" % e, ERROR)
        return ERR
    allResults = []
    results = json.loads(response.text)
    scrollId = results['_scroll_id']
    allResults.append(results['hits']['hits'])
    scrollUrl = "http://%s:%s/_search/scroll?scroll=10m&scroll_id=%s" % (esUrl, esPort, scrollId)
    scrollQuery = json.dumps({"scroll_id": "%s" % scrollId})
    while len(results['hits']['hits']) > 0:
        response = requests.get(scrollUrl, data=scrollQuery, headers={'Content-Type': 'application/json'})
        results = json.loads(response.text)
        allResults.append(results['hits']['hits'])
    if verbose:
        pprint.pprint(allResults)
    return allResults


# main
myParser = makeParser()
myOpts = myParser.parse_args()
# init dummy list for query result set so IDE checks will stop crying OMG
resultSet = []
# determine which subcommand was called, invoke the corresponding function with correct params
if myOpts.command == "simple":
    # simple query, one term only
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = querySingleTermSslAuth(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                           myOpts.esQueryOne, clientCertFull, clientKeyFull, myOpts.verbose)
    elif not myOpts.ssl:
        resultSet = querySingleTermNoSsl(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                         myOpts.esQueryOne)
elif myOpts.command == "simple_15m":
    # simple query, one term only, past 15 minutes
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = querySingleTermSslAuth15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                              myOpts.esQueryOne, clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = querySingleTermNoSsl15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                            myOpts.esQueryOne)
elif myOpts.command == "simple_date":
    # single term query with date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = querySingleTermSslAuthDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                    myOpts.esQueryOne, myOpts.esDaysBack, clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = querySingleTermNoSslDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                  myOpts.esQueryOne, myOpts.esDaysBack)
elif myOpts.command == "complex_and":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                         myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "AND",
                                         clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSsl(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne, myOpts.esQueryOne,
                           myOpts.esFieldTwo, myOpts.esQueryTwo, "AND")
elif myOpts.command == "complex_and_15m":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                            myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "AND",
                                            clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslLast15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                              myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "AND")
elif myOpts.command == "complex_and_date":
    # compound query, date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        if myOpts.verbose:
            print("Cert path: %s" % clientCertFull)
            print("Key file: %s" % clientKeyFull)
        resultSet = queryTwoTermsSslAuthDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                  myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "AND",
                                                  myOpts.esDaysBack, clientCertFull, clientKeyFull, myOpts.verbose)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "AND",
                                                myOpts.esDaysBack)
elif myOpts.command == "complex_or":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                         myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "OR",
                                         clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSsl(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne, myOpts.esQueryOne,
                                       myOpts.esFieldTwo, myOpts.esQueryTwo, "OR")
elif myOpts.command == "complex_or_15m":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                            myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "OR",
                                            clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslLast15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                              myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "OR")
elif myOpts.command == "complex_or_date":
    # compound query, date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuthDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                  myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "OR",
                                                  myOpts.esDaysBack, clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "OR",
                                                myOpts.esDaysBack)
elif myOpts.command == "complex_not":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                         myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT",
                                         clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSsl(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne, myOpts.esQueryOne,
                                       myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT")
elif myOpts.command == "complex_not_15m":
    # compound query, no date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuth15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                            myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT",
                                            clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslLast15m(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                              myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT")
elif myOpts.command == "complex_not_date":
    # compound query, date range filter
    if myOpts.ssl:
        # need to do SSL cert auth for API call
        clientCert = "%s.crt" % myOpts.sslCertBasename
        clientKey = "%s.key" % myOpts.sslCertBasename
        if not os.path.isdir(myOpts.sslCertPath):
            logWriter("SSL cert auth requested but path to SSL certs is not correct!", CRITICAL)
            sys.exit(1)
        clientCertFull = os.path.join(myOpts.sslCertPath, clientCert)
        clientKeyFull = os.path.join(myOpts.sslCertPath, clientKey)
        resultSet = queryTwoTermsSslAuthDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                  myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT",
                                                  myOpts.esDaysBack, clientCertFull, clientKeyFull)
    elif not myOpts.ssl:
        resultSet = queryTwoTermsNoSslDateRange(myOpts.esUrl, myOpts.esPort, myOpts.esIndex, myOpts.esFieldOne,
                                                myOpts.esQueryOne, myOpts.esFieldTwo, myOpts.esQueryTwo, "NOT",
                                                myOpts.esDaysBack)
if resultSet == ERR:
    print("Query failed.")
    sys.exit(1)
if myOpts.verbose:
    pprint.pprint(resultSet)
if myOpts.esNamespace == "all":
    queryHits = len(resultSet[0])
    print(queryHits)
    sys.exit(0)
else:
    queryHits = 0
    if myOpts.debug:
        print(len(resultSet[0]))
        print(type(resultSet[0]))
        print(len(resultSet[1]))
        print(type(resultSet[1]))
    for thisResult in resultSet[0]:
        if thisResult['_source']['kubernetes'][u'namespace_name'] == myOpts.esNamespace:
            queryHits = queryHits + 1
    print(queryHits)
sys.exit(0)



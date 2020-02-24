#!/usr/bin/python
"""
rmq-queuecheck.py:  script to monitor RabbitMQ queue object & return message count for that queue
                    Michael Liermann (michael.liermann@playsafesa.com), February 2020
"""

# module imports
import requests
import argparse
import sys
import logging

# define constants
OK = "OK"
ERR = "99999"
NULL = "null"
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
    set up command-line parser
    :return: ArgParse instance
    """
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-H', '--host', dest="rmqHost", help="RabbitMQ host or cluster to probe", action='store')
    myParser.add_argument('-P', '--port', dest='rmqPort', help="RabbitMQ API port (default: 80)", default=80, type=int,
                          action='store')
    myParser.add_argument('-q', '--queue', dest='rmqQueue', action='store', help='RMQ queue to probe')
    myParser.add_argument('-u', '--user', dest='rmqUser', action='store', help='RabbitMQ user account for monitoring')
    myParser.add_argument('-p', '--pass', dest='rmqPass', action='store', help='password for monitoring user')
    myParser.add_argument('-V', '--vhost', dest='rmqVhost', action='store', default='/', help="RabbitMQ VHOST")
    return myParser


def probeQueue(rmqHost, rmqPort, rmqUser, rmqPass, rmqVhost, rmqQueue):
    """
    make API call to RabbitMQ host and return message count for specified queue
    :param rmqHost: RabbitMQ host to query
    :param rmqPort: RabbitMQ API port
    :param rmqUser: RabbitMQ user
    :param rmqPass: RabbitMQ port
    :param rmqVhost: RabbitMQ VHOST
    :param rmqQueue: name of queue to probe
    :return: message count, or ERR if API call fails
    """
    # assemble URL for API call
    rabbitApiUrl = ""
    if rmqVhost == "/":
        # need to URLencode the slash, otherwise API call fails
        urlVhost = "%2F"
    else:
        urlVhost = rmqVhost
    rabbitApiUrl = "http://%s:%s/api" % (rmqHost, rmqPort)
    # check if specified queue even exists on this RMQ host/cluster - if not, return ERR
    allQueuesUrl = "%s/queues/%s" % (rabbitApiUrl, urlVhost)
    allQueues = requests.get(allQueuesUrl, auth=requests.auth.HTTPBasicAuth(rmqUser, rmqPass))
    queueList = []
    for i in allQueues.json():
        queueList.append(i['name'])
    if rmqQueue not in queueList:
        return ERR
    # now we know the queue exists, so we query the API for the details for that queue
    myQueue = requests.get("%s/%s" % (allQueuesUrl, rmqQueue), auth=requests.auth.HTTPBasicAuth(rmqUser, rmqPass)).json()
    # return message count
    return myQueue['messages']


# main
myParser = makeParser()
if len(sys.argv) < 2:
    myParser.print_help()
    sys.exit(1)
myOpts = myParser.parse_args()
print probeQueue(myOpts.rmqHost, myOpts.rmqPort, myOpts.rmqUser, myOpts.rmqPass, myOpts.rmqVhost, myOpts.rmqQueue)
sys.exit()




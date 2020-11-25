#!/usr/bin/python
"""
kubeprober.py:  Python tool to retrieve all manner of data from a Kubernetes cluster
                monolithic version of various more specialised monitoring scripts for K8S
                Michael Liermann (michael.liermann@playsafesa.com), November 2019
"""

from __future__ import print_function
import kubernetes
from pprint import pprint
import os
import logging
from datetime import datetime,timedelta
import pytz
from optparse import OptionParser
import sys
import yaml

# define constants
OK = "OK"
ERR = "ERR"
LOGFILE = os.path.basename(__file__).rstrip('.py') + ".log"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"

def makeParser():
    """
    constructs command-line parser
    :return: OptionParser instance
    """
    defaultKubeconfig = os.environ.get("KUBECONFIG")
    myParser = OptionParser(usage="Usage: kubeprober-eventwatch [options]")
    myParser.add_option('-c', '--config', action="store", dest="configFile",
                        default=defaultKubeconfig, help="config file for Kubernetes API")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-t', '--timewindow', type=int, action='store', dest="timeInterval",
                        help="time interval to query, default 10 minutes", default=10)
    myParser.add_option('-n', '--namespace', action='store', dest="podNamespace",
                        help="namespace to probe, or ALL if not specified", default="ALL")
    myParser.add_option('-q', '--quiet', action='store_true', dest='quiet', help='suppress logging', default=False)
    myParser.add_option('-o', '--output', type='choice', action='store', dest='outputFormat',
                        choices=['numeric', 'text'], default='numeric', help='output format')
    return myParser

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

def parseYaml(yamlFile, quietMode):
    """
    helper function to parse YAML file to Python dict
    :param yamlFile: full path to YAML input file
    :param quietMode: if True, suppress logging
    :return: Python dict or ERR
    """
    try:
        with open(yamlFile, 'r') as f:
            myDict = yaml.load(f, Loader=yaml.BaseLoader)
        f.close()
    except Exception as e:
        if not quietMode:
            logWriter("Could not parse YAML file %s: error %s" % (yamlFile, e), WARNING)
        return ERR
    return myDict


def getEventData(apiClient, quietMode, verboseMode):
    """
    get event data from Kubernetes cluster
    :param apiClient: kubernetes.client.CoreV1Api instance
    :param quietMode: if True, do not log at all
    :param verboseMode: if True, do all the logging
    :return: event data JSON object or ERR
    """
    if not quietMode:
        logWriter("retrieving all event data from Kubernetes...", INFO)
    try:
        eventData = apiClient.list_event_for_all_namespaces()
    except Exception as e:
        if not quietMode:
            logWriter(("Error retrieving events data from Kubernetes: %s" % e), ERROR)
        return ERR
    if not quietMode:
        logWriter(("successfully retrieved %s events from Kubernetes" % len(eventData.items)), INFO)
    return eventData


def prepEventData(eventData, quietMode, verboseMode):
    """
    prettifies event data from getEventData() into Pythonic data object
    :param eventData: JSON object with event data from K8S
    :param quietMode: if True, do not log at all
    :param verboseMode: if True, log verbosely
    :return: list of dicts of event data
    """
    # init an empty list
    neatEventData=[]
    if not quietMode:
        logWriter("prettifying event data from Kubernetes API", INFO)
    for i in eventData.items:
        eventDataDict={}
        eventDataDict['objectKind']=i.involved_object.kind
        eventDataDict['objectName'] = i.involved_object.name
        eventDataDict['objectNamespace'] = i.involved_object.namespace
        eventDataDict['eventLastTimestamp'] = i.last_timestamp
        eventDataDict['eventReason'] = i.reason
        eventDataDict['eventType'] = i.type
        neatEventData.append(eventDataDict)
        if verboseMode and not quietMode:
            logWriter(("processed event %s for %s %s in namespace %s at %s") % (i.reason, i.involved_object.kind,
                        i.involved_object.name, i.involved_object.namespace, i.last_timestamp), INFO)
    return neatEventData


def getScalingEventCount(eventData, podNamespace, timeInterval, quietMode, verboseMode):
    """
    process event data from K8S cluster and return count of cluster scaling events over specified interval
    :param timeInterval: time period to evaluate, default is 10 minutes
    :param eventData: list of dicts of events from K8S cluster
    :param podNamespace: namespace to query
    :param quietMode: log or not (True or False)
    :param verboseMode: be verbose or not (True or False)
    :return: integer representing count of events for which 'eventReason'is 'ScalingReplicaSet',
    """
    timeNow = datetime.now().replace(tzinfo=pytz.UTC)
    maxEventAge = timedelta(minutes=timeInterval)
    scalingEvents = 0
    if not quietMode:
        logWriter(("finding scaling events for past %s minutes in namespace %s" % (timeInterval, podNamespace)),INFO)
        logWriter("returning data in table format", INFO)
    for thisEvent in eventData:
        # loopity loop
        if timeNow-thisEvent['eventLastTimestamp'] < maxEventAge:
            # event is in time window we care about, but is it a scaling event?
            if thisEvent['eventReason']=='ScalingReplicaSet':
                # and is it in a namespace we care about?
                if podNamespace=="ALL" or thisEvent['objectNamespace']==podNamespace:
                    if verboseMode and not quietMode:
                        logWriter("found scaling event for %s in namespace %s at %s"
                                  % (thisEvent['objectName'],
                                     thisEvent['objectNamespace'],
                                     thisEvent['eventLastTimestamp']),
                                  INFO)
                    scalingEvents=scalingEvents+1
    if not quietMode:
        logWriter("found %s scaling events in past %s minutes" % (scalingEvents, timeInterval), INFO)
    return scalingEvents


def getScalingEventTable(eventData, podNamespace, timeInterval, quietMode, verboseMode):
    """
    process event data from K8S cluster and return table of cluster scaling events over specified interval
    :param timeInterval: time period to evaluate, default is 10 minutes
    :param eventData: list of dicts of events from K8S cluster
    :param podNamespace: namespace to query
    :param quietMode: log or not (True or False)
    :param verboseMode: be verbose or not (True or False)
    :return: integer representing count of events for which 'eventReason'is 'ScalingReplicaSet',
    """
    timeNow = datetime.now().replace(tzinfo=pytz.UTC)
    maxEventAge = timedelta(minutes=timeInterval)
    scalingEvents = ""
    if not quietMode:
        logWriter(("finding scaling events for past %s minutes in namespace %s" % (timeInterval, podNamespace)),INFO)
        logWriter("returning data in table format", INFO)
    for thisEvent in eventData:
        # loopity loop
        if timeNow-thisEvent['eventLastTimestamp'] < maxEventAge:
            # event is in time window we care about, but is it a scaling event?
            if thisEvent['eventReason']=='ScalingReplicaSet':
                # and is it in a namespace we care about?
                if podNamespace=="ALL" or thisEvent['objectNamespace']==podNamespace:
                    if verboseMode and not quietMode:
                        logWriter("found scaling event for %s in namespace %s at %s"
                                  % (thisEvent['objectName'],
                                     thisEvent['objectNamespace'],
                                     thisEvent['eventLastTimestamp']),
                                  INFO)
                    scalingEventEntry = "%-*s %-*s %-*s\n" % (75, thisEvent['objectName'],
                                                                   16, thisEvent['objectNamespace'],
                                                                   20,thisEvent['eventLastTimestamp'])
                    scalingEvents=scalingEvents+scalingEventEntry
    if not quietMode:
        logWriter("found the following scaling events in past %s minutes" % timeInterval, INFO)
        logWriter(scalingEvents, INFO)
    return scalingEvents


def main():
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    # set up command-line parser & parse command-line arguments
    theParser = makeParser()
    (myOpts, myArgs) = theParser.parse_args()
    if not myOpts.quiet:
        logWriter("Program started", INFO)
    # log full config file path if in verbose mode
    configFile = myOpts.configFile
    if myOpts.verbose and not myOpts.quiet:
        logWriter(("Using config file %s for this run" % configFile), INFO)

    # process command-line arguments
    if not os.path.exists(configFile) or not os.path.isfile(configFile):
        if not myOpts.quiet:
            logWriter(("Cannot open config file %s" % configFile), CRITICAL)
            logWriter("This means connections to Kubernetes will fail.", CRITICAL)
            logWriter("Check file contents and permissions before running this tool again.", CRITICAL)
            logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)

    # suppress YAML deprecation warnings
    yaml.warnings({'YAMLLoadWarning': False})

    if myOpts.verbose:
        # log name of server from config file to logs
        yamlData = parseYaml(configFile, myOpts.quiet)
        if yamlData != ERR and not myOpts.quiet:
            logWriter(("Using %s as Kubernetes upstream" % yamlData['clusters'][0]['cluster']['server']), INFO)
            logWriter(("Kubernetes user is %s" % yamlData['users'][0]['name']), INFO)

    try:
        kubernetes.config.load_kube_config(configFile)
    except Exception as e:
        if not myOpts.quiet:
            logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
            logWriter("This means connections to Kubernetes will fail.", CRITICAL)
            logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)
    try:
        apiInstance = kubernetes.client.CoreV1Api()
    except Exception as e:
        if not myOpts.quiet:
            logWriter(("error initialising API client: %s" % e), CRITICAL)
        sys.exit(1)
    # now see if it worked
    myEvents = getEventData(apiInstance, myOpts.quiet, myOpts.verbose)
    neatEvents = prepEventData(myEvents, myOpts.quiet, myOpts.verbose)
    if myOpts.outputFormat == "numeric":
        scalingCount = getScalingEventCount(neatEvents, myOpts.podNamespace, myOpts.timeInterval, myOpts.quiet, myOpts.verbose)
        print(scalingCount)
    else:
        scalingTable = getScalingEventTable(neatEvents, myOpts.podNamespace, myOpts.timeInterval, myOpts.quiet, myOpts.verbose)
        print(scalingTable)
    return OK


if __name__ == '__main__':
    main()
    sys.exit()
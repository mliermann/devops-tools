#!/usr/bin/python
"""
kubeprober-remote-podrestarts.py:   script to return Kubernetes pod restart count from remote cluster for a given namespace
                                    intended for use from Zabbix
                                    Michael Liermann (michael.liermann@playsafesa.com), November 2019
"""

from __future__ import print_function
from kubernetes import client, config
from datetime import datetime
import pytz
from pprint import pprint
from optparse import OptionParser
import sys
import os
import logging
import yaml


# define constants
OK = "OK"
ERR = "ERR"
LOGFILE = "kubeprober-podrestarts.log"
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
    myParser = OptionParser(usage="Usage: kubeprober-podrestarts.py [options]")
    myParser.add_option('-c', '--config', action="store", dest="configFile",
                        default=defaultKubeconfig, help=("config file for Kubernetes API (default: %s)" % defaultKubeconfig))
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-n', '--namespace', action='store', dest="podNamespace",
                        help="namespace to probe, or ALL if not specified", default="ALL")
    myParser.add_option('-o', '--output', type='choice', action='store', dest='outputFormat',
                        choices=['numeric', 'text'], default='numeric', help='output format')
    myParser.add_option('-u', '--url', action='store', dest='kubeUrl', help="URL of Kubernetes cluster")
    return myParser

def parseYaml(yamlFile):
    """
    helper function to parse YAML file to Python dict
    :param yamlFile: full path to YAML input file
    :return: Python dict or ERR
    """
    try:
        with open(yamlFile, 'r') as f:
            myDict = yaml.load(f, Loader=yaml.FullLoader)
        f.close()
    except Exception as e:
        logWriter("Could not parse YAML file %s: error %s" % (yamlFile, e), WARNING)
        return ERR
    return myDict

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

def getPodData(apiClient):
    """
    retrieve pod details from cluster
    :param apiClient: API client class instance
    :return: pod data JSON object or ERR
    """
    try:
        podData = apiClient.list_pod_for_all_namespaces(watch=False, timeout_seconds=60)
    except Exception as e:
        logWriter(("Error retrieving pod data: %s" % e), ERROR)
        return ERR
    return podData

def getPodRestartCount(podData, desiredNamespace):
    """
    retrieve pod data and return restart count
    :param podData: Python dict object
    :param desiredNamespace: namespace to query (may be ALL)
    :return: integer, or ERR if something goes wrong
    """
    podRestartCount = 0
    for i in podData:
        if desiredNamespace == "ALL":
            podRestartCount = podRestartCount + i['pod_restart_count']
        else:
            if i['pod_namespace'] == desiredNamespace:
                podRestartCount = podRestartCount + i['pod_restart_count']
    return podRestartCount

def getPodRestarts(podData, desiredNamespace):
    """
    retrieve pod data and return table of restart events
    :param podData: Python dict object
    :param desiredNamespace: namespace to query (may be ALL)
    :return: text table, or ERR if something goes wrong
    """
    podRestartTable = ""
    for i in podData:
        if desiredNamespace == "ALL":
            # we return pod name, pod namespace, pod status, and pod restarts, separated by tab, terminated by newline
            podRestartEntry="%-*s %-*s %-*s %-*s\n" % (75,i['pod_name'], 16,i['pod_namespace'],
                                                  10,i['pod_container_status'], 10,i['pod_restart_count'])
            podRestartTable = podRestartTable + podRestartEntry
        else:
            if i['pod_namespace'] == desiredNamespace:
                # we return pod name, pod namespace, pod status, and pod restarts, separated by tab, terminated by newline
                podRestartEntry = "%-*s %-*s %-*s %-*s\n" % (75, i['pod_name'], 16, i['pod_namespace'],
                                                             10, i['pod_container_status'],
                                                             10, i['pod_restart_count'])
                podRestartTable = podRestartTable + podRestartEntry
    return podRestartTable

def prepPodData(podData):
    """
    reformats pod data retrieved from K8S into a nicer Python object
    :param podData: JSON pod data retrieved from K8S
    :return: list of dicts of pod data, or ERR
    """
    # initialise empty list
    neatPodData = []
    for i in podData.items:
        podDataDict = {}
        podDataDict['pod_name'] = i.metadata.name
        podDataDict['pod_ip'] = i.status.pod_ip
        podDataDict['pod_namespace'] = i.metadata.namespace
        podDataDict['pod_restart_count'] = i.status.container_statuses[0].restart_count
        podDataDict['pod_base_image'] = i.spec.containers[0].image
        if i.spec.containers[0].ports is not None:
            podDataDict['pod_container_port'] = i.spec.containers[0].ports[0].container_port
        else:
            podDataDict['pod_container_port'] = "None"
        podChanged = False
        lastState = ""
        if i.status.container_statuses[0].last_state.running is not None:
            podChanged = True
            lastState = "RUNNING"
        elif i.status.container_statuses[0].last_state.terminated is not None:
            podChanged = True
            lastState = "TERMINATED"
        elif i.status.container_statuses[0].last_state.waiting is not None:
            podChanged = True
            lastState = "WAITING"
        if podChanged:
            podDataDict['pod_last_state'] = lastState
        # get container state for this pod
        theStatus = ""
        if i.status.container_statuses[0].state.running is not None:
            theStatus = "Running"
        elif i.status.container_statuses[0].state.terminated is not None:
            theStatus = "Terminated"
        elif i.status.container_statuses[0].state.waiting is not None:
            theStatus = "Waiting"
        podDataDict['pod_container_status'] = theStatus
        podDataDict['pod_host_ip'] = i.status.host_ip
        podDataDict['pod_start_time'] = i.status.start_time
        podDataDict['pod_cluster_node'] = i.spec.node_name
        # initialise empty list for pod_state_changes
        podDataDict['pod_state_changes'] = []
        # get list of all state changes & list
        for k in i.status.conditions:
            stateChange = {}
            stateChange['state'] = k.type
            stateChange['time'] = k.last_transition_time
            podDataDict['pod_state_changes'].append(stateChange)
        timeNow = datetime.now().replace(tzinfo=pytz.UTC)
        timeRunning = (timeNow - i.status.start_time)
        podDataDict['pod_runtime'] = timeRunning
        neatPodData.append(podDataDict)
    return neatPodData

def main():
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)
    # set up command-line parser & parse command-line arguments
    theParser = makeParser()
    (myOpts, myArgs) = theParser.parse_args()
    # log full config file path if in verbose mode
    cfgFilepath = myOpts.configFile
    if myOpts.verbose:
        logWriter(("Using config file %s for this run" % cfgFilepath), INFO)

    # process command-line arguments
    configFile = myOpts.configFile
    if not os.path.exists(configFile) or not os.path.isfile(configFile):
        logWriter(("Cannot open config file %s" % cfgFilepath), CRITICAL)
        logWriter("This means connections to Kubernetes will fail.", CRITICAL)
        logWriter("Check file contents and permissions before running this tool again.", CRITICAL)
        logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)
    # init Kubernetes client config object
    myToken="eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrdWJlcm5ldGVzL3NlcnZpY2VhY2NvdW50Iiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9uYW1lc3BhY2UiOiJsaXRoaXVtIiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9zZWNyZXQubmFtZSI6InphYmJpeC10b2tlbi03N3hoeiIsImt1YmVybmV0ZXMuaW8vc2VydmljZWFjY291bnQvc2VydmljZS1hY2NvdW50Lm5hbWUiOiJ6YWJiaXgiLCJrdWJlcm5ldGVzLmlvL3NlcnZpY2VhY2NvdW50L3NlcnZpY2UtYWNjb3VudC51aWQiOiJjNWQ0NjY0NS02N2ZmLTExZTktYWRjNi0wMDUwNTY5NDE2ODIiLCJzdWIiOiJzeXN0ZW06c2VydmljZWFjY291bnQ6bGl0aGl1bTp6YWJiaXgifQ.EsAnj8ry3oZCgW9gU8V0EftG8noXyM8alhxHpnV_6noGHzEdk2Jzkc5Qvwx5_AeWtDUGDbaq5JElLld2dywzU1Z99BfJzeZeVsiDtd0N9Hux-TPxtwoK3LHlhid_qqXwuD-sV1p-q7TMRqrQhiHBGPmvCqOCdiib5Y3fDYNKxS87hQi0Yt4kc4ucuXWq60YNKFRoNpFVADl25Yes2Ym1xMLmF1ir0ucE60fZnLhyK8jnePNvHI4WdCttWn40-1nFo5EmAhyO7O2gCvkQxK5XuQRum0WkEpMgGUQMVBvv38omZeb1UrI3Rnw8zKPgUC--gvZzOaHaulndiCTvzdzFuQ"
    myConfiguration = client.Configuration()
    # obtain Kubernetes config & authenticate against the cluster, then create API client objects
    try:
        config.load_kube_config(configFile)
    except Exception as e:
        logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
        logWriter("This means connections to Kubernetes will fail.", CRITICAL)
        logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)
    ### somewhere in this section, there is a mistake w/r/t initiating the API client
    myConfiguration.host=myOpts.kubeUrl
    myConfiguration.verify_ssl=False
    myConfiguration.api_key = {"authorization": "Bearer" + myToken}
    myClient = client.ApiClient(myConfiguration)
    try:
        v1 = client.CoreV1Api(myClient)
    except Exception as e:
        logWriter(("error initialising API client: %s" % e), CRITICAL)
        print(e)
        sys.exit(1)
    ### somewhere in the above section, there is a mistake w/r/t initiating the API client
    # obtain required data, prepare it, and return it
    logWriter("retrieving all pod data from cluster", INFO)
    ret = getPodData(v1)
    if myOpts.verbose:
        logWriter(("Raw pod data: %s" % ret), INFO)
    if isinstance(ret, str):
        logWriter("ERROR: could not retrieve pod data.", CRITICAL)
        sys.exit(255)
    else:
        logWriter("prettifying retrieved raw pod data", INFO)
        podData = prepPodData(ret)
        if myOpts.outputFormat == 'numeric':
            restartCount=getPodRestartCount(podData, myOpts.podNamespace)
            if restartCount != ERR:
                print(restartCount)
                sys.exit(0)
            else:
                print("ERROR: could not retrieve pod restart count.")
                sys.exit(255)
        else:
            restartTable=getPodRestarts(podData, myOpts.podNamespace)
            print(restartTable)
            sys.exit(0)


if __name__ == '__main__':
    main()
    sys.exit()

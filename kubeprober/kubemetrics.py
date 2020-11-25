#!/usr/bin/python
"""
kubemetrics.py: get metrics for Kubernetes pod
                Michael Liermann (michael.liermann@playsafesa.com), November 2019
"""

from __future__ import print_function
from kubernetes import client, config
from pprint import pprint
import sys
import os
import logging
import argparse
import json


# define constants
OK = "OK"
ERR = "ERR"
LOGFILE = "kubemetrics.log"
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


def newParser():
    """
    construct better command-line parser with subcommands
    :return: argparse instance
    """
    defaultKubeconfig = os.environ.get("KUBECONFIG")
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-c', '--config', action='store', default=defaultKubeconfig, dest="configFile",
                          help=("config file for Kubernetes API (default: %s) - incluster if used from pod" % defaultKubeconfig))
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_argument('-n', '--namespace', action='store', dest="namespace", help="namespace")
    myParser.add_argument('-p', '--pod', action='store', dest="podname", help="pod name")
    myParser.add_argument('-m', '--metric', action='store', dest="metric", help="metric to retrieve",
                          choices = ["cpu", "ram"])
    return myParser


def main():
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)

    # set up command-line parser & parse command-line arguments
    theParser = newParser()
    myOpts = theParser.parse_args()
    # log full config file path if in verbose mode
    if myOpts.verbose:
        logWriter(("Using config file %s for this run" % myOpts.configFile), INFO)

    # process command-line arguments
    configFile = myOpts.configFile
    if configFile != "incluster":
        if not os.path.exists(configFile) or not os.path.isfile(configFile):
            logWriter(("Cannot open config file %s" % configFile), CRITICAL)
            logWriter("This means connections to Kubernetes will fail.", CRITICAL)
            logWriter("Check file contents and permissions before running this tool again.", CRITICAL)
            logWriter("Cannot continue - aborting!", CRITICAL)
            sys.exit(1)

    # load Kubernetes config & initialise API connection
    if configFile == "incluster":
        # load incluster config
        try:
            config.load_incluster_config()
        except Exception as e:
            logWriter("Could not load incluster Kubernetes config", CRITICAL)
            logWriter("Are you sure you are running from inside a Kubernetes cluster?", CRITICAL)
            logWriter("Cannot continue - aborting!", CRITICAL)
            sys.exit()
    else:
        try:
            config.load_kube_config(configFile)
        except Exception as e:
            logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
            logWriter("This means connections to Kubernetes will fail.", CRITICAL)
            logWriter("Cannot continue - aborting!", CRITICAL)
            sys.exit(1)
    try:
        apiClient = client.ApiClient()
    except Exception as e:
        logWriter(("error initialising API client: %s" % e), CRITICAL)
        sys.exit(1)
    apiUri = "/apis/metrics.k8s.io/v1beta1/namespaces/%s/pods" % myOpts.namespace
    ret_metrics = apiClient.call_api(apiUri, 'GET', auth_settings=['BearerToken'], response_type='json',
                                     _preload_content=False)
    response = ret_metrics[0].data.decode('utf-8')
    apiData = json.loads(str(response))
    if myOpts.verbose:
        print("Received this response from API:")
        pprint(apiData)
    podData = apiData['items']
    # multiple pods may match the podname specified, so we need to anticipate that
    myData = []
    for i in podData:
        podName = i['metadata']['name']
        podName = str(podName)
        if podName.startswith(myOpts.podname):
            if myOpts.verbose:
                print("*** HIT: %s ***" % podName)
            podCpu = 0.0
            podMemory = 0.0
            for j in i['containers']:
                thisPodCpu = str(j['usage']['cpu']).rstrip('n')
                thisPodMemory = str(j['usage']['memory']).rstrip('Ki')
                if myOpts.verbose:
                    print(thisPodCpu, type(thisPodCpu))
                    print(thisPodMemory, type(thisPodMemory))
                podCpu = podCpu + float(thisPodCpu)
                podMemory = podMemory + float(thisPodMemory)
            myData.append({'cpu': podCpu, 'memory': podMemory})
            if myOpts.verbose:
                print("CPU: %s, memory: %s" % (podCpu, podMemory))
    if myOpts.verbose:
        pprint(myData)
    cpuTotal = 0
    memTotal = 0
    for i in myData:
        cpuTotal = cpuTotal + i['cpu']
        memTotal = memTotal + i['memory']
    if myOpts.metric == 'cpu':
        print(cpuTotal)
    elif myOpts.metric == 'ram':
        print("%s" % (memTotal / (1024.0 * 1024.0)))
    return OK


if __name__ == '__main__':
    main()
    sys.exit()


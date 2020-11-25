#!/usr/bin/python
"""
kubeprober.py:  Python tool to retrieve all manner of data from a Kubernetes cluster
                monolithic version of various more specialised monitoring scripts for K8S
                Michael Liermann (michael.liermann@playsafesa.com), November 2019
"""

from __future__ import print_function
from kubernetes import client, config
from datetime import datetime, timedelta
import pytz
from pprint import pprint
from optparse import OptionParser
import sys
import os
import logging
import yaml
import argparse


# define constants
OK = "OK"
ERR = "ERR"
LOGFILE = "kubeprober.log"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"


def newParser():
    """
    construct better command-line parser with subcommands
    :return: argparse instance
    """
    defaultKubeconfig = os.environ.get("KUBECONFIG")
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-c', '--config', action='store', default=defaultKubeconfig, dest="configFile",
                          help=("config file for Kubernetes API (default: %s)" % defaultKubeconfig))
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_argument('-u', '--url', action='store', dest='kubeUrl', help='Kubernetes cluster URL')
    cmdParser=myParser.add_subparsers(dest='command')
    # not all commands need a subparser
    # possible values for command:
    #   get-pods (optional -n / --namespace parameter)
    #   get-deployments (optional -n / --namespace parameter)
    #   get-namespaces
    #   get-nodes
    #   get-replicas (optional -n / --namespace parameter)
    #   get-restarts (optional -n / --namespace parameter, optional -o / --output parameter)
    #   get-problem-pods (optional -n / --namespace parameter)
    #   get-pod-count (-e / --expected parameter, optional -n / --namespace parameter)
    getPodsParser = cmdParser.add_parser('get-pods')
    getPodsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                               help="namespace to inspect, ALL if not specified")
    getDeploymentsParser = cmdParser.add_parser('get-deployments')
    getDeploymentsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                      help="namespace to inspect, ALL if not specified")
    getReplicasParser = cmdParser.add_parser('get-replicas')
    getReplicasParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                   help="namespace to inspect, ALL if not specified")
    getRestartsParser = cmdParser.add_parser('get-restarts')
    getRestartsParser.add_argument('-o', '--output', action='store', dest='outputFormat', choices=['numeric', 'text'],
                                   default='numeric', help='output format')
    getRestartsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                   help="namespace to inspect, ALL if not specified")
    getProblemPodsParser = cmdParser.add_parser('get-problem-pods')
    getProblemPodsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                      help="namespace to inspect, ALL if not specified")
    getNamespacesParser = cmdParser.add_parser('get-namespaces')
    getNodesParser = cmdParser.add_parser('get-nodes')
    getAllParser = cmdParser.add_parser('get-all')
    getPodCountParser = cmdParser.add_parser('get-pod-count')
    getPodCountParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                   help="namespace to inspect, ALL if not specified")
    getPodCountParser.add_argument('-e', '--expected', action='store', dest='expectCount', type=int,
                                   help="expected pod count", default=0)
    getPodCountParser.add_argument('-N', '--name', action='store', dest='podName', default="ALL",
                                   help="pod name to inspect, ALL if not specified")
    getPodCountParser.add_argument('-m', '--mode', action='store', dest='opsMode', default="report",
                                   choices = ['compare', 'report'], help="mode of operation")
    showPodParser=cmdParser.add_parser('show-pod')
    showPodParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                               help="namespace to inspect, ALL if not specified")
    showPodParser.add_argument('-N', '--name', action='store', dest='podName',
                               help="pod name to inspect, ALL if not specified")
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


def prettyTime(uglyTime):
    """
    returns a string ('pretty time') from a timedelta -
    used for printing duration
    """
    try:
        uglySeconds = uglyTime.total_seconds()
    except Exception as e:
        return "an unknown time"
    theHours, remainder = divmod(uglySeconds, 3600)
    theMinutes, theSeconds = divmod(remainder, 60)
    theDays = uglyTime.days
    theTime = ""
    if theDays > 0:
        theTime = theTime + ("%s days, " % theDays)
    if theHours > 0:
        theTime = theTime + ("%s hours, " % theHours)
    if theMinutes > 0:
        theTime = theTime + ("%s minutes, and " % theMinutes)
    theTime = theTime + str(theSeconds) + " seconds"
    return theTime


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


def getEventData(apiClient):
    """
    get event data from Kubernetes cluster
    :param apiClient: kubernetes.client.CoreV1Api instance
    :return: event data JSON object or ERR
    """
    try:
        eventData = apiClient.list_event_for_all_namespaces()
    except Exception as e:
        logWriter(("Error retrieving events data from Kubernetes: %s" % e), ERROR)
        return ERR
    return eventData


def prepEventData(eventData):
    """
    prettifies event data from getEventData() into Pythonic data object
    :param eventData: JSON object with event data from K8S
    :return: list of dicts of event data
    """
    # init an empty list
    neatEventData=[]
    for i in eventData.items:
        eventDataDict={}
        eventDataDict['objectKind']=i.involved_object.kind
        eventDataDict['objectName'] = i.involved_object.name
        eventDataDict['objectNamespace'] = i.involved_object.namespace
        eventDataDict['eventLastTimestamp'] = i.last_timestamp
        eventDataDict['eventReason'] = i.reason
        eventDataDict['eventType'] = i.type
        neatEventData.append(eventDataDict)
    return neatEventData


def getScalingEvents(eventData, timeInterval=10):
    """
    process event data from K8S cluster and return count of cluster scaling events over specified interval
    :param timeInterval: time period to evaluate, default is 10 minutes
    :param eventData: list of dicts of events from K8S cluster
    :return: integer representing count of events for which 'eventReason'is 'ScalingReplicaSet',
    """
    timeNow = datetime.now().replace(tzinfo=pytz.UTC)
    maxEventAge = timedelta(minutes=timeInterval)
    scalingEvents = 0
    for thisEvent in eventData:
        # loopity loop
        if timeNow-thisEvent.eventLastTimestamp < maxEventAge:
            # event is in time window we care about, but is it a scaling event?
            if thisEvent.eventReason=='ScalingReplicaSet':
                scalingEvents=scalingEvents+1
    return scalingEvents


def getPodData(apiClient, k8sNamespace):
    """
    retrieve pod details from cluster
    :param apiClient: API client class instance
    :param k8sNamespace: namespace to query
    :return: pod data JSON object or ERR
    """
    if k8sNamespace == "ALL":
        try:
            podData = apiClient.list_pod_for_all_namespaces(watch=False, timeout_seconds=60)
        except Exception as e:
            logWriter(("Error retrieving pod data: %s" % e), ERROR)
            return ERR
    else:
        try:
            podData = apiClient.list_namespaced_pod(k8sNamespace, watch=False, timeout_seconds=60)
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


def getPodProblems(podData, desiredNamespace):
    """
    return list of pods with problems
    :param podData: pod data from getPodData (need raw data from API)
    :param desiredNamespace: namespace to query
    :return: list of {pod name, pod status, pod status reason} or ERR
    """
    # initialise an empty list of pods to return
    problemPods = []
    for i in podData.items:
        # initialise an empty dict to hold pod data
        probPod = {}
        podHasProblem = False
        if desiredNamespace == "ALL":
            # check for pod statuses, find pods with problems, add to list
            podStatus = inspectPod(i)
            if podStatus['podState'] != "OK":
                # pod has a problem
                problemPods.append(podStatus)
        else:
            if i.metadata.namespace == desiredNamespace:
                # check for pod statuses, find pods with problems, add to list
                podStatus = inspectPod(i)
                if type(podStatus) is not str:
                    if podStatus['podState'] != "OK":
                        # pod has a problem
                        problemPods.append(podStatus)
    return problemPods


def unpackPodStatus(statusList):
    """
    convert a list of Kubernetes pod statuses into a Pythonic dict to allow easier querying
    :param statusList: list of pod status conditions from Kubernetes API
    :return: dict of dicts, or ERR
    """
    podConditions = {}
    for thisStatus in statusList:
        podStatusDetail = {}
        if thisStatus.type == "Initialized":
            if thisStatus.status == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            podStatusDetail['message'] = thisStatus.message
            podStatusDetail['reason'] = thisStatus.reason
            podConditions['initialized'] = podStatusDetail
        if thisStatus.type == "Ready":
            if thisStatus.status == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            podStatusDetail['message'] = thisStatus.message
            podStatusDetail['reason'] = thisStatus.reason
            podConditions['ready'] = podStatusDetail
        if thisStatus.type == "ContainersReady":
            if thisStatus.status == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            podStatusDetail['message'] = thisStatus.message
            podStatusDetail['reason'] = thisStatus.reason
            podConditions['containersready'] = podStatusDetail
        if thisStatus.type == "PodScheduled":
            if thisStatus.status == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            podStatusDetail['message'] = thisStatus.message
            podStatusDetail['reason'] = thisStatus.reason
            podConditions['podscheduled'] = podStatusDetail
        if thisStatus.type == "Unschedulable":
            if thisStatus.status == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            podStatusDetail['message'] = thisStatus.message
            podStatusDetail['reason'] = thisStatus.reason
            podConditions['unschedulable'] = podStatusDetail
    return podConditions


def getPodCounts(podData, podNamespace, podName):
    """
    obtain count of active pods matching namespace and name combination
    :param podData: pod data from getPodData()
    :param podNamespace: namespace to check (likely not needed - getPodData filters on namespace)
    :param podName: pod name spec (do startswith match)
    :return: count of running pods, or ERR if operation fails for some reason
    """
    podsFound = 0
    for i in podData.items:
        if podNamespace == "ALL":
            # print "all namespaces"
            if podName == "ALL":
                # print "all pods"
                if i.status.container_statuses[0].ready:
                    # print "pod is ready"
                    podsFound += 1
            elif podName != "ALL":
                if i.metadata.name.startswith(podName):
                    # print "pod name match"
                    if i.status.container_statuses[0].ready:
                        print("pod is ready")
                        podsFound += 1
        elif i.metadata.namespace == podNamespace:
            # print "namespace match"
            if i.metadata.name.startswith(podName) or podName == "ALL":
                # print "pod name match"
                if i.status.container_statuses[0].ready:
                    # print "pod ready"
                    podsFound += 1
    # print "Found %s pods" % podsFound
    return podsFound


def inspectPod(aPod):
    """
    inspect a single pod to determine whether it is in a problem state or not
    if not, return OK; if yes, return details of the pod & the problem
    :param aPod: data set representing a single K8S pod
    :return: OK if pod has no problems / dict if it does
    """
    # the logic to use here:
    # check status.container_statuses[0].ready - if True, pod has no problems; otherwise, continue below
    # look at status.container_statuses[0].last_state
    # (if all three subitems of last_state are None, then container started clean & kept running
    # check status.container_statuses[0].restart_count - if it is greater than 0 and pod is not ready, assume CrashLoopBackoff
    # init some booleans that we use to track state
    podInTrouble = False
    podHasInitialised = False
    podTerminated = False
    podCrashing = False
    podReady = False
    containersReady = False
    # and initialise an array that we use to store details of the pod's problems
    podProblems = []
    # and initialise a dict representing details of this pod, to return if the pod is in trouble
    podDetails = {}
    podDetails['podName'] = aPod.metadata.name
    if 'app' in aPod.metadata.labels:
        podDetails['appName'] = aPod.metadata.labels['app']
    elif 'k8s-app' in aPod.metadata.labels:
        podDetails['appName'] = aPod.metadata.labels['k8s-app']
    podDetails['namespace'] = aPod.metadata.namespace
    # unpack pod status condition array into something friendlier
    podStatus = unpackPodStatus(aPod.status.conditions)
    if podStatus['ready']['status'] is True:
        # all is good with this pod
        podDetails['podState'] = "OK"
        podDetails['comment'] = "pod is ready"
        podDetails['reason'] = "all is well"
        return podDetails
    elif podStatus['ready']['status'] is False:
        if podStatus['initialized']['status'] is False and podStatus['podscheduled']['status'] is True:
            # no attempt has been made to start the pod yet, so assume it's OK for now
            podDetails['podState'] = "WAITING"
            podDetails['comment'] = "pod is scheduled but not started yet"
            podDetails['reason'] = "K8S scheduling, timing"
            return podDetails
        if podStatus['initialized']['status'] is False and podStatus['podscheduled']['status'] is False \
                and podStatus['unschedulable']['status'] is True:
            # Kubernetes cannot schedule the pod for some reason - assemble pod data for alert & return
            podDetails['podState'] = "PROBLEM"
            podDetails['comment'] = "Kubernetes cannot schedule this pod - check Kubernetes node & cluster health"
            podDetails['reason'] = "Kubernetes resource exhaustion or cluster/node health"
            return podDetails
        if podStatus['initialized']['status'] is True and podStatus['containersready']['status'] is True:
            # this should never happen
            podDetails['podState'] = "WEIRDNESS"
            podDetails['comment'] = 'pod claims to be simultaneously ready and not ready - something weird is going on'
            podDetails['reason'] = "unknown"
            return podDetails
        if podStatus['initialized']['status'] is True and podStatus['containersready']['status'] is False:
            # pod initialised, not running, check what the problem is
            if aPod.status.container_statuses[0].restart_count > 0:
                # check for CrashLoopBackOff
                if aPod.status.container_statuses[0].last_state.terminated is not None \
                        or aPod.status.container_statuses[0].last_state.waiting is not None:
                    # error is likely CrashLoopBackOff, report it
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod seems to be in crash & restart loop"
                    if aPod.status.container_statuses[0].last_state.waiting is not None:
                        podDetails['reason'] = aPod.status.container_statuses[0].last_state.waiting.reason
                    else:
                        podDetails['reason'] = aPod.status.container_statuses[0].last_state.terminated.reason
                    return podDetails
                if aPod.status.container_statuses[0].last_state.terminated is not None and \
                        aPod.status.container_statuses[0].state.running is not None:
                    # pod terminated, restarts > 0, and pod running now - likely waiting to crash
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod previously terminated and has logged restarts - likely in CrashLoop"
                    podDetails['reason'] = aPod.status.container_statuses[0].last_state.terminated.reason
                    return podDetails
            elif aPod.status.container_statuses[0].restart_count == 0:
                # pod is not restarting, so it either ended normally OR the image can't be pulled for some reason
                # if image can't be pulled, we should probably see podStatus['initialized']['status'] == False -
                #   maybe check for & handle image pull errors earlier in this function?
                if aPod.status.container_statuses[0].last_state.terminated is not None and \
                        aPod.status.container_statuses[0].last_state.terminated.exit_code != 0:
                    # pod terminated with an error and did not try to restart
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod terminated with a non-zero exit status"
                    podDetails['reason'] = aPod.status.container_statuses[0].last_state.terminated.reason
                    return podDetails
                if aPod.status.container_statuses[0].last_state.waiting is not None:
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod is in a waiting state, check the reason"
                    podDetails['reason'] = aPod.status.container_statuses[0].last_state.waiting.reason
                    return podDetails
                if aPod.status.container_statuses[0].last_state.terminated is not None and \
                        aPod.status.container_statuses[0].last_state.terminated.exit_code == 0 \
                        and aPod.status.container_statuses[0].state.terminated is not None:
                    # pod terminated cleanly and did not try to restart
                    podDetails['podState'] = "OK"
                    podDetails['comment'] = "pod terminated with a zero exit status"
                    podDetails['reason'] = aPod.status.container_statuses[0].last_state.terminated.reason
                    return podDetails
                # add logic here to catch image pull errors
                if aPod.status.container_statuses[0].state.running is None and \
                    aPod.status.container_statuses[0].state.terminated is None and \
                    aPod.status.container_statuses[0].state.waiting is not None and \
                    aPod.status.container_statuses[0].state.waiting.reason.startswith('ImagePull'):
                    # image pull error or ImagePullBackOff state
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "image pull failing, check deployment status & configuration"
                    podDetails['reason'] = aPod.status.container_statuses[0].state.waiting.reason
                    return podDetails
            elif podStatus['initialized']['status'] is False and podStatus['containersready']['status'] is False:
                podDetails['podState'] = "PROBLEM"
                podDetails['comment'] = "pod is in a waiting state, check the reason"
                podDetails['reason'] = aPod.status.container_statuses[0].last_state.waiting.reason
    # I'm sure that the above won't catch ImagePullError / ImagePullBackOff, may need to add checks etc.
    # but let's test what we have for now
    # yeah, Image errors fall straight through to the below line - fix logic to catch them
    return OK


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


def showPod(podData, podName, podNamespace):
    """
    pretty print all data about a single pod
    :param podData: pod data from getPodData()
    :param podName: name of pod
    :param podNamespace: namespace of pod
    :return: OK
    """
    for i in podData.items:
        if i.metadata.name.startswith(podName) and i.metadata.namespace == podNamespace:
            pprint(i)
    return OK


def printPodData(podData):
    """
    prettified output of desired data for K8S pods on this cluster
    :param podData: output from getPodData
    :return: OK
    """
    for i in podData.items:
        print("POD------------------------------------")
        print("Pod name: %s" % i.metadata.name)
        print("Pod IP: %s" % i.status.pod_ip)
        print("Pod namespace: %s" % i.metadata.namespace)
        print("Pod restart count: %s" % i.status.container_statuses[0].restart_count)
        print("Base image for container is %s" % i.spec.containers[0].image)
        if i.spec.containers[0].ports is not None:
            print("Container port is %s" % i.spec.containers[0].ports[0].container_port)
        else:
            print("No port information found for this container!")
        # check if pod status changed
        podChanged = False
        if i.status.container_statuses[0].last_state.running is not None:
            podChanged = True
            lastState = "RUNNING"
        elif i.status.container_statuses[0].last_state.terminated is not None:
            podChanged = True
            lastState = "TERMINATED"
        elif i.status.container_statuses[0].last_state.waiting is not None:
            podChanged = True
            lastState = "WAITING"
        if podChanged == True:
            print("Container status changed - last state was %s" % lastState)
        else:
            print("No status changes logged for container %s" % i.status.container_statuses[0].container_id)
        # get container state for this pod
        theStatus = ""
        if i.status.container_statuses[0].state.running is not None:
            theStatus = "Running"
        elif i.status.container_statuses[0].state.terminated is not None:
            theStatus = "Terminated"
        elif i.status.container_statuses[0].state.waiting is not None:
            theStatus = "Waiting"
        print("Container status: %s" % theStatus)
        print("Host IP: %s" % i.status.host_ip)
        print("Pod running since %s" % i.status.start_time)
        print("Pod running on node %s" % i.spec.node_name)
        # get list of all state changes & list
        for k in i.status.conditions:
            print("Pod entered state %s at %s" % (k.type, k.last_transition_time))
        timeNow = datetime.now().replace(tzinfo=pytz.UTC)
        print("Time now is %s" % timeNow)
        timeRunning = (timeNow - i.status.start_time)
        print("Pod has been running for %s" % prettyTime(timeRunning))
        print("------------------------------")
    print("Done listing pods.")
    return OK


def getDeploymentData(apiClient, k8sNamespace):
    """
    retrieve deployment data from K8S API
    :param apiClient: authenticated AppsV1Api instance
    :param k8sNamespace: namespace to query
    :return: JSON data object or ERR
    """
    if k8sNamespace == "ALL":
        try:
            deploymentData = apiClient.list_deployment_for_all_namespaces()
        except Exception as e:
            logWriter("Error: could not retrieve deployment data from K8S API!", ERROR)
            logWriter(("Error is %s" % e), ERROR)
            return ERR
    else:
        try:
            deploymentData = apiClient.list_namespaced_deployment(k8sNamespace)
        except Exception as e:
            logWriter("Error: could not retrieve deployment data from K8S API!", ERROR)
            logWriter(("Error is %s" % e), ERROR)
            return ERR
    return deploymentData


def prepDeploymentData(deploymentData):
    """
    prepares Python data object from JSON API response data
    :param deploymentData: JSON data from K8S API
    :return: Python list of dicts, or ERR
    """
    # initialise empty list
    neatDeployData = []
    # iterate over data from API and construct a dict for each
    for i in deploymentData.items:
        if i is not None:
            deployDataDict = {'deployment_namespace': i.metadata.namespace, 'deployment_name': i.metadata.name,
                              'deployment_creation_timestamp': i.metadata.creation_timestamp,
                              'deployment_uid': i.metadata.uid, 'deployment_strategy': i.spec.strategy.type,
                              'deployment_source_image': i.spec.template.spec.containers[0].image,
                              # 'deployment_container_port': i.spec.template.spec.containers[0].ports[0].container_port,
                              'deployment_available_replicas': i.status.available_replicas,
                              'deployment_ready_replicas': i.status.ready_replicas}
            if i.status.available_replicas == i.status.ready_replicas:
                deployDataDict['deployment_all_replicas_ready'] = "Yes"
            else:
                deployDataDict['deployment_all_replicas_ready'] = "No"
            if i.status.unavailable_replicas is not None:
                deployDataDict['deployment_unavailable_replicas'] = i.status.unavailable_replicas
            else:
                deployDataDict['deployment_unavailable_replicas'] = 0
            deployDataDict['deployment_updated_replicas'] = i.status.updated_replicas
            if i.status.updated_replicas != i.status.available_replicas:
                deployDataDict['deployment_all_replicas_updated'] = "No"
            else:
                deployDataDict['deployment_all_replicas_updated'] = "Yes"
            # handle container ports etc. here
            deployDataDict['containerData'] = []
            for aContainer in i.spec.template.spec.containers:
                thisContainerData = {}
                if aContainer.name is not None:
                    thisContainerData['containerName'] = aContainer.name
                if aContainer.ports  is not None:
                    thisContainerData['containerPorts'] = []
                    for aPort in aContainer.ports:
                        if aPort.container_port is not None:
                            thisContainerData['containerPorts'].append(aPort.container_port)
                deployDataDict['containerData'].append(thisContainerData)
            neatDeployData.append(deployDataDict)
    if len(neatDeployData) == 0:
        return ERR
    else:
        return neatDeployData


def printDeploymentData(deploymentData):
    """
    pretty prints desired deployment data
    :param deploymentData: JSON data object
    :return: OK
    """
    for i in deploymentData.items:
        print("DEPLOYMENT----------------------")
        print("Namespace for this deployment: %s" % i.metadata.namespace)
        print("Name of this deployment: %s" % i.metadata.name)
        print("Deployment creation timestamp: %s" % i.metadata.creation_timestamp)
        print("UID for this deployment: %s" % i.metadata.uid)
        print("Strategy for this deployment is %s" % i.spec.strategy.type)
        print("Deployment source image: %s" % i.spec.template.spec.containers[0].image)
        print("Container port for this deployment: %s" % i.spec.template.spec.containers[0].ports[0].container_port)
        print("Available replicas for this deployment: %s" % i.status.available_replicas)
        if i.status.ready_replicas != i.status.available_replicas:
            print("WARNING: not all available replicas are in a ready state!")
        if i.status.unavailable_replicas is not None:
            print("WARNING: %s replicas are unavailable!" % i.status.unavailable_replicas)
        if i.status.updated_replicas != i.status.available_replicas:
            print("WARNING: not all replicas have updated (%s of %s updated, %s not updated)" % \
                (i.status.updated_replicas, i.status.available_replicas, (i.status.available_replicas - i.status.updated_replicas)))
        else:
            print("All replicas for this deployment are up to date.")
    print("Deployment data done.")
    return OK


def getNamespaces(apiClient):
    """
    returns list of namespaces from K8S cluster
    :param apiClient: v1 API client instance
    :return: ERR or JSON data object
    """
    try:
        namespaceData = apiClient.list_namespace()
    except Exception as e:
        logWriter(("ERROR retrieving namespaces: %s" % e), ERROR)
        return ERR
    return namespaceData


def prepNamespaces(namespaceData):
    """
    prepares Python data object from API namespace data
    :param namespaceData: JSON data from K8S API
    :return: Python list of dicts, or ERR
    """
    # initialise an empty list
    neatNamespaceData = []
    for i in namespaceData.items:
        # initialise empty dict
        nsDataDict = {'namespace_name': i.metadata.name, 'namespace_creation_timestamp': i.metadata.creation_timestamp,
                      'namespace_uid': i.metadata.uid, 'namespace_status': i.status.phase}
        neatNamespaceData.append(nsDataDict)
    if len(neatNamespaceData) == 0:
        return ERR
    else:
        return neatNamespaceData


def printNamespaces(namespaceData):
    """
    pretty print the relevant parts of namespace data
    :param namespaceData: JSON data object representing a K8S namespace list
    :return: OK
    """
    for i in namespaceData.items:
        print("NAMESPACE-----------------------------")
        print("Namespace name: %s" % i.metadata.name)
        print("Namespace created at %s" % i.metadata.creation_timestamp)
        print("Namespace UID is %s" % i.metadata.uid)
        print("Namespace status is %s" % i.status.phase)
    print("-----------------------------------")
    return OK


def getNodes(apiClient):
    """
    retrieve node data from K8S cluster
    :param apiClient: authenticated v1 K8S API client instance
    :return: JSON data object or ERR
    """
    try:
        nodeData = apiClient.list_node()
    except Exception as e:
        logWriter(("ERROR retrieving node data: %s" % e), ERROR)
        return ERR
    return nodeData


def prepNodeData(nodeData):
    """
    prepare Python data object from nodeData
    :param nodeData: JSON data from K8S API
    :return: Python list of dicts, or ERR
    """
    # initialise empty list for returned data
    neatNodeData = []
    for i in nodeData.items:
        # initialise an empty dict too
        nodeDataDict = {'node_name': i.metadata.name}
        if i.metadata.cluster_name is not None:
            nodeDataDict['node_cluster_name'] = i.metadata.cluster_name
        else:
            nodeDataDict['node_cluster_name'] = "None"
        # hacky stuff to determine node public IP happens here
        publicIP = ""
        for key in i.metadata.annotations:
            if "public-ip" in key:
                publicIP = i.metadata.annotations[key]
        if publicIP == "":
                publicIP = "this.ip.is.fake"
        nodeDataDict['node_public_ip'] = publicIP
        nodeDataDict['node_creation_timestamp'] = i.metadata.creation_timestamp
        if i.metadata.namespace is None:
            nodeDataDict['node_namespace'] = "None"
        else:
            nodeDataDict['node_namespace'] = i.metadata.namespace
        if i.spec.pod_cidr is not None:
            nodeDataDict['node_pod_network'] = i.spec.pod_cidr
        else:
            nodeDataDict['node_pod_network'] = "None"
        nodeDataDict['node_internal_ip'] = i.status.addresses[0].address
        # we want to have a list of conditions here, as follows:
        #   - condition name (Ready, PIDPressure, DiskPressure, MemoryPressure)
        #   - condition status (True or False)
        #   - last heartbeat time
        #   - last transition time
        nodeConditions = []
        for j in i.status.conditions:
            nodeConditionDict = {'condition_name': j.type, 'condition_status': j.status,
                                 'condition_last_heartbeat': j.last_heartbeat_time,
                                 'condition_last_transition': j.last_transition_time}
            nodeConditions.append(nodeConditionDict)
        nodeDataDict['node_condition_list'] = nodeConditions
        nodeDataDict['node_docker_runtime_version'] = i.status.node_info.container_runtime_version
        nodeDataDict['node_kubelet_version'] = i.status.node_info.kubelet_version
        nodeDataDict['node_architecture'] = i.status.node_info.architecture
        nodeDataDict['node_operating_system'] = i.status.node_info.operating_system
        nodeDataDict['node_kernel_version'] = i.status.node_info.kernel_version
        nodeDataDict['node_images'] = []
        for k in i.status.images:
            # if len(k.names) > 1, then we want the second item in the list; otherwise, we want the first
            if len(k.names) > 1:
                nodeDataDict['node_images'].append(k.names[1])
            else:
                nodeDataDict['node_images'].append(k.names[0])
        neatNodeData.append(nodeDataDict)
    if len(neatNodeData) == 0:
        return ERR
    else:
        return neatNodeData


def printNodeData(nodeData):
    """
    pretty print node data
    :param nodeData: node data as JSON object
    :return: OK
    """
    for i in nodeData.items:
        print("NODE------------------------------------")
        print("Node name is %s" % i.metadata.name)
        if i.metadata.cluster_name is not None:
            print("Node is part of cluster %s" % i.metadata.cluster_name)
        # hacky stuff to determine node public IP happens here
        publicIP = ""
        for key in i.metadata.annotations:
            if "public-ip" in key:
                publicIP = i.metadata.annotations[key]
        if publicIP != "":
            print("Node public IP is %s" % publicIP)
        print("Node creation time is %s" % i.metadata.creation_timestamp)
        if i.metadata.namespace is not None:
            print("Node namespace is %s" % i.metadata.namespace)
        if i.spec.pod_cidr is not None:
            print("Pod network is %s" % i.spec.pod_cidr)
        print("Node internal IP is %s" % i.status.addresses[0].address)
        # get node state - do not assume that number of elements in conditions will always be constant
        # so, what we should do here to identify problems:
        #   - iterate over conditions list
        #   - if status is True for any condition other than KubeletReady, there is a problem
        #   - report status of all conditions, or only ones that indicate a problem, plus overall Kubelet state?
        for j in i.status.conditions:
            if j.status == "True":
                if j.reason == "KubeletReady":
                    print("Node is in state READY since %s" % j.last_transition_time)
                else:
                    print("Node is reporting problem %s since %s" % (j.type, j.last_transition_time))
            elif j.status == "False":
                if j.reason == "KubeletReady":
                    print("Node is NOT READY since %s" % j.last_transition_time)
        # get node specs
        print("Docker runtime version on this node is %s" % i.status.node_info.container_runtime_version)
        print("Kubelet version on this node is %s" % i.status.node_info.kubelet_version)
        print("Node architecture and OS is %s/%s" % (i.status.node_info.architecture, i.status.node_info.operating_system))
        print("Node kernel version is %s" % i.status.node_info.kernel_version)
        # enumerate images present on node
        print("The following images are present on this node:")
        for k in i.status.images:
            print(" -- %s" % k.names[1])
    print("------------------------------------------------------")
    return OK


def getReplicas(apiClient,  k8sNamespace):
    """
    retrieve replica data from Kubernetes cluster
    :param apiClient: authenticated K8S API client instance
    :param k8sNamespace: namespace to query
    :return: JSON data object or ERR
    """
    if k8sNamespace == "ALL":
        try:
            replicaData = apiClient.list_replica_set_for_all_namespaces()
        except Exception as e:
            logWriter(("Could not retrieve replica set data - error is %s" % e), CRITICAL)
            return ERR
    else:
        try:
            replicaData = apiClient.list_namespaced_replica_set(k8sNamespace)
        except Exception as e:
            logWriter(("Could not retrieve replica set data - error is %s" % e), CRITICAL)
            return ERR
    return replicaData


def printReplicaData(replicaData):
    """
    pretty print replica data, or at least the parts we care about
    :param replicaData: JSON data object
    :return: OK
    """
    for i in replicaData.items:
        print("REPLICA-----------------------------------------------")
        print("Replica name is %s" % i.metadata.name)
        print("Replica namespace is %s" % i.metadata.namespace)
        print("Replica is part of app %s" % i.metadata.labels.app)
        print("Replica creation timestamp is %s" % i.metadata.creation_timestamp)
        print("Replica generation is %s" % i.metadata.generation)
        print("Number of desired replicas is %s" % i.spec.replicas)
        print("Replica uses container image %s" % i.spec.template.spec.containers[0].image)
        print("Replica has container name %s" % i.spec.template.spec.containers[0].name)
        print("Replica container port is %s" % i.spec.template.spec.containers[0].ports[0].container_port)
        print("Replica container protocol is %s" % i.spec.template.spec.containers[0].ports[0].protocol)
        print("Number of available replicas is %s" % i.status.available_replicas)
        print("Number of replicas ready is %s" % i.status.ready_replicas)
    return OK


def prepReplicaData(replicaData):
    """
    creates a Python data object from JSON API data
    :param replicaData: JSON format data from K8S API
    :return: PYthon list of dicts, or ERR
    """
    # set up empty list for return values
    neatReplicaData = []
    for i in replicaData.items:
        # init an empty dict
        replicaDataDict = {}
        replicaDataDict['replica_name'] = i.metadata.name
        replicaDataDict['replica_namespace'] = i.metadata.namespace
        if 'app' in i.metadata.labels:
            replicaDataDict['replica_app'] = i.metadata.labels['app']
        replicaDataDict['replica_creation_timestamp'] = i.metadata.creation_timestamp
        replicaDataDict['replica_generation'] = i.metadata.generation
        replicaDataDict['replica_desired_replica_count'] = i.spec.replicas
        # add logic here to handle multiple container definitions, and multiple ports & port names per replica
        replicaDataDict['container_data'] = []
        for j in i.spec.template.spec.containers:
            # initialise an empty dict for container data
            containerData = {}
            containerData['replica_container_image'] = j.image
            containerData['replica_container_name'] = j.name
            if j.ports is not None:
                # add support for multiple ports here
                portData = []
                for k in j.ports:
                    thisPort = {}
                    thisPort['replica_container_port'] = k.container_port
                    thisPort['replica_container_protocol'] = k.protocol
                    portData.append(thisPort)
                containerData['portData'] = portData
            else:
                portData = []
                thisPort = {}
                thisPort['replica_container_port'] = "0"
                thisPort['replica_container_protocol'] = "None"
                portData.append(thisPort)
                containerData['portData'] = portData
            replicaDataDict['container_data'].append(containerData)
        replicaDataDict['replica_available_replicas'] = i.status.available_replicas
        replicaDataDict['replica_labeled_replicas'] = i.status.fully_labeled_replicas
        replicaDataDict['replica_ready_replicas'] = i.status.ready_replicas
        replicaDataDict['replica_replica_count'] = i.status.replicas
        if i.status.ready_replicas == i.spec.replicas:
            replicaDataDict['replica_all_replicas_ready'] = "True"
        else:
            replicaDataDict['replica_all_replicas_ready'] = "False"
        neatReplicaData.append(replicaDataDict)
    if len(neatReplicaData) == 0:
        return ERR
    else:
        return neatReplicaData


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
    if not os.path.exists(configFile) or not os.path.isfile(configFile):
        logWriter(("Cannot open config file %s" % configFile), CRITICAL)
        logWriter("This means connections to Kubernetes will fail.", CRITICAL)
        logWriter("Check file contents and permissions before running this tool again.", CRITICAL)
        logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)

    if myOpts.verbose:
        # log name of server from config file to logs
        yamlData = parseYaml(configFile)
        if yamlData != ERR:
            logWriter(("Using %s as Kubernetes upstream" % yamlData['clusters'][0]['cluster']['server']), INFO)
            logWriter(("Kubernetes user is %s" % yamlData['users'][0]['name']), INFO)

    # # load Kubernetes config & initialise API connection
    # try:
    #     config.load_kube_config(configFile)
    # except Exception, e:
    #     logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
    #     logWriter("This means connections to Kubernetes will fail.", CRITICAL)
    #     logWriter("Cannot continue - aborting!", CRITICAL)
    #     sys.exit(1)
    # try:
    #     v1 = client.CoreV1Api()
    # except Exception, e:
    #     logWriter(("error initialising API client: %s" % e), CRITICAL)
    #     sys.exit(1)
    # try:
    #     newApi = client.AppsV1Api()
    # except Exception, e:
    #     logWriter(("error initialising API client: %s" % e), CRITICAL)
    #     sys.exit(1)

    # init Kubernetes client config object
    #myToken = "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrdWJlcm5ldGVzL3NlcnZpY2VhY2NvdW50Iiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9uYW1lc3BhY2UiOiJsaXRoaXVtIiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9zZWNyZXQubmFtZSI6InphYmJpeC10b2tlbi03N3hoeiIsImt1YmVybmV0ZXMuaW8vc2VydmljZWFjY291bnQvc2VydmljZS1hY2NvdW50Lm5hbWUiOiJ6YWJiaXgiLCJrdWJlcm5ldGVzLmlvL3NlcnZpY2VhY2NvdW50L3NlcnZpY2UtYWNjb3VudC51aWQiOiJjNWQ0NjY0NS02N2ZmLTExZTktYWRjNi0wMDUwNTY5NDE2ODIiLCJzdWIiOiJzeXN0ZW06c2VydmljZWFjY291bnQ6bGl0aGl1bTp6YWJiaXgifQ.EsAnj8ry3oZCgW9gU8V0EftG8noXyM8alhxHpnV_6noGHzEdk2Jzkc5Qvwx5_AeWtDUGDbaq5JElLld2dywzU1Z99BfJzeZeVsiDtd0N9Hux-TPxtwoK3LHlhid_qqXwuD-sV1p-q7TMRqrQhiHBGPmvCqOCdiib5Y3fDYNKxS87hQi0Yt4kc4ucuXWq60YNKFRoNpFVADl25Yes2Ym1xMLmF1ir0ucE60fZnLhyK8jnePNvHI4WdCttWn40-1nFo5EmAhyO7O2gCvkQxK5XuQRum0WkEpMgGUQMVBvv38omZeb1UrI3Rnw8zKPgUC--gvZzOaHaulndiCTvzdzFuQ"
    myToken="LnajRF-2onqGCbc1d0TZA2lSWud34rtn44MpfqtVkvg"
    myConfiguration = client.Configuration()
    # obtain Kubernetes config & authenticate against the cluster, then create API client objects
    try:
        config.load_incluster_config()
    except Exception as e:
        logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
        logWriter("This means connections to Kubernetes will fail.", CRITICAL)
        logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)
    ### somewhere in this section, there is a mistake w/r/t initiating the API client
    myConfiguration.host = myOpts.kubeUrl
    myConfiguration.verify_ssl = False
    myConfiguration.api_key = {"authorization": "Bearer" + myToken}
    myClient = client.ApiClient(myConfiguration)
    try:
        v1 = client.CoreV1Api(myClient)
    except Exception as e:
        logWriter(("error initialising API client: %s" % e), CRITICAL)
        print(e)
        sys.exit(1)

    # at this point, we have an authenticated API client and are ready to query Kubernetes
    # now we must decide what to do based on the value of myOpts.command

    # get-pods command
    if myOpts.command in ["get-pods", "get-all"]:
        logWriter("retrieving pod data", INFO)
        ret = getPodData(v1, myOpts.kubeNamespace)
        if ret != ERR:
            podData = prepPodData(ret)
            pprint(podData)
    # end of get-pods command handler

    # get-deployments command
    if myOpts.command in ["get-deployments", "get-all"]:
        logWriter("retrieving deployment data", INFO)
        # TO DO: add support for myOpts.namespace to getDeploymentData()
        # code below gets all deployments
        deployData = getDeploymentData(v1, myOpts.kubeNamespace)
        if deployData != ERR:
            depData = prepDeploymentData(deployData)
            if depData != ERR:
                pprint(depData)
    # end of get-deployments command handler

    # get-namespaces command
    if myOpts.command in ["get-namespaces", "get-all"]:
        logWriter("retrieving namespace data", INFO)
        # list component status
        nsData=getNamespaces(v1)
        if nsData != ERR:
            namespaceData = prepNamespaces(nsData)
            if namespaceData != ERR:
                pprint(namespaceData)
    # end of get-namespaces command handler

    # get-nodes command
    if myOpts.command in ["get-nodes", "get-all"]:
        logWriter("retrieving node data", INFO)
        # list nodes
        nodeData = getNodes(v1)
        if nodeData != ERR:
            nodesData = prepNodeData(nodeData)
            if nodesData != ERR:
                pprint(nodesData)
    # end of get-nodes command handler

    # get-replicas command
    if myOpts.command in ["get-replicas", "get-all"]:
        logWriter("retrieving replica data", INFO)
        # list replicas
        replicaData = getReplicas(v1, myOpts.kubeNamespace)
        if replicaData != ERR:
            replData = prepReplicaData(replicaData)
            if replData != ERR:
                pprint(replData)
    # end of get-replicas command handler

    # get-restarts command
    if myOpts.command in ["get-restarts", "get-all"]:
        logWriter("retrieving pod restart count")
        # get pod data
        podData = getPodData(v1, myOpts.kubeNamespace)
        if podData != ERR:
            restartCount = getPodRestartCount(prepPodData(podData), myOpts.kubeNamespace)
            if restartCount != ERR:
                print(restartCount)
    # end of get-restarts command handler

    # get-problem-pods command
    if myOpts.command in ["get-problem-pods", "get-all"]:
        logWriter("retrieving problem pods")
        # get pod data
        podData = getPodData(v1, myOpts.kubeNamespace)
        if podData != ERR:
            #problemPods = podProblemTest(podData, myOpts.kubeNamespace)
            # 3 lines below toggled off for testing - MSL
            problemPods = getPodProblems(podData, myOpts.kubeNamespace)
            if problemPods != ERR:
                print(problemPods)
    # end of get-problem-pods command handler

    # show-pod command handler
    if myOpts.command in ["show-pod", "get-all"]:
        logWriter("showing single pod")
        # get pod data
        podData = getPodData(v1, myOpts.kubeNamespace)
        if podData != ERR:
            showPod(podData, myOpts.podName, myOpts.kubeNamespace)
    # end of show-pod command handler

    # get-pod-count command handler
    if myOpts.command == "get-pod-count":
        logWriter("getting pod count for pods matching %s in namespace %s" % (myOpts.podName, myOpts.kubeNamespace))
        podData = getPodData(v1, myOpts.kubeNamespace)
        if podData != ERR:
            podCount = getPodCounts(podData, myOpts.kubeNamespace, myOpts.podName)
            if myOpts.opsMode == "compare":
                if podCount != int(myOpts.expectCount):
                    print("CRITICAL: pod count (%s) does NOT match expected count (%s)!" % (podCount, myOpts.expectCount))
                else:
                    print("OK: pod counts MATCH expected count!")
            elif myOpts.opsMode == "report":
                print(podCount)
    # end of get-pod-count command handler

    logWriter("program run complete.", INFO)
    return OK


if __name__ == '__main__':
    main()
    sys.exit()

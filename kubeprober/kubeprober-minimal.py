#!/usr/bin/python
"""
kubeprober-minimal.py:  Python tool to retrieve all manner of data from a Kubernetes cluster
                monolithic version of various more specialised monitoring scripts for K8S
                stub version for testing things - do not use in prod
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

# define constants
OK = "OK"
ERR = "ERR"
LOGFILE = "kubeprober.log"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"
VERBOSE=True


def makeParser():
    """
    constructs command-line parser
    :return: OptionParser instance
    """
    defaultKubeconfig = os.environ.get("KUBECONFIG")
    myParser = OptionParser(usage="Usage: kubeprober [options]")
    myParser.add_option('-c', '--config', action="store", dest="configFile",
                        default=defaultKubeconfig, help="config file for Kubernetes API")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('--get-pods', action='store_true', dest="getPods", help="retrieve pod data", default=False)
    myParser.add_option('--get-deployments', action='store_true', dest="getDeployments",
                        help="retrieve deployment data", default=False)
    myParser.add_option('--get-namespaces', action='store_true', dest="getNamespaces",
                        help="retrieve namespace data", default=False)
    myParser.add_option('--get-nodes', action='store_true', dest="getNodes", help="retrieve node data", default=False)
    myParser.add_option('--get-replicas', action='store_true', dest="getReplicas",
                        help="retrieve replica data", default=False)
    myParser.add_option('--get-events', action='store_true', dest="getEvents",
                        help="retrieve event data", default=False)
    myParser.add_option('--get-all', action='store_true', dest="getAll", help="retrieve all data", default=False)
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
    if VERBOSE:
        pprint(eventData)
    return eventData


def prepEventData(eventData):
    """
    prettifies event data from getEventData() into Pythonic data object
    :param eventData: JSON object with event data from K8S
    :return: list of dicts of event data
    """
    # init an empty list
    neatEventData = []
    for i in eventData.items:
        eventDataDict = {}
        eventDataDict['objectKind'] = i.involved_object.kind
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
        if timeNow - thisEvent.eventLastTimestamp < maxEventAge:
            # event is in time window we care about, but is it a scaling event?
            if thisEvent.eventReason == 'ScalingReplicaSet':
                scalingEvents = scalingEvents + 1
    return scalingEvents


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
    if VERBOSE:
        pprint(podData)
    return podData


def getPodRestarts(podData, desiredNamespace):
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


def getDeploymentData(apiClient):
    """
    retrieve deployment data from K8S API
    :param apiClient: authenticated AppsV1Api instance
    :return: JSON data object or ERR
    """
    try:
        deploymentData = apiClient.list_deployment_for_all_namespaces()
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
        deployDataDict = {'deployment_namespace': i.metadata.namespace, 'deployment_name': i.metadata.name,
                          'deployment_creation_timestamp': i.metadata.creation_timestamp,
                          'deployment_uid': i.metadata.uid, 'deployment_strategy': i.spec.strategy.type,
                          'deployment_source_image': i.spec.template.spec.containers[0].image,
                          'deployment_container_port': i.spec.template.spec.containers[0].ports[0].container_port,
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
                  (i.status.updated_replicas, i.status.available_replicas,
                   (i.status.available_replicas - i.status.updated_replicas)))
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
            nodeDataDict['node_images'].append(k.names[1])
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
        print("Node architecture and OS is %s/%s" %
              (i.status.node_info.architecture, i.status.node_info.operating_system))
        print("Node kernel version is %s" % i.status.node_info.kernel_version)
        # enumerate images present on node
        print("The following images are present on this node:")
        for k in i.status.images:
            print(" -- %s" % k.names[1])
    print("------------------------------------------------------")
    return OK


def getReplicas(apiClient):
    """
    retrieve replica data from Kubernetes cluster
    :param apiClient: authenticated K8S API client instance
    :return: JSON data object or ERR
    """
    try:
        replicaData = apiClient.list_replica_set_for_all_namespaces()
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
            # print i.metadata.labels.keys()
            replicaDataDict['replica_app'] = i.metadata.labels['app']
        replicaDataDict['replica_creation_timestamp'] = i.metadata.creation_timestamp
        replicaDataDict['replica_generation'] = i.metadata.generation
        replicaDataDict['replica_desired_replica_count'] = i.spec.replicas
        replicaDataDict['replica_container_image'] = i.spec.template.spec.containers[0].image
        replicaDataDict['replica_container_name'] = i.spec.template.spec.containers[0].name
        replicaDataDict['replica_container_port'] = i.spec.template.spec.containers[0].ports[0].container_port
        replicaDataDict['replica_container_protocol'] = i.spec.template.spec.containers[0].ports[0].protocol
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
    theParser = makeParser()
    (myOpts, myArgs) = theParser.parse_args()
    # log full config file path if in verbose mode
    myPath = os.getcwd()
    cfgFilepath = os.path.join(myPath, myOpts.configFile)
    if myOpts.verbose:
        logWriter(("Using config file %s for this run" % cfgFilepath), INFO)

    # process command-line arguments
    configFile = myOpts.configFile
    if (not os.path.exists(configFile) or not os.path.isfile(configFile)):
        logWriter(("Cannot open config file %s" % cfgFilepath), CRITICAL)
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

    try:
        config.load_kube_config(configFile)
    except Exception as e:
        logWriter("Could not process config file %s - error is %s" % (configFile, e), CRITICAL)
        logWriter("This means connections to Kubernetes will fail.", CRITICAL)
        logWriter("Cannot continue - aborting!", CRITICAL)
        sys.exit(1)
    try:
        v1 = client.CoreV1Api()
    except Exception as e:
        logWriter(("error initialising API client: %s" % e), CRITICAL)
        sys.exit(1)
    try:
        newApi = client.AppsV1Api()
    except Exception as e:
        logWriter(("error initialising API client: %s" % e), CRITICAL)
        sys.exit(1)
    # now see if it worked
    if myOpts.getEvents:
        getEventData(v1)
        sys.exit()
    if myOpts.getPods or myOpts.getAll:
        logWriter("retrieving pod data", INFO)
        ret = getPodData(v1)
        if ret != ERR:
            podData = prepPodData(ret)
            pprint(podData)
    if myOpts.getDeployments or myOpts.getAll:
        logWriter("retrieving deployment data", INFO)
        # code below gets all deployments
        deployData = getDeploymentData(newApi)
        if deployData != ERR:
            depData = prepDeploymentData(deployData)
            if depData != ERR:
                pprint(depData)
    if myOpts.getNamespaces or myOpts.getAll:
        logWriter("retrieving namespace data", INFO)
        # list component status
        nsData = getNamespaces(v1)
        if nsData != ERR:
            namespaceData = prepNamespaces(nsData)
            if namespaceData != ERR:
                pprint(namespaceData)
    if myOpts.getNodes or myOpts.getAll:
        logWriter("retrieving node data", INFO)
        # list nodes
        nodeData = getNodes(v1)
        if nodeData != ERR:
            nodesData = prepNodeData(nodeData)
            if nodesData != ERR:
                pprint(nodesData)
    if myOpts.getReplicas or myOpts.getAll:
        logWriter("retrieving replica data", INFO)
        # list replicas for all namespaces
        replicaData = getReplicas(newApi)
        if replicaData != ERR:
            replData = prepReplicaData(replicaData)
            if replData != ERR:
                pprint(replData)
    logWriter("program run complete.", INFO)
    return OK


if __name__ == '__main__':
    main()
    sys.exit()

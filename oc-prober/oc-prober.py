#!/usr/bin/python
"""
oc-prober.py:   tool to query Openshift cluster using REST API
                for use from monitoring suites such as Nagios or Zabbix
                written for Openshift version 3.7
                Michael Liermann (michael.liermann@playsafesa.com), February 2020

Token: eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrdWJlcm5ldGVzL3NlcnZpY2VhY2NvdW50Iiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9uYW1lc3BhY2UiOiJsaXRoaXVtIiwia3ViZXJuZXRlcy5pby9zZXJ2aWNlYWNjb3VudC9zZWNyZXQubmFtZSI6InVhdHUtdG9rZW4tYzFycDQiLCJrdWJlcm5ldGVzLmlvL3NlcnZpY2VhY2NvdW50L3NlcnZpY2UtYWNjb3VudC5uYW1lIjoidWF0dSIsImt1YmVybmV0ZXMuaW8vc2VydmljZWFjY291bnQvc2VydmljZS1hY2NvdW50LnVpZCI6ImY2ODIzNDRjLTU5NWEtMTFlYS1iY2RkLTAwNTA1Njk0MTY4MiIsInN1YiI6InN5c3RlbTpzZXJ2aWNlYWNjb3VudDpsaXRoaXVtOnVhdHUifQ.njtd3LrirWbbL3ZyUs2TKxQEGs1xSroD7oMAHZ07VDlkIjFsbac_lisqr8_zE8lQnFa5PXTY5fhCS14bHXzVwZ8zGxFPFPMXh5lSOODAnovf8hMFR2MwBSxcOAp2ToWG4PhxDFJlLf0UqgkgfKeuSW9gMuVd2HNz7a9s9GN8SFphUJg2Fe9bloTkjMNKOq6SCXUOUyY10huUb6To9CeQcGDtYo4JFhfHscL7x_tSKViW3-0TE9q0C4m35Z4BlUPA44Qs8OoSzgCYIiFFgaBeEILZsz-awrWNLfqT2jH7hhAyVQmhXuWIJFuvEe_U68Hh2WVPVxv92SboKbQuFHO7EA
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
from datetime import datetime
import pytz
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


# below needs to be reworked to match commands this tool will support - MSL
def makeParser():
    """
    create better command-line parser with subcommands
    :return: ArgumentParser instance
    """
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help='verbose mode')
    myParser.add_argument('-D', '--debug', action='store_true', default=False, help="debug mode")
    # implement subparsers for different modes of operation below
    cmdParser = myParser.add_subparsers(dest='command', help='subcommand to query cluster')
    # set up parent parser for the subcommand parsers with required common options
    parentParser = argparse.ArgumentParser(add_help=False)
    parentParser.add_argument('-S', '--ssl', action='store_true', default=False, help="use SSL for API call")
    parentParser.add_argument('-u', '--url', action='store', dest='ocUrl', help="URL of Openshift cluster",
                              required=True)
    parentParser.add_argument('-p', '--port', action='store', dest='ocPort', help="Openshift cluster port",
                              required=True)
    parentParser.add_argument('-t', "--token", dest='osToken', action='store',
                              help='bearer token for Openshift API auth', required=True)
    ###
    getPodsParser = cmdParser.add_parser('get-pods', parents=[parentParser], help='get list of pods')
    getPodsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                               help="namespace to inspect, ALL if not specified")
    ###
    getDeploymentsParser = cmdParser.add_parser('get-deployments', parents=[parentParser],
                                                help='get list of deployments')
    getDeploymentsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                      help="namespace to inspect, ALL if not specified")
    ###
    getRestartsParser = cmdParser.add_parser('get-restarts', parents=[parentParser], help='get pod restart count')
    getRestartsParser.add_argument('-o', '--output', action='store', dest='outputFormat', choices=['numeric', 'text'],
                                   default='numeric', help='output format')
    getRestartsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                   help="namespace to inspect, ALL if not specified")
    ###
    getProblemPodsParser = cmdParser.add_parser('get-problem-pods', parents=[parentParser],
                                                help='get list of pods with problems')
    getProblemPodsParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                      help="namespace to inspect, ALL if not specified")
    ###
    getNamespacesParser = cmdParser.add_parser('get-namespaces', parents=[parentParser], help='list namespaces')
    ###
    getNodesParser = cmdParser.add_parser('get-nodes', parents=[parentParser], help='get list of nodes in cluster')
    ###
    getPodCountParser = cmdParser.add_parser('get-pod-count', parents=[parentParser], help='get pod count')
    getPodCountParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                                   help="namespace to inspect, ALL if not specified")
    getPodCountParser.add_argument('-e', '--expected', action='store', dest='expectCount', type=int,
                                   help="expected pod count", default=0)
    getPodCountParser.add_argument('-N', '--name', action='store', dest='podName', default="ALL",
                                   help="pod name to inspect, ALL if not specified")
    getPodCountParser.add_argument('-m', '--mode', action='store', dest='opsMode', default="report",
                                   choices=['compare', 'report'], help="mode of operation")
    ###
    showPodParser = cmdParser.add_parser('show-pod', parents=[parentParser], help='show details of specific pod')
    showPodParser.add_argument('-n', '--namespace', action='store', dest='kubeNamespace', default="ALL",
                               help="namespace to inspect, ALL if not specified")
    showPodParser.add_argument('-N', '--name', action='store', dest='podName',
                               help="pod name to inspect, ALL if not specified")
    ###
    return myParser


def makeRequest(requestUrl, requestToken, requestMethod):
    """
    make HTTP request to Openshift REST API
    :param requestUrl: base URL for request (http://server:port or https://server:port)
    :param requestToken: bearer token for REST API authentication
    :param requestMethod: API method (/api/version/method or similar)
    :return: API response object, or ERR
    """
    theHeaders = {"Authorization": "Bearer %s" % requestToken}
    theUrl = "%s/%s" % (requestUrl, requestMethod)
    logWriter("making REST call to %s" % theUrl, INFO)
    try:
        r = requests.get(theUrl, headers=theHeaders, verify=False)
    except Exception as e:
        print("FAIL: %s" % e)
        logWriter("API connection failed: %s" % e, CRITICAL)
        return ERR
    return r.json()


def getPodData(osUrl, osNamespace, osToken, verbose=False):
    """
    get data on pods from Openshift
    :param osUrl: base URL (with protocol & port) of Openshift server/cluster
    :param osNamespace: K8S namespace for which to get pod details
    :param osToken: bearer token for REST call
    :return: JSON data structure or ERR
    """
    logWriter("retrieving list of pods for namespace %s" % osNamespace, INFO)
    reqMethod = "/api/v1/namespaces/%s/pods" % osNamespace
    # GET /api/v1/namespaces/{namespace}/pods
    # and also maybe GET /api/v1/namespaces/{namespace}/pods/{name}/status
    return makeRequest(osUrl, osToken, reqMethod)


def getDeployments(osUrl, osNamespace, osToken, verbose=False):
    """
        get data on deployments from Openshift
        :param osUrl: base URL (with protocol & port) of Openshift server/cluster
        :param osNamespace: K8S namespace for which to get pod details
        :param osToken: bearer token for REST call
        :return: JSON data structure or ERR
        """
    logWriter("retrieving deployments for namespace %s" % osNamespace, INFO)
    reqMethod = "/oapi/v1/namespaces/%s/deploymentconfigs" % osNamespace
    # GET /oapi/v1/namespaces/{namespace}/deploymentconfigs
    # and also maybe GET /oapi/v1/namespaces/{namespace}/deploymentconfigs/{name}/status
    return makeRequest(osUrl, osToken, reqMethod)


def prepDeploymentData(deploymentData):
    """
    prepares Python data object from JSON API response data
    :param deploymentData: JSON data from K8S API
    :return: Python list of dicts, or ERR
    """
    # initialise empty list
    neatDeployData = []
    # iterate over data from API and construct a dict for each
    for i in deploymentData['items']:
        if i is not None:
            # switch below off later - MSL
            pprint.pprint(i)
            deployDataDict = {'deployment_namespace': i['metadata']['namespace'], 'deployment_name': i['metadata']['name'],
                              'deployment_creation_timestamp': i['metadata']['creationTimestamp'],
                              'deployment_uid': i['metadata']['uid'], 'deployment_strategy': i['spec']['strategy']['type'],
                              'deployment_source_image': i['spec']['template']['spec']['containers'][0]['image'],
                              # 'deployment_container_port': i.spec.template.spec.containers[0].ports[0].container_port,
                              'deployment_available_replicas': i['status']['availableReplicas'],
                              'deployment_ready_replicas': i['status']['readyReplicas']}
            if i['status']['availableReplicas'] == i['status']['readyReplicas']:
                deployDataDict['deployment_all_replicas_ready'] = "Yes"
            else:
                deployDataDict['deployment_all_replicas_ready'] = "No"
            if i['status']['unavailableReplicas'] is not None:
                deployDataDict['deployment_unavailable_replicas'] = i['status']['unavailableReplicas']
            else:
                deployDataDict['deployment_unavailable_replicas'] = 0
            deployDataDict['deployment_updated_replicas'] = i['status']['updatedReplicas']
            if i['status']['updatedReplicas'] != i['status']['availableReplicas']:
                deployDataDict['deployment_all_replicas_updated'] = "No"
            else:
                deployDataDict['deployment_all_replicas_updated'] = "Yes"
            # handle container ports etc. here
            deployDataDict['containerData'] = []
            for aContainer in i['spec']['template']['spec']['containers']:
                thisContainerData = {}
                if aContainer['name'] is not None:
                    thisContainerData['containerName'] = aContainer['name']
                if 'ports' in aContainer and aContainer['ports'] is not None:
                    thisContainerData['containerPorts'] = []
                    for aPort in aContainer['ports']:
                        if 'containerPort' in aPort and aPort['containerPort'] is not None:
                            thisContainerData['containerPorts'].append(aPort['containerPort'])
                deployDataDict['containerData'].append(thisContainerData)
            neatDeployData.append(deployDataDict)
    if len(neatDeployData) == 0:
        return ERR
    else:
        return neatDeployData


def getNodes(osUrl, osToken, verbose=False):
    """
    get data on cluster nodes from Openshift
    :param osUrl: base URL of Openshift API
    :param osNamespace: namespace to probe
    :param osToken: bearer token for API authentication
    :param verbose: verbose on or off
    :return: JSON data object or ERR
    """
    logWriter("retrieving nodes", INFO)
    reqMethod = "/api/v1/nodes"
    # GET /api/v1/nodes and also possibly GET /api/v1/nodes/{name}/status
    myNodes = makeRequest(osUrl, osToken, reqMethod)
    if myNodes['status'] == "Failure" or myNodes['code'] == 403:
        print("ERROR: %s" % myNodes['message'])
        return ERR
    if myNodes == ERR:
        return ERR
    return myNodes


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


def prepPodData(podData):
    """
    reformats pod data retrieved from K8S into a nicer Python object
    :param podData: JSON pod data retrieved from K8S
    :return: list of dicts of pod data, or ERR
    """
    # initialise empty list
    neatPodData = []
    for i in podData:
        podDataDict = {}
        podDataDict['pod_name'] = str(i['metadata']['name'])
        if "podIP" in i['status']:
            podDataDict['pod_ip'] = str(i['status']['podIP'])
        else:
            podDataDict['pod_ip'] = "0.0.0.0"
        podDataDict['pod_namespace'] = str(i['metadata']['namespace'])
        podDataDict['pod_restart_count'] = i['status']['containerStatuses'][0]['restartCount']
        podDataDict['pod_base_image'] = str(i['spec']['containers'][0]['image'])
        if "ports" in i['spec']['containers'][0]:
            if i['spec']['containers'][0]['ports'] is not None:
                podDataDict['pod_container_port'] = i['spec']['containers'][0]['ports'][0]['containerPort']
        else:
            podDataDict['pod_container_port'] = "None"
        podChanged = False
        lastState = ""
        if i['status']['containerStatuses'][0]['lastState'] is not None:
            if "running" in i['status']['containerStatuses'][0]['lastState']:
                if i['status']['containerStatuses'][0]['lastState']['running'] is not None:
                    podChanged = True
                    lastState = "RUNNING"
            elif "terminated" in i['status']['containerStatuses'][0]['lastState']:
                if i['status']['containerStatuses'][0]['lastState']['terminated'] is not None:
                    podChanged = True
                    lastState = "TERMINATED"
            elif "waiting" in i['status']['containerStatuses'][0]['lastState']:
                if i['status']['containerStatuses'][0]['lastState']['waiting'] is not None:
                    podChanged = True
                    lastState = "WAITING"
        if podChanged:
            podDataDict['pod_last_state'] = lastState
        # get current container state for this pod
        theStatus = ""
        if "running" in i['status']['containerStatuses'][0]['state']:
            if i['status']['containerStatuses'][0]['state']['running'] is not None:
                theStatus = "Running"
        if "terminated" in i['status']['containerStatuses'][0]['state']:
            if i['status']['containerStatuses'][0]['state']['terminated'] is not None:
                theStatus = "Terminated"
        if "waiting" in i['status']['containerStatuses'][0]['state']:
            if i['status']['containerStatuses'][0]['state']['waiting'] is not None:
                theStatus = "Waiting"
        podDataDict['pod_container_status'] = theStatus
        podDataDict['pod_host_ip'] = str(i['status']['hostIP'])
        podDataDict['pod_start_time'] = datetime.strptime(i['status']['startTime'], "%Y-%m-%dT%H:%M:%SZ")
        podDataDict['pod_cluster_node'] = str(i['spec']['nodeName'])
        # initialise empty list for pod_state_changes
        podDataDict['pod_state_changes'] = []
        # get list of all state changes & list
        for k in i['status']['conditions']:
            stateChange = {}
            stateChange['state'] = str(k['type'])
            stateChange['time'] = datetime.strptime(k['lastTransitionTime'], "%Y-%m-%dT%H:%M:%SZ")
            podDataDict['pod_state_changes'].append(stateChange)
        timeNow = datetime.utcnow()
        timeRunning = (timeNow - datetime.strptime(i['status']['startTime'], "%Y-%m-%dT%H:%M:%SZ"))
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
    for i in podData['items']:
        if str(i['metadata']['name']).startswith(podName) and i['metadata']['namespace'] == podNamespace:
            pprint.pprint(i)
    return OK


def getPodCounts(podData, podNamespace, podName):
    """
    obtain count of active pods matching namespace and name combination
    :param podData: pod data from getPodData()
    :param podNamespace: namespace to check (likely not needed - getPodData filters on namespace)
    :param podName: pod name spec (do startswith match)
    :return: count of running pods, or ERR if operation fails for some reason
    """
    podsFound = 0
    for i in podData['items']:
        if podNamespace == "ALL":
            if podName == "ALL":
                if i['status']['container_statuses'][0]['ready']:
                    podsFound += 1
            elif podName != "ALL":
                if str(i['metadata']['name']).startswith(podName):
                    if i['status']['containerStatuses'][0]['ready']:
                        podsFound += 1
        elif i['metadata']['namespace'] == podNamespace:
            if str(i['metadata']['name']).startswith(podName) or podName == "ALL":
                if i['status']['containerStatuses'][0]['ready']:
                    podsFound += 1
    return podsFound


def unpackPodStatus(statusList):
    """
    convert a list of Kubernetes pod statuses into a Pythonic dict to allow easier querying
    :param statusList: list of pod status conditions from Kubernetes API
    :return: dict of dicts, or ERR
    """
    # add checks for existence of 'message' and 'reason' fields before trying to assign them
    podConditions = {}
    for thisStatus in statusList:
        podStatusDetail = {}
        # logic for ContainersNotReady status goes here
        if thisStatus['type'] == "Ready" and thisStatus['status'] == "False":
            if "message" in thisStatus:
                if "unready status" in thisStatus['message']:
                    if "reason" in thisStatus and thisStatus['reason'] == "ContainersNotReady":
                        # seems safe to assume this pod is in an unready state
                        podConditions['containersready'] = {}
                        podConditions['containersready']['status'] = False
                        podConditions['containersready']['message'] = thisStatus['message']
                        podConditions['containersready']['reason'] = thisStatus['reason']
                        # also set readiness status condition
                        podStatusDetail['status'] = False
                        podStatusDetail['message'] = thisStatus['message']
                        podStatusDetail['reason'] = thisStatus['reason']
                        podConditions['ready'] = podStatusDetail
                    elif "reason" in thisStatus and thisStatus['reason'] != "ContainersNotReady":
                        # pod not ready for some other reason
                        podStatusDetail['status'] = False
                        podStatusDetail['message'] = thisStatus['message']
                        podStatusDetail['reason'] = thisStatus['reason']
                        podConditions['ready'] = podStatusDetail
                        # need to set containersready details
                        podConditions['containersready'] = {}
                        podConditions['containersready']['status'] = False
                        podConditions['containersready']['message'] = thisStatus['message']
                        podConditions['containersready']['reason'] = thisStatus['reason']
                elif "unready status" not in thisStatus['message']:
                    # pod is not ready, but no message regarding an unready container
                    podStatusDetail['status'] = False
                    podStatusDetail['message'] = thisStatus['message']
                    if "reason" in thisStatus:
                        podStatusDetail['reason'] = thisStatus['reason']
                    else:
                        podStatusDetail['reason'] = "no reason found"
                    podConditions['ready'] = podStatusDetail
                    # need to set containersready details
                    podConditions['containersready'] = {}
                    podConditions['containersready']['status'] = False
                    podConditions['containersready']['message'] = thisStatus['message']
                    podConditions['containersready']['reason'] = podStatusDetail['reason']
            elif "message" not in thisStatus:
                # pod is not ready, but no message regarding an unready container
                podStatusDetail['status'] = False
                podStatusDetail['message'] = "no message found"
                if "reason" in thisStatus:
                    podStatusDetail['reason'] = thisStatus['reason']
                else:
                    podStatusDetail['reason'] = "no reason found"
                podConditions['ready'] = podStatusDetail
                # need to set containersready details
                podConditions['containersready'] = {}
                podConditions['containersready']['status'] = False
                podConditions['containersready']['message'] = podStatusDetail['message']
                podConditions['containersready']['reason'] = podStatusDetail['reason']
        elif thisStatus['type'] == "Ready" and thisStatus['status'] == 'True':
            podStatusDetail['status'] = True
            podConditions['containersready'] = {}
            podConditions['containersready']['status'] = True
            if "message" in thisStatus:
                podConditions['containersready']['message'] = thisStatus['message']
                podStatusDetail['message'] = thisStatus['message']
            else:
                podConditions['containersready']['message'] = "no message found"
                podStatusDetail['message'] = "no message found"
            if "reason" in thisStatus:
                podConditions['containersready']['reason'] = thisStatus['reason']
                podStatusDetail['reason'] = thisStatus['reason']
            else:
                podConditions['containersready']['reason'] = "no reason found"
                podStatusDetail['reason'] = "no reason found"
            podConditions['ready'] = podStatusDetail
        elif thisStatus['type'] == "Initialized":
            if thisStatus['status'] == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            if 'message' in thisStatus:
                podStatusDetail['message'] = thisStatus['message']
            else:
                podStatusDetail['message'] = "no message found"
            if 'reason' in thisStatus:
                podStatusDetail['reason'] = thisStatus['reason']
            else:
                podStatusDetail['reason'] = "no reason found"
            podConditions['initialized'] = podStatusDetail
        elif thisStatus['type'] == "ContainersReady":
            if thisStatus['status'] == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            if 'message' in thisStatus:
                podStatusDetail['message'] = thisStatus['message']
            else:
                podStatusDetail['message'] = "no message found"
            if 'reason' in thisStatus:
                podStatusDetail['reason'] = thisStatus['reason']
            else:
                podStatusDetail['reason'] = "no reason found"
            podConditions['containersready'] = podStatusDetail
        elif thisStatus['type'] == "PodScheduled":
            if thisStatus['status'] == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            if 'message' in thisStatus:
                podStatusDetail['message'] = thisStatus['message']
            else:
                podStatusDetail['message'] = "no message found"
            if 'reason' in thisStatus:
                podStatusDetail['reason'] = thisStatus['reason']
            else:
                podStatusDetail['reason'] = "no reason found"
            podConditions['podscheduled'] = podStatusDetail
        elif thisStatus['type'] == "Unschedulable":
            if thisStatus['status'] == 'True':
                podStatusDetail['status'] = True
            else:
                podStatusDetail['status'] = False
            if 'message' in thisStatus:
                podStatusDetail['message'] = thisStatus['message']
            else:
                podStatusDetail['message'] = "no message found"
            if 'reason' in thisStatus:
                podStatusDetail['reason'] = thisStatus['reason']
            else:
                podStatusDetail['reason'] = "no reason found"
            podConditions['unschedulable'] = podStatusDetail
    return podConditions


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
    podDetails = {}
    podDetails['podName'] = aPod['metadata']['name']
    if 'app' in aPod['metadata']['labels']:
        podDetails['appName'] = aPod['metadata']['labels']['app']
    elif 'k8s-app' in aPod['metadata']['labels']:
        podDetails['appName'] = aPod['metadata']['labels']['k8s-app']
    podDetails['namespace'] = aPod['metadata']['namespace']
    # unpack pod status condition array into something friendlier
    podStatus = unpackPodStatus(aPod['status']['conditions'])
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
            if aPod['status']['containerStatuses'][0]['restartCount'] > 0:
                # check for CrashLoopBackOff
                if "terminated" in aPod['status']['containerStatuses'][0]['lastState'] \
                        or "waiting" in aPod['status']['containerStatuses'][0]['lastState']:
                    # error is likely CrashLoopBackOff, report it
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod seems to be in crash & restart loop"
                    if "waiting" in aPod['status']['containerStatuses'][0]['lastState']:
                        if aPod['status']['containerStatuses'][0]['lastState']['waiting'] is not None:
                            podDetails['reason'] = aPod['status']['containerStatuses'][0]['lastState']['waiting']['reason']
                    elif "terminated" in aPod['status']['containerStatuses'][0]['lastState']:
                        podDetails['reason'] = aPod['status']['containerStatuses'][0]['lastState']['terminated']['reason']
                    return podDetails
                if "terminated" in aPod['status']['containerStatuses'][0]['lastState'] and \
                        "running" in aPod['status']['containerStatuses'][0]['lastState']:
                    # pod terminated, restarts > 0, and pod running now - likely waiting to crash
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod previously terminated and has logged restarts - likely in CrashLoop"
                    podDetails['reason'] = aPod['status']['containerStatuses'][0]['lastState']['terminated']['reason']
                    return podDetails
            elif aPod['status']['containerStatuses'][0]['restartCount'] == 0:
                # pod is not restarting, so it either ended normally OR the image can't be pulled for some reason
                # if image can't be pulled, we should probably see podStatus['initialized']['status'] == False -
                #   maybe check for & handle image pull errors earlier in this function?
                if "terminated" in aPod['status']['containerStatuses']['lastState'] and \
                        aPod['status']['containerStatuses'][0]['lastState']['terminated'] is not None and \
                        aPod['status']['containerStatuses'][0]['lastState']['terminated']['exitCode'] != 0:
                    # pod terminated with an error and did not try to restart
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod terminated with a non-zero exit status"
                    podDetails['reason'] = str(aPod['status']['containerStatuses'][0]['lastState']['terminated']['reason'])
                    return podDetails
                if "waiting" in aPod['status']['containerStatuses'][0]['lastState'] and \
                        aPod['status']['containerStatuses'][0]['lastState']['waiting'] is not None:
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "pod is in a waiting state, check the reason"
                    podDetails['reason'] = str(aPod['status']['containerStatuses'][0]['lastState']['waiting']['reason'])
                    return podDetails
                if "terminated" in aPod['status']['containerStatuses'][0]['lastState'] and \
                        aPod['status']['containerStatuses'][0]['lastState']['terminated'] is not None and \
                        aPod['status']['containerStatuses'][0]['lastState']['terminated']['exitCode'] == 0:
                    # pod terminated cleanly and did not try to restart
                    podDetails['podState'] = "OK"
                    podDetails['comment'] = "pod terminated with a zero exit status"
                    podDetails['reason'] = str(aPod['status']['containerStatuses'][0]['lastState']['terminated']['reason'])
                    return podDetails
                # add logic here to catch image pull errors
                if "running" not in aPod['status']['containerStatuses'][0]['state'] and \
                    "terminated" not in aPod['status']['containerStatuses'][0]['state'] and \
                    "waiting" in aPod['status']['containerStatuses'][0]['state'] and \
                    aPod['status']['containerStatuses'][0]['state']['waiting'] is not None and \
                    str(aPod['status']['containerStatuses'][0]['state']['waiting']['reason']).startswith("ImagePull"):
                    # image pull error or ImagePullBackOff state
                    podDetails['podState'] = "PROBLEM"
                    podDetails['comment'] = "image pull failing, check deployment status & configuration"
                    podDetails['reason'] = str(aPod['status']['containerStatuses'][0]['state']['waiting']['reason'])
                    return podDetails
            elif podStatus['initialized']['status'] is False and podStatus['containersready']['status'] is False:
                podDetails['podState'] = "PROBLEM"
                podDetails['comment'] = "pod is in a waiting state, check the reason"
                podDetails['reason'] = str(aPod['status']['containerStatuses'][0]['state']['waiting']['reason'])
                return podDetails
    # I'm sure that the above won't catch ImagePullError / ImagePullBackOff, may need to add checks etc.
    # but let's test what we have for now
    # yeah, Image errors fall straight through to the below line - fix logic to catch them
    return OK


def getPodProblems(podData, desiredNamespace):
    """
    return list of pods with problems
    :param podData: pod data from getPodData (need raw data from API)
    :param desiredNamespace: namespace to query
    :return: list of {pod name, pod status, pod status reason} or ERR
    """
    # initialise an empty list of pods to return
    problemPods = []
    for i in podData['items']:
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
            if i['metadata']['namespace'] == desiredNamespace:
                # check for pod statuses, find pods with problems, add to list
                podStatus = inspectPod(i)
                if type(podStatus) is not str:
                    if podStatus['podState'] != "OK":
                        # pod has a problem
                        problemPods.append(podStatus)
    return problemPods


def getNamespaces(ocUrl, ocToken):
    """
    returns list of namespaces from K8S cluster
    :param ocUrl: URL for Openshift cluster API port
    :param ocToken: bearer token for API auth
    :return: ERR or JSON data object
    """
    try:
        namespaceData = makeRequest(ocUrl, ocToken, "/api/v1/namespaces")
    except Exception as e:
        logWriter(("ERROR retrieving namespaces: %s" % e), ERROR)
        return ERR
    print("N.B: due to account restrictions, this function currently does NOT work properly in Openshift!")
    if namespaceData['status'] == 'Failure' or namespaceData['code'] == 403:
        logWriter("ERROR enumerating namespaces: %s" % namespaceData['message'], ERROR)
        print("ERROR enumerating namespaces: %s" % namespaceData['message'])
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


def main():
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)

    # set up command-line parser & parse command-line arguments
    theParser = makeParser()
    myOpts = theParser.parse_args()

    # get-pods command
    if myOpts.command == "get-pods":
        logWriter("retrieving pod data", INFO)
        ret = getPodData("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
        if ret != ERR:
            podData = prepPodData(ret['items'])
            pprint.pprint(podData)
    # end of get-pods command handler

    # get-deployments command
    if myOpts.command in ["get-deployments", "get-all"]:
        logWriter("retrieving deployment data", INFO)
        # TO DO: add support for myOpts.namespace to getDeploymentData()
        # code below gets all deployments
        deployData = getDeployments("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
        if deployData != ERR:
            depData = prepDeploymentData(deployData)
            if depData != ERR:
                pprint.pprint(depData)
    # end of get-deployments command handler

    # get-namespaces command
    if myOpts.command in ["get-namespaces", "get-all"]:
        logWriter("retrieving namespace data", INFO)
        # GET /api/v1/namespaces
        nsData=getNamespaces("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.osToken)
        if nsData != ERR:
            namespaceData = prepNamespaces(nsData)
            if namespaceData != ERR:
                pprint.pprint(namespaceData)
    # end of get-namespaces command handler

    # get-nodes command
    if myOpts.command in ["get-nodes", "get-all"]:
        logWriter("retrieving node data", INFO)
        # list nodes
        # GET /api/v1/nodes and also possibly GET /api/v1/nodes/{name}/status
        nodeData = getNodes("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.osToken)
        if nodeData != ERR:
            nodesData = prepNodeData(nodeData)
            if nodesData != ERR:
                pprint.pprint(nodesData)
    # end of get-nodes command handler

    # get-restarts command
    if myOpts.command in ["get-restarts", "get-all"]:
        logWriter("retrieving pod restart count", INFO)
        # get pod data
        podData = getPodData("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
        if podData != ERR:
            restartCount = getPodRestartCount(prepPodData(podData['items']), myOpts.kubeNamespace)
            if restartCount != ERR:
                print(restartCount)
    # end of get-restarts command handler

    # get-problem-pods command
    if myOpts.command in ["get-problem-pods", "get-all"]:
        logWriter("retrieving problem pods", INFO)
        # get pod data
        podData = getPodData("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
        if podData != ERR:
            #problemPods = podProblemTest(podData, myOpts.kubeNamespace)
            # 3 lines below toggled off for testing - MSL
            problemPods = getPodProblems(podData, myOpts.kubeNamespace)
            if problemPods != ERR:
                print(problemPods)
    # end of get-problem-pods command handler

    # show-pod command handler
    if myOpts.command in ["show-pod", "get-all"]:
        logWriter("showing single pod", INFO)
        # get pod data
        podData = getPodData("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
        if podData != ERR:
            showPod(podData, myOpts.podName, myOpts.kubeNamespace)
    # end of show-pod command handler

    # get-pod-count command handler
    if myOpts.command == "get-pod-count":
        logWriter("getting pod count for pods matching %s in namespace %s" % (myOpts.podName, myOpts.kubeNamespace), INFO)
        podData = getPodData("%s:%s" % (myOpts.ocUrl, myOpts.ocPort), myOpts.kubeNamespace, myOpts.osToken)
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


def connectTest(osUrl, osToken):
    """
    test ability to connect to Openshift instance from Zabbix pod or cluster master using token
    :param osUrl: URL for Openshift cluster
    :param osToken: bearer token for auth
    :return: OK or ERR
    """
    theHeaders = {"Authorization": "Bearer %s" % osToken}
    theUrl = "https://%s/oapi/v1" % osUrl
    try:
        r = requests.get(theUrl, headers=theHeaders, verify=False)
    except Exception as e:
        print("FAIL: %s" % e)
        logWriter("API connection failed: %s" % e, CRITICAL)
        return ERR
    return r.json()


if __name__ == '__main__':
    main()
    sys.exit()
#!/usr/bin/python
"""
jsonunpacker.py:    script to generate services CSV file from JSON-format deployments dump file
"""

# module imports
from __future__ import print_function
import csv
import json
import sys
from pprint import pprint
import re

# constants
OK = "OK"
ERR = "ERR"
JSONFILE = "kl-lithium-deployments.json"
CSVFILE = "klima.csv"
VERBOSE = False


def unpackDeployment(deploymentData):
    """
    extract desired data from JSON object describing a single K8S deployment
    :param deploymentData: JSON object describing a Kubernetes deployment
    :return: Python dict, or ERR
    """
    # first init an empty dict object
    thisDeploy = {}
    # get service name
    thisDeploy["serviceName"] = deploymentData['metadata']['name']
    # get image name
    imageDetail = str(deploymentData['spec']['template']['spec']['containers'][0]['image']).split(':')
    imageName = imageDetail[0]
    # need to split off registry name - split on forward slahes, assume last part belongs with image name
    imageNameParts = imageName.split("/")
    thisDeploy['imageName'] = imageNameParts[-2] + "/" + imageNameParts[-1]
    # get image tag
    thisDeploy['imageTag'] = imageDetail[1]
    ### will need to parse SPRING_DATASOURCE_URL to get DB details
    # set null values for dbServer and dbName first, in case they are not present
    thisDeploy['dbServer'] = ""
    thisDeploy['dbName'] = ""
    # set JVM parameters to safe defaults in case they are not present
    thisDeploy['javaHeapMax'] = 768
    thisDeploy['javaMetaMax'] = 192
    thisDeploy['javaStackMax'] = 10
    if 'env' in deploymentData['spec']['template']['spec']['containers'][0]:
        for confItem in deploymentData['spec']['template']['spec']['containers'][0]['env']:
            if confItem['name'] == "SPRING_DATASOURCE_URL":
                # we have found the DB connection string, now we must tokenise it
                if confItem['value'].startswith("jdbc"):
                    # below logic is shit - use regex instead
                    dbString = re.sub("jdbc:mysql://","",confItem['value'])
                    dbString = dbString.split("?")
                    if not dbString[0].startswith("/"):
                        # values present, tokenise
                        dbStringSplit = dbString[0].split("/")
                        thisDeploy['dbServer'] = dbStringSplit[0]
                        thisDeploy['dbName'] = dbStringSplit[1]
            # extract JVM parameters if we have any
            elif confItem['name'] == "JAVA_HEAP_MAX":
                thisDeploy['javaHeapMax'] = int(confItem['value'].rstrip("m"))
            elif confItem['name'] == "JAVA_META_MAX":
                thisDeploy['javaMetaMax'] = int(confItem['value'].rstrip("m"))
            elif confItem['name'] == "JAVA_STACK_MAX":
                thisDeploy['javaStackMax'] = int(confItem['value'].rstrip("m"))
    return thisDeploy


def writeToCsv(outData, csvFile):
    """
    write outData to CSV file
    :param outData: list of Python dicts holding deployment data
    :param csvFile: name & path of CSV file to write
    :return: OK or ERR
    """
    with open(csvFile, 'w') as f:
        fieldnames = ['ServiceName', 'ImageName', 'ImageTag', 'DbServer', 'DbName', 'JAVA_HEAP_MAX',
                      'JAVA_META_MAX', 'JAVA_STACK_MAX']
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for outDatum in outData:
            writer.writerow({'ServiceName': outDatum['serviceName'], 'ImageName': outDatum['imageName'],
                             'ImageTag': outDatum['imageTag'], 'DbServer': outDatum['dbServer'],
                             'DbName': outDatum['dbName'], 'JAVA_HEAP_MAX': outDatum['javaHeapMax'],
                             'JAVA_META_MAX': outDatum['javaMetaMax'], 'JAVA_STACK_MAX': outDatum['javaStackMax']})
    f.close()
    return OK


# main
if __name__ == "__main__":
    try:
        with open(JSONFILE) as json_file:
            jsonData= json.load(json_file)
    except Exception as e:
        print(e)
        sys.exit(1)
    json_file.close()
    # init empty list object to hold unpacked deployment data
    allDeploys = []
    for jsonDatum in jsonData[0]['items']:
        deployData = unpackDeployment(jsonDatum)
        if deployData != "ERR":
            allDeploys.append(deployData)
    # now write to output CSV file
    if VERBOSE:
        print(allDeploys)
    outStatus = writeToCsv(allDeploys, CSVFILE)
    if outStatus == "OK":
        print("wrote CSV file, program complete")
    else:
        print("something failed")
    sys.exit()

#!/usr/bin/python
"""
svccreate.py:   script to create Kubernetes service definition files for PSSA
                based on existing Bash scripts
"""

from __future__ import print_function
import argparse
import logging
from pprint import pprint
import os
import sys
import yaml
import re
import csv
import ConfigParser

OK = "OK"
ERR = "ERR"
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


def makeCliParser():
    """
    create command-line parser
    :return: argparse instance
    """
    progDescription="A tool to generate K8S deployment files from an environment specification file & a service manifest."
    progDescription = progDescription + "\nEnvironment specification is an INI-format file that holds environment variables."
    progDescription = progDescription + "\nService manifest is a CSV file with headers and eight columns:"
    progDescription = progDescription + "\n * ServiceName"
    progDescription = progDescription + "\n * ImageNameName"
    progDescription = progDescription + "\n * ImageTag"
    progDescription = progDescription + "\n * DbServer (optional)"
    progDescription = progDescription + "\n * DbName (optional)"
    progDescription = progDescription + "\n * JAVA_HEAP_MAX"
    progDescription = progDescription + "\n * JAVA_META_MAX"
    progDescription = progDescription + "\n * JAVA_STACK_MAX"
    progDescription = progDescription + "\n\n made with love, coffee, and Python."
    myParser = argparse.ArgumentParser(description=progDescription, prog="svccreate.py",
                                       formatter_class=argparse.RawTextHelpFormatter)
    myParser.add_argument('-c', '--config', action='store', default=".env", dest="envFile",
                          help=("environment variables source file (default: %s)" % ".env"))
    myParser.add_argument('-s', '--svcfile', action='store', default="svcfile", dest="svcFile",
                          help=("service details source file (default: %s)" % "svcfile"))
    myParser.add_argument('-n', '--namespace', action='store', default="NONE", dest="svcNamespace",
                          help="namespace / project ID to use (default: develop)")
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help="verbose mode (default: off)")
    myParser.add_argument('-t', '--test', action='store_true', default=False, help='testing mode ON (default: off)')
    myParser.add_argument('-d', '--destination', action='store', dest="svcDestPath", default="services",
                          help="destination path for created templates (default: services)")
    myParser.add_argument('-T', '--template', action='store', default='svctemplate.yml', dest='baseTemplate',
                          help='base template to use (default: svctemplate.yml)')
    return myParser


def svcCsvFileParser(inFile):
    """
    parse CSV file into a list of dicts
    :param inFile: input CSV file containing service details
    :return: list of dicts, or ERR
    """
    fieldNames=['ServiceName','ImageName','ImageTag','DbServer','DbName','JAVA_HEAP_MAX','JAVA_META_MAX','JAVA_STACK_MAX']
    serviceData = []
    try:
        with open(inFile) as f:
            reader=csv.DictReader(f, fieldnames=fieldNames, delimiter=";")
            for row in reader:
                if row['ServiceName'] == 'ServiceName':
                    continue
                serviceDetail = {}
                serviceDetail['serviceName'] = row['ServiceName']
                serviceDetail['imageName'] = row['ImageName']
                serviceDetail['imageTag'] = row['ImageTag']
                serviceDetail['dbServer'] = row['DbServer']
                serviceDetail['dbName'] = row['DbName']
                serviceDetail['javaHeapMax'] = row['JAVA_HEAP_MAX']
                serviceDetail['javaMetaMax'] = row['JAVA_META_MAX']
                serviceDetail['javaStackMax'] = row['JAVA_STACK_MAX']
                serviceData.append(serviceDetail)
        f.close()
    except Exception as e:
        logWriter("Could not read file %s: error %s" % (inFile, e), ERROR)
        print("Could not read file %s: error %s" % (inFile, e))
        return ERR
    return serviceData


def envParser(inFile):
    """
    parse dotfile inFile line by line, return Python dict or ERR
    :param inFile: Bash-style dotfile that exports env vars
    :return: ERR or dict
    """
    try:
        with open (inFile, 'r') as f:
            fileContent = f.readlines()
            f.close()
    except Exception as e:
        print("Could not read file %s: error %s" % (inFile, e))
        return ERR
    # set up empty dict to store parsed data
    envVars = {}
    # loop over fileContent
    for fileLine in fileContent:
        # check if line is a comment
        if fileLine.startswith("#"):
            # skip & ignore this line, it is a comment
            continue
        if fileLine.startswith("export") or fileLine.startswith("EXPORT"):
            # env var being exported, we must parse this line
            fileLine = fileLine.split(" ")[1]
            envVarName = fileLine.split("=")[0]
            envVarValue = fileLine.split("=")[1].rstrip("\n")
            envVars[envVarName] = envVarValue
    return envVars


def envFileParser(envFile, k8sNamespace):
    """
    parses a ConfigParser-formatted environment definition
    :param envFile: ConfigParser-format configuration file with a section per namespace
    :param k8sNamespace: K8S namespace (needs to match AWS_PROJECT_ID, else return an error
    :return: Pythonic dict, or ERR on failures
    """
    # first check if this file even exists
    # then:
    #   - get list of sections via RawConfigParser.sections()
    #   - check if k8sNamespace is in sections; if not, return ERR
    #   - use RawConfigParser.items() to return key-value pairs in desired section
    #   - loop over the result of the above & map to Python dict
    #   - return dict - output will remain the same as from envParser
    # only needed code change for rest of script is to pass desired namespace to envFileParser along with env file name
    if not os.path.isfile(envFile):
        logWriter("could not locate K8S environment file %s, aborting!" % envFile, CRITICAL)
        return ERR
    try:
        thisConfig = ConfigParser.RawConfigParser()
        thisConfig.readfp(open(envFile))
        if thisConfig.has_section(k8sNamespace):
            envVars = {}
            for key, value in thisConfig.items(k8sNamespace):
                envVars[str(key).upper()] = value
            return envVars
        else:
            logWriter("could not find environment details for namespace %s in file %s" % (k8sNamespace, envFile), CRITICAL)
            logWriter("aborting program run!", CRITICAL)
            print("ERROR: Could not find environment details for namespace %s in file %s" % (k8sNamespace, envFile))
            return ERR
    except Exception as e:
        logWriter("error parsing config file %s: %s" % (envFile, e), CRITICAL)
        return ERR


def parseTemplate(templateFile, verbose=False):
    """
    read YAML file into Python dict & return
    :param templateFile: service template file, from myOpts.baseTemplate
    :return: Python dict or ERR
    """
    try:
        with open(templateFile, 'r') as f:
            templateDocs = yaml.safe_load_all(f)
            if verbose:
                printTemplate(templateDocs)
            templateData = []
            for thisDoc in templateDocs:
                templateData.append(thisDoc)
            f.close()
            return templateData
    except Exception as e:
        logWriter("could not parse service template file %s: error %s" % (templateFile, e), CRITICAL)
        return ERR


def printTemplate(templateData):
    """
    pretty print contents of service template, for troubleshooting purposes
    :param templateData: template data - either from file svctemplate.yml, or edited by script
    :return: OK or ERR
    """
    for thisDoc in templateData:
        pprint(thisDoc)
    return OK


def writeTemplate(templateName, deployTemplateDict, serviceTemplateDict):
    """
    create new template file containing service and deployment data
    :param templateName: name of template to write (full output path)
    :param deployTemplateDict: Python dict representing Kubernetes deployment data
    :param serviceTemplateDict: Python dict representing Kubernetes service data
    :return: OK or ERR
    """
    try:
        with open(templateName, 'w') as f:
            f.write(yaml.dump_all([deployTemplateDict, serviceTemplateDict], default_flow_style=False))
        f.close()
    except Exception as e:
        print(e)
        return ERR
    return OK


# main
if __name__ == "__main__":
    # set up logging
    logBasename = str(os.path.basename(__file__)).rstrip(".py")
    logFilename = logBasename + ".log"
    logging.basicConfig(filename=logFilename, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)
    # initialise command-line parser & parse command-line options
    myParser = makeCliParser()
    myOpts = myParser.parse_args()
    if myOpts.verbose:
        logWriter(("Using environment file %s for this run" % myOpts.envFile), INFO)
        logWriter(("Using service definition file %s for this run" % myOpts.svcFile), INFO)
    # parse our environment, or try to
    targetNamespace = myOpts.svcNamespace
    myEnvironment = envFileParser(myOpts.envFile, targetNamespace)
    if myEnvironment == ERR:
        logWriter("Cannot parse environment file %s - aborting" % myOpts.envFile, CRITICAL)
        print("Cannot parse environment file %s - aborting" % myOpts.envFile)
        sys.exit(1)
    # parse services file next, abort on failure
    myServices = svcCsvFileParser(myOpts.svcFile)
    if myServices == ERR:
        logWriter("Cannot parse services file %s - aborting" % myOpts.svcFile, CRITICAL)
        print("Cannot parse services file %s - aborting" % myOpts.svcFile)
        sys.exit(1)
    if myOpts.test:
        pprint(myServices)
    # have services and environment variables parsed, can now do actual work
    # check if service template file exists, exit with error if it does not
    if myOpts.verbose:
        logWriter("using file %s as base template" % myOpts.baseTemplate, INFO)
    if not os.path.isfile(myOpts.baseTemplate):
        logWriter("base template %s not found or not readable - aborting!" % myOpts.baseTemplate, CRITICAL)
        print("Base template %s not found or not readable - aborting!" % myOpts.baseTemplate)
        sys.exit(1)
    # try to parse the service template file
    templateData = parseTemplate(myOpts.baseTemplate)
    if templateData == "ERR":
        logWriter("cannot parse service template - aborting program run.", CRITICAL)
        print("Cannot parse base service template %s - aborting program run." % myOpts.baseTemplate)
        sys.exit(1)
    # we have a valid service template loaded now & can begin to create services based on it
    # but first, split templateData into deployBaseTemplate and serviceBaseTemplate
    for thisDoc in templateData:
        if thisDoc['kind'] == "Deployment":
            deployBaseTemplate = thisDoc
        elif thisDoc['kind'] == "Service":
            serviceBaseTemplate = thisDoc
    # test whether split templates are good or not
    if myOpts.test:
        print("Split base service template svctemplate.yml into the below two subtemplates.")
        print("Deployment template:")
        pprint(deployBaseTemplate)
        print("Service template:")
        pprint(serviceBaseTemplate)
    # set up main program loop here
    for myService in myServices:
        # edit new deployment template first
        thisDeployment = deployBaseTemplate
        thisService = serviceBaseTemplate
        thisDeployment['metadata']['labels']['app'] = myService['serviceName']
        thisDeployment['metadata']['name'] = myService['serviceName']
        thisDeployment['metadata']['namespace']= targetNamespace
        thisDeployment['spec']['selector']['matchLabels']['app'] = myService['serviceName']
        thisDeployment['spec']['template']['metadata']['labels']['app'] = myService['serviceName']
        thisDeployment['spec']['template']['spec']['affinity']['podAntiAffinity']['preferredDuringSchedulingIgnoredDuringExecution'][0]['podAffinityTerm']['labelSelector']['matchExpressions'][0]['values'][0] = myService['serviceName']
        thisDeployment['spec']['template']['spec']['containers'][0]['name'] = myService['serviceName']
        # locate & edit DB server and DB name parameters in deployment template
        if myService['dbServer'] != NULL and myService['dbName'] != NULL:
            dbConnString = ""
            for i in thisDeployment['spec']['template']['spec']['containers'][0]['env']:
                if i['name'] == "SPRING_DATASOURCE_URL":
                    dbConnString = i['value']
            if dbConnString == "":
                logWriter("error locating SPRING_DATASOURCE_URL parameter in template definition file", ERROR)
            else:
                newDbConn = re.sub('dbserver', myService['dbServer'], dbConnString)
                newDbConn = re.sub('dbname', myService['dbName'], newDbConn)
                for i in thisDeployment['spec']['template']['spec']['containers'][0]['env']:
                    if i['name'] == "SPRING_DATASOURCE_URL":
                        i['value'] = newDbConn
        # DB connection string done; to do: image registry / image name / image tag - regex this as above
        imageSpec = thisDeployment['spec']['template']['spec']['containers'][0]['image']
        myImageSpec = "%s/%s:%s" % (str(myEnvironment['AWS_REG']), myService['imageName'], myService['imageTag'])
        newImageSpec = re.sub('REGISTRY', str(myEnvironment['AWS_REG']), imageSpec)
        newImageSpec = re.sub('IMAGE', myService['imageName'], newImageSpec)
        newImageSpec = re.sub('TAG', myService['imageTag'], newImageSpec)
        thisDeployment['spec']['template']['spec']['containers'][0]['image'] = myImageSpec
        for jvmParam in thisDeployment['spec']['template']['spec']['containers'][0]['env']:
            if jvmParam['name'] == "JAVA_HEAP_MAX":
                jvmParam['value'] = re.sub('768', myService['javaHeapMax'], jvmParam['value'])
            elif jvmParam['name'] == "JAVA_META_MAX":
                jvmParam['value'] = re.sub('192', myService['javaMetaMax'], jvmParam['value'])
            elif jvmParam['name'] == "JAVA_STACK_MAX":
                jvmParam['value'] = re.sub('10', myService['javaStackMax'], jvmParam['value'])
            else:
                pass
        # JVM options done - deployment should now be completely edited
        if myOpts.test:
            pprint(thisDeployment)
        # make changes to service template data
        thisService['metadata']['name'] = myService['serviceName']
        thisService['metadata']['namespace'] = targetNamespace
        thisService['metadata']['labels']['app'] = myService['serviceName']
        thisService['spec']['selector']['app'] = myService['serviceName']
        if myOpts.test:
            pprint(thisService)

        # template has been modified and is ready to be written to disk - but where to?
        if myOpts.svcDestPath.startswith("/"):
            # assume an absolute path has been specified
            if not os.path.isdir(myOpts.svcDestPath):
                try:
                    os.makedirs(myOpts.svcDestPath)
                except Exception as e:
                    logWriter("destination directory %s does not exist, and I could not create it!"
                              % myOpts.svcDestPath, CRITICAL)
                    logWriter("error from system: %s" % e, CRITICAL)
                    logWriter("cannot write templates, exiting!", CRITICAL)
                    print("Error writing templates - check log files!")
                    sys.exit(1)
            if not os.path.exists(myOpts.svcDestPath):
                try:
                    os.makedirs(myOpts.svcDestPath)
                except Exception as e:
                    logWriter("destination directory %s does not exist, and I could not create it!"
                              % myOpts.svcDestPath, CRITICAL)
                    logWriter("error from system: %s" % e, CRITICAL)
                    logWriter("cannot write templates, exiting!", CRITICAL)
                    print("Error writing templates - check log files!")
                    sys.exit(1)
            templateOutName = os.path.join(myOpts.svcDestPath, myService['serviceName'])
        else:
            # assume a relative path, so get current dir & assemble full path
            basePath = os.path.join(os.getcwd(), myOpts.svcDestPath)
            if not os.path.exists(basePath):
                try:
                    os.makedirs(basePath)
                except Exception as e:
                    logWriter("destination directory %s does not exist, and I could not create it!"
                              % basePath, CRITICAL)
                    logWriter("error from system: %s" % e, CRITICAL)
                    logWriter("cannot write templates, exiting!", CRITICAL)
                    print("Error writing templates - check log files!")
                    sys.exit(1)
            if not os.path.isdir(basePath):
                try:
                    os.makedirs(basePath)
                except Exception as e:
                    logWriter("destination directory %s does not exist, and I could not create it!"
                              % basePath, CRITICAL)
                    logWriter("error from system: %s" % e, CRITICAL)
                    logWriter("cannot write templates, exiting!", CRITICAL)
                    print("Error writing templates - check log files!")
                    sys.exit(1)
            templateOutName = os.path.join(basePath, myService['serviceName'])
        # we have the target path now & can write the YAML to disk
        if myOpts.verbose:
            logWriter("writing template file %s to disk" % templateOutName, INFO)
        writeTemplate(templateOutName, thisDeployment, thisService)
    logWriter("completed program run, service definitions created and written.")
    print("Completed program run, service definitions created and written.")
    sys.exit(0)





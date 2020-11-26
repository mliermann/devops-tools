#!/usr/bin/python
"""
pipefixer.py:   tool to modify Gitlab CI YML configs
                michael.liermann@playsafesa.com - November 2019

                Use this regex to parse mvn commands: ^[\s]*- mvn package (?P<command>[\S]*) -D(?P<param1>[\S]*) -f (?P<infile>[\S]*)
"""

from __future__ import print_function
import re
from optparse import OptionParser
import os

# define constants, if any needed
OK = 0
ERR = 1
MATCH = "match"
NO_MATCH = "no_match"
VERSION = "1.0"


def makeParser():
    """
    creates OptionParser object instance with specified command-line options
    :return: parser
    """
    myParser = OptionParser(usage="usage string here", version="%s" % VERSION)
    myParser.add_option("-i", "--infile", action="store", dest="infile", help="input file")
    myParser.add_option("-o", "--outfile", action="store", dest="outfile", help="output file")
    return myParser


def readFile(fileName):
    """
    reads a file line by line & returns a list of strings
    :param fileName: input file
    :return: list of strings, or ERR if file cannot be read
    """
    if not os.path.exists(fileName):
        print("ERROR: could not access input file %s" % fileName)
        return ERR
    if not os.path.isfile(fileName):
        print("ERROR: %s is not a file!" % fileName)
        return ERR
    try:
        with open(fileName, 'r') as f:
            fileText = f.read().splitlines()
        f.close()
        return fileText
    except Exception as e:
        print("ERROR: exception reading %s" % fileName)
        print("Error message: %s" % e)
        return ERR
    # should never execute the below line, but just in case...
    return OK


def scanLine(textLine, compRegex):
    """
    scans a line of text against a compiled regex
    :param textLine: line of text to scan
    :param compRegex: compiled regex
    :return: MATCH or NO_MATCH
    """
    x = compRegex.match(textLine)
    if x is not None:
        #return compRegex.findall(textLine)
        return x.groupdict()
    else:
        return NO_MATCH


def makeLine(projName):
    """
    generate new Maven script line using project name extracted by regex
    :param projName: name of input project for -f parameter, used to name image
    :return: string
    """
    if "/" in projName:
        appName = projName
        appName = appName.split("/")[1]
    else:
        appName = projName
    newLine = ""
    newLine = newLine + "    - mvn package "
    newLine = newLine + "com.google.cloud.tools:jib-maven-plugin:build -Dimage=eu.gcr.io/pssa-resources/lithium/"
    newLine = newLine + appName + ":$CI_BUILD_REF_NAME" + " -f " + projName
    return newLine


def writeFile(fileContent, fileName):
    """
    write fileContent to fileName
    :param fileContent: list of strings
    :param fileName: file path
    :return: OK or ERR
    """
    try:
        with open(fileName, 'w') as f:
            for oneLine in fileContent:
                oneLine = oneLine + "\n"
                f.write(oneLine)
        f.close()
    except Exception as e:
        print(e)
        return ERR
    return OK


# dummy main for testing
cliParser = makeParser()
(opts, args) = cliParser.parse_args()
inFile = opts.infile
outFile = opts.outfile
theLines = readFile(inFile)
theRegex = re.compile("^[\s]*- mvn package (?P<command>[\S]*) -D(?P<param1>[\S]*) -f (?P<infile>[\S]*)")
newLines = []
for thisLine in theLines:
    isItAMatch = scanLine(thisLine, theRegex)
    if isItAMatch != NO_MATCH:
        projectName = isItAMatch['infile']
        print("Changing line '%s':" % thisLine)
        newLine = makeLine(projectName)
        print("Changed it to '%s'" % newLine)
        newLines.append(newLine)
    else:
        newLines.append(thisLine)
        pass
print("New YAML file contents:")
for i in newLines:
    print(i)
writeFile(newLines, outFile)
print("All done.")


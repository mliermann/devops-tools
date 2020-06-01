#!/usr/bin/python
"""
assetshrinker.py:   script to do GZIP compression of files with specified extension, keeping original extension
                    Michael Liermann (Michael.liermann@playsafesa.com), May 2020
"""

# module imports
import os
import zipfile
import shutil
import sys
import logging
import optparse
import gzip

# define constants
OK = "OK"
ERR = "ERR"
FILEPATH = "/home/msl/Scripts/foo"
SHRINK_FILETYPES = ["css", "ts", "js", "csv", "txt"]
DELETE_SOURCE = False
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"


def makeParser():
    """
    create command-line parser instance
    :return: OptionParser instance
    """
    myParser = optparse.OptionParser(usage="Usage: parsegeoipdatav2.py [options]")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-s', '--srcpath', action='store', dest="srcPath",
                        help="path for files to compress (default: %s)" % FILEPATH, default=FILEPATH)
    myParser.add_option('-d', '--delete', action='store_true', default=DELETE_SOURCE, dest="deleteSrc",
                        help="delete source files after processing (default: %s)" % DELETE_SOURCE)
    return myParser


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


def main():
    """
    main function
    :return: OK or ERR
    """
    # parse command-line arguments
    try:
        myParser = makeParser()
        (myOpts, myArgs) = myParser.parse_args()
    except Exception as e:
        print "FATAL: could not parse command line arguments: %s" % e
        return ERR

    # set up logging
    try:
        logFilename = (str(os.path.basename(__file__)).rstrip(".py")) + ".log"
        logging.basicConfig(filename=logFilename, level=logging.INFO, format='%(asctime)s %(message)s')
        logWriter("Program started", INFO)
    except Exception as e:
        print "FATAL: could not set up logging: %s" % e
        return ERR

    # get list of files only in target directory
    allFiles = [f for f in os.listdir(myOpts.srcPath) if os.path.isfile(os.path.join(FILEPATH, f))]
    # now find only those files matching desired extension
    filesToProcess = []
    for i in allFiles:
        k = i
        if k.split(".")[-1] in SHRINK_FILETYPES:
            filesToProcess.append(i)
    # now we have a list of files matching the desired extensions
    for thisFile in filesToProcess:
        fileFullName = os.path.join(myOpts.srcPath, thisFile)
        zippedFile = fileFullName + ".gz"
        # code for gzip operation goes here
        data = open(fileFullName, 'rb')
        fileOut = gzip.open(zippedFile, 'wb', compresslevel = 9)
        fileOut.write(data)
        fileOut.close()
        if myOpts.deleteSrc:
            os.remove(fileFullName)
            os.rename(zippedFile, fileFullName)
        elif not myOpts.deleteSrc:
            os.rename(fileFullName, (fileFullName + ".bak"))
            os.rename(zippedFile, fileFullName)
    return OK


if __name__ == "__main__":
    main()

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
    myParser = optparse.OptionParser(usage="Usage: assetshrinker.py [options]")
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
    if myOpts.verbose:
        print "Getting contents of path %s" % myOpts.srcPath
    allFiles = [f for f in os.listdir(myOpts.srcPath) if os.path.isfile(os.path.join(myOpts.srcPath, f))]
    if myOpts.verbose:
        print allFiles
    # now find only those files matching desired extension
    filesToProcess = []
    for i in allFiles:
        k = i
        if k.split(".")[-1] in SHRINK_FILETYPES:
            filesToProcess.append(i)
    # now we have a list of files matching the desired extensions
    if myOpts.verbose:
        print "Found these files to process: %s" % filesToProcess
    for thisFile in filesToProcess:
        if myOpts.verbose:
            print "Processing file %s" % thisFile
        fileFullName = os.path.join(myOpts.srcPath, thisFile)
        if myOpts.verbose:
            print "Full input file path is %s" % fileFullName
        zippedFile = fileFullName + ".gz"
        if myOpts.verbose:
            print "Output file name is %s" % zippedFile
        # gzip compression of found files
        with open(fileFullName, 'rb') as f_in, gzip.open(zippedFile, 'wb') as f_out:
            f_out.writelines(f_in)
        if myOpts.deleteSrc:
            os.remove(fileFullName)
            os.rename(zippedFile, fileFullName)
        elif not myOpts.deleteSrc:
            os.rename(fileFullName, (fileFullName + ".bak"))
            os.rename(zippedFile, fileFullName)
    return OK


if __name__ == "__main__":
    main()

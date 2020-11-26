#!/usr/bin/python
"""
assetshrinkerv2.py:     script to do GZIP compression of files with specified extension, keeping original extension
                        Michael Liermann (Michael.liermann@playsafesa.com), May 2020
                        improvements from assetshrinker.py:
                        * can specify file types to process on command line
                        * can specify destination location for output as command-line parameter
"""

# module imports
from __future__ import print_function
import os
import sys
import logging
import optparse
import gzip

# define constants
OK = "OK"
ERR = "ERR"
FILEPATH = "~/foo"
SHRINK_FILETYPES = ["css", "ts", "js", "csv", "txt", "html"]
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
    myParser = optparse.OptionParser(usage="Usage: %s [options]" % os.path.basename(__file__))
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-s', '--srcpath', action='store', dest="srcPath",
                        help="path for files to compress (default: %s)" % FILEPATH, default=FILEPATH)
    myParser.add_option('-o', '--outpath', action='store', dest='destPath', default=FILEPATH,
                        help='desired output path for processed files (default: %s' % FILEPATH)
    myParser.add_option('-d', '--delete', action='store_true', default=DELETE_SOURCE, dest="deleteSrc",
                        help="delete source files after processing (default: %s)" % DELETE_SOURCE)
    myParser.add_option('-e', '--extension', action="append", dest="fileExts", help="file extensions to process")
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
        print("FATAL: could not parse command line arguments: %s" % e)
        return ERR

    # set up logging
    try:
        logFilename = (str(os.path.basename(__file__)).rstrip(".py")) + ".log"
        logging.basicConfig(filename=logFilename, level=logging.INFO, format='%(asctime)s %(message)s')
        logging.getLogger().addHandler(logging.StreamHandler(sys.stdout))
        logWriter("Program started", INFO)
    except Exception as e:
        print("FATAL: could not set up logging: %s" % e)
        return ERR

    # get list of files only in target directory
    if myOpts.verbose:
        logWriter("Getting contents of path %s" % myOpts.srcPath)
    try:
        allFiles = [f for f in os.listdir(myOpts.srcPath) if os.path.isfile(os.path.join(myOpts.srcPath, f))]
    except Exception as e:
        logWriter("Could not get contents of directory %s - aborting!" % myOpts.srcPath, CRITICAL)
        logWriter("Error: %s" % e, CRITICAL)
        return ERR
    # now find only those files matching desired extension
    # first check if we received file extensions on the command line
    if len(myOpts.fileExts) > 0:
        fileTypes = myOpts.fileExts
    else:
        fileTypes = SHRINK_FILETYPES
    filesToProcess = []
    for i in allFiles:
        k = i
        if k.split(".")[-1] in fileTypes:
            filesToProcess.append(i)
    # now we have a list of files matching the desired extensions
    if myOpts.verbose:
        logWriter("Found these files to process: %s" % filesToProcess)
    # does output dir differ from source dir? if so, try to create it & fail if we can't
    if not os.path.isdir(myOpts.destPath):
        try:
            logWriter("Creating output directory %s for processed files" % myOpts.destPath)
            os.mkdir(myOpts.destPath)
        except Exception as e:
            logWriter("Could not create output directory %s - aborting." % myOpts.destPath, CRITICAL)
            logWriter("Error: %s" % e, CRITICAL)
            return ERR
    # process files
    for thisFile in filesToProcess:
        if myOpts.verbose:
            logWriter("Processing file %s" % thisFile)
        try:
            fileFullName = os.path.join(myOpts.srcPath, thisFile)
        except Exception as e:
            logWriter("Could not construct full path for file %s: %s" % (thisFile, e), CRITICAL)
            return ERR
        if myOpts.verbose:
            logWriter("Full input file path is %s" % fileFullName)
        zippedFile = os.path.join(myOpts.destPath, thisFile) + ".gz"
        # zippedFile = fileFullName + ".gz"
        if myOpts.verbose:
            logWriter("Output file name is %s" % zippedFile)
        # gzip compression of found files
        try:
            with open(fileFullName, 'rb') as f_in, gzip.open(zippedFile, 'wb', compresslevel=9) as f_out:
                f_out.writelines(f_in)
                if myOpts.verbose:
                    logWriter("Wrote compressed file %s" % zippedFile)
        except Exception as e:
            logWriter("Could not perform gzip compression: %s" % e, CRITICAL)
            return ERR
        if myOpts.deleteSrc:
            os.remove(fileFullName)
            if myOpts.verbose:
                logWriter("Deleted source file %s" % fileFullName)
            fixedName = os.path.join(myOpts.destPath, thisFile)
            os.rename(zippedFile, fixedName)
            if myOpts.verbose:
                logWriter("Renamed output file %s to %s" % (zippedFile, fixedName))
        elif not myOpts.deleteSrc:
            fixedName = os.path.join(myOpts.destPath, thisFile)
            os.rename(fileFullName, (fileFullName + ".bak"))
            if myOpts.verbose:
                logWriter("Renamed source file %s to %s" % (fileFullName, (fileFullName + ".bak")))
            os.rename(zippedFile, fixedName)
            if myOpts.verbose:
                logWriter("Renamed output file %s to %s" % (zippedFile, fixedName))
    return OK


if __name__ == "__main__":
    main()

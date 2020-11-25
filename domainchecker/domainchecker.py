#!/usr/bin/python2.7
"""
domainchecker.py:   tool to retrieve & display information about a domain
                    Michael Liermann (michael.liermann@playsafesa.com), March 2020
"""

# module imports
from __future__ import print_function
import argparse
import whois
import datetime
import sys
import logging
import os

# define constants
OK = "OK"
ERR = "ERR"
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


def makeParser():
    """
    create better command-line parser with subcommands
    :return: ArgumentParser instance
    """
    myParser = argparse.ArgumentParser()
    myParser.add_argument('-v', '--verbose', action='store_true', default=False, help='verbose mode')
    myParser.add_argument('-D', '--debug', action='store_true', default=False, help="debug mode")
    # implement subparsers for different modes of operation below
    cmdParser = myParser.add_subparsers(dest='command')
    ###
    # subcommands:
    # expiry - get expiry date for domain (expiration_date)
    # validity - show time remaining until domain expires
    # updated - return most recent updated_date
    # name - return domain owner (name field)
    # city - return domain owner city
    # country - return domain owner country
    # registrar - return registrar info
    # nameservers - return list of name servers for this domain
    # creation - return creation date (most recent if multiple in data)
    # all - return all whois data
    #   all above commands only use one parameter, namely domain
    expiryParser = cmdParser.add_parser('expiry')
    expiryParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    validityParser = cmdParser.add_parser('validity')
    validityParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    updatedParser = cmdParser.add_parser('updated')
    updatedParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    nameParser = cmdParser.add_parser('name')
    nameParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    cityParser = cmdParser.add_parser('city')
    cityParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    countryParser = cmdParser.add_parser('country')
    countryParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    registrarParser = cmdParser.add_parser('registrar')
    registrarParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    nameserversParser = cmdParser.add_parser('nameservers')
    nameserversParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    creationParser = cmdParser.add_parser('creation')
    creationParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    allParser = cmdParser.add_parser("all")
    allParser.add_argument('-d', '--domain', action='store', dest='domain', help='domain to query')
    ###
    return myParser


def doWhois(theDomain):
    """
    do a whois query against the specified domain & return the results
    :param theDomain: domain name or IP address
    :return: WHOIS data in Python dict format, or ERR
    """
    try:
        w = whois.whois(theDomain)
    except Exception as e:
        logWriter("could not retrieve whois data for domain %s - error is %s" % (theDomain, e), ERROR)
        return ERR
    return w


def main():
    """
    main function
    :return: should always be exit code 0
    """
    # set up logging
    logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
    logWriter("Program started", INFO)

    # set up command-line parser & parse command-line arguments
    theParser = makeParser()
    myOpts = theParser.parse_args()

    # since we do a whois no matter what command we're running, let's just do the lookup now
    whoisData = doWhois(myOpts.domain)
    if whoisData == ERR:
        return ERR

    # what subcommand are we executing?
    if myOpts.command == "expiry":
        if type(whoisData.expiration_date) == list:
            print(whoisData.expiration_date[0])
        else:
            print(whoisData.expiration_date)
        return OK

    if myOpts.command == "validity":
        if type(whoisData.expiration_date) == list:
            print((whoisData.expiration_date[0] - datetime.datetime.now()).days)
        else:
            print((whoisData.expiration_date - datetime.datetime.now()).days)
        return OK

    if myOpts.command == "updated":
        # there might be more than one date in updated_date, so need to assume there are multiple & return the most recent one
        updateDates = whoisData.updated_date
        if len(updateDates) == 1:
            print(updateDates[0])
            return OK
        else:
            print(max(updateDates))
            return OK

    if myOpts.command == "name":
        if whoisData.name == None:
            if type(whoisData.domain_name) == list:
                print(whoisData.domain_name[0])
        else:
            print(whoisData.name)
        return OK

    if myOpts.command == "city":
        print(whoisData.city)
        return OK

    if myOpts.command == "country":
        print(whoisData.country)
        return OK

    if myOpts.command == "registrar":
        print(whoisData.registrar)
        return OK

    if myOpts.command == "nameservers":
        print(whoisData.name_servers)
        return OK

    if myOpts.command == "creation":
        print(min(whoisData.creation_date))
        return OK

    if myOpts.command == "all":
        print(whoisData)
        return OK


if __name__ == '__main__':
    main()
    sys.exit()
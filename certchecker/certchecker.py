#!/usr/bin/python
"""
certchecker.py: Zabbix plugin to retrieve & monitor certificate information
                Michael Liermann (michael.liermann@playsafesa.com)
                Version history:
                ----------------
                0.1 - MVP, checks SSL cert expiry only, accept min remaining days as parameter
"""

# imports
from __future__ import print_function
import ssl
import datetime
import socket
from optparse import OptionParser
import logging
import re
import os

# constants
OK = "OK"
ERR = "ERR"
ERR_CONNFAIL = "ERR_CONNFAIL"
VERBOSE = False
LOGFILE = os.path.basename(__file__).rstrip(".py") + ".log"
DEBUG = "DEBUG"
INFO = "INFO"
WARNING = "WARNING"
ERROR = "ERROR"
CRITICAL = "CRITICAL"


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
    constructs command-line parser
    :return: OptionParser instance
    """
    myParser = OptionParser(usage="Usage: certchecker [options]")
    myParser.add_option('-H', '--host', action="store", dest="hostName", help="host to query", type="string")
    myParser.add_option('-v', '--verbose', action='store_true', default=False, help="verbose mode")
    myParser.add_option('-d', '--days', action='store', dest="minDays", help="minimum days cert should be valid",
                        type="int", default=30)
    myParser.add_option('-o', '--output-format', type="choice", action="store", help="output format for check result",
                        choices=['detail', 'result', 'time'], default="detail", dest="outFormat")
    return myParser


def validateHost(hostname):
    """
    strip funky characters off the supplied host name,
    ensure it is a valid FQDN / internet host name per RFC or an IP
    note that port, if supplied as part of command-line parameter, needs to be stripped before validating
    BUT! before calling testHost, port must be added again, or check will use default SSL port
    :param hostname: host name
    :return: sanitised version of supplied host name, or ERR if it cannot be validated
    """
    # first strip off http:// and https:// if string begins with them
    #if hostname.startswith("http://"):
    #    hostname = hostname.lstrip("http://")
    #if hostname.startswith("https://"):
    #    hostname = hostname.lstrip("https://")
    # just in case some other protocol is used, we split on the "//" operator & discard everything before it
    #if "//" in hostname:
    #    hostname=hostname.split("//")[1]
    # should now have any crud stripped off the beginning of the host name - now check if it's valid
    if len(hostname) > 255:
        return ERR
    if hostname[-1] == ".":
        hostname = hostname[:-1]
    allowed = re.compile("(?!-)[A-Z\d-]{1,63}(?<!-)$", re.IGNORECASE)
    match = True
    # split hostname into segments & check each one
    for hostSegment in hostname.split("."):
        if not allowed.match(hostSegment):
            match = False
    if not match:
        return ERR
    else:
        return hostname


def ssl_expiry_datetime(hostname):
    """
    retrieves SSL cert expiry date for specified hostname,
    returns a datetime object
    :param hostname: host name to query
    :return: datetime object, or ERR
    """
    ssl_date_fmt = r'%b %d %H:%M:%S %Y %Z'
    # add code here to get port from hostname if it has one appended
    if ":" in hostname:
        myHost = hostname.split(":")[0]
        myPort = int(hostname.split(":")[1])
    else:
        myHost = hostname
        myPort = 443
    context = ssl.create_default_context()
    conn = context.wrap_socket(
        socket.socket(socket.AF_INET),
        server_hostname=myHost,
    )
    # 3 second timeout because Lambda has runtime limitations
    conn.settimeout(3.0)

    logWriter('Connect to %s' % hostname, INFO)
    try:
        conn.connect((myHost, myPort))
    except Exception as e:
        logWriter(e, ERROR)
        return ERR_CONNFAIL
    logWriter("retrieving cert", INFO)
    try:
        ssl_info = conn.getpeercert()
    except Exception as e:
        logWriter(e, ERROR)
        return ERR_CONNFAIL
    # parse the string from the certificate into a Python datetime object
    return datetime.datetime.strptime(ssl_info['notAfter'], ssl_date_fmt)


def ssl_valid_time_remaining(hostname):
    """
    retrieve days remaining in a cert's lifetime
    :param hostname: host name
    :return: int or ERR
    """
    expires = ssl_expiry_datetime(hostname)
    if expires == ERR_CONNFAIL:
        return ERR_CONNFAIL
    logWriter('SSL cert for %s expires at %s' % (hostname, expires.isoformat()), INFO)
    return expires - datetime.datetime.utcnow()


def testHost(hostname, buffer_days=30):
    """
    test if cert expiry date for host is greater than x days
    :param hostname: host name to checkf'{hostname} cert error {e}'
    :param buffer_days: minimum days cert must remain valid
    :return:
    """
    try:
        will_expire_in = ssl_valid_time_remaining(hostname)
    except ssl.CertificateError as e:
        return ERR
    except ssl.SSLError as e:
        return ERR
    except socket.timeout as e:
        return ERR
    else:
        if will_expire_in == ERR_CONNFAIL:
            return "Cert has expired"
        if will_expire_in < datetime.timedelta(days=0):
            return "Cert has expired"
        elif will_expire_in < datetime.timedelta(days=buffer_days):
            return "Cert expires in under %s days" % buffer_days
        else:
            return "Cert valid for at least %s more days" % buffer_days

# below are three variants of testHost to cater for different output formats
# this is hacky, should be rolled into one single function with an additional variable to specify result format


def testHostDetail(hostname, buffer_days=30):
    """
    test if cert expiry date for host is greater than x days
    :param hostname: host name to checkf'{hostname} cert error {e}'
    :param buffer_days: minimum days cert must remain valid
    :return: string output
    """
    try:
        will_expire_in = ssl_valid_time_remaining(hostname)
    except ssl.CertificateError as e:
        return ERR
    except ssl.SSLError as e:
        return ERR
    except socket.timeout as e:
        return ERR
    else:
        if will_expire_in == ERR_CONNFAIL:
            return "Cert has expired"
        if will_expire_in < datetime.timedelta(days=0):
            return "Cert has expired"
        elif will_expire_in < datetime.timedelta(days=buffer_days):
            return "Cert expires in under %s days" % buffer_days
        else:
            return "Cert valid for at least %s more days" % buffer_days


def testHostTime(hostname, buffer_days=30):
    """
    test if cert expiry date for host is greater than x days
    :param hostname: host name to checkf'{hostname} cert error {e}'
    :param buffer_days: minimum days cert must remain valid
    :return: integer representing days valid (negative if cert has expired)
    """
    try:
        will_expire_in = ssl_valid_time_remaining(hostname)
    except ssl.CertificateError as e:
        return ERR
    except ssl.SSLError as e:
        return ERR
    except socket.timeout as e:
        return ERR
    if will_expire_in == ERR_CONNFAIL:
        return -1
    return int(will_expire_in.days)


def testHostResult(hostname, buffer_days=30):
    """
    test if cert expiry date for host is greater than x days
    :param hostname: host name to checkf'{hostname} cert error {e}'
    :param buffer_days: minimum days cert must remain valid
    :return: Nagios-style OK, WARNING or CRITICAL
    """
    try:
        will_expire_in = ssl_valid_time_remaining(hostname)
    except ssl.CertificateError as e:
        return ERR
    except ssl.SSLError as e:
        return ERR
    except socket.timeout as e:
        return ERR
    if will_expire_in == ERR_CONNFAIL:
        return CRITICAL
    if will_expire_in < datetime.timedelta(days=0):
        return CRITICAL
    elif will_expire_in < datetime.timedelta(days=buffer_days):
        return WARNING
    else:
        return OK


def main():
    """
    the main function, for C nostalgists
    :return: zero
    """
    # set up command-line parser & parse command-line arguments
    theParser = makeParser()
    (myOpts, myArgs) = theParser.parse_args()
    # it seems to be impossible to reliably check for correct number of arguments in optparse, so we go on faith here
    if myOpts.verbose:
        # log command-line options
        logWriter("Received the following command-line options", INFO)
        logWriter("     Host to check is %s" % myOpts.hostName, INFO)
        logWriter("     Minimum cert validity is %s" % myOpts.minDays, INFO)
        logWriter("     Output format is %s" % myOpts.outFormat, INFO)
    # first strip off http:// and https:// if string begins with them
    if myOpts.hostName.startswith("http://"):
        myOpts.hostName = myOpts.hostName.lstrip("http://")
    if myOpts.hostName.startswith("https://"):
        myOpts.hostName = myOpts.hostName.lstrip("https://")
    # just in case some other protocol is used, we split on the "//" operator & discard everything before it
    if "//" in myOpts.hostName:
        myOpts.hostName = myOpts.hostName.split("//")[1]
    # if the supplied host name has a port at the end, we need to strip the port off before validating the
    #   host name, then attach it again afterwards
    if ":" in myOpts.hostName:
        myHost = myOpts.hostName.split(":")[0]
        myPort = myOpts.hostName.split(":")[1]
    else:
        myHost = myOpts.hostName
        myPort = ""
    # ensure we have a valid hostname
    cleanHost = validateHost(myHost)
    if cleanHost == ERR:
        # given a bad hostname, cannot continue
        logWriter("ERROR: host name %s is not valid, cannot be checked!" % myOpts.hostName, ERROR)
        return ERR
    # now reassemble host & port
    if myPort != "":
        myHost = cleanHost + ":" + myPort
    else:
        myHost = cleanHost
    if myOpts.outFormat == "time":
        print(testHostTime(myHost, myOpts.minDays))
    elif myOpts.outFormat == "detail":
        print(testHostDetail(myHost, myOpts.minDays))
    elif myOpts.outFormat == "result":
        print(testHostResult(myHost, myOpts.minDays))
    return 0


# main
# set up logging
logging.basicConfig(filename=LOGFILE, level=logging.INFO, format='%(asctime)s %(message)s')
logWriter("Program started", INFO)
main()
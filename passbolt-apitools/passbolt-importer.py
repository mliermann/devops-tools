#!/usr/bin/python3
"""
passbolt-importer.py:   tool to do bulk credential imports into a Passbolt instance using the REST API
                        Michael Liermann (michael.liermann@playsafesa.com), March 2020
                        written in the Month of the Great Plague
"""

# module imports
import requests
import argparse
import logging
import sys
import datetime
import os
import csv
from requests_gpgauthlib import GPGAuthSession
from requests_gpgauthlib.utils import create_gpg, get_workdir, import_user_private_key_from_file
from pprint import pprint
import gnupg


# define constants
OK = "OK"
ERR = "ERR"
NULL = "null"
DEBUG = "debug"
INFO = "info"
WARNING = "warning"
ERROR = "error"
CRITICAL = "critical"
VERBOSE=True

# constants needed for calls to API
SERVER_URL = 'http://pssa-passbolt.playsafesa.com'
SERVER_FINGERPRINT = '5BEA447979F414E180480B8D7A53AF65122080D4'
USER_PRIVKEY=str(os.path.join(os.getcwd(), "keys", "secret-key-7DDE396A.asc"))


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


def encryptData(gpgHandle, theData, theRecipient):
    """
    use GPG to encrypt data
    :param theData: data to encrypt
    :param theRecipient: recipient as per GPG
    :return: encrypted data object, or ERR
    """
    if VERBOSE:
        gpgHandle.list_keys()
    try:
        cryptData = gpgHandle.encrypt(data=theData, recipients=[theRecipient])
    except Exception as e:
        logWriter("error encrypting data: %s" % e, ERROR)
        return ERR
    if not cryptData.ok:
        logWriter("error encrypting data: %s" % cryptData.status, ERROR)
        return ERR
    if VERBOSE:
        pprint(str(cryptData))
    return str(cryptData)


def makeResource(rscName, rscDescription, rscUsername, rscUri, rscSecretUserId, rscSecretPassword, rscRecipient,
                 gpgHandle):
    """
    assemble Python dict object from supplied parameters, for use as Passbolt API Resource
    :param rscName: name of this resource
    :param rscDescription: description of this resource
    :param rscUsername: user name for this login
    :param rscUri: URI for this secret
    :param rscSecretUserId: UUID of user whose public key is in use for this (6ea6aeb3-b073-4834-bb6e-e9cda2716803)
    :param rscSecretPassword: plaintext password to be encrypted by encryptData()
    :param rscRecipient: GPG fingerprint of recipient for password encrypt operation
    :param gpgHandle: GPG object
    :return: Pythonic dict object representing a Passbolt Resource object, or ERR
    """
    myResource = {}
    myResource['name'] = rscName
    myResource['description'] = rscDescription
    myResource['username'] = rscUsername
    myResource['uri'] = rscUri
    mySecrets = []
    mySecretUid = rscSecretUserId
    mySecretPass = encryptData(gpgHandle, rscSecretPassword, rscRecipient)
    mySecret = {}
    mySecret['user_id'] = mySecretUid
    mySecret['data'] = mySecretPass
    mySecrets.append(mySecret)
    myResource['secrets'] = mySecrets
    return myResource


def postResource(authSession, resourceData, serverUrl):
    """
    POSt a resource object to the API
    :param authSession: GPGAuthSession object for Requests
    :param resourceData: Python dict representing Passbolt API Resource object
    :param serverUrl: base URL of Passbolt API
    :return: OK or ERR
    """
    #postUri = authSession.build_absolute_uri('/resources.json')
    postUri = "%s/%s?api-version=v2" % (serverUrl, "resources.json")
    try:
        postResult = authSession.post(postUri, data=resourceData)
    except Exception as e:
        logWriter("error making request: %s" % e, ERROR)
        return ERR
    return postResult


def testAuth(serverUrl, serverFingerprint, userPrivkey):
    """
    create authenticated connection to Passbolt API using user private key file
    :param serverUrl: URL of Passbolt server API
    :param serverFingerprint: GPG fingerprint of Passbolt server
    :param userPrivkey: ASC-format private key file for API user
    :return: OK or ERR
    """
    gpg = create_gpg(get_workdir())
    import_user_private_key_from_file(gpg, userPrivkey)
    ga = GPGAuthSession(
        gpg=gpg,
        server_url=serverUrl,
        auth_uri='/auth/'
    )
    assert ga.server_fingerprint == serverFingerprint
    ga.authenticate()
    all_resources = ga.get(ga.build_absolute_uri('/resources.json')).json()['body']
    pprint(all_resources)
    all_users = ga.get(ga.build_absolute_uri('/users.json')).json()['body']
    pprint(all_users)
    print("--------------------------------------------------")
    this_user = ga.get(ga.build_absolute_uri('/users/me.json')).json()['body']
    pprint(this_user)
    print("--------------------------------------------------")
    print("testing encryption...")
    userFingerprint = "DD31199C616B7AD7A6684AFFFA1118C87DDE396A"
    print(gpg.list_keys())
    crypt = encryptData(gpg, "foo", userFingerprint)
    print(str(crypt))
    testResource = makeResource("API test", "resource created by API for testing", "testuser", "https://testsite.biz",
                                "0bb8c39e-72ab-4d96-88fd-f488978c64d1", "testpassword", userFingerprint, gpg)
    pprint(testResource)
    postUri = "%s/%s?api-version=v2" % (serverUrl, "resources.json")
    print(postUri)
    ga.authenticate()
    postResult = ga.post(postUri, data=testResource)
    print(postResult)
    return OK


# main
testAuth(SERVER_URL, SERVER_FINGERPRINT, USER_PRIVKEY)


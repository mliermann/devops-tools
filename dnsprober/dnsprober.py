#!/usr/bin/python2
"""
dnsprober.py:   tool to query DNS and return pass/fail for lookup, or time taken for query
                uses dnspython (dnspython.org / pip install dnspython)
"""

import optparse
import dns.resolver
import logging
import datetime
import sys

try:
    theAnswer = dns.resolver.query('www.reddit.com')
except dns.resolver.NXDOMAIN:
    print "Could not find host name"
    sys.exit()
except dns.resolver.NoAnswer:
    print "Received an empty response"
    sys.exit()

# we have a result
for anIp in theAnswer:
    print anIp
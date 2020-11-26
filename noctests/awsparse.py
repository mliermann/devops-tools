#!/usr/bin/python2

import requests
import socket
import struct
import sys

def cidr_to_netmask(cidr):
    """
    convert CIDR notation to dotted-quad netmask
    taken straight from Stack Overflow
    :param cidr: CIDR format subnet, string
    :return: tuple of strings
    """
    network, net_bits = cidr.split('/')
    host_bits = 32 - int(net_bits)
    netmask = socket.inet_ntoa(struct.pack('!I', (1 << 32) - (1 << host_bits)))
    return network, netmask

# main
try:
    r = requests.get("https://ip-ranges.amazonaws.com/ip-ranges.json")
except Exception, e:
    print "Error connecting to URL: %s" % e
    sys.exit(1)
for i in r.json()['prefixes']:
    print i['ip_prefix'], cidr_to_netmask(i['ip_prefix'])
sys.exit(0)
    

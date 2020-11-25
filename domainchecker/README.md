# README for domainchecker.py

## Overview
This utility is intended to retrieve & display information about a DNS domain.

## Requirements
Other than Python (2.7+ or 3.x) and its standard library, this utility has no particular requirements. It is compatible
with both major Python versions.

## Usage
The domainchecker utility implements various subcommands, and its exact usage differs depending on mode of operation.
```
usage: domainchecker.py [-h] [-v] [-D]
                        {expiry,validity,updated,name,city,country,registrar,nameservers,creation,all}
                        ...

positional arguments:
  {expiry,validity,updated,name,city,country,registrar,nameservers,creation,all}

optional arguments:
  -h, --help            show this help message and exit
  -v, --verbose         verbose mode
  -D, --debug           debug mode
```
Usage and purpose of the individual subcommands is given below.

### expiry
Return expiry date for a registered domain.
```
usage: domainchecker.py expiry [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py expiry -d google.com
2028-09-14 04:00:00
```
### validity
Return remaining domain registration validity in days.
```
usage: domainchecker.py validity [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py validity -d google.com
2849
```
### updated
Return date a domain's registration data was last updated.
```
usage: domainchecker.py updated [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py updated -d google.com
2019-09-09 15:39:04
```
### name
Return name information for this domain.
```
usage: domainchecker.py name [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py name -d google.com
GOOGLE.COM
```
### city
Return the city information in a given domain's `whois` data.
```
usage: domainchecker.py city [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Few domains have this information listed, hence no example.
### country
Return country information from domain `whois` data.
```
usage: domainchecker.py country [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py country -d google.com
US
```
### registrar
Return registrar details for this domain, if available.
```
usage: domainchecker.py registrar [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py registrar -d google.com
MarkMonitor, Inc.
```
### nameservers
Returns the nameservers listed as SOA for this domain.
```
usage: domainchecker.py nameservers [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py nameservers -d google.com
[u'NS1.GOOGLE.COM', u'NS2.GOOGLE.COM', u'NS3.GOOGLE.COM', u'NS4.GOOGLE.COM', u'ns2.google.com', u'ns3.google.com', u'ns1.google.com', u'ns4.google.com']
```
### creation
Returns creation date for this domain.
```
usage: domainchecker.py creation [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py creation -d google.com
1997-09-15 00:00:00
```
### all
Returns all `whois` data for a domain.
```
usage: domainchecker.py all [-h] [-d DOMAIN]

optional arguments:
  -h, --help            show this help message and exit
  -d DOMAIN, --domain DOMAIN
                        domain to query
```
Example output:
```
msl@msl-mintbox:~/Scripts/devops-tools/domainchecker$ python domainchecker.py all -d google.com
{
  "updated_date": [
    "2019-09-09 15:39:04", 
    "2019-09-09 08:39:04"
  ], 
  "status": [
    "clientDeleteProhibited https://icann.org/epp#clientDeleteProhibited", 
    "clientTransferProhibited https://icann.org/epp#clientTransferProhibited", 
    "clientUpdateProhibited https://icann.org/epp#clientUpdateProhibited", 
    "serverDeleteProhibited https://icann.org/epp#serverDeleteProhibited", 
    "serverTransferProhibited https://icann.org/epp#serverTransferProhibited", 
    "serverUpdateProhibited https://icann.org/epp#serverUpdateProhibited", 
    "clientUpdateProhibited (https://www.icann.org/epp#clientUpdateProhibited)", 
    "clientTransferProhibited (https://www.icann.org/epp#clientTransferProhibited)", 
    "clientDeleteProhibited (https://www.icann.org/epp#clientDeleteProhibited)", 
    "serverUpdateProhibited (https://www.icann.org/epp#serverUpdateProhibited)", 
    "serverTransferProhibited (https://www.icann.org/epp#serverTransferProhibited)", 
    "serverDeleteProhibited (https://www.icann.org/epp#serverDeleteProhibited)"
  ], 
  "name": null, 
  "dnssec": "unsigned", 
  "city": null, 
  "expiration_date": [
    "2028-09-14 04:00:00", 
    "2028-09-13 00:00:00"
  ], 
  "zipcode": null, 
  "domain_name": [
    "GOOGLE.COM", 
    "google.com"
  ], 
  "country": "US", 
  "whois_server": "whois.markmonitor.com", 
  "state": "CA", 
  "registrar": "MarkMonitor, Inc.", 
  "referral_url": null, 
  "address": null, 
  "name_servers": [
    "NS1.GOOGLE.COM", 
    "NS2.GOOGLE.COM", 
    "NS3.GOOGLE.COM", 
    "NS4.GOOGLE.COM", 
    "ns2.google.com", 
    "ns3.google.com", 
    "ns1.google.com", 
    "ns4.google.com"
  ], 
  "org": "Google LLC", 
  "creation_date": [
    "1997-09-15 04:00:00", 
    "1997-09-15 00:00:00"
  ], 
  "emails": [
    "abusecomplaints@markmonitor.com", 
    "whoisrequest@markmonitor.com"
  ]
}
```
Errors and debugging information are written to **domainchecker.log**.

## Improvement roadmap
The following improvements to this tool are desirable & should be implemented:
* make output formatting more flexible
* add true/false queries for specific status flags
* mask null values in output from `all` subcommand

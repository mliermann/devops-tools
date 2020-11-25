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

```
Errors and other information will be written to **domainchecker.log**.

## Improvement roadmap
The following improvements to this tool are desirable & should be implemented:
* make output formatting more flexible

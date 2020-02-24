# README for esquery.py / esquery-certauth.py

## Purpose
These scripts are intended for use in a monitoring system such as Zabbix or Nagios.
Implemented in Python, they perform a query against an Elasticsearch instance using the Elasticsearch REST API.
Variants exist for both unauthenticated access and authentication via client SSL certificate.

## Requirements
* Python 2.7
* Requests
* Python client libraries for Elasticsearch
* for authenticated connections, a valid client certificate and matching key

## Usage
### Unauthenticated queries
These are handled by esquery.py; usage as below:

    Usage: esquery.py [options]
    
    Options:
    -h, --help            show this help message and exit
    -v, --verbose         verbose mode
    -u ESURL, --url=ESURL
                        URL for Elasticsearch cluster
    -p ESPORT, --port=ESPORT
                        port for ES cluster (default 9200
    -q ESQUERY, --query=ESQUERY
                        query string
    -i ESINDEX, --index=ESINDEX
                        ES index to query
    -f ESFIELD, --field=ESFIELD
                        field to search against
    -n ESNAMESPACE, --namespace=ESNAMESPACE
                        namespace to query
In this example, we want to query ES cluster `elastic.foo.local`, searching in index `myindex` for any records where 
field `myfield` matches the string "foo" and that originates in Kubernetes namespace `mynamespace`:
`esquery.py -u elastic.foo.local -p 9200 -i myindex -f myfield -n mynamespace -q "foo"`

### Authenticated queries
These are handled by esquery-certauth.py; usage as below:

    Usage: esquery-certauth.py [options]

    Options:
    -h, --help            show this help message and exit
    -v, --verbose         verbose mode
    -u ESURL, --url=ESURL
                        URL for Elasticsearch cluster
    -p ESPORT, --port=ESPORT
                        port for ES cluster (default 9200
    -q ESQUERY, --query=ESQUERY
                        query string
    -i ESINDEX, --index=ESINDEX
                        ES index to query
    -f ESFIELD, --field=ESFIELD
                        field to search against
    -c CERTPATH, --certpath=CERTPATH
                        path to client SSL certificate
    -C CERTBASENAME, --certname=CERTBASENAME
                        base name of SSL cert chain

Assume we want to query ES instance `securecluster` as above, but using client certificates located at `/home/ssl` and
named `clientcert`, we would run the below command:

`./esquery-certauth.py -u securecluster -p 9200 -i myindex  -f myfield -c /home/ssl -C clientcert -q "foo NOT bar"`

## Improvement roadmap
* unify functionality of both plugins into a single plugin, implementing the auth mechanism as a sub-command
* add support for more complex queries / passing a Lucene query
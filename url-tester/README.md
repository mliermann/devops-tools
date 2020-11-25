# url-tester.py

## utility to monitor and report URL availability

## Description
This is a utility that does the following:
* attempts to establish a connection to a HTTP/HTTPS resource, optionally using one of several authentication mechanisms
* output result of above connection attempt to standard out or to an Elasticsearch index

## Requirements
This utility requires the following software environment:
* Python 3
* Python Requests library
* Python Elasticsearch client library

Run the command `pip install -r requirements.txt` to install the two needed libraries. 

## Usage
Invoke the utility as follows:
```
python url-tester.py [-c <path-to-config>] [-d] [-e]
```
All command-line options default to sensible values & can thus be omitted.
* use the `-c` flag to specify a configuration file other than the default `url-tester.ini`
* use the `-d` flag to activate debug-level logging (default is False)
* use the `-e` flag to disable Elasticsearch output, e.g. for troubleshooting purposes (default is enabled) 

## Output
This shows a sample run of the utility and the document generated and sent to Elasticsearch:
```
msl@msl-mintbox:~/Scripts/devops-tools/url-tester$ python3 url-tester.py -e
Test result: PASS
{'statusCode': 200, 'responseText': '{"loggedIn":true,"username":"admin","iss":"argocd"}', 
'headers': {'Content-Type': 'application/json', 'Grpc-Metadata-Content-Type': 'application/grpc', 
'Date': 'Wed, 25 Nov 2020 14:38:38 GMT', 'Content-Length': '51', 'Via': '1.1 google', 
'Alt-Svc': 'clear'}, 'testResult': 'PASS'}
```
Alerting can be done on the `statusCode` field in Elasticsearch, for any values other than `200` or for specific error codes.

## Configuration
This utility is configured entirely by values specified in the configuration file, which is in the usual Python 
ConfigParser format (also used in Windows INI files).

The individual configuration options available in this file and used by this utility are outlined below.

Configuration options for the web resource being monitored are as follows:
* **testurl/Host**: FQDN or IP address of host to monitor; this is also used as the base for any URL used for authentication.
If the web resource you are monitoring requires authentication against a different top-level host than the URL you wish
to monitor is hosted on, then this utility **will not work for you** without a rewrite of the authentication section and a
corresponding change to the configuration file format.
* **testurl/Port**: port to connect to. See above caveat regarding alternate IP/FQDN/port specifications for authentication
and monitoring, and the impact on script functionality. Expects a numeric value.
* **testurl/SSL**: use SSL to connect to URL or not. Options are **yes** or **no**.
* **testurl/TestEndpoint**: the web resource to connect to for availability monitoring. Can be blank in the simplest
possible monitoring scenario, e.g. we want to monitor availability of web root on **http://somesite.some.tld**, but
should represent an API endpoint showing actual site functionality wherever possible

Authentication options required for access to the web resource are as follows:
* **auth/Auth**: use authentication for HTTP request (options are **yes** or **no**)
* **auth/AuthSchema**: authentication schema to use; options are **Bearer** for bearer token auth and **Basic** for
basic HTTP authentication. If expanding this utility to also support client certificate based HTTP authentication, you
would need to add an additional supported value here and in the `getConfig()` function.
* **auth/AuthUser**: user account name for authentication - required either for full auth, or to generate bearer token
* **auth/AuthPassword**: password for user authentication - required either for full auth, or to generate bearer token
* **auth/AuthBasicUrl**: HTTP endpoint for basic authentication, required if `AuthSchema` is `Basic`
* **auth/AuthGetToken**: HTTP endpoint for bearer token generation, required if `AuthSchema` is `Bearer`

The configuration options below specify how to output results to Elasticsearch for reporting or alerting.
* **elastic/ElasticUrl**: IP or FQDN of ES instance or cluster
* **elastic/ElasticPort**: Elasticsearch data port to connect to - note this **must** be specified, as the code does not
assume a default value
* **elastic/ElasticUseSSL**: use SSL for Elasticsearch connection - options are **yes** or **no**
* **elastic/ElasticUseAuth**: use authentication for Elasticsearch connection - options **yes** or **no**
* **elastic/ElasticAuthSchema**: authentication schema to use for Elasticsearch; must be specified if `ElasticUseAuth`
is set to `yes`. Available options are **password** for user/password auth, or **certificate** for client SSL certificate
based authentication.
* **elastic/ElasticAuthUser**: user name for Elasticsearch authentication. Required if `ElasticUseAuth` is `yes` and
`ElasticAuthSchema` is `password`.
* **elastic/ElasticAuthPass**: password for Elasticsearch authentication. Required if `ElasticUseAuth` is `yes` and
`ElasticAuthSchema` is `password`.
* **elastic/ElasticClientCert**: client SSL certificate for Elasticsearch authentication. Required if `ElasticUseAuth` is `yes` and
`ElasticAuthSchema` is `certificate`.
* **elastic/ElasticIndex**: the Elasticsearch index to write to.

## Potential improvements
The following possible improvements are in-scope for this tool and should be considered.
* add support for other authentication methods - OAuth, client certificate, others
* support output of metrics to other destinations - Splunk, Loggly, fluentd, RabbitMQ / AMQP

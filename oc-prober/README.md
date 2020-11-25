# README for oc-prober.py

## Description
This is a tool to extract information from an Openshift cluster using the Openshift REST API. Functionality is much like
the `kubeprober` utility in this repository.

## Requirements
* Python (2.7 or 3.x)
* Requests
* a valid Openshift service account with cluster admin privileges
* a security token for the above

## Usage
Token is passed in as a command-line parameter to avoid hardcoded credentials potentially being exposed.
```
usage: oc-prober.py [-h] [-v] [-D]
                    {get-pods,get-deployments,get-restarts,get-problem-pods,get-namespaces,get-nodes,get-pod-count,show-pod}
                    ...

positional arguments:
  {get-pods,get-deployments,get-restarts,get-problem-pods,get-namespaces,get-nodes,get-pod-count,show-pod}
                        subcommand to query cluster
    get-pods            get list of pods
    get-deployments     get list of deployments
    get-restarts        get pod restart count
    get-problem-pods    get list of pods with problems
    get-namespaces      list namespaces
    get-nodes           get list of nodes in cluster
    get-pod-count       get pod count
    show-pod            show details of specific pod

optional arguments:
  -h, --help            show this help message and exit
  -v, --verbose         verbose mode
  -D, --debug           debug mode
```
The utility has a number of subcommands, the usage of which can be documented using `python oc-prober.py <subcommand> -h`,
 for example:
```
msl@msl-mintbox:~/Scripts/devops-tools/oc-prober$ python oc-prober.py get-pods -h
usage: oc-prober.py get-pods [-h] [-S] -u OCURL -p OCPORT -t OSTOKEN
                             [-n KUBENAMESPACE]

optional arguments:
  -h, --help            show this help message and exit
  -S, --ssl             use SSL for API call
  -u OCURL, --url OCURL
                        URL of Openshift cluster
  -p OCPORT, --port OCPORT
                        Openshift cluster port
  -t OSTOKEN, --token OSTOKEN
                        bearer token for Openshift API auth
  -n KUBENAMESPACE, --namespace KUBENAMESPACE
                        namespace to inspect, ALL if not specified
```
Or:
````
msl@msl-mintbox:~/Scripts/devops-tools/oc-prober$ python oc-prober.py get-deployments -h
usage: oc-prober.py get-deployments [-h] [-S] -u OCURL -p OCPORT -t OSTOKEN
                                    [-n KUBENAMESPACE]

optional arguments:
  -h, --help            show this help message and exit
  -S, --ssl             use SSL for API call
  -u OCURL, --url OCURL
                        URL of Openshift cluster
  -p OCPORT, --port OCPORT
                        Openshift cluster port
  -t OSTOKEN, --token OSTOKEN
                        bearer token for Openshift API auth
  -n KUBENAMESPACE, --namespace KUBENAMESPACE
                        namespace to inspect, ALL if not specified
```
The utility logs errors and debug messages to **oc-prober.log** in the same directory as the script.

### Wrapper scripts included
The shell scripts in this repo show some specific use cases for a Playsafe OpenShift cluster; they can be adapted to show
how to implement specific monitoring scenarios using this utility.
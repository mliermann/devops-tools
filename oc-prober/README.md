# README for oc-prober.py

## Description
This is a tool to extract information from an Openshift cluster using the Openshift REST API.

## Requirements
* Python 2.7
* Requests
* a valid Openshift service account with cluster admin privileges
* a security token for the above

## Usage
Token is passed in as a command-line parameter to avoid hardcoded credentials potentially being exposed.
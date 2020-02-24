#!/usr/bin/python

import os
import sys
import yaml
from kubernetes import client, config
from openshift.dynamic import DynamicClient

#config.load_incluster_config()
config.load_kube_config()
k8s_config = client.Configuration()
k8s_client = client.api_client.ApiClient(configuration=k8s_config)
dyn_client = DynamicClient(k8s_client)

v1_projects = dyn_client.resources.get(api_version="project.openshift.io/v1", kind="Project")

v1_pods = dyn_client.resources.get(api_version="v1", kind="Pod")

print(v1_projects.get())

print(v1_pods.get())
#!/bin/bash
curl -X POST \
-H "Authorization: Bearer "$(gcloud auth print-access-token) \
-H "Content-Type: application/json; charset=utf-8" \
-d @requestbody-apitest.json \
https://www.googleapis.com/sql/v1beta4/projects/roxor-preprod-rgp/instances

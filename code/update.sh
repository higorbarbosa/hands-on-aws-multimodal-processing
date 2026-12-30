#!/usr/bin/env bash
set -eu
zip -j function.zip code/lambda_function.py
aws lambda update-function-code --function-name MediaPilot --zip-file fileb://function.zip --query '[FunctionName,Runtime,LastUpdateStatus]'
aws lambda wait function-updated-v2 --function-name MediaPilot
echo 'MediaPilot ready'

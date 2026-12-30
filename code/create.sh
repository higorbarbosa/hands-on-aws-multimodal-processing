#!/usr/bin/env bash
set -eu
export AWS_DEFAULT_REGION=us-east-1 AWS_REGION=us-east-1 AWS_PAGER=''
[[ "$B" == mediapilot-* ]] || exit 1
A=$(aws sts get-caller-identity --query Account --output text)
role="arn:aws:iam::$A:role/MediaPilot"
case "$1" in
  function)
    aws logs create-log-group --log-group-name /aws/lambda/MediaPilot
    aws logs put-retention-policy --log-group-name /aws/lambda/MediaPilot --retention-in-days 1
    zip -j function.zip code/baseline/lambda_function.py
    aws lambda create-function --function-name MediaPilot --runtime python3.13 --handler lambda_function.lambda_handler --zip-file fileb://function.zip --role "${role}Worker" --environment "Variables={BUCKET=$B}" --timeout 90 --memory-size 512 --query '[FunctionName,Runtime,Timeout,MemorySize]'
    aws lambda wait function-active-v2 --function-name MediaPilot
    echo 'MediaPilot active'
    ;;
  flow)
    sed "s/FUNCTION_ARN/arn:aws:lambda:us-east-1:$A:function:MediaPilot/g" code/workflow.json > machine.json
    aws stepfunctions create-state-machine --name MediaPilot --role-arn "${role}Flow" --type STANDARD --definition file://machine.json --query creationDate
    ;;
  *) exit 1;;
esac

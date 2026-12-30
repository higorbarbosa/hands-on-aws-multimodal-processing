"""Inspect or start one lab run from CloudShell."""
import boto3, json, sys, os
sf=boto3.client('stepfunctions')
machine='arn:aws:states:us-east-1:'+boto3.client('sts').get_caller_identity()['Account']+':stateMachine:MediaPilot'
op=sys.argv[1]
if op=='run':
    case=sys.argv[2]
    assert case in ('match','conflict','missing','unreadable')
    print(case, sf.start_execution(stateMachineArn=machine,input=json.dumps({'case':case}))['startDate'])
elif op=='list':
    for x in sf.list_executions(stateMachineArn=machine,maxResults=10)['executions']:
        r=sf.describe_execution(executionArn=x['executionArn'])
        print(json.loads(r['input'])['case'],r['status'],r.get('error',''))
        if r['status']=='SUCCEEDED':
            y=json.loads(r['output'])
            print(y.get('location_check','baseline'), y['estimate']['status'],y['summary']['text'])
elif op=='test':
    for a in sys.argv[2:]:
        assert a in ('policy','image','pdf')
        r=boto3.client('lambda').invoke(FunctionName='MediaPilot',Payload=json.dumps({'case':'match','action':a}).encode())
        print(a,json.dumps(json.load(r['Payload']),ensure_ascii=False,indent=2))

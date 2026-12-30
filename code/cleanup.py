"""Remove only MediaPilot lab resources. Run from this clone after reviewing the inventory."""
import os, sys, re, boto3
b=os.environ['B']
assert re.fullmatch('mediapilot-[a-z0-9-]{6,45}',b)
session=boto3.Session(region_name='us-east-1')
s,t,f,l,g=[session.client(x) for x in ('s3','transcribe','stepfunctions','lambda','logs')]
a=session.client('sts').get_caller_identity()['Account']
arn=f'arn:aws:states:us-east-1:{a}:stateMachine:MediaPilot'
log='/aws/lambda/MediaPilot'
def listing(client,api,field,**args):
    if not client.can_paginate(api):
        items=[]
        while True:
            page=getattr(client,api)(**args)
            items.extend(page.get(field,[]))
            if not page.get("NextToken"):return items
            args["NextToken"]=page["NextToken"]
    return [x for page in client.get_paginator(api).paginate(**args) for x in page.get(field,[])]
def inventory():
    found=b in [x['Name'] for x in s.list_buckets()['Buckets']]
    machine=any(x['stateMachineArn']==arn for x in listing(f,'list_state_machines','stateMachines'))
    worker=any(x['FunctionName']=='MediaPilot' for x in listing(l,'list_functions','Functions'))
    group=any(x['logGroupName']==log for x in listing(g,'describe_log_groups','logGroups',logGroupNamePrefix=log))
    jobs=[x for x in listing(t,'list_transcription_jobs','TranscriptionJobSummaries',JobNameContains='mediapilot-') if re.fullmatch('mediapilot-[0-9a-f]{32}',x['TranscriptionJobName'])]
    owned=[x for x in jobs if t.get_transcription_job(TranscriptionJobName=x['TranscriptionJobName'])['TranscriptionJob']['Media']['MediaFileUri'].startswith('s3://'+b+'/incoming/')]
    print('Region: us-east-1   Bucket:',b)
    for label,value in zip(['S3 bucket','Standard workflow','Lambda function','Log group','Transcription jobs'],[found,machine,worker,group,len(owned)]):
        print(label,int(value))
    return found,machine,worker,group,owned
found,machine,worker,group,jobs=inventory()
if sys.argv[1:]!=['delete',b]:sys.exit()
if machine:
    assert not f.list_executions(stateMachineArn=arn,statusFilter='RUNNING')['executions']
    assert f.describe_state_machine(stateMachineArn=arn)['roleArn'].endswith(':role/MediaPilotFlow')
if worker:
    conf=l.get_function_configuration(FunctionName='MediaPilot')
    assert conf['Environment']['Variables']['BUCKET']==b and conf['Role'].endswith(':role/MediaPilotWorker')
assert all(x['TranscriptionJobStatus'] in ('COMPLETED','FAILED') for x in jobs)
keys=[x['Key'] for x in listing(s,'list_objects_v2','Contents',Bucket=b)] if found else []
for k in keys:
    assert k=='transcripts/.write_access_check_file.temp' or k in {'incoming/'+x for x in os.listdir('samples')} or re.fullmatch(r'(transcripts|curated/(match|conflict|missing|unreadable))/mediapilot-[0-9a-f]{32}\.json',k),k
if machine:f.delete_state_machine(stateMachineArn=arn)
if worker:l.delete_function(FunctionName='MediaPilot')
for job in jobs:t.delete_transcription_job(TranscriptionJobName=job['TranscriptionJobName'])
if group:g.delete_log_group(logGroupName=log)
for k in keys:s.delete_object(Bucket=b,Key=k)
if found:s.delete_bucket(Bucket=b)
print('Deletion requested. Objects removed:',len(keys))
print('IAM retained. Run inventory again when deletion finishes.')

"""Administrator only. Inspect first. One sandbox, one bucket, us-east-1."""
import boto3, json, re, sys
bucket, user = sys.argv[1:]
assert re.fullmatch('mediapilot-[a-z0-9-]{6,45}',bucket)
iam=boto3.client('iam')
iam.get_user(UserName=user)
account=boto3.client('sts').get_caller_identity()['Account']
s='arn:aws:s3:::'+bucket
role=f'arn:aws:iam::{account}:role/MediaPilot'
fn=f'arn:aws:lambda:us-east-1:{account}:function:MediaPilot'
sf=f'arn:aws:states:us-east-1:{account}:'
logs=f'arn:aws:logs:us-east-1:{account}:log-group:/aws/lambda/MediaPilot'
jobs=f'arn:aws:transcribe:us-east-1:{account}:transcription-job/mediapilot-*'
def grant(actions,resources='*',**cond):
    x=dict(Effect='Allow',Action=actions.split(),Resource=resources)
    if cond:x['Condition']={'StringEquals':cond}
    return x
def doc(rows):
    return json.dumps(dict(Version='2012-10-17',Statement=rows))
def setup(name,service,rows):
    name='MediaPilot'+name
    iam.create_role(RoleName=name,AssumeRolePolicyDocument=doc([dict(Effect='Allow',Principal={'Service':service+'.amazonaws.com'},Action='sts:AssumeRole')]))
    iam.put_role_policy(RoleName=name,PolicyName='MediaPilot',PolicyDocument=doc(rows))
    print(name,'created')
own={'s3:ResourceAccount':account}
read=[grant('s3:GetBucketLocation s3:ListBucket',s,**own),grant('s3:GetObject',s+'/*',**own)]
ai=[grant('bedrock:InvokeModel',[f'arn:aws:bedrock:us-east-1:{account}:inference-profile/us.amazon.nova-lite-v1:0','arn:aws:bedrock:us-*::foundation-model/amazon.nova-lite-v1:0']),grant('textract:AnalyzeDocument'),grant('transcribe:GetTranscriptionJob transcribe:StartTranscriptionJob',jobs)]
setup('Worker','lambda',read+ai+[grant('s3:PutObject',[s+'/transcripts/*',s+'/curated/*'],**own),grant('logs:CreateLogStream logs:PutLogEvents',logs+':*')])
setup('Flow','states',[grant('lambda:InvokeFunction',fn)])
rows=read+ai+[
 grant('s3:ListAllMyBuckets transcribe:ListTranscriptionJobs states:ListStateMachines lambda:ListFunctions logs:DescribeLogGroups'),
 grant('s3:CreateBucket s3:DeleteBucket s3:GetEncryptionConfiguration s3:GetBucketPublicAccessBlock s3:GetBucketOwnershipControls s3:GetBucketVersioning s3:GetBucketTagging s3:GetBucketPolicyStatus',s),
 grant('s3:PutObject s3:DeleteObject',s+'/*',**own),
 grant('transcribe:DeleteTranscriptionJob',jobs),
 grant('iam:GetRole',[role+'Worker',role+'Flow']),
 grant('iam:PassRole',role+'Worker',**{'iam:PassedToService':'lambda.amazonaws.com'}),
 grant('iam:PassRole',role+'Flow',**{'iam:PassedToService':'states.amazonaws.com'}),
 grant('lambda:CreateFunction lambda:GetFunction lambda:GetFunctionConfiguration lambda:UpdateFunctionCode lambda:DeleteFunction lambda:ListTags lambda:InvokeFunction lambda:GetPolicy',fn),
 grant('states:CreateStateMachine states:DescribeStateMachine states:DeleteStateMachine states:ListExecutions states:StartExecution states:ListTagsForResource',sf+'stateMachine:MediaPilot'),
 grant('states:DescribeExecution states:GetExecutionHistory states:DescribeStateMachineForExecution states:StopExecution',sf+'execution:MediaPilot:*'),
 grant('logs:CreateLogGroup logs:PutRetentionPolicy logs:DeleteLogGroup logs:DescribeLogStreams logs:GetLogEvents logs:FilterLogEvents',[logs,logs+':*'])]
print('Assigning MediaPilotConsole to',user)
policy=iam.create_policy(PolicyName='MediaPilotConsole',PolicyDocument=doc(rows))['Policy']['Arn']
iam.create_group(GroupName='MediaPilotOperators')
iam.attach_group_policy(GroupName='MediaPilotOperators',PolicyArn=policy)
iam.add_user_to_group(GroupName='MediaPilotOperators',UserName=user)
print('MediaPilotOperators ready')

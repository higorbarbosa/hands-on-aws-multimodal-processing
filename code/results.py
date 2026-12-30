import boto3, json, os
s=boto3.client('s3')
b=os.environ['B']
print('Case         Call     Photo    Location     PDF        Review')
for obj in s.list_objects_v2(Bucket=b,Prefix='curated/').get('Contents',[]):
    d=json.load(s.get_object(Bucket=b,Key=obj['Key'])['Body'])
    if 'reported' in d:
        fields=('scenario','reported','observed','location_check','document_status','requires_human_review')
        print('%-12s %-8s %-8s %-12s %-10s %s'%tuple(d[k] for k in fields))

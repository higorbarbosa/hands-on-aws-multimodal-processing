"""Read the actual synthetic evidence, including speaker labels."""
import boto3,os,json,sys
s=boto3.client('s3')
b=os.environ['B']
def read(key):
    return json.loads(s.get_object(Bucket=b,Key=key)['Body'].read())
for obj in s.list_objects_v2(Bucket=b,Prefix='curated/').get('Contents',[]):
    doc=read(obj['Key'])
    if len(sys.argv)>1 and sys.argv[1]!=doc['scenario']:continue
    print(doc['scenario'],doc.get('location_check','baseline'),doc['estimate']['status'])
    print(doc['call']['text'])
    print(doc['photo']['text'])
    print(doc['summary']['text'])
    if len(sys.argv)>1:
        r=read('transcripts/'+doc['call']['job']+'.json')['results']
        for t in r['speaker_labels']['segments'][:8]:
            print(t['speaker_label'],t['start_time'],t['end_time'])

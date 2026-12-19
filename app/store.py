"""Same boto3 DynamoDB protocol in local and AWS modes; optimistic CAS."""
import os, json, copy
import boto3
from botocore.exceptions import ClientError
from botocore.config import Config
from .engine import seed

class Store:
    def __init__(self, endpoint=None, table=None):
        self.table=table or os.getenv('TABLE_NAME','warmwindow')
        options={'region_name':os.getenv('AWS_REGION','ap-south-1'),'config':Config(connect_timeout=3,read_timeout=5,retries={'max_attempts':1})}
        if endpoint: options.update(endpoint_url=endpoint,aws_access_key_id='local-demo',aws_secret_access_key='local-demo')
        self.client=boto3.client('dynamodb',**options)
    def get(self):
        r=self.client.get_item(TableName=self.table,Key={'pk':{'S':'demo'}},ConsistentRead=True).get('Item')
        return (int(r['version']['N']),json.loads(r['payload']['S'])) if r else (0,seed())
    def mutate(self,fn):
        for _ in range(12):
            v,s=self.get(); result=fn(s)
            kwargs={'TableName':self.table,'Item':{'pk':{'S':'demo'},'version':{'N':str(v+1)},'payload':{'S':json.dumps(s,separators=(',',':'))}},'ConditionExpression':'attribute_not_exists(pk)' if v==0 else '#v = :v'}
            if v: kwargs.update(ExpressionAttributeNames={'#v':'version'},ExpressionAttributeValues={':v':{'N':str(v)}})
            try: self.client.put_item(**kwargs); return result,s
            except ClientError as e:
                if e.response['Error']['Code']!='ConditionalCheckFailedException': raise
        raise RuntimeError('Concurrent updates; please try again.')

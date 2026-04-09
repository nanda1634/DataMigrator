import boto3

def assume_role(role_arn, external_id):
    # This uses the credentials of the IAM User you created in Account A
    sts_client = boto3.client('sts') 
    response = sts_client.assume_role(
        RoleArn=role_arn,
        RoleSessionName="ExternalUploadSession",
        ExternalId=external_id
    )
    c = response['Credentials']
    return {
        "access_key": c['AccessKeyId'],
        "secret_key": c['SecretAccessKey'],
        "session_token": c['SessionToken']
    }

def create_s3_client(temp_creds: dict, region: str):
    """
    Creates S3 client using temporary credentials
    """

    session = boto3.Session(
        aws_access_key_id=temp_creds["access_key"],
        aws_secret_access_key=temp_creds["secret_key"],
        aws_session_token=temp_creds["session_token"],
        region_name=region
    )

    return session.client("s3")

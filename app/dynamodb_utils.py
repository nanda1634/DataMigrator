import boto3
from botocore.exceptions import ClientError


def get_dynamodb_resource(region: str):
    return boto3.resource("dynamodb", region_name=region)


def create_table_if_not_exists(table_name: str, key_name: str, region: str):
    dynamodb = get_dynamodb_resource(region)

    try:
        table = dynamodb.Table(table_name)
        table.load()  # Check if exists
        return table

    except ClientError:
        table = dynamodb.create_table(
            TableName=table_name,
            KeySchema=[
                {"AttributeName": key_name, "KeyType": "HASH"}
            ],
            AttributeDefinitions=[
                {"AttributeName": key_name, "AttributeType": "S"}
            ],
            BillingMode="PAY_PER_REQUEST"
        )

        table.wait_until_exists()
        return table


def insert_items(table, df, key_name: str):

    with table.batch_writer() as batch:

        for _, row in df.iterrows():

            item = {key_name: str(row[key_name])}

            for col in df.columns:
                if col != key_name:
                    item[col] = str(row[col])

            batch.put_item(Item=item)
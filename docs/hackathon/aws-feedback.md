# AWS Feedback — Grounded in Actual Implementation & Testing

> Review personally before submitting to confirm it reflects your own experience.

## What Was Difficult / Could Be Improved

1. **Unhelpful error message on hyphenated dummy credentials in DynamoDB Local 3.3.2:**
   When running Boto3 against official AWS DynamoDB Local 3.3.2 (`-inMemory -sharedDb`), passing `aws_access_key_id="local-dev-key"` caused `DescribeTable` to fail with `UnrecognizedClientException: The Access Key ID or security token is invalid`. It did not indicate that hyphens are rejected in local dummy key formatting. Switching to AWS's alphanumeric example (`fakeMyKeyId` / `fakeSecretAccessKey`) fixed it immediately. Adding a hint in the local error message or DynamoDB Local startup banner would save beginners meaningful time.

2. **Low-level typed attribute boilerplate & reserved keyword ergonomics:**
   Using `boto3.client("dynamodb")` for conditional writes requires explicit type wrappers (`{"S": ...}`, `{"N": ...}`) plus `ExpressionAttributeNames` for common field names like `version`. Providing a compact, copy-pasteable optimistic-locking recipe with jittered retry directly in the Boto3 `put_item` documentation would make concurrency-safe writes far more approachable for students.

*(Note: No live AWS cloud console/IAM/Lambda deployment was executed in this workspace, so no claims about live cloud onboarding are fabricated here.)*

## What Worked Well

1. **Seamless endpoint portability via Boto3:**
   Passing `endpoint_url` to `boto3.client("dynamodb")` allowed the exact same `Store` class to run identically against our zero-setup local adapter, official AWS DynamoDB Local 3.3.2, and Amazon DynamoDB in the cloud — with zero branching in our allocation engine.

2. **Expressive conditional writes & structured error codes:**
   `ConditionExpression="attribute_not_exists(pk)"` and `"#v = :v"` express optimistic locking concisely right at the storage layer. Botocore's structured `ClientError` (`ConditionalCheckFailedException`) made it straightforward to distinguish recoverable race conflicts from real failures and expose genuine retry/conflict counts in the UI Race Lab.

3. **Zero-scan composite key queries:**
   Storing `DATE#<YYYY-MM-DD>` state and `EVENT#<ISO>#<ver>` audit rows under the same `pk` lets us load venue state with a single consistent `GetItem` and fetch recent audit history with a single `Query` (`begins_with(sk, "EVENT#")`).

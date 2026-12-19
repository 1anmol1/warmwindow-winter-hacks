# AWS Usage Breakdown (Verified vs Optional)

## 1. AWS Open-Source & Local Technologies ACTUALLY Exercised

| Technology | Status | Exact Usage in WarmWindow 2.0 |
| --- | --- | --- |
| **AWS SDK for Python (`boto3` 1.45.5 / `botocore` 1.45.5)** | **Verified & Running** | All persistence calls in [`app/store.py`](../../app/store.py): `CreateTable`, `DescribeTable`, `GetItem` (`ConsistentRead=True`), conditional `PutItem` (`attribute_not_exists(pk)` / `#v = :v`), and `Query` (`begins_with(sk, "EVENT#")`). Custom retry loop with exponential backoff + full jitter on `ConditionalCheckFailedException`. |
| **Official AWS DynamoDB Local 3.3.2 (Java JAR)** | **Verified Locally** | Extracted in `.dynamodb-local/` (gitignored) and tested on Java 17 (`-inMemory -sharedDb`). Passed 10-thread barrier concurrency race: **1 winner**, **4 later-slot overflow**, **5 waitlisted**, **19 conflicts resolved**, **11 audit rows queried**, **1 auto-promotion on release**. |
| **Custom Local SQLite Protocol Adapter** | **Dev/CI Fallback Only** | [`app/local_dynamo.py`](../../app/local_dynamo.py) — explicitly labelled `(NOT AWS Cloud)`. Exists solely for zero-setup dev, CI without Java, and Render fallback when live AWS creds are absent. |

## 2. AWS Cloud Services — Optional / Not Yet Deployed

| Service | Template Location | Status |
| --- | --- | --- |
| **Amazon DynamoDB (Cloud)** | [`template.yaml`](../../template.yaml) (`QueueTable`, composite `pk`+`sk`, `PAY_PER_REQUEST`) | Template ready; **not deployed** (no valid AWS credentials in workspace). |
| **AWS Lambda (Python 3.12 + Mangum)** | [`template.yaml`](../../template.yaml) (`QueueFunction` → `app.web.handler`) | Handler implemented; **not deployed**. |
| **Amazon API Gateway (HTTP API)** | [`template.yaml`](../../template.yaml) (`DemoApi`, throttling 10 RPS / burst 20) | Template ready; **not deployed**. |
| **Amazon CloudWatch Logs** | [`template.yaml`](../../template.yaml) (`QueueLogs`, 7-day retention) | Template ready; **not deployed**. |

## 3. Why AWS DynamoDB Fits This Problem
- **Strong single-partition consistency (`ConsistentRead=True`):** Prevents reading stale seat availability when competing visitors race for the last accessible seat.
- **Native conditional writes (`ConditionExpression`):** Moves the double-booking invariant to the storage engine instead of trusting browser-side UI checks.
- **Composite key design (`pk` + `sk`):** Isolates every judge demo session + venue (`SESSION#<sid>#VENUE#<vid>`) cleanly, and stores append-only `EVENT#` audit entries alongside the `DATE#` state record for single-partition `Query` reads with zero full-table scans.
- **Serverless cost fit:** `PAY_PER_REQUEST` fits sporadic community-centre morning traffic without idle provisioned capacity costs.

# WarmWindow — A warmer way to wait

**Nobody should have to stand in the cold just to get their turn.**

Winter Hacks 2026 · WeMakeDevs × AWS Builder Center · solo entry prototype.

A person who needs a pension-office or community-centre appointment may have to stand outside on a cold morning even when only a small indoor waiting room is available. WarmWindow coordinates 15-minute indoor seat reservations rather than asking everyone to arrive at once. A visitor chooses an earliest arrival time and standard or accessible seating; the allocation engine finds the next compatible window or adds them to a waiting list. Releasing a reservation automatically promotes the oldest eligible waiting request. No personal information is collected.


## Run locally (no AWS account or billing)

Python 3.11+ and Git are sufficient. Tested here on Python 3.13 and Boto3 1.43.18.

```sh
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell instead: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run.py
```

Open http://127.0.0.1:8000. To stop, press Ctrl+C. All data is fictional and persisted in `warmwindow.sqlite` locally. The reset button clears demo records. The local server binds to loopback only.

## Demonstrate the hard part

1. Select **10:15**, Accessible seat and reserve. One seat is confirmed.
2. Reserve the same accessible window again. The second token is waiting rather than double-booked.
3. Release the first token from the coordinator table. The second token is automatically promoted.
4. Refresh. The stored result survives; inspect the event log.
5. Run the concurrent last-seat test to show six simultaneous requests cannot overbook one seat.

```sh
python -m unittest discover -s tests -v
```

## Architecture and AWS usage

```mermaid
flowchart TD
  A[Browser: HTML CSS JS] --> B[Python route / Lambda handler]
  B --> C[Allocation engine]
  C --> D[Boto3 DynamoDB client]
  D --> E[Local mode: SQLite protocol adapter]
  D -. optional cloud deployment .-> F[Amazon DynamoDB]
  G[Amazon API Gateway] -. optional .-> B
```

The actual running local project uses **Boto3 and Botocore**, AWS's open-source Python SDK, to issue real DynamoDB API-shaped `GetItem` and conditional `PutItem` requests to a tiny loopback SQLite adapter written for this project. It is NOT the AWS DynamoDB cloud service, official DynamoDB Local, or a production database emulator. The adapter only implements the two operations required here. The SDK signs the requests; the local adapter does not validate signatures. Optimistic version checking is implemented inside an atomic SQLite transaction. A stale write returns the DynamoDB-style conditional failure code; Boto3 exposes the failure and the application retries using fresh state. This is a meaningful use of the SDK rather than simply listing AWS in the README.

An AWS SAM template is also included for actual API Gateway HTTP API, Lambda and DynamoDB deployment. Cloud deployment is **not performed or verified** in the supplied build. The SDK-only local route should be confirmed with the organizers if there is any uncertainty about the open-source requirement; actual SAM/cloud use is a stronger demonstration.

### Optional actual AWS deployment

Only deploy if you have an authorized AWS cloud account, credentials configured locally and a budget you can afford. Builder Center registration is not a cloud account. Free-tier eligibility is account-specific; budget alerts are not hard spending limits. This is a public, mutable fictional demo, not a real service. Restrict access or keep it local; never collect real data. The HTTP API throttling settings are a basic mitigation, not authentication. Never share AWS secrets.

Install AWS SAM CLI and configure credentials using AWS's official guides. From this directory (with Python 3.12 available):

```sh
sam validate --lint
sam build
sam deploy --guided
```

Choose a region such as `ap-south-1`, a unique stack name and acknowledge the permissions/public API warnings only if appropriate. Use the `DemoURL` output. Repeat the demo workflow and tests manually against the deployed URL before claiming cloud use. Delete resources after judging if no longer needed:

```sh
sam delete --stack-name YOUR_STACK --region ap-south-1
```

Review the AWS console for remaining resources and charges. See [SAM CLI docs](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/using-sam-cli.html), [Boto3 conditional writes](https://docs.aws.amazon.com/boto3/latest/reference/services/dynamodb/client/put_item.html), and [AWS SDK for Python](https://aws.amazon.com/sdk-for-python/).

## Engineering decisions and limitations

- One versioned queue record makes demo-wide allocation and waitlist promotion atomic. A conflicting write is retried up to 12 times. A larger service would split by venue/date, use conditional transactions, cap item growth and support contention metrics.
- Standard seats never take the accessible-seat allocation. Waiting requests are reconsidered in insertion order, respecting earliest arrival and seat category; a blocked request does not block another compatible request.
- A reservation is for an indoor waiting seat, not a guaranteed service appointment. Windows are illustrative, fixed, and not actual forecasts. No clinical or emergency triage.
- Demo tokens are sequential and all records are intentionally visible. Real use needs authenticated visitor/coordinator access, unguessable tokens, separate venue workspaces, expiry, check-in, no-show handling, privacy controls and accessibility/usability testing with intended users.
- The local adapter is intentionally narrow; real DynamoDB behavior, IAM, API Gateway and SAM deployment still need cloud integration testing.

## Tests

Eight tests pass in the local environment, including a six-request concurrency test via the real SDK and local adapter. See `docs/test-results.txt`. CI configuration is included but has not run on GitHub yet.

## Contest and credits

Fresh implementation prepared on 19 December 2026 during the published event dates. Git history reflects actual build steps, authored by ChatGPT; no dates or contributions have been fabricated. AI assistance: ChatGPT generated the initial implementation, tests, UI and documentation at Anmol Patil's request. The participant must personally run, understand, review, adapt and verify the work, and describe their real contributions and AI assistance in the submission. Do not represent the generated code as independently handwritten. Confirm organizer acceptance of the local SDK approach before submission. No affiliation with any real service centre; demo data and design are fictional. No Swiggy or employer code, data, APIs or credentials are used.

Third-party dependency: [Boto3](https://github.com/boto/boto3) and its dependencies, under their respective licenses (Boto3 and Botocore Apache-2.0). No third-party images or copied project templates. The application UI is original AI-assisted HTML/CSS/JS. See [official event rules](https://www.wemakedevs.org/aws/winter/rules). No award, user adoption, or cloud deployment is claimed.

Browser testing was attempted in the build environment but browser navigation was blocked by its administrator. The Python HTTP server, SDK integration and backend tests were exercised separately; the participant must verify the UI in a normal browser before submission.

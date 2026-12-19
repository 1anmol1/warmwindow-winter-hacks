# Submission material — review after running the project

## Title
WarmWindow — A warmer way to wait

## GitHub link
Paste the actual public repository URL after publishing. Do not submit a guessed link.

## Deployed URL
Leave blank unless actually deployed and checked.

## YouTube link
Upload your own verified demonstration under three minutes as Public or Unlisted. Test signed out.

## What does your project do?
WarmWindow starts with a small winter problem: someone needs to visit a community service centre, but the indoor waiting room has limited seats and people may end up standing in the cold. The prototype lets visitors select their earliest arrival time and a standard or accessible seat. It offers the next compatible 15-minute window or places the request on a waiting list. When a booking is released, the oldest eligible waiting request is automatically reconsidered. The technical challenge is keeping capacity consistent when multiple people ask for the final seat at the same time. The interface includes availability, a visitor token, a coordinator view and a visible event history. All data is fictional; no names, phone numbers or medical details are collected. It is a prototype, not a live government appointment system. Future development would require secure user accounts, check-in and expiry, real centre schedules, and validation with intended users.

## How AWS is used (local implementation)
WarmWindow uses AWS's open-source SDK for Python (Boto3/Botocore) as the persistence layer. It calls GetItem and conditional PutItem using the DynamoDB protocol. The running local version connects to a small custom SQLite-backed adapter, not the real AWS service. A version comparison prevents stale writes; when two requests conflict, the application reloads state and retries allocation. A local concurrent test submits six requests for the final accessible seat and verifies that only one is reserved. An AWS SAM template defines an optional API Gateway, Lambda and DynamoDB cloud architecture; it has not yet been deployed or tested on AWS. No live AWS cloud service is claimed. If you actually deploy, update this answer with the observed results.

## Team leader's contributions (edit to match reality)
I am the sole registered participant. I selected and reviewed the project direction and used ChatGPT to generate an initial implementation, tests and documentation. [Describe the actual changes, debugging, verification, demo recording and submission work you personally completed.] The AI-assisted code is disclosed in the repository. Do not claim tasks you have not done.

## Feedback — what could be better (use only after verifying yourself)
While working with the Boto3 DynamoDB interface locally, I found that the low-level typed attribute format and conditional-write syntax required careful reading. Handling ConditionalCheckFailedException correctly is particularly important for concurrent reservations. A short end-to-end beginner example showing an optimistic-locking retry loop, with a diagram of the conflicting requests, would make this workflow easier to understand. I haven't yet deployed the AWS cloud services, so I can't give first-hand feedback about their cloud onboarding or operation.

## Feedback — what worked well (use only after verifying yourself)
The Boto3 client supports explicit endpoint configuration, which makes it possible to keep the same storage interface during local development. I also appreciated how the conditional PutItem operation provides a way to express a version check at the storage layer instead of trusting a browser-side availability indicator. The SDK's structured error handling helped the prototype distinguish a concurrent write from an ordinary failure. The published Boto3 API reference was useful for understanding the request format.

## AI disclosure
ChatGPT was used to generate the initial application code, tests, UI and documentation. [Add any other AI tools you actually use and your own verification steps.]

# Song-Repeat Alert — System Architecture

mermaid
Copy
Edit
flowchart TB
    subgraph AWS
        CW[Cron Rule<br>rate(1 minute)]
        L[Lambda<br>(checker)]
        DB[(DynamoDB<br>SongPlays)]
    end

    API[Radio “now_playing” JSON<br>(rogersdigitalmedia.com)]
    SMS[Twilio SMS Gateway]

    CW --> L
    L -->|HTTP GET| API
    L -->|read/write| DB
    L -->|REST API| SMS
markdown
Copy
Edit

## Components

| # | Component | Service | Responsibility |
|---|-----------|---------|----------------|
| 1 | **CloudWatch Event Rule** | AWS CloudWatch | Triggers Lambda every 60 s. |
| 2 | **Lambda function `checker`** | AWS Lambda (Python 3.12) | Executes pseudocode to detect repeats and call Twilio. |
| 3 | **DynamoDB table `SongPlays`** | AWS DynamoDB | Stores `(date, song)` pairs; PAY_PER_REQUEST billing; TTL on `ttl`. |
| 4 | **Twilio Messaging** | Twilio | Sends SMS to recipients. |

## Data Flow

1. **Trigger** — CloudWatch invokes `checker` on a strict 60 s cadence.  
2. **Fetch** — Lambda pulls the current playlist JSON, extracts `artist` & `title`.  
3. **Lookup** — Lambda queries `SongPlays` with partition key = today’s date.  
4. **Branch**  
   * **First see** → Insert row in DynamoDB.  
   * **Repeat** → Skip insert, call Twilio REST API.  
5. **TTL Cleanup** — DynamoDB automatically deletes rows 48 h after `first_seen`.

## Deployment Pipeline

1. **Local machine / agent**  
   * `serverless deploy` → Serverless Framework compiles CloudFormation, packages code, uploads to S3, and applies the stack.  
2. **IAM roles** generated automatically by Serverless with least-privilege policy (Lambda basic + DynamoDB CRUD + CloudWatch Logs).  
3. **Environment variables** injected via `serverless.yml` (pulled from local shell or `.env`).

## Scalability & Cost

* Lambda runtime ≤ 128 MB, avg execution < 300 ms → ~0.038 GB-s/day.  
* DynamoDB on-demand ~150 writes + 150 reads/day → well under free tier.  
* Only variable cost is Twilio SMS (≈ \$0.0075 per message in North America).

## Future Enhancements

* Swap cron for a continuously running container (Fly.io) to poll every 5 s.  
* Add an S3 bucket + Athena for long-term song analytics.  
* Build a lightweight React dashboard served from S3/CloudFront.  
* Implement exponential back-off & DLQ via Lambda destinations for robustness.

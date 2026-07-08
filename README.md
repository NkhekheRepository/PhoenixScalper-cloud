# PhoenixScalper-cloud

PhoenixScalper V2 — cloud deployment on AWS (EC2 + Docker Compose + EFS).

## Architecture

- **EC2** (t3.small): runs the bot container
- **EFS**: persistent SQLite database storage
- **Docker Compose**: container orchestration
- **GitHub Actions**: CI/CD pipeline

## Prerequisites

1. AWS account with permissions to create resources
2. GitHub account
3. Binance API key (IP-restrict to the EC2 Elastic IP)
4. Telegram bot token

## Deployment

### 1. Provision infrastructure

Deploy the CloudFormation stack:

```bash
aws cloudformation create-stack \
  --stack-name phoenix-scalper \
  --template-body file://aws/cloudformation.yml \
  --parameters ParameterKey=SSHLocation,ParameterValue=YOUR_IP/32
```

Or use the AWS Console → CloudFormation → Create stack → Upload template.

Outputs: EC2 public IP, EFS filesystem ID, SSH command.

### 2. Configure GitHub secrets

Add these secrets to your GitHub repo → Settings → Secrets and variables → Actions:

| Secret | Value |
|--------|-------|
| `SSH_PRIVATE_KEY` | EC2 key pair private key |
| `HOST` | EC2 Elastic IP |
| `EXCHANGE_API_KEY` | Binance API key |
| `EXCHANGE_API_SECRET` | Binance API secret |
| `TELEGRAM_BOT_TOKEN` | Telegram bot token |
| `TELEGRAM_CHAT_ID` | Telegram chat ID |
| `API_PASSWORD` | API server password |
| `JWT_SECRET` | Random string for JWT |

### 3. Deploy

Push to `main` — GitHub Actions will:

1. SSH into EC2
2. `git pull`
3. Write `.env` from secrets
4. Copy `config.json.example` → `config.json`
5. `docker compose up -d --build`

### 4. Verify

```bash
curl http://<EC2-IP>:8082/api/v1/count
```

Expected: `{"current":0,"max":5,"total_stake":0.0}`

### Switching to live trading

In `config.json`, change:

```json
"dry_run": false,
"dry_run_wallet": 100
```

And ensure your Binance API key has trading permissions and sufficient funds.

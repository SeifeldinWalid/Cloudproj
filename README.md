# Smart Student Expense Manager (AWS Serverless Web App)

Serverless cloud expense tracker built in **us-east-1** for the Cloud Computing Project (Spring 25-26).

## AWS Architecture (6 Core Services + CloudShell & IAM)
- **Amazon S3**: Hosts the static single-page frontend (`frontend/index.html`) via Static Website Hosting.
- **Amazon CloudFront**: Delivers the S3 frontend globally over HTTPS with edge caching.
- **AWS Lambda (`ExpenseManagerAPI`)**: Python serverless REST API exposed via a public Function URL with CORS enabled (`LabRole`, 15s timeout).
- **Amazon RDS (`expense-db`)**: Managed MySQL `db.t3.micro` database (`expense_tracker`) storing `budgets` and `expenses`.
- **Amazon SNS (`ExpenseAlerts`)**: Sends automated email alerts when monthly spending reaches >= 80% of the set allowance (once per budget update) and on Lambda error alarms.
- **Amazon CloudWatch**: Captures Lambda logs/metrics and triggers an error alarm to `ExpenseAlerts`.
- **AWS CloudShell**: Used for MariaDB schema initialization and Lambda zip deployment.

## Repository Structure
- `frontend/index.html` - Static dashboard (HTML, Tailwind CSS, Chart.js, vanilla JS)
- `backend/lambda_function.py` - Python AWS Lambda API handler
- `backend/requirements.txt` - Python dependencies (`pymysql`; `boto3` is built into Lambda)
- `database/schema.sql` - MySQL schema and initial `2026-12` budget seed
- `docs/` - Architecture diagram and presentation assets

## API Endpoints
- `GET /summary?month=YYYY-MM` - Returns monthly allowance, total spent, remaining balance, percent used, category totals, and expenses list
- `POST /budget` - Sets/updates monthly allowance and resets `alert_sent`
- `POST /expenses` - Logs an expense and triggers an SNS email if monthly spend >= 80%
- `DELETE /expenses?id=123` - Deletes an expense by ID

## Lambda Environment Variables Required
Configure these in the AWS Lambda Console (never commit real values):
- `DB_HOST`
- `DB_USER`
- `DB_PASS`
- `DB_NAME`
- `SNS_TOPIC_ARN`

## Deploying Backend Updates via AWS CloudShell
```bash
mkdir -p ~/expense-lambda && cd ~/expense-lambda
pip3 install pymysql -t .
# Copy backend/lambda_function.py into ~/expense-lambda, then zip & deploy:
zip -r function.zip .
aws lambda update-function-code --function-name ExpenseManagerAPI --zip-file fileb://function.zip
```

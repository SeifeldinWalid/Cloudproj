import json
import os
import pymysql
import boto3
from datetime import date

sns = boto3.client("sns", region_name="us-east-1")

def get_conn():
    return pymysql.connect(
        host=os.environ["DB_HOST"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASS"],
        database=os.environ["DB_NAME"],
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True
    )

def resp(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body, default=str)
    }

def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "GET")
    path = http.get("path", "/")
    params = event.get("queryStringParameters") or {}
    body = json.loads(event.get("body") or "{}") if event.get("body") else {}

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            # 1. GET /summary?month=2026-12
            if method == "GET" and path.startswith("/summary"):
                month = params.get("month", date.today().strftime("%Y-%m"))
                cur.execute("SELECT monthly_allowance, alert_sent FROM budgets WHERE month_year=%s", (month,))
                b = cur.fetchone()
                allowance = float(b["monthly_allowance"]) if b else 0.0

                cur.execute(
                    "SELECT id, amount, category, description, expense_date FROM expenses "
                    "WHERE DATE_FORMAT(expense_date, '%%Y-%%m')=%s ORDER BY expense_date DESC, id DESC",
                    (month,)
                )
                expenses = cur.fetchall()
                total_spent = sum(float(e["amount"]) for e in expenses)

                by_cat = {}
                for e in expenses:
                    by_cat[e["category"]] = round(by_cat.get(e["category"], 0.0) + float(e["amount"]), 2)

                return resp(200, {
                    "month": month,
                    "monthly_allowance": allowance,
                    "total_spent": round(total_spent, 2),
                    "remaining": round(allowance - total_spent, 2),
                    "percent_used": round((total_spent / allowance * 100), 1) if allowance > 0 else 0,
                    "by_category": by_cat,
                    "expenses": expenses
                })

            # 2. POST /budget
            if method == "POST" and path.startswith("/budget"):
                month = body.get("month_year", date.today().strftime("%Y-%m"))
                allowance = float(body["monthly_allowance"])
                cur.execute(
                    "INSERT INTO budgets (month_year, monthly_allowance, alert_sent) VALUES (%s, %s, FALSE) "
                    "ON DUPLICATE KEY UPDATE monthly_allowance=%s, alert_sent=FALSE",
                    (month, allowance, allowance)
                )
                return resp(200, {"message": "Budget updated", "month_year": month, "monthly_allowance": allowance})

            # 3. POST /expenses (also checks 80% threshold & triggers SNS)
            if method == "POST" and path.startswith("/expenses"):
                amount = float(body["amount"])
                category = body["category"]
                description = body.get("description", "")
                exp_date = body.get("expense_date", str(date.today()))
                month = exp_date[:7]

                cur.execute(
                    "INSERT INTO expenses (amount, category, description, expense_date) VALUES (%s, %s, %s, %s)",
                    (amount, category, description, exp_date)
                )

                # Check budget threshold
                alert_triggered = False
                cur.execute("SELECT monthly_allowance, alert_sent FROM budgets WHERE month_year=%s", (month,))
                b = cur.fetchone()
                if b and float(b["monthly_allowance"]) > 0 and not b["alert_sent"]:
                    cur.execute(
                        "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE DATE_FORMAT(expense_date, '%%Y-%%m')=%s",
                        (month,)
                    )
                    total = float(cur.fetchone()["total"])
                    pct = (total / float(b["monthly_allowance"])) * 100
                    if pct >= 80:
                        sns.publish(
                            TopicArn=os.environ["SNS_TOPIC_ARN"],
                            Subject=f"Budget Alert ({month}): {pct:.1f}% Used!",
                            Message=f"Heads up! You have spent {total:.2f} out of your {float(b['monthly_allowance']):.2f} allowance for {month} ({pct:.1f}%)."
                        )
                        cur.execute("UPDATE budgets SET alert_sent=TRUE WHERE month_year=%s", (month,))
                        alert_triggered = True

                return resp(201, {"message": "Expense added", "alert_triggered": alert_triggered})

            # 4. DELETE /expenses?id=123
            if method == "DELETE" and path.startswith("/expenses"):
                exp_id = params.get("id")
                cur.execute("DELETE FROM expenses WHERE id=%s", (exp_id,))
                return resp(200, {"message": "Expense deleted", "id": exp_id})

            return resp(404, {"error": "Route not found"})
    except Exception as e:
        print("ERROR:", str(e))
        return resp(500, {"error": str(e)})
    finally:
        conn.close()

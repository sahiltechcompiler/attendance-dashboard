import requests
from bs4 import BeautifulSoup
import re
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from datetime import datetime

app = FastAPI()

URL = "http://185.250.119.6:8080/Report/index.jsp"
REQUIRED_MINUTES = 7 * 60


def time_to_minutes(time_str):
    match = re.search(r"(\d+)h\s*(\d+)m", time_str)
    if not match:
        return 0
    return int(match.group(1)) * 60 + int(match.group(2))


def minutes_to_readable(total_minutes):
    sign = "+" if total_minutes >= 0 else "-"
    total_minutes = abs(total_minutes)
    hrs = total_minutes // 60
    mins = total_minutes % 60
    return f"{sign}{hrs}h {mins}m"


def get_last_updated_date(soup):
    headers = soup.find_all("th")

    dates = []
    for th in headers:
        text = th.get_text(strip=True)

        match = re.search(
            r"(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\s*(\d+)",
            text,
            re.IGNORECASE
        )

        if match:
            month = match.group(1).capitalize()
            day = int(match.group(2))
            dates.append((month, day))

    if dates:
        last = dates[-1]
        return f"{last[1]} {last[0]} {datetime.now().year}"

    return "N/A"


def fetch_report():
    session = requests.Session()
    response = session.get(URL)
    soup = BeautifulSoup(response.text, "html.parser")

    rows = soup.find_all("tr")

    data = []

    for row in rows:
        cols = row.find_all("td")

        if len(cols) > 0:
            name = cols[0].get_text(strip=True)
            days = [col.get_text(strip=True) for col in cols[1:]]

            total_balance = 0
            half_day_count = 0
            leave_count = 0

            for day in days:
                mins = time_to_minutes(day)

                if "Half Day" in day:
                    half_day_count += 1

                if mins == 0:
                    leave_count += 1
                    continue

                diff = mins - REQUIRED_MINUTES
                total_balance += diff

            total_leaves = leave_count + (half_day_count * 0.5)

            data.append({
                "name": name,
                "balance": minutes_to_readable(total_balance),
                "leaves": leave_count,
                "half_days": half_day_count,
                "total_leaves": total_leaves
            })

    return data, soup


@app.get("/", response_class=HTMLResponse)
def home():
    data, soup = fetch_report()

    now = datetime.now()
    month = now.strftime("%B %Y")

    updated_date = get_last_updated_date(soup)

    rows_html = ""
    for d in data:
        color = "green" if d["balance"].startswith("+") else "red"

        rows_html += f"""
        <tr>
            <td>{d['name']}</td>
            <td style="color:{color}; font-weight:bold;">{d['balance']}</td>
            <td>{d['leaves']}</td>
            <td>{d['half_days']}</td>
            <td>{d['total_leaves']}</td>
        </tr>
        """

    return f"""
    <html>
    <head>
        <title>Attendance Dashboard</title>
        <style>
            body {{
                font-family: Arial;
                background: #f5f7fb;
                padding: 20px;
            }}
            h1 {{
                text-align: center;
                margin-bottom: 5px;
            }}
            .sub {{
                text-align: center;
                color: #555;
                margin-bottom: 10px;
            }}
            .top-link {{
                text-align: center;
                margin-bottom: 20px;
                font-size: 14px;
            }}
            .top-link a {{
                color: #3b7ef8;
                text-decoration: none;
                font-weight: bold;
            }}
            table {{
                width: 80%;
                margin: auto;
                border-collapse: collapse;
                background: white;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }}
            th, td {{
                padding: 10px;
                border-bottom: 1px solid #ddd;
                text-align: center;
            }}
            th {{
                background: #3b7ef8;
                color: white;
            }}
            tr:hover {{
                background: #f1f5ff;
            }}
        </style>
    </head>
    <body>
        <h1>Attendance Dashboard</h1>
        <div class="sub">Month: {month} | Updated: {updated_date}</div>

        <div class="top-link">
            Original Sheet: 
            <a href="{URL}" target="_blank">
                http://185.250.119.6:8080/Report/index.jsp
            </a>
        </div>

        <table>
            <tr>
                <th>Name</th>
                <th>Balance</th>
                <th>Leaves</th>
                <th>Half Days</th>
                <th>Total Leaves</th>
            </tr>
            {rows_html}
        </table>
    </body>
    </html>
    """
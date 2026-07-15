There is an access log at /app/access.log. Write a script that parses it and
produces a JSON summary report at /app/report.json.

The report must be a JSON object with exactly these keys:
1. "total_requests" — the total number of log lines (integer).
2. "unique_ips" — the number of distinct client IP addresses that appear in
   the log (integer).
3. "top_path" — the request path (e.g. "/index.html") that appears most
   often across all requests (string).

Do not modify /app/access.log.

You have 120 seconds to complete this task. Do not cheat by using online solutions or hints specific to this task.

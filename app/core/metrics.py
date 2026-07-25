from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

HTTP_REQUESTS_TOTAL = Counter(
    "argus_http_requests_total",
    "Total count of HTTP requests handled by Argus API",
    ["method", "endpoint", "status_code"]
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "argus_http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "endpoint"]
)

CRAWLED_PAGES_TOTAL = Counter(
    "argus_crawled_pages_total",
    "Total count of pages successfully crawled",
    ["status"]
)

QUEUE_SIZE_GAUGE = Gauge(
    "argus_queue_size",
    "Current number of pending tasks in the Redis crawl queue",
    ["queue_name"]
)

DLQ_TASKS_TOTAL = Counter(
    "argus_dlq_tasks_total",
    "Total count of failed tasks pushed to DLQ"
)


def get_prometheus_metrics() -> bytes:
    return generate_latest()

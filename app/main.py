from fastapi import FastAPI

app = FastAPI()

@app.get("/crawl")
def startCrawl(url: str, depth: int):
    return {
        "url": url,
        "depth": depth,
        "status": "queued"
    }
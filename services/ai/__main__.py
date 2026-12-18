import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "services.ai.app:app",
        host="127.0.0.1",
        port=8010,
        workers=1,
        proxy_headers=False,
        limit_concurrency=16,
        timeout_keep_alive=5,
        access_log=False,
    )

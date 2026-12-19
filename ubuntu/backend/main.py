from fastapi import FastAPI

app = FastAPI(title="Docker Lab API", version="1.0.0")


@app.get("/api/hello")
def hello():
    return {"message": "Hello from FastAPI!", "service": "docker-lab"}


@app.get("/api/health")
def health():
    return {"status": "healthy"}

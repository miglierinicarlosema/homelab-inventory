from fastapi import FastAPI

app = FastAPI(
    title="Homelab Inventory",
    version="0.1.0"
)

@app.get("/")
def root():
    return {
        "service": "homelab-inventory",
        "version": "0.1.0"
    }

@app.get("/health")
def health():
    return {"status": "ok"}

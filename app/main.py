from fastapi import FastAPI

app = FastAPI(
    title="AI Debugging Assistant",
    version="1.0.0",
    description="AI-powered debugging assistant for logs, stack traces, and API errors."
)

@app.get("/")
async def root():
    return {
        "message": "Welcome to AI Debugging Assistant 🚀"
    }

@app.get("/health")
async def health():
    return {
        "status": "healthy"
    }
from fastapi import FastAPI

from app.modules.auth.routes import router as auth_router
from app.modules.users.routes import router as users_router

app = FastAPI()

app.include_router(auth_router)
app.include_router(users_router)

@app.get("/")
def read_root():
    return {"Hello": "World"}

@app.get("/health")
def health():
    return {"Healt": "ok"}
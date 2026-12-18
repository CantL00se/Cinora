import os, secrets, hashlib, hmac, time
from datetime import datetime, timedelta, timezone
from typing import Optional
import jwt
import httpx
from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from pwdlib import PasswordHash
from sqlalchemy import create_engine, String, Integer, DateTime, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session, sessionmaker

DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]
TMDB_API_KEY = os.getenv("TMDB_API_KEY", "")
TMDB_BASE = "https://api.themoviedb.org/3"
engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
password_hash = PasswordHash.recommended()

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password: Mapped[str] = mapped_column(String(512))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

Base.metadata.create_all(engine)
app = FastAPI(title="CINORA API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS","*").split(","), allow_credentials=False, allow_methods=["GET","POST"], allow_headers=["Authorization","Content-Type"])

def db():
    with SessionLocal() as s:
        yield s

class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

def token_for(user: User):
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user.id), "iat": now, "exp": now + timedelta(days=7)}, JWT_SECRET, algorithm="HS256")

def current_user(authorization: Optional[str] = Header(default=None), session: Session = Depends(db)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    try:
        payload = jwt.decode(authorization[7:], JWT_SECRET, algorithms=["HS256"])
        user = session.get(User, int(payload["sub"]))
    except Exception:
        user = None
    if not user: raise HTTPException(401, "Invalid or expired token")
    return user

@app.get("/health")
def health():
    return {"status":"ok","service":"cinora-api"}

@app.post("/api/v1/auth/register", status_code=201)
def register(data: RegisterIn, session: Session = Depends(db)):
    email = data.email.lower().strip()
    if session.scalar(select(User).where(User.email == email)):
        raise HTTPException(409, "Email already registered")
    user = User(email=email, password=password_hash.hash(data.password))
    session.add(user); session.commit(); session.refresh(user)
    return {"access_token":token_for(user),"token_type":"bearer","user":{"id":user.id,"email":user.email}}

@app.post("/api/v1/auth/login")
def login(data: LoginIn, session: Session = Depends(db)):
    user = session.scalar(select(User).where(User.email == data.email.lower().strip()))
    if not user or not password_hash.verify(data.password, user.password):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token":token_for(user),"token_type":"bearer","user":{"id":user.id,"email":user.email}}

@app.get("/api/v1/me")
def me(user: User = Depends(current_user)):
    return {"id":user.id,"email":user.email}

@app.get("/api/v1/catalog/trending")
async def trending(kind: str = "movie", page: int = 1):
    if kind not in {"movie","tv"}: raise HTTPException(400,"kind must be movie or tv")
    if not 1 <= page <= 500: raise HTTPException(400,"Invalid page")
    if not TMDB_API_KEY: raise HTTPException(503,"TMDB_API_KEY is not configured on the server")
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.get(f"{TMDB_BASE}/trending/{kind}/week", params={"api_key":TMDB_API_KEY,"page":page})
    if response.status_code != 200: raise HTTPException(502,"TMDB request failed")
    return response.json()

@app.get("/api/v1/catalog/search")
async def search(q: str, kind: str = "multi", page: int = 1):
    if kind not in {"movie","tv","multi"}: raise HTTPException(400,"Invalid search kind")
    if not q.strip() or len(q) > 100: raise HTTPException(400,"Invalid query")
    if not 1 <= page <= 500: raise HTTPException(400,"Invalid page")
    if not TMDB_API_KEY: raise HTTPException(503,"TMDB_API_KEY is not configured on the server")
    async with httpx.AsyncClient(timeout=12) as client:
        response = await client.get(f"{TMDB_BASE}/search/{kind}", params={"api_key":TMDB_API_KEY,"query":q.strip(),"page":page})
    if response.status_code != 200: raise HTTPException(502,"TMDB request failed")
    return response.json()

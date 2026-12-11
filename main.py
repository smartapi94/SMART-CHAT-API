import os
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from model_client import ModelUnavailable, generate_reply
from security import create_api_key, delete_api_key, get_key_record, initialize_db, list_api_keys, verify_admin_token

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_db()
    yield

app = FastAPI(title='SMART-CHAT-API', version='1.0.0', lifespan=lifespan)
origins = [x.strip() for x in os.getenv('CORS_ORIGINS', '*').split(',') if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=False, allow_methods=['GET','POST','DELETE'], allow_headers=['Authorization','Content-Type','X-Admin-Token'])

class ChatMessage(BaseModel):
    role: str = Field(pattern='^(system|user|assistant)$')
    content: str = Field(min_length=1, max_length=20000)

class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=40)
    model: str = 'gemini'
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int = Field(default=512, ge=1, le=4096)

class CreateKeyRequest(BaseModel):
    label: str = Field(default='default', min_length=1, max_length=64)

async def require_api_key(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail='Use Authorization: Bearer YOUR_SMART_API_KEY')
    record = get_key_record(authorization.removeprefix('Bearer ').strip())
    if not record:
        raise HTTPException(status_code=401, detail='Invalid SMART API key')
    return record

async def require_admin(x_admin_token: str | None = Header(default=None)):
    if not verify_admin_token(x_admin_token):
        raise HTTPException(status_code=403, detail='Owner admin token missing or invalid')

@app.get('/')
async def root():
    return {'name':'SMART-CHAT-API','version':app.version,'docs':'/docs'}

@app.get('/health')
async def health():
    return {'status':'ok','service':'SMART-CHAT-API','gemini_configured':bool(os.getenv('GEMINI_API_KEY','').strip()),'model':os.getenv('GEMINI_MODEL','gemini-2.5-flash')}

@app.post('/admin/keys', dependencies=[Depends(require_admin)])
async def admin_create_key(body: CreateKeyRequest):
    key = create_api_key(body.label)
    return {'created':True,'label':body.label,'api_key':key,'warning':'Copy this key now; it cannot be shown again.'}

@app.get('/admin/keys', dependencies=[Depends(require_admin)])
async def admin_list_keys():
    return {'keys':list_api_keys()}

@app.delete('/admin/keys/{key_id}', dependencies=[Depends(require_admin)])
async def admin_delete_key(key_id: int):
    if not delete_api_key(key_id):
        raise HTTPException(status_code=404, detail='API key not found')
    return {'deleted':True,'key_id':key_id}

@app.post('/chat')
async def chat(body: ChatRequest, _key=Depends(require_api_key)):
    try:
        answer = await generate_reply([m.model_dump() for m in body.messages], body.temperature, body.max_tokens)
    except ModelUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {'id':'smart-chat-response','object':'chat.completion','model':body.model,'choices':[{'index':0,'message':{'role':'assistant','content':answer},'finish_reason':'stop'}]}

"""Local credential store and LAN session controls."""
import ctypes as c
from ctypes import wintypes as wt
import json
from pathlib import Path
import ipaddress
import secrets
import threading
import time

ROOT=Path(__file__).resolve().parent
SECRET_FILE=ROOT/'settings.dat'
LAN_IP='192.168.0.20'
SUBNET=ipaddress.ip_network('192.168.0.0/23')
PORT=8796
LAN_URL=f'http://{LAN_IP}:{PORT}'
LOCK=threading.RLock()
CONFIG={}
FAILURES={}
SESSIONS={}
MAX_AGE=8*3600

class Blob(c.Structure):
    _fields_=[('size',wt.DWORD),('data',c.c_void_p)]

def protect(raw,encrypt=True):
    buf=c.create_string_buffer(raw)
    src=Blob(len(raw),c.cast(buf,c.c_void_p))
    dst=Blob()
    lib=c.WinDLL('Crypt32',use_last_error=True)
    fn=lib.CryptProtectData if encrypt else lib.CryptUnprotectData
    if not fn(c.byref(src),None,None,None,None,1,c.byref(dst)):
        raise c.WinError(c.get_last_error())
    try:
        return c.string_at(dst.data,dst.size)
    finally:
        c.windll.kernel32.LocalFree(c.c_void_p(dst.data))

def store(values):
    with LOCK:
        temp=SECRET_FILE.with_suffix('.pending')
        temp.write_bytes(protect(json.dumps(values).encode()))
        temp.replace(SECRET_FILE)
        CONFIG.clear()
        CONFIG.update(values)

def init():
    with LOCK:
        if SECRET_FILE.exists():
            CONFIG.update(json.loads(protect(SECRET_FILE.read_bytes(),False)))
        else:
            store(dict(api=secrets.token_urlsafe(32),lan_api=secrets.token_urlsafe(32),
                       pin=f'{secrets.randbelow(10**9):09}',ali='',workspace='',runpod='',endpoint=''))

def settings():
    with LOCK:
        return CONFIG.copy()

def rotate():
    with LOCK:
        store(dict(CONFIG,lan_api=secrets.token_urlsafe(32),pin=f'{secrets.randbelow(10**9):09}'))
        SESSIONS.clear()

def login(ip,pin):
    now=time.monotonic()
    with LOCK:
        attempts=FAILURES[ip]=[x for x in FAILURES.get(ip,[]) if now-x<300]
        if len(attempts)>=6:
            return 429,''
        if not pin.isascii() or not secrets.compare_digest(pin,CONFIG['pin']):
            attempts.append(now)
            return 403,''
        attempts.clear()
        cookie=secrets.token_urlsafe(32)
        for key,(_,end) in list(SESSIONS.items()):
            if end<=now:
                SESSIONS.pop(key)
        SESSIONS[cookie]=(ip,now+MAX_AGE)
        return 200,cookie

def session(ip,key):
    with LOCK:
        address,end=SESSIONS.get(key,(None,0))
        return ip==address and end>time.monotonic()

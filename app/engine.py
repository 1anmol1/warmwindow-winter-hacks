"""Deterministic capacity allocation, with no personal information."""
import copy
from datetime import datetime, timezone
from uuid import uuid4

SLOTS = ['09:00','09:15','09:30','09:45','10:00','10:15']

def fresh():
    return {'slots':[{'time':t,'capacity':4,'accessible':1} for t in SLOTS], 'bookings':[], 'events':[], 'seq':0}

def log(s, message):
    s['events'] = ([{'message':message,'at':datetime.now(timezone.utc).isoformat(timespec='seconds')}] + s['events'])[:20]

def available(s, slot, accessible):
    booked=[b for b in s['bookings'] if b['status']=='reserved' and b['slot']==slot['time']]
    a=sum(b['accessible'] for b in booked)
    regular=len(booked)-a
    return a<slot['accessible'] if accessible else regular<slot['capacity']-slot['accessible']

def allocate(s, b):
    for slot in s['slots']:
        if slot['time']>=b['earliest'] and available(s,slot,b['accessible']):
            b.update(status='reserved',slot=slot['time'])
            return True
    b.update(status='waiting',slot=None)
    return False

def reserve(s, earliest, accessible):
    if earliest not in SLOTS or type(accessible) is not bool: raise ValueError('Choose a valid arrival time and seat type.')
    if len(s['bookings'])>=120: raise ValueError('Demo capacity reached. Reset the fictional workspace.')
    s['seq']+=1
    b={'token':'W-'+str(s['seq']).zfill(3),'earliest':earliest,'accessible':accessible,'status':'waiting','slot':None}
    allocate(s,b); s['bookings'].append(b)
    log(s,f"{b['token']} · {'reserved '+b['slot'] if b['slot'] else 'joined waiting list'}")
    return b

def cancel(s,token):
    b=next((b for b in s['bookings'] if b['token']==token and b['status']!='cancelled'),None)
    if not b: raise ValueError('Active token not found.')
    b.update(status='cancelled',slot=None); log(s,token+' · released')
    for w in s['bookings']:
        if w['status']=='waiting' and allocate(s,w): log(s,w['token']+' · promoted to '+w['slot'])
    return b

def seed():
    s=fresh()
    for t in SLOTS[:2]:
        for _ in range(3): reserve(s,t,False)
        reserve(s,t,True)
    s['events']=[]; log(s,'Fictional winter morning loaded')
    return s

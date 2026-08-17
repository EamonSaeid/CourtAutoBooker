import requests
import json
import pickle
import os
import seleniumwire
import time
from datetime import date, timedelta, datetime
from dotenv import load_dotenv

load_dotenv()

location_to_court_dict={
    'Indoor Tennis Court 1': 'Court 1',
    'Indoor Tennis Court 2': 'Court 2',
    'Indoor Tennis Court 3': 'Court 3',
    'Indoor Tennis Court 4': 'Court 4',
    'Studio Tennis Court 1B':'Court 1',
    'Studio Tennis Court 1A':'Court 1',
    'Indoor Court 1': 'Court 1',
    'Indoor Court 2': 'Court 2',
    'Indoor Court 3': 'Court 3',
    'Indoor Court 4': 'Court 4',
    'Studio STUDIO FAR TENNIS COURT 6':'Court 6'
 }


tennis_class_courts=[ 'Indoor Court 1',
 'Indoor Court 2',
 'Indoor Court 3',
 'Indoor Tennis Court 1',
 'Indoor Tennis Court 2',
 'Indoor Tennis Court 3',
 'Indoor Tennis Court 4',
 'Studio STUDIO FAR TENNIS COURT 6',
 'Studio Tennis Court 1B']


court_ids = {
    1364: 'Court 1',
    10733: 'Court 2',
    10735: 'Court 3',
    10736: 'Court 4'
}

def parse_to_datetime(input_date: str, input_time:str):
    date_time_string=f"{input_date} {input_time}"
    return  datetime.strptime(date_time_string,"%Y-%m-%d %H:%M")
    

def send_telegram_message(message):
    bot_token=os.environ["TELEGRAM_BOT_TOKEN"]
    chat_id=os.environ["TELEGRAM_CHAT_ID"]
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message
    }
    response = requests.post(url, data=payload)
    if response.status_code == 200:
        print("Message sent successfully")
    else:
        print("Failed to send message:", response.text)


CLUB_ID=os.environ["CLUB_ID"]

r=requests.get(f"https://mobile-app-back.davidlloyd.co.uk/clubs/{CLUB_ID}/sessions/timetable")
courts_already_booked=[]
for i in r.json()['sessionsDetails']: 
    if  i['locations'][0] in tennis_class_courts and i['status']!="cancelled":
        for location in i['locations']:
            class_start_time=parse_to_datetime(input_date=i['date'],input_time=i['startTime']) 
            class_end_time=class_start_time + timedelta(minutes=i["duration"])
            courts_already_booked.append({
                'Court': location_to_court_dict.get(location,''),
                'startTime':class_start_time,
                'endTime':class_end_time
            })

username=os.environ["DL_USERNAME"]
password=os.environ["DL_PASSWORD"]
login_url="https://mobile-app-back.davidlloyd.co.uk/web-login"

headers={'content-length': '60',
'sec-ch-ua-platform': '"macOS"',
'x-app-version': 'dev',
'user-agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
'accept': 'application/json, text/javascript, */*; q=0.01',
'sec-ch-ua': '"Google Chrome";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
'content-type': 'application/json',
'sec-ch-ua-mobile': '?0',
'origin': 'https://www.davidlloyd.co.uk',
'sec-fetch-site': 'same-site',
'sec-fetch-mode': 'cors',
'sec-fetch-dest': 'empty',
'referer': 'https://www.davidlloyd.co.uk/',
'accept-encoding': 'gzip, deflate, br, zstd',
'accept-language': 'en-GB,en-US;q=0.9,en;q=0.8',
'priority': 'u=1, i'}

login_data={
    "username": username,
    "password": password
}
login_body=json.dumps(login_data)

response=requests.request('POST', url=login_url, headers=headers, data=login_body)
print(response.status_code)  # don't print the body, the auth token is in there
auth_token=response.json()['token']


with open(f"base_requests/courts.pkl", "rb") as f:
    courts_request=pickle.load(f)
    headers = dict(courts_request.headers)
    headers["x-auth-token"] = auth_token
    courts_request.headers = headers

available_slots=[]
for i in range(1,9):
    
    search_urls=[]
    url = courts_request.url.split("/")
    search_date_string=(date.today()+timedelta(days=i)).isoformat()
    url[6]=search_date_string
    search_urls.append("/".join(url))
    url[7]="1"+url[7]
    search_urls.append("/".join(url))
    print(f"Getting page results for {search_date_string}")
    
    
    
    
    for url in search_urls:
        resp = requests.request(method='GET', url=url, headers=dict(courts_request.headers), params=courts_request.params)
        if resp.status_code==200:
            slots=resp.json().get('slots',[])
            day_slots=[
                {
                    "Court":court_ids[i['courtId']],
                    'startTime':parse_to_datetime(input_date=search_date_string,input_time=i['startTime']),
                    'endTime':parse_to_datetime(input_date=search_date_string,input_time=i['startTime'])+timedelta(minutes=i['duration']),
                    'duration':i['duration']

                } 
                for i in slots if i['courtId'] in court_ids.keys()
            ]
            available_slots.extend(day_slots)
        else:
            print(resp.status_code)
            print(resp.json())
            break
        time.sleep(5)

def datetime_ranges_overlap(a_start, a_end, b_start, b_end):
    """Debug version with logging"""
    overlap = a_start < b_end and a_end > b_start
    

    
    return overlap


courts_available_to_book = []

for available_slot in available_slots:
    slot_start = available_slot['startTime']
    slot_end   = available_slot['endTime']
    slot_court = available_slot['Court']
    
    is_blocked = False
    
    for booked in courts_already_booked:
        if slot_court == booked['Court']:
            booked_start = booked['startTime']
            booked_end   = booked['endTime']
            
            if datetime_ranges_overlap(slot_start, slot_end, booked_start, booked_end):
                is_blocked = True
                break  # early exit — no need to check more bookings
    
    if not is_blocked:
        courts_available_to_book.append(available_slot)




peak_slots = []

for s in courts_available_to_book:
    start_dt = s['startTime']           # datetime
    start_time = start_dt.time()        # extract just the time part
    mins = start_time.hour * 60 + start_time.minute
    
    # Get day of week from the datetime
    day_name = start_dt.strftime('%A')  # 'Monday', 'Saturday', etc.
    is_weekend = day_name in ['Saturday', 'Sunday']
    
    if not is_weekend:
        # Mon–Fri: 18:00 (1080) to 22:00 (1320)
        if 1080 <= mins < 1320:
            peak_slots.append(s)
    else:
        # Sat–Sun: 08:00 (480) to 12:00 (720)
        if 480 <= mins < 720:
            peak_slots.append(s)

# 3. Find 90-min and 120-min combinations
found_combos = {}

for a in peak_slots:
    for b in peak_slots:
        if a['startTime'].date() != b['startTime'].date():
            continue
        
        a_mins = a['startTime'].hour * 60 + a['startTime'].minute
        b_mins = b['startTime'].hour * 60 + b['startTime'].minute
        diff_mins = b_mins - a_mins
        
        # 90-min combo: second starts 30 min after first
        if diff_mins == 30:
            # Sort courts by start time so the earliest gets the lower number
            slots_sorted = sorted([a, b], key=lambda x: x['startTime'])
            court_times = [
                f"{slots_sorted[0]['Court']} at {slots_sorted[0]['startTime'].strftime('%H')}",
                f"{slots_sorted[1]['Court']} at {slots_sorted[1]['startTime'].strftime('%H')}"
            ]
            courts_str = ", ".join(court_times)
            
            key = f"{a['startTime'].strftime('%Y-%m-%d')}_{a['startTime'].strftime('%H:%M')}_90"
            found_combos[key] = (
                f"🎾 90m Slot: {a['startTime'].strftime('%A')} "
                f"{a['startTime'].day}{'th' if 11<=a['startTime'].day<=13 else {1:'st',2:'nd',3:'rd'}.get(a['startTime'].day%10,'th')} "
                f"@ {a['startTime'].strftime('%H:%M')} "
                # f"({courts_str})"
            )
        
        # 120-min combo: second starts 60 min after first
        if diff_mins == 60:
            slots_sorted = sorted([a, b], key=lambda x: x['startTime'])
            court_times = [
                f"{slots_sorted[0]['Court']} at {slots_sorted[0]['startTime'].strftime('%H')}",
                f"{slots_sorted[1]['Court']} at {slots_sorted[1]['startTime'].strftime('%H')}"
            ]
            courts_str = ", ".join(court_times)
            
            key = f"{a['startTime'].strftime('%Y-%m-%d')}_{a['startTime'].strftime('%H:%M')}_120"
            found_combos[key] = (
                f"🎾 120m Slot: {a['startTime'].strftime('%A')} "
                f"{a['startTime'].day}{'th' if 11<=a['startTime'].day<=13 else {1:'st',2:'nd',3:'rd'}.get(a['startTime'].day%10,'th')} "
                f"@ {a['startTime'].strftime('%H:%M')} "
                # f"({courts_str})"
            )

# 4. Print sorted results
message=''
for msg in sorted(found_combos.values()):
    message+=msg+"\n"

if message=='':
    message='No courts found'



send_telegram_message(message)

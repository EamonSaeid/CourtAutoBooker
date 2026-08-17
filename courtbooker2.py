import requests
import json
import logging
import pickle
import os

import copy
import gzip
import io
import sys
from court_booking_funcs import *

from datetime import datetime, timedelta
import time
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(
    filename="app.log",
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s",
)

print(datetime.now())

test_mode=False
# test_mode=True


today = datetime.now()
days_ahead = 9
future_date = today + timedelta(days=days_ahead)
formatted_date = future_date.strftime("%Y-%m-%d")
# court_times = ["19:00","20:00"]

court_preferences = {
    "Monday": {"times": ["20:00","21:00 "], "mode": "2 hr slot"},
    "Tuesday": {"times": ["19:00"], "mode": "1 hr slot"},
    "Wednesday": {"times": ["19:00", "20:00"], "mode": "2 hr slot"},
    "Thursday": {"times": ["18:30", "19:30"], "mode": "2 hr slot"},
    "Friday": {"times": ["20:00","21:00"], "mode": "2 hr slot"},
    # "Friday": {"times": ["08:00","09:00"], "mode": "1 hr slot"},
    "Saturday": {"times": ["08:00", "9:00"], "mode": "2 hr slot"},
    # "Saturday": {"times": ["07:00", "08:00"], "mode": "1 hr slot"},
    "Sunday": {"times": ["08:00", "09:00"], "mode": "2 hr slot"},
}



day_of_week = future_date.strftime("%A")  # Get the day of the week

# Get preferences for that day
preferences_for_day = court_preferences.get(day_of_week, {"times": [], "mode": "N/A"})
court_times=preferences_for_day['times']
mode=preferences_for_day['mode']
print(f"We are going to search for courts at {formatted_date} at {court_times}")

# Both members' encoded contact ids come out of the captured requests - see capture_requests.py
# Player 2 books first, so that player 1 (me) gets whatever is left over
players = {
    os.environ["PLAYER_2_NAME"]: os.environ["PLAYER_2_CONTACT_ID"],
    os.environ["PLAYER_1_NAME"]: os.environ["PLAYER_1_CONTACT_ID"],
}

# Set courts and priorities
court_ids = {
    "court1": 1364,
    "court2": 10733,
    "court3": 10735,
    "court4": 10736,
    "court5": 10731,
    "court6": 10738,
}

court_mapping = {
    1364: "Court 1",
    10733: "Court 2",
    10735: "Court 3",
    10736: "Court 4",
    10731: "Court 5",
    10738: "Court 6",
}


# Priority order: 3, 4, 5, 2, 6, 1
court_priority = [
    court_ids["court3"],
    court_ids["court4"],
    court_ids["court5"],
    # court_ids["court2"],
    # court_ids["court6"],
    # court_ids["court1"],
]

if test_mode==False:
    wait_until_time(7, 58, 0)

login_request = login(os.environ["DL_USERNAME"], os.environ["DL_PASSWORD"])
auth_token = login_request.json()["token"]

request_files = {
    "courts": "courts.pkl",
    "hold_court_req": "hold_court_req.pkl",
    "initial_confirm_req": "initial_confirm_req.pkl",
    "secondary_confirm_req": "secondary_confirm_req.pkl",
}


# Load each request object from its pickle file and update auth token
for req_name, file_name in request_files.items():
    with open(f"base_requests/{file_name}", "rb") as f:

        request_files[req_name] = pickle.load(f)

        # Update the authorization token in the headers
        if request_files[req_name].headers:
            headers = dict(request_files[req_name].headers)
            headers["x-auth-token"] = auth_token
            request_files[req_name].headers = headers
        else:
            print(f"Warning: No headers found in {req_name}")

courts = request_files["courts"]
hold_court_req = request_files["hold_court_req"]
initial_confirm_req = request_files["initial_confirm_req"]
secondary_confirm_req = request_files["secondary_confirm_req"]

if test_mode==False:
    wait_until_time(8, 0, 1)

time.sleep(1)


logging.info("")
searches=0
while searches<3:
    available_courts = getAvailableCourts(
        courts, date=formatted_date, court_times=court_times, court_priority=court_priority
    )
    if available_courts:
        print("The following courts are available:")
        print(available_courts)
        break
    time.sleep(1)
    searches+=1


successful_bookings = {}
no_go_courts = []
MAX_RETRIES = 3  # Maximum retries for transient errors
delay_502 = 3  # Delay between retries in seconds for 502 errors

for player_name, encoded_id in players.items():
    
    available = re_prioritize_courts(available_courts, successful_bookings, court_times, court_priority, mode)
    booking_successful=False
    
    for court in available:

        if booking_successful==True:
            break

        if court in no_go_courts:
            print(
                f"Skipping {court_mapping[court['courtId']]} for {player_name} at {court['startTime']}"
            )
            continue
        print(
            f"Attempting to hold {court_mapping[court['courtId']]} for {player_name} at {court['startTime']}"
        )
        
        attempt = 0
        while attempt < MAX_RETRIES:
            attempt += 1
            try:
                hold_court_resp_raw = holdCourt(
                        hold_court_req,
                        contact_id=encoded_id,
                        court=court,
                        booking_date=formatted_date,
                        start_time=court["startTime"],
                    )
                if hold_court_resp_raw.status_code == 200:
                    
                    hold_court_resp = json.loads(hold_court_resp_raw.content)
                    print(
                        f"{player_name}: You are currently holding court: {court_mapping[hold_court_resp['details']['courtId']]} for {hold_court_resp['date']} at {hold_court_resp['startTime']}"
                    )
                    booking_ref = hold_court_resp["encodedBookingReference"]
                    successful_bookings[player_name] = {
                        "court": court,
                        "booking_ref": booking_ref,
                        "encoded_id": encoded_id,
                    }
                    no_go_courts.append(court)
                    booking_successful=True
                    break
                
                elif hold_court_resp_raw.status_code in {502,503,504}:
                    print(
                        f"Retryable error: {court['courtId']} for {player_name} at {court['startTime']} - error code {hold_court_resp_raw.status_code} \n {hold_court_resp_raw.text}"
                    )
                    time.sleep(attempt*delay_502)

                else:
                    print(
                        f"Non-Retryable error: {court['courtId']} for {player_name} at {court['startTime']} error code {hold_court_resp_raw.status_code} - {hold_court_resp_raw.text}"
                    )
                    no_go_courts.append(court)
                    break
            except Exception as e:
                print()
time.sleep(10)

for player, booking_details in successful_bookings.items():
    print(f"Confirming booking for {player}")
    initial_confirm_resp = initialConfirm(
        initial_confirm_req,
        booking_details["booking_ref"],
        booking_details["encoded_id"],
    )
    time.sleep(3)

    print(initial_confirm_resp)
    secondary_confirm_resp = secondaryConfirm(
        secondary_confirm_req,
        booking_details["booking_ref"],
        booking_details["encoded_id"],
    )
    print(secondary_confirm_resp)
    time.sleep(3)


if successful_bookings:
    msg=f"Courts booked for next {future_date.strftime("%A") + ":  " +future_date.strftime("%m-%d")} \n \n "
    for key,val in successful_bookings.items():
        msg+=f"\n{court_mapping[val['court']['courtId']]} booked for {key} at {val['court']['startTime']}"
else:
    msg=":( Sorry, seems I couldn't get you a court today."

send_telegram_message(msg)

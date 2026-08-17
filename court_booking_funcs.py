import requests
import json
import logging
import pickle
import time
import copy
import gzip
import io
import os
import pickle

from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()


def login(username, password):

    login_url = "https://mobile-app-back.davidlloyd.co.uk/web-login"

    headers = {
        "content-length": "60",
        "sec-ch-ua-platform": '"macOS"',
        "x-app-version": "dev",
        "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36",
        "accept": "application/json, text/javascript, */*; q=0.01",
        "sec-ch-ua": '"Google Chrome";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
        "content-type": "application/json",
        "sec-ch-ua-mobile": "?0",
        "origin": "https://www.davidlloyd.co.uk",
        "sec-fetch-site": "same-site",
        "sec-fetch-mode": "cors",
        "sec-fetch-dest": "empty",
        "referer": "https://www.davidlloyd.co.uk/",
        "accept-encoding": "gzip, deflate, br, zstd",
        "accept-language": "en-GB,en-US;q=0.9,en;q=0.8",
        "priority": "u=1, i",
    }

    login_data = {"username": username, "password": password}
    login_body = json.dumps(login_data)

    response = requests.request("POST", url=login_url, headers=headers, data=login_body)

    if response.status_code == 200:
        print("login successful")
        return response

    return response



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

def animateSleep(sleep_time, message):
    print(f"Next step: {message} in:")
    for i in range(sleep_time, 1, -1):
        print(i)
        time.sleep(1)

def save_failed_request(request_obj, filename_prefix="failed_request"):
    # Create the base folder
    base_folder = os.path.join(os.getcwd(), "failed_requests")
    os.makedirs(base_folder, exist_ok=True)

    # Create a subfolder for the current date
    date_folder = os.path.join(base_folder, datetime.now().strftime("%Y-%m-%d"))
    os.makedirs(date_folder, exist_ok=True)

    # Save the request object as a pickle file
    file_path = os.path.join(date_folder, f"{filename_prefix}_{datetime.now().strftime('%H%M%S')}.pkl")
    with open(file_path, "wb") as f:
        pickle.dump(request_obj, f)
    
    print(f"Request saved to: {file_path}")

def wait_until_time(hour=8, minute=0, second=0):
    now = datetime.now()
    print(datetime.now())
    target_time = now.replace(hour=hour, minute=minute, second=second, microsecond=0)
    print(f"waiting till {target_time}")
    if now >= target_time:
        target_time += timedelta(days=1)
    wait_seconds = (target_time - now).total_seconds()
    print(f"Waiting until {target_time}. Sleep time: {wait_seconds} seconds")
    time.sleep(wait_seconds)
    print(f"its go time: {time.time()}")


def modifyCourtDate(req, date):
    # Edit the string in the court search URL to only search on required date
    url = req.url
    url = url.split("/")
    url[6] = date
    req.url = "/".join(url)
    return req


def prioritizeCourts(available_courts, court_priority, court_times):
    print("Inside prioritizeCourts")
    print("Available courts:", available_courts)
    print("Court priority:", court_priority)
    print("Court times:", court_times)

    prioritized_courts = []
    temp_available_courts = copy.deepcopy(
        available_courts
    )  # Deep copy to avoid modifying the original list

    for court_time in court_times:
        for court_id in court_priority:

            # Manual loop to match courts instead of list comprehension
            matched_courts = []
            for court in temp_available_courts:

                if court["courtId"] == court_id and court["startTime"] == court_time:
                    matched_courts.append(court)

            print(f"Matched courts: {matched_courts}")

            if matched_courts:
                # Add matched courts to the prioritized_courts list
                prioritized_courts.extend(matched_courts)
                print(prioritized_courts)

                # Remove matched courts from temp_available_courts
                temp_available_courts = [
                    court
                    for court in temp_available_courts
                    if court not in matched_courts
                ]

    print("Prioritized courts:", prioritized_courts)
    return prioritized_courts


def add_time(time, offset):
    """Helper function to add/subtract hours to a time string in 'HH:MM' format."""
    from datetime import datetime, timedelta

    dt = datetime.strptime(time, "%H:%M")
    new_time = (dt + timedelta(hours=offset)).strftime("%H:%M")
    return new_time


def re_prioritize_courts(courts, successful_bookings, court_times, court_priority,mode):
    prioritized_courts = []

    if successful_bookings and mode=="2 hr slot":
        booking = next(iter(successful_bookings.values()))["court"]
        booked_court_id = booking["courtId"]
        booked_time = booking["startTime"]

        # First, prioritize the same court one hour after the booked time
        next_time = add_time(booked_time, 1)
        for court in courts:
            if court["courtId"] == booked_court_id and court["startTime"] == next_time:
                prioritized_courts.append(court)

        # Next, prioritize other courts one hour after the booked time
        for court in courts:
            if court["courtId"] != booked_court_id and court["startTime"] == next_time:
                prioritized_courts.append(court)

        # Finally, prioritize courts one hour before the booked time
        previous_time = add_time(booked_time, -1)
        for court in courts:
            if court["startTime"] == previous_time:
                prioritized_courts.append(court)

    # If there are no successful bookings, use the times in court_times as is
    else:
        for court_time in court_times:
            for court_num in court_priority:
                for court in courts:
                    if (
                        court["startTime"] == court_time
                        and court["courtId"] == court_num
                    ):
                        prioritized_courts.append(court)

    return prioritized_courts


def getAvailableCourts(req, date, court_times, court_priority):
    # Bestpoke requestor for the court search; To ensure the request is made with the modified new date
    modifyCourtDate(req, date)
    url = req.url
    method = req.method

    headers = dict(req.headers)
    params = req.params

    resp = requests.request(method=method, url=url, headers=headers, params=params)
    available_courts = []
    if resp.status_code == 200:
        print("request successful")
        data = resp.json()
        # print(data)
        for slot in data.get("slots", []):
            # print(slot)
            if slot["startTime"] in court_times and slot["duration"] == 60:
                # print(slot)
                available_courts.append(slot)

        print(len(available_courts))

        if len(available_courts) != 0:

            return available_courts
        else:
            print("No courts found on date")
            return
    else:
        save_failed_request(resp, filename_prefix="SearchCourts")
        return


def holdCourt(hold_court_req, contact_id, court, booking_date, start_time):
    url = hold_court_req.url
    method = hold_court_req.method

    headers = dict(hold_court_req.headers)

    request_body = {
        "bookedMemberEncodedContactId": contact_id,
        "courtId": int(court["courtId"]),
        "date": booking_date,
        "startTime": start_time,
        "sportsPackageId": 1,
        "playersEncodedContactIds": [],
    }

    return requests.request(method, url=url, headers=headers, json=request_body)


def modifyBookingRef(req, booking_ref):
    url = req.url
    url = url.split("/")
    url[8] = booking_ref
    req.url = "/".join(url)
    return req


def initialConfirm(req, booking_ref, contact_id):
    modifyBookingRef(req, booking_ref)
    url = req.url
    method = req.method
    headers = dict(req.headers)
    # params=req.params

    body = {
        "bookedMemberEncodedContactId": contact_id,
        "playersEncodedContactIds": [contact_id],
    }

    return requests.request(method, url=url, headers=headers, json=body)


def secondaryConfirm(req, booking_ref, contact_id):
    modifyBookingRef(req, booking_ref)
    url = req.url
    method = req.method
    headers = dict(req.headers)
    body = {"playersEncodedContactIds": [], "courtConfirmationType": "provisional"}

    return requests.request(method, url=url, headers=headers, json=body)

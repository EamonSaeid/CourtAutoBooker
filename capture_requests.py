"""
Step 1 of the project: drive the David Lloyd members app in a seleniumwire-backed
Chrome, make a real booking by hand, then pull the requests the web app fired out
of the driver and pickle them.

Those pickles become the templates that courtbooker2.py replays every morning -
all it has to do is swap in a fresh auth token, the date, the court and the time.

Run this once (and again whenever the site changes) - it books a court and then
cancels it, purely so the booking requests show up in driver.requests.
"""

import os
import time
import pickle

from seleniumwire import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from dotenv import load_dotenv

from court_booking_funcs import animateSleep

load_dotenv()

# Your club's id - it's in the urls the members app calls
CLUB_ID = os.environ["CLUB_ID"]

driver = webdriver.Chrome()

animateSleep(5, "Initialising web page")

# Go to site

driver.get("https://www.davidlloyd.co.uk/members-app/")
animateSleep(10, "Initialising web page: Enter email and password")


# Enter email
email_input = driver.find_element(By.XPATH, "//input[@placeholder='Email address']")
email_input.send_keys(os.environ["DL_USERNAME"])
# Enter password
password_input = driver.find_element(By.XPATH, "//input[@placeholder='Password']")
password_input.send_keys(os.environ["DL_PASSWORD"])
# Login
login_button = driver.find_element(By.XPATH, "//*[@id='login-form']/div[2]/button[1]")
login_button.click()

animateSleep(10, "Logging in")

try:
    number_popup_confirm = driver.find_element(
        By.XPATH, "/html/body/div[1]/div[2]/div/div[17]/div[3]/div/div[2]/button[2]"
    )
    number_popup_confirm.click()
except:
    print("looks like no need to confirm, all good!")


animateSleep(10, "Logging in, letting buttons marinate")
book_court_button = driver.find_element(
    By.XPATH,
    "/html/body/div[1]/div[2]/div/div[17]/div[1]/div[3]/div[2]/div[1]/div[2]/label/div[2]",
)
book_court_button.click()
animateSleep(4, "Selecting court")

date_select_wheel = driver.find_element(
    By.XPATH, '//*[@id="new-dates-carousel-swipe-area"]/div/div[1]'
)
actions = ActionChains(driver)

animateSleep(4, "Scrolling to date")

# The date picker is a swipe carousel, so drag it left a few times to get
# a few days into the future
x_offset = -200
y_offset = 0
for _ in range(3):
    actions.click_and_hold(date_select_wheel).move_by_offset(
        x_offset, y_offset
    ).release().perform()
    print("sleeping 4 seconds")
    time.sleep(4)

time_select_wheel = driver.find_element(
    By.XPATH, '//*[@id="new-hours-carousel-swipe-area"]/div/div[1]'
)

print("sleeping 2 seconds")
time.sleep(2)
actions.click_and_hold(time_select_wheel).move_by_offset(
    -50, y_offset
).release().perform()
print("sleeping 2 seconds")
time.sleep(2)
find_court_button = driver.find_element(
    By.XPATH, "/html/body/div[1]/div[2]/div/div[20]/div/div[4]/div"
)
find_court_button.click()
animateSleep(10, "Selecting courts")

found_court = False
while found_court == False:
    try:
        first_court_in_list = driver.find_element(
            By.XPATH,
            "/html/body/div[1]/div[2]/div/div[20]/div/div[2]/div/div[2]/div/div[2]/ul/li[1]",
        )
        print("Found court to book")
        found_court = True
    except:
        print("No courts at time, lets scroll")
        court_scroll_box = driver.find_element(
            By.XPATH,
            "/html/body/div/div[2]/div/div[20]/div/div[2]/div/div[2]/div/div[2]/div[2]",
        )
        actions.click_and_hold(court_scroll_box).move_by_offset(
            -100, y_offset
        ).release().perform()

animateSleep(5, "Waiting to click the first court in the list")
first_court_in_list.click()
animateSleep(5, "Provisionally booking court")

make_provisional_booking_btn = driver.find_element(
    By.XPATH,
    "/html/body/div[1]/div[2]/div/div[20]/div/div[5]/div/div[2]/div[3]/div/div",
)
make_provisional_booking_btn.click()
animateSleep(10, "Cancelling court")

cancel_booking_btn = driver.find_element(
    By.XPATH,
    "/html/body/div[1]/div[2]/div/div[20]/div/div[5]/div/div[1]/div/div/div[2]/div[1]/span[2]",
)
cancel_booking_btn.click()
print("sleeping 5 seconds")
time.sleep(5)
confirm_cancel_btn = driver.find_element(
    By.XPATH,
    "/html/body/div[1]/div[2]/div/div[20]/div/div[5]/div/div[1]/div/div/div[3]/div/div[2]/div[2]",
)
print("sleeping 5 seconds")
time.sleep(5)
confirm_cancel_btn.click()
print("Waiting 8 seconds, closing the browser")
time.sleep(8)
driver.close()
print("Congrats, script ran successfully")


# Now sift through everything the app fired off and pick out the 4 requests
# that actually matter
booking_reqs = [
    i
    for i in list(driver.requests)
    if i.url.startswith("https://mobile-app-back.davidlloyd.co.uk/")
]

# GET the list of free courts on a date
courts_bookable = [
    req
    for req in booking_reqs
    if req.url.startswith(
        f"https://mobile-app-back.davidlloyd.co.uk/clubs/{CLUB_ID}/court-slots/"
    )
]
courts = next(iter(courts_bookable), None)  # Returns None if the list is empty

# POST to put a 10 minute hold on a court
hold_court_req_search = [
    req
    for req in booking_reqs
    if req.url.startswith(
        f"https://mobile-app-back.davidlloyd.co.uk/clubs/{CLUB_ID}/bookings/court"
    )
]
hold_court_req = next(iter(hold_court_req_search), None)

# PUT the players onto the held booking
initial_confirm_req_search = [
    req
    for req in booking_reqs
    if req.url.startswith(
        f"https://mobile-app-back.davidlloyd.co.uk/clubs/{CLUB_ID}/members/me/bookings"
    )
    and req.method == "PUT"
]
initial_confirm_req = next(iter(initial_confirm_req_search), None)

# POST to actually confirm it
secondary_confirm_req_search = [
    req
    for req in booking_reqs
    if req.url.startswith(
        f"https://mobile-app-back.davidlloyd.co.uk/clubs/{CLUB_ID}/members/me/bookings"
    )
    and req.method == "POST"
]
secondary_confirm_req = next(iter(secondary_confirm_req_search), None)


all_reqs = {
    "courts": courts,
    "hold_court_req": hold_court_req,
    "initial_confirm_req": initial_confirm_req,
    "secondary_confirm_req": secondary_confirm_req,
}

os.makedirs("base_requests", exist_ok=True)
for key, val in all_reqs.items():
    with open(f"base_requests/{key}.pkl", "wb") as f:
        pickle.dump(val, f)
    print(f"saved base_requests/{key}.pkl")

# The pickles have your (now expired) auth token and your encoded contact id
# baked into them - that's why base_requests/ is gitignored.
print("\nYour encoded contact id is in the court-slots url:")
print(courts.url)

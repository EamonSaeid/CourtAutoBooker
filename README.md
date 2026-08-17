# CourtAutoBooker

Peak tennis courts at my gym go instantly. Booking opens at 8am, 9 days ahead.
I reverse-engineered the David Lloyd web app's API, rebuilt the flow in Python,
and left an old laptop to book my courts each morning.

Ran for months until the web app was retired and the API went mobile-only —
hence sharing it.

## Flow

1. Authenticate with member credentials, retrieve token
2. Search available courts
3. Hold a court (15-minute window to confirm)
4. Confirm the booking
5. Submit player names (second confirmation step)
6. Telegram message with what was booked, or what broke

## Stack

Python, `requests`, Telegram Bot API. Scheduled via Task Scheduler on a spare laptop. 
Initially studied the API flow using SeleniumWire to see what was going on under the hood, saved these requests using pickle and loaded in and updated the request objects with my fresh login token.

## Setup

Credentials read from `.env` — see `.env.example`.

# CourtAutoBooker

Peak tennis courts at my gym go instantly. Booking opens at 8am, 9 days ahead.
I reverse-engineered the David Lloyd web app's API, rebuilt the flow in Python,
and left an old laptop to book my courts each morning.

It ran for months until the web app was retired in early 2025 and the API went mobile-only. 
I did pivot the application to just search for courts in evenings, to try and find late cancellations, but this ultimately was also blocked.

## How I worked it out

Studied the API using SeleniumWire to see what the web app was sending,
pickled the captured requests, then replayed them with a fresh login token.

## Flow

1. Authenticate with member credentials, retrieve token
2. Search available courts
3. Hold a court (15-minute window to confirm)
4. Confirm the booking
5. Submit player names (second confirmation step)
6. Telegram message with what was booked, or what broke

Running unattended meant failures had to surface on their own — hence the
Telegram alerting and retries around the hold/confirm sequence.

## Stack

Python, `requests`, Telegram Bot API. Scheduled via Task Scheduler on a spare laptop. 

## Setup

Credentials read from `.env` — see `.env.example`.

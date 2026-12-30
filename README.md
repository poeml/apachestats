# apachestats 2.0 alpha 1

Python 3 and RRDtool. The tag svn-r19 preserves the original GPL sources
(Copyright Novell Inc.). Imported from https://svn.poeml.de/svn/apachestats/trunk/
with revision messages, dates and SVN usernames. The @svn.poeml.de
addresses are synthetic identifiers. New code under GPL v2 or later.
Never deploy the old public Apache configuration.

## Local trial on Debian 13

Install python3 and rrdtool. Use an unprivileged account. Configure mod_status
with ExtendedStatus On, restricted to local access, on the loopback default
virtual host. Check that /server-status?auto returns BusyWorkers, IdleWorkers,
Total Accesses, Uptime and ReqPerSec. From the checkout run

    ./apachestats-log --state ./state --web ./web
    python3 -m http.server 8080 --bind 127.0.0.1 --directory web

Repeat the first command once per minute via crontab with absolute paths.
Use --port to change the Apache port. Keep state outside the web root.
Open http://127.0.0.1:8080/ locally or via SSH forwarding. Reload for new data.
Allow several minutes for initial samples. A failed poll leaves the last
successful export in place. Check its displayed timestamp.

RRD archives keep average and maximum values at 1 min for 30 days,
15 min for 30 days and hourly for 5 years. JSON v1 exports averages for
24h, 30 days and 1 year respectively. Max Ø is the largest visible average.
Null means unavailable. The probe itself contributes to Apache traffic.
This alpha does not read legacy RRDs. Access logs, traffic, memory,
live mode and packaging are pending.

## Tests

    python3 test.py
    python3 test.py --browser

The latter also needs Playwright and its Chromium installation.

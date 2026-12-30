# apachestats 2.0 alpha 2.1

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
Open http://127.0.0.1:8080/ locally or via SSH forwarding. Restrict
access to trusted administrators. JSON includes WSGI process group names.
The dashboard refreshes every minute while visible and unzoomed.
Reset zoom to resume. Failed probes leave the last successful export
in place. A stale snapshot is flagged after 150 seconds.

## Upgrade from alpha 1

Fast-forward the existing checkout. Keep your cron command, state directory
and web directory. If serving a separate copy of index.html, update that
copy too. Reload the page after the next export. No database conversion.
The first new counter sample only establishes a baseline. Missing values
are null. Coarse archives need several samples before data appears.

apache-v2.rrd retains its original 30-day minute and quarter-hour archives
and five-year hourly history (AVERAGE and MAX). Additional status.rrd and
mem-*.rrd files keep 48 hours at one minute, 31 days at 15 minutes and
370 days hourly. Per-group files remain on disk when groups disappear.
One RRD per observed group. The JSON v2 views cover 24h, 30 days and
365 days and regenerate every minute, quarter hour and hour respectively.
current.json contains the latest snapshot. Use columns to interpret rows.
Peaks are maxima of minute samples. Shorter spikes can be missed.
Duration is the change in Total Duration divided by completed accesses.
Longer views average interval means without weighting by request count.
Traffic uses Total kBytes and includes the monitoring request over time.
CPULoad comes directly from Apache. The local probe includes body reads.

Linux process accounting covers visible apache2/httpd processes on this
host, including other instances. RSS double counts shared pages. PSS is
omitted for a group if any observed member lacks readable smaps_rollup.
Process titles can be truncated by mod_wsgi. Matching visible prefixes
are combined. Do not elevate privileges for the collector.

Still pending: access log analysis, high-frequency live mode and packaging.

## Tests

    python3 test.py
    python3 test.py --browser

The latter also needs Playwright and its Chromium installation.

## OBS releases

Pushes to main build and test Debian sources. Configure OBS_USER and
OBS_PASSWORD in this repository's Actions secrets. To publish, run
Actions → OBS packages → Run workflow on main with publish enabled.
The destination is home:poeml/apachestats. Use a newer Debian version
for each release. Update the upstream version for changes outside debian/.
Generate local sources with bash packaging/obs/source.sh from a clean checkout.

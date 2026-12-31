# apachestats

**What was Apache doing when the site slowed down?** apachestats records
[Apache httpd’s mod_status](https://httpd.apache.org/docs/2.4/mod/mod_status.html)
once a minute. Drag across a spike in the request rate to see how worker
availability, response times, traffic and memory changed over the same period.

A systemd timer runs a short-lived Python collector. RRDtool keeps the
history on disk. Apache serves static HTML and JSON, and the browser draws
the graphs. Collection continues with the dashboard closed. Access log analysis is optional. No database server or separate dashboard service is required.

## Reading the graphs during an incident

Start with **requests per second and idle workers**. The busiest minute
isn't always the one in which clients had to wait.

| What you see | What to check next |
| --- | --- |
| Requests/s climb while idle workers remain available and duration stays flat | Apache is handling more work. Compare outgoing bytes/s to see whether response sizes changed too. |
| Requests/s stay flat, duration rises and idle workers approach zero | Check the scoreboard. Are workers reading requests, sending replies or in keep-alive? Check the active MPM and the error log for MaxRequestWorkers warnings before raising limits. |
| A single WSGI group grows while other groups stay flat | Compare its process count and memory across a similar workload and a worker recycle. An increase in total RSS alone does not establish a leak. |
| The local status probe gets slower | Compare system load and busy workers. The probe measures a loopback HTTP request including the response body. Test the public route separately for DNS, TLS and network delays. |

In the **24 h** view, move the pointer over a graph to read all graphs at
the same time. Drag to zoom. **Zoom zurück** returns to the full range and
resumes automatic refresh. An unzoomed, visible tab refreshes once a minute.

## Installation on Debian 13

Packages are built in the [openSUSE Build Service](https://build.opensuse.org/package/show/home:poeml/apachestats).
Use the [Debian 13 repository](https://download.opensuse.org/repositories/home:/poeml/Debian_13/)
if you already trust and have configured `home:poeml` as an APT source.
Otherwise, the [architecture-independent package](https://download.opensuse.org/repositories/home:/poeml/Debian_13/all/)
is also available for individual installation with `apt install ./filename.deb`.

### 1. Install and check the collector

With the APT source configured, run as root on the Apache host:

```sh
apt update
apt install apachestats
systemctl list-timers apachestats.timer
curl -fsS 'http://127.0.0.1/server-status?auto'
```

The package starts the timer automatically. The default probe uses HTTP
on **127.0.0.1:80**. Look for `Total Accesses`, `Uptime`, `BusyWorkers`
and `IdleWorkers`. A login page, redirect or ordinary HTML page usually
means the request reached the wrong virtual host.

If your existing status endpoint works, keep it. If port 80 redirects to
HTTPS or serves another application, use the bundled site below for both
the dashboard and the probe.

### 2. Enable the local dashboard

The optional site binds to **127.0.0.1:8080**. Check that the port is
free first. Enable `mod_status` with `ExtendedStatus On` and review any
existing status handlers to ensure they are restricted to trusted clients.

```sh
ss -ltn 'sport = :8080'
a2enmod status
a2ensite apachestats
apache2ctl configtest && systemctl reload apache2
curl -fsS 'http://127.0.0.1:8080/server-status?auto'
```

To collect from this site, set `PORT=8080` in
`/etc/apachestats/apachestats.conf`. The next run reads the new value.
This setting changes the probe destination only. The listener is configured
in `/etc/apache2/sites-available/apachestats.conf`.

### 3. Connect from your workstation

```sh
ssh -N -L 127.0.0.1:18080:127.0.0.1:8080 admin@webserver
```

Replace `admin@webserver` with your SSH destination. Open
[http://127.0.0.1:18080/](http://127.0.0.1:18080/) while the tunnel is open.
Keep the dashboard private. It exposes operational details including process
group names. Local users on the server can also reach the loopback listener.

## Optional access log analysis

### One compact log for all virtual hosts (Debian)

If you don't want to grant access to existing logs, the package ships
an optional Apache configuration. Enable it as root:

```sh
a2enconf apachestats-log
apache2ctl configtest && systemctl reload apache2
```

This is separate from the dashboard site. Apache 2.4.19+ with
`mod_log_config` and `mod_logio` is required. The packaged collector
detects the enabled configuration at its next run. No logs.json entry
is required. Allow one poll to establish a cursor, generate traffic,
then check the source selector after the following minute.

The extra log records one line per completed request, including requests
to virtual hosts with their own CustomLog. It contains the configured
server name (%v), Unix start second, method, final status, bytes in and
out, and duration in microseconds. It omits client addresses, request
targets, user agents, referrers and cookies. Server names and timing can
still be sensitive. The status probe and dashboard traffic are included.

The package creates /var/log/apachestats/access.log as root:apachestats
with mode 0640. The collector reads it once per minute. Install logrotate
and procps for the supplied daily rotation policy (two old files, delayed
compression and an Apache reload after rotation). Check free space on
high-volume sites before enabling this additional write per request.

Select **GlobalLog · alle** for the total or a specific host for its
breakdown. The first 32 distinct names seen since initialization get
individual histories. Later names still contribute to the total. Virtual
hosts sharing a ServerName are grouped together. Existing logs.json
sources remain independent: never add their rates to the global rate.
Back up global.json with the RRDs. To disable new logging:

```sh
a2disconf apachestats-log
apache2ctl configtest && systemctl reload apache2
```

### Existing access logs

Enable one file first. For example, if a virtual host already uses the
following format, no Apache change is necessary:

```apache
LogFormat "%h %l %u %t \"%r\" %>s %b \"%{Referer}i\" \"%{User-Agent}i\" %I %O %D" combinedio_duration
```

Create `/etc/apachestats/logs.json` as root. The collector reads it on each
run. Use absolute paths to regular files or stable symlinks.

```json
{
  "files.example.org": {
    "path": "/var/log/apache2/files-access.log",
    "format": "combinedio_duration"
  }
}
```

Check access from the service account, including execute permission on
parent directories. Configure the log producer or rotation policy to keep
new files readable under the same policy. Prefer a dedicated log group or
a narrowly scoped ACL. Do not make logs world-readable. The packaged
service has ProtectHome enabled.

```sh
sudo -u apachestats test -r /var/log/apache2/files-access.log && echo readable
journalctl -u apachestats.service -n 20
```

The first poll starts at EOF. Generate some traffic and wait for the next
complete minute. Select the source above the graphs. Only the access log
panels change with the selection. Server-wide charts remain visible.

| Format | Fields after the quoted user agent |
| --- | --- |
| `combined` | None |
| `combinedio` | Received and sent bytes (`%I %O`, requires mod_logio) |
| `combinedio_duration` | Bytes and duration in microseconds (`%I %O %D`) |

The parser accepts a leading virtual host and an SSL protocol/cipher pair
before the quoted request. A label represents **one file**. A shared file
combines all its hosts. Use a new label when changing the file or format.
Up to 32 sources are supported. Labels are visible in the dashboard.

- Counts, traffic and errors are rates over the time between reads. The
  DAV series counts PROPFIND, PROPPATCH, MKCOL, MOVE, COPY, LOCK and UNLOCK.
- The one-second peak counts requests with the same standard Apache
  timestamp within a batch. This is a minute-by-minute estimate. Long
  requests may finish in different batches despite sharing a start second.
- Latency is calculated from completed log entries. Percentiles use merged
  histograms. A p95 of ≤ 125 ms means at least 95% fell within that bound.
  Values beyond the last bucket (32 s) have no numeric upper bound.
- Access RRDs retain 25 hours of minute samples, 31 days at 15 minutes
  and 370 days hourly. The collector records offsets and aggregates only.
  It never copies request paths, client addresses or user agents to JSON.
- Partial lines wait for the next poll. The collector checks the previous
  symlink target and a renamed .1 file on rotation. Multiple rotations
  between polls, delayed writes to closed generations, compression and
  copytruncate can cause gaps. Avoid copytruncate when possible.
- Remove a source from the configuration to stop reading it. Its state
  stays on disk. Old exports may retain aggregates until regenerated.

### Daily cronolog files

For a daily log tree, add an absolute `template` to an entry. Use the
collector host's local calendar and the same timezone as cronolog.
Only the numeric substitutions `%Y`, `%m` and `%d` are supported.

```json
{
  "files.example.org": {
    "path": "/var/log/apache2/files.example.org/access.log",
    "template": "/var/log/apache2/files.example.org/%Y/%m/files.example.org-%Y%m%d-access.log",
    "format": "combinedio_duration"
  }
}
```

With a template, the dated file is authoritative. The collector checks
the current symlink and reports a mismatch or a broken link in the
dashboard. It still reads the dated file. Before the first request of
the day, a missing daily file is normal. If the file never appears,
check cronolog and its permissions. A stale writer that continues to use
an older file can still cause missing data.

On first activation an existing daily file starts at EOF. Adding the
template to an existing source preserves the cursor if the previous
target matches its poll date or the day before. Keep the same source
label, path and format. The collector checks yesterday for late writes,
and scans up to 14 previous calendar days after downtime. It can read a
previous day's `.bz2` archive when the plain file has disappeared. Archive
offsets refer to uncompressed bytes. Compressed input is streamed, but
decompression may take time. A corrupt archive can block that source
until repaired. Check the service journal on errors.

Recovered requests count towards the next batch. Historical minute
samples are not reconstructed. Missing days can represent either a
quiet site or a gap. Check traversal rights on all parent directories
and read access to dated files, including after a year change.
Default symlink-only behaviour is unchanged when `template` is absent.

## Is collection working?

```sh
systemctl status apachestats.timer
journalctl -u apachestats.service -n 20 --no-pager
curl -fsS http://127.0.0.1:8080/current.json | python3 -m json.tool
```

- **Service inactive between runs** is expected. The timer should be active.
  A successful run ends with `Deactivated successfully`.
- **Empty graphs at first** are normal. Rates need two counter readings.
  Start with the 24-hour view. Longer intervals take time to fill.
- **Old data still visible** can mean the probe failed. Check the snapshot
  timestamp and journal. The dashboard flags snapshots older than 150 seconds.
- **Missing PSS** means the collector could not read every process in that
  group. Keep it unprivileged. RSS counts shared pages more than once.

## What the numbers mean

- **Requests/s** compares completed requests between samples with Apache’s
  average since startup. On a quiet host, the probe itself contributes about
  one request per minute and can account for the only busy worker.
- **Request duration** uses the change in `Total Duration` divided by the
  change in `Total Accesses`. For example, 600 requests and 12,000 ms of
  additional duration give a 20 ms mean. A few very slow requests can hide
  in that mean. Use access logs with `%D` for individual durations, percentiles
  or a breakdown by virtual host. apachestats currently reports server-wide
  counters even when the probe runs on a dedicated virtual host.
- **Worker counts** are snapshots. RRDtool can interpolate between sample
  times, so archived counts may be fractional. A peak between polls can go
  undetected. In the longer views, the peak lines preserve the largest
  archived minute values for request rate and busy workers.
- **Process memory** covers all visible Linux `apache2` and `httpd`
  processes on the host, including other instances. The total already
  includes the WSGI groups. Truncated process titles can merge groups with
  the same visible prefix.

## History on disk

| Dashboard range | Resolution | Export updated |
| --- | --- | --- |
| 24 hours | 1 minute | Every minute |
| 30 days | 15 minutes | Every quarter hour |
| 1 year | 1 hour | Every hour |

Zooming enlarges the selected export. Use the 24-hour view for minute
detail. Longer views average interval means without weighting them by
request count.

Back up **`/var/lib/apachestats/state/`** to preserve the history.
The JSON files under `/var/lib/apachestats/web/` can be regenerated.
Each RRD has a fixed size. New process groups create additional files.

| Archive | Minute data | 15-minute data | Hourly data |
| --- | --- | --- | --- |
| `apache-v2.rrd` — requests, workers, local probe | 30 days | 30 days | 5 years |
| `status.rrd` and `mem-*.rrd` — additional metrics | 48 hours | 31 days | 370 days |

To investigate a spike from several days ago at minute resolution, query
the archive directly as root. The first column contains Unix timestamps.

```sh
rrdtool fetch /var/lib/apachestats/state/apache-v2.rrd AVERAGE \
    --resolution 60 --start end-7d --end now
```

## Project history

Peter Poeml developed apachestats while working on the openSUSE download
infrastructure and [MirrorBrain](https://mirrorbrain.org/). A redirect
server could handle a rush of download requests while the mirrors carried
most of the bytes. Watching Apache’s request rate and worker pool alongside
traffic made that distinction visible.

The [Subversion history](https://svn.poeml.de/svn/apachestats/trunk/)
begins on 24 March 2007. The original Python scripts sampled Apache every
minute and generated server-side graphs every three minutes. The
[svn-r19 tag](https://github.com/poeml/apachestats/tree/svn-r19) preserves
the original implementation. Version 2 keeps the one-minute sampling
interval and RRDtool archives, moves graph rendering into the browser and
adds synchronized zoom and Linux process-group statistics.

The original code is copyright Novell Inc. and licensed under the GPL.
The new implementation is licensed under GPL version 2 or later.

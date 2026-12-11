# Wellness Community Platform: System Design

**Draft v1, 9 December 2026.** The product name is not final, so this document says "the platform."

**Two decisions since, both on 10 December.** Talk lives only in Community: program and session pages carry no comments, so the first release in section 10 now needs a small Community in place of comments on lessons. And nothing can be downloaded: worksheets and books are read in a reader built into the app. [`architecture/08-no-downloads-and-the-reader.md`](architecture/08-no-downloads-and-the-reader.md) covers the second.

This is a design for the wellness and mental health community platform: video programs, daily check-ins, community spaces and live sessions. It covers the architecture, how load balancing and scaling work, which framework to use and how it handles a request, the security design, the ways the system is likely to fail, and the harder problems around the code.

Version numbers, cloud service behavior and legal points were checked on the date above against the sources in section 12. Traffic figures are assumptions to design against, not forecasts.

## Contents

1. [The design on one page](#1-the-design-on-one-page)
2. [What the system has to do](#2-what-the-system-has-to-do)
3. [Architecture](#3-architecture)
4. [Load balancing](#4-load-balancing)
5. [Scaling](#5-scaling)
6. [Framework](#6-framework)
7. [Security design](#7-security-design)
8. [How it will break](#8-how-it-will-break)
9. [Challenges](#9-challenges)
10. [Build order](#10-build-order)
11. [Open decisions](#11-open-decisions)
12. [Sources](#12-sources)

## 1. The design on one page

Build one Django application, package it as containers, and run it on AWS behind a content delivery network and a load balancer. PostgreSQL holds the data. Redis handles caching and realtime fan-out. A queue feeds background workers. A managed video service handles everything about video.

| Decision | Choice | Main reason |
|---|---|---|
| Application shape | One codebase split into modules (a "modular monolith") | A small team can run one deployable well. GitHub and Shopify each run their core product as a single Rails application |
| Framework | Django with Django REST Framework | The strongest built-in security among the stacks you already know |
| Compute | Containers on Amazon ECS with Fargate, spread over two or three Availability Zones | No servers to patch, and capacity grows by adding identical copies |
| Front door | Amazon CloudFront and AWS WAF in front of an Application Load Balancer | Caching and attack filtering happen before traffic reaches your code |
| Database | PostgreSQL on Amazon RDS (Multi-AZ), reached through RDS Proxy | One relational source of truth, with automatic failover |
| Cache and realtime | Amazon ElastiCache (Redis-compatible) | Cached reads, rate limits and WebSocket fan-out |
| Background work | Celery workers reading from Amazon SQS | Notifications, moderation checks and email run outside the request |
| Video | A managed video service such as Mux or Cloudflare Stream | Encoding and delivery are a specialty, and video never passes through your servers |
| Sign-in | Amazon Cognito with passkeys and multi-factor sign-in | Passwords never touch your servers |
| Clients | React on the web, Flutter on mobile | Your existing skills |

Three risks matter more than any infrastructure choice:

1. **A bug that shows one member another member's private check-ins.** No framework prevents this kind of mistake, and for this product it is the most damaging one. See section 7.
2. **The database.** Application servers are easy to multiply. The database is one shared system, and load problems will show up there first. See section 5.
3. **Community safety.** Moderating posts and responding to members in distress takes trained people, and that capacity grows far more slowly than server capacity. See sections 7 and 9.

## 2. What the system has to do

### Features

- Programs made of short video lessons, with progress tracking
- A daily check-in for mood and stress, and an optional private journal
- Community spaces: open spaces by topic, and small cohort groups that start a program together
- Live sessions with chat
- Push and email notifications
- A free tier and paid subscriptions
- Later: publishing tools for vetted instructors

### Targets

These are proposed targets, so the design has something concrete to meet.

| Quality | Target |
|---|---|
| Availability | 99.9% each month, which allows about 43 minutes of downtime |
| Speed | 95% of API reads answered within 300 ms |
| Data loss if the database must be restored | No more than 5 minutes of writes |
| Time to restore service after losing the database | Under 1 hour |
| Privacy | Check-in and journal content readable only by the member who wrote it |

## 3. Architecture

```
+------------------------------------------------------------------+
| CLIENTS        React web app              Flutter mobile app     |
+------------------------------------------------------------------+
        |  pages, API calls, WebSockets           |  video
        v                                         v
+----------------------------------------+  +----------------------+
| EDGE                                   |  | VIDEO SERVICE        |
| Route 53 -> CloudFront + AWS WAF       |  | upload, encode,      |
| TLS, caching, attack filtering         |  | store, deliver       |
+----------------------------------------+  +----------------------+
        |  /api/* and /ws/*         |  everything else
        v                           v
+-----------------------------+  +---------------------------------+
| APPLICATION LOAD BALANCER   |  | S3 BUCKET                       |
| private, in 2-3 zones       |  | built React app, static files   |
+-----------------------------+  +---------------------------------+
        |
        v
+------------------------------------------------------------------+
| APPLICATION   containers on ECS Fargate, private, in 2-3 zones   |
|                                                                  |
|   API service         Realtime service      Worker service       |
|   Django + DRF        Django Channels       Celery               |
|   handles /api/*      handles /ws/*         reads the job queue  |
|   N tasks             M tasks               K tasks              |
+------------------------------------------------------------------+
        |
        v
+------------------------------------------------------------------+
| DATA          private, no public address                         |
|                                                                  |
|   RDS Proxy -> PostgreSQL (Multi-AZ)    source of truth          |
|   ElastiCache (Redis-compatible)        cache, limits, fan-out   |
|   SQS                                   job queue                |
|   S3 (private bucket)                   member uploads           |
+------------------------------------------------------------------+
```

**Terms.** A *task* is one running copy of a container. A *zone* (Availability Zone) is a separate group of data centers inside one AWS region. *Fargate* means AWS runs the containers, so there are no servers for you to manage. *DRF* is Django REST Framework.

**Not drawn:** Amazon Cognito for sign-in, the email and push services that workers call, and monitoring. The diagram shows the full design. Section 10 gives the order to build it in, and the realtime service comes last.

### Four paths through the system

**Reading: a member opens the home screen**

1. The browser loads the React app from CloudFront, which serves it from its cache. None of your servers is involved.
2. The app calls `GET /api/home`. CloudFront passes the request through the WAF rules and on to the load balancer, which picks an API task.
3. Django verifies the access token and builds the response: the member's current program from PostgreSQL, the list of spaces from the Redis cache.
4. The JSON reply returns the same way, within the 300 ms target.

**Watching: a member plays a lesson**

1. The app asks the API for the lesson. Django checks the subscription and returns a playback address that expires after a short time.
2. The player streams the video directly from the video service's delivery network, at a quality that adapts to the connection.
3. About every 30 seconds the app reports progress to the API in one small request.

Video is the heaviest traffic in the product, and none of it touches the load balancer, the application or the database.

**Writing: a member posts in a space**

1. `POST /api/spaces/42/posts` reaches an API task. Django validates the input and confirms that the member belongs to space 42.
2. The post is saved in PostgreSQL. Once the save commits, a moderation job is put on the queue.
3. The API replies at once, and the author sees the post.
4. A worker runs the automated checks. If the post passes, the worker marks it visible and publishes an event through Redis, and the realtime service pushes it to members who have that space open.
5. If the checks flag the post, it goes to the human review queue instead (section 7.6).

**Live: a member joins a live session**

1. The video comes from a live streaming service, again directly to the player.
2. Chat runs over a WebSocket: CloudFront, then the load balancer, then a realtime task that holds the connection open.
3. Each chat message is checked, saved, and passed through Redis to every realtime task, which forwards it to its own connected members.

## 4. Load balancing

Traffic is spread at three levels: around the world by CloudFront, across application tasks by the Application Load Balancer, and across database connections by RDS Proxy.

### 4.1 CloudFront: the global layer

A member's device looks up the domain in Route 53 and connects to the nearest CloudFront location. CloudFront does four jobs there:

- Ends the encrypted (TLS) connection close to the member, which shortens every round trip
- Serves the React app and other static files from its cache
- Runs AWS WAF rules that block common attack patterns and rate-limit abusive clients
- Forwards API and WebSocket requests to the load balancer

Configure the load balancer as a CloudFront "VPC origin." It then sits in private subnets and accepts traffic only from your CloudFront distribution, so nobody can skip the WAF by calling the load balancer directly. The AWS page for this feature lists gRPC as unsupported and does not mention WebSockets, so test WebSocket traffic through it before building the realtime service on it. The older method is a public load balancer that forwards only requests carrying a secret header that CloudFront adds.

### 4.2 The Application Load Balancer

The load balancer receives each request and chooses one healthy task to handle it.

| Mechanism | How it works | What to set |
|---|---|---|
| Routing rules | A listener reads each request's path and forwards it to a target group | `/api/*` to the API tasks, `/ws/*` to the realtime tasks |
| Target groups | ECS registers every new task with its target group and removes tasks that stop | Nothing. This is automatic |
| Choosing a task | Round robin is the default. "Least outstanding requests" picks the task with the fewest requests in progress | Least outstanding requests for the API, because a feed query costs far more than saving a check-in |
| Health checks | The balancer calls a health address on each task at a fixed interval (30 seconds by default) and stops routing to tasks that fail | A shallow `/healthz` endpoint, described below |
| Zones | Each balancer node spreads requests across tasks in every zone | Always on. Keep at least one task in each zone |
| Stickiness | None for the API. Tasks hold no member state, so any task can serve any request | Leave off. A WebSocket is the exception: it stays on the task that accepted it |
| Draining | A task being removed gets no new requests, and requests in progress may finish. The default wait is 300 seconds | About 30 seconds for the API, longer for realtime |
| Idle timeout | A connection with no data for 60 seconds is closed | Have WebSocket clients send a small ping every 30 seconds |

**Health checks need care.** Three rules:

1. Keep `/healthz` shallow. It should confirm only that the process can answer a request. If it also tests the database, a 30-second database hiccup fails the check on every task at once. ECS then starts replacing all of them, and a short hiccup can become an outage of several minutes.
2. Answer `/healthz` in a small piece of middleware that runs before Django's host and HTTPS checks. The balancer's health checks arrive over plain HTTP with an IP address in the Host header, and Django would otherwise reject them.
3. Add a deeper `/readyz` endpoint that does test the database, cache and queue. Use it for dashboards and for verifying a deployment, never for the balancer.

**Deployments use the same machinery.** In a rolling update, ECS starts tasks running the new version, waits for them to pass health checks, then drains and stops the old ones. Turn on the ECS deployment circuit breaker so that a release whose tasks never become healthy is rolled back automatically. For a few minutes both versions serve traffic, which is why database changes have to work with old and new code at once (section 8).

### 4.3 RDS Proxy: the database layer

PostgreSQL starts a separate process for every connection, so connections are costly and limited. RDS Proxy sits between the application and the database, keeps a small pool of real database connections, and lends one to an application connection for the length of a transaction. Many application connections share few database connections. During a database failover the proxy also keeps application connections open while it switches to the new primary.

### 4.4 What load balancing cannot do

A load balancer divides work among tasks. It does not reduce the work. If one query is slow, every task is slow, and adding tasks only opens more database connections. That problem is solved in the database and the cache, which is the subject of the next section.

## 5. Scaling

### 5.1 Five rules

1. **Tasks keep no member state.** Sessions, uploads and caches live in shared services, so any task can be added or removed at any time.
2. **Static files and video are served from the edge.** The heaviest bytes never reach the application.
3. **Cache what many members read.** The program catalog, the list of spaces and the first page of each space change rarely and are read constantly.
4. **Queue what can wait.** Emails, push notifications, moderation checks and counters run in workers, so a request returns in milliseconds.
5. **Protect the database first.** It is the one component that cannot simply be copied.

### 5.2 Sizing: a worked example

Assumptions, to be replaced with measurements as soon as there is real traffic:

- 20% of monthly members use the platform on a given day
- An active member causes 40 API requests a day
- The busiest hour runs at 5 times the daily average
- One API task has 2 vCPUs and 5 worker processes. An average request takes 100 ms, so a task can serve 50 requests a second at full stretch. Plan for half of that, 25 a second, to leave headroom

| Monthly members | Active per day | Requests per day | Average per second | Peak per second | Tasks needed at peak | Tasks to run |
|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 2,000 | 80,000 | 0.9 | 5 | 1 | 2 |
| 100,000 | 20,000 | 800,000 | 9.3 | 46 | 2 | 3 |
| 1,000,000 | 200,000 | 8,000,000 | 93 | 463 | 19 | 20 |

"Tasks to run" adds one spare and never drops below two, so losing a task or a zone does not cause an outage.

What the numbers show:

- **Application servers are the cheap part.** Under these assumptions, a million monthly members need about 20 small containers.
- **Database connections grow with tasks.** Twenty tasks with 5 workers each hold 100 connections, before counting the worker and realtime services. PostgreSQL's connection limit depends on the instance's memory, so pooling (section 4.3) matters early.
- **Bursts are the real test.** Suppose a push notification brings 10% of 200,000 daily members into the app within two minutes, and opening the app makes 10 requests. That is about 1,700 requests a second, more than three times the normal peak. Twenty tasks serve 1,000 a second at full stretch, so without preparation the app stalls. Section 8 lists the guardrails.

### 5.3 Autoscaling

Each service scales on the signal that best reflects its load.

| Service | Scale on | Reason |
|---|---|---|
| API | Average CPU held near 50%, or requests per task | Follows request volume directly |
| Workers | Jobs waiting in the queue per worker | A growing backlog means jobs arrive faster than they finish |
| Realtime | Open connections per task | Connections consume memory even when idle |

How to configure it:

- Use ECS target tracking: choose a metric and a target value, and ECS adds or removes tasks to hold it. It adds tasks quickly and removes them slowly.
- Run at a 50% target because a new task needs time to download its image, start and pass health checks. The spare half absorbs load during that gap.
- Set the minimum to two tasks per service, in different zones.
- Set the maximum from the database connection budget, so autoscaling can never open more connections than the database accepts.
- Before a known event, such as a live session or a scheduled notification, use scheduled scaling to add tasks 15 minutes ahead.

### 5.4 The database ladder

Take these steps in order. Each is cheaper and safer than the one after it.

1. **Fix queries.** Add indexes, remove repeated per-row queries, and set a statement timeout so one bad query cannot hold a worker for minutes.
2. **Pool connections.** RDS Proxy does this in front of the database. Django also has its own PostgreSQL connection pool since version 5.1, which avoids opening a new connection on every request.
3. **Use a larger instance.** Simple, and effective for a long time.
4. **Cache hot reads in Redis.**
5. **Add read replicas** for read-heavy endpoints such as feeds and search. Replicas lag slightly, so send a member's reads to the primary for a few seconds after that member writes.
6. **Move side workloads off the primary.** Search goes to a search service, and reporting goes to a replica or a data warehouse.
7. **Partition the largest tables by time:** posts, notifications, events.
8. **Split the data by domain, or shard it.** This is years away and should stay there as long as possible.

### 5.5 The community feed

The feed is the busiest read path in a community product, so its design decides much of the load.

- **A feed belongs to a space.** There is no platform-wide follower graph, so a post is written once and never copied into thousands of personal timelines.
- **Pages are fetched by position, not by offset.** Each request asks for the 20 posts older than the last one seen. With an index on space, time and id, page 500 costs the same as page 1:

  ```sql
  SELECT id, author_id, body, created_at
  FROM community_post
  WHERE space_id = 42
    AND status = 'visible'
    AND (created_at, id) < ('2026-12-09 18:00:00+00', 981234)
  ORDER BY created_at DESC, id DESC
  LIMIT 20;
  ```

- **The first page of each space is cached for a few seconds.** In a busy space, thousands of readers share one query.
- **Counts are stored, not counted.** Comment and reaction totals live on the post row and are updated by workers.
- **Feeds have an end.** That is a product decision about doomscrolling, and it also caps the load one session can create.

### 5.6 Growth stages

| | Launch (up to about 10,000 monthly members) | Growth (about 100,000) | Large (about 1,000,000) |
|---|---|---|---|
| API tasks | 2 | 3 to 4 | About 20, autoscaled |
| Database | One small Multi-AZ instance | Larger instance, RDS Proxy, one read replica | Large primary, several replicas, partitioned tables |
| Cache | One small node | A primary with a replica | Separate clusters for cache and for realtime |
| Realtime | Not built. The app checks for new posts every 30 to 60 seconds | Realtime service for live sessions | Autoscaled on connections |
| Search | PostgreSQL full-text search | PostgreSQL full-text search | A dedicated search service |
| Regions | One | One, with backups copied to a second | One active, one warm standby |
| Main work | Shipping features | Monitoring, load tests, query tuning | On-call rotation, cost control |

## 6. Framework

### 6.1 Recommendation

Use **Django**, with **Django REST Framework** for the API.

No framework is the single most secure one. Django, Ruby on Rails, Spring and ASP.NET Core all ship defenses against the same core attacks. Among mature frameworks like these, the safest choice is the one the team knows best, because most real security failures come from mistakes in a team's own code and settings. You already work in Python and Django.

The other reasons:

- **Security is built in and on by default** (section 6.2).
- **It includes what this product needs:** a database layer with migrations, a user and permission model, input validation, and an admin site that can serve as the moderation console in the first week.
- **It is proven far beyond this scale** (section 6.5).
- **It has long-term-support releases** that receive security fixes for about three years.
- **The surrounding tools are mature:** Django REST Framework for APIs, Channels for WebSockets, Celery for background jobs.

**Which version.** On 9 December 2026 the current release is Django 6.1. The next long-term-support release, 6.2, is due in April 2027. Start on 6.1, move to 6.2 when it ships, and stay on long-term-support releases from then on. Django 6.0 added built-in Content Security Policy support and a standard interface for background tasks. That interface defines and queues jobs but includes no worker to run them, which is why this design still uses Celery.

### 6.2 What Django secures, and what it leaves to you

| Attack or risk | What Django does | What remains your job |
|---|---|---|
| SQL injection | The database layer sends values separately from the SQL text | Avoid hand-written SQL. Where it is unavoidable, pass values as parameters |
| Cross-site scripting | Templates escape HTML automatically. Content Security Policy support is built in since 6.0 | React escapes output on the web client. Never insert member content as raw HTML. Set a strict policy |
| Cross-site request forgery | Middleware requires a secret token on state-changing requests that use cookies | Keep it enabled wherever cookies carry the session |
| Clickjacking | Middleware sends a header that forbids framing the site | Set it to deny |
| Password theft | Passwords are stored as salted, deliberately slow hashes | Better still, hold no passwords at all (section 7.4) |
| Forged Host headers | Requests for unknown hostnames are rejected | List the exact hostnames |
| Insecure transport | Settings for HTTPS redirect, strict transport security and secure cookies | Turn them on in production and run `manage.py check --deploy` |
| Broken access control | Building blocks only: authentication, permissions, object lookups | Everything. Each endpoint must confirm that this member may see this record |
| Abuse and flooding | Request throttling in Django REST Framework | Set limits per endpoint, and add WAF rate limits |
| Unsafe uploads | Validation hooks | Send uploads straight to a private storage bucket, limit size and type, re-encode images |
| Vulnerable dependencies | Nothing | Pin versions and scan them in the build pipeline |

The OWASP Top 10 for 2025 ranks broken access control first, security misconfiguration second and software supply chain failures third. Injection, the category where framework defaults help most, is fifth. The framework is the smaller part of security. Your access rules, settings and dependencies are the larger part.

### 6.3 How a request moves through Django

Take `POST /api/spaces/42/posts` as the example.

1. **Application server.** The load balancer hands the request to a task. Gunicorn, the Python application server, gives it to a free worker process.
2. **Middleware.** A fixed chain runs on every request: security headers, session handling, request-forgery protection, authentication.
3. **Routing.** Django matches the path to a view, the function that handles this endpoint.
4. **Who and whether.** Django REST Framework verifies the access token (who is this), runs the permission classes (may this member post at all) and applies throttles (is this member posting too fast).
5. **Validation.** A serializer checks every input field against a declared type and length and rejects anything unexpected.
6. **Access to the record.** The view loads space 42 through a query that is already restricted to spaces this member belongs to. A member who is not in the space gets "not found."
7. **The write.** The post is saved through the database layer inside a transaction. When the transaction commits, a moderation job is put on the queue.
8. **Response.** A serializer builds the reply from an explicit list of fields, middleware adds security headers, and the reply returns through the load balancer.

Steps 4 to 6 are where security is decided. Set the project default to "signed-in members only," so a new endpoint is closed until someone deliberately opens it.

### 6.4 Modules

One codebase, divided into modules that each own their data.

| Module | Owns | Note |
|---|---|---|
| `accounts` | Member profile linked to the sign-in identity, roles, consent records | |
| `programs` | Programs, lessons, progress | |
| `checkins` | Mood and stress logs, journal entries | Most sensitive. Encrypted, owner-only (section 7.3) |
| `community` | Spaces, memberships, posts, comments, reactions | |
| `moderation` | Reports, review queue, actions, audit log | Staff only |
| `live` | Sessions, schedules, chat history | |
| `notifications` | Preferences, device tokens, send log | |
| `billing` | Plans, and subscription status received from the payment provider | No card data stored |

One rule keeps this healthy: a module reads another module's data by calling that module's functions, never by querying its tables. If a module ever needs to become a separate service, the boundary already exists.

### 6.5 Who runs on Django

- **Instagram.** Its engineering team described it in 2016 as the world's largest deployment of Django, and reported that year serving more than 500 million monthly members on a Django web tier. A July 2026 survey of engineering blogs and code repositories lists it as still running on Django.
- **Sites named by the Django project itself:** Disqus, Mozilla, National Geographic, Pinterest, the Knight Foundation, the MacArthur Foundation, the Open Knowledge Foundation and OpenStack.
- **Sentry,** the error-monitoring service, whose application code is public and built on Django.
- **Nextdoor,** the neighborhood social network, reported as a Python and Django monolith with a React front end.
- **Also listed in the July 2026 survey:** Bitbucket Cloud, Eventbrite, Robinhood and Zapier.

The framework will not be the limit for this platform.

### 6.6 Alternatives

| Framework | Language | Security defaults | Known for running | Fit here |
|---|---|---|---|---|
| Django | Python | Strong and built in | Instagram, Sentry | Best fit: you know it |
| Ruby on Rails | Ruby | Strong and built in | GitHub, Shopify | Equal in quality, and a new language for you |
| Spring Boot with Spring Security | Java or Kotlin | Strong, with more to configure | Netflix | Heavy for a very small team |
| ASP.NET Core | C# | Strong and built in | Stack Overflow | Good, and a new ecosystem for you |
| Laravel | PHP | Strong and built in | | Good, and a new language for you |
| FastAPI | Python | Few. You assemble sign-in, sessions, admin and request-forgery protection yourself | | Better as a small side service |
| Express or NestJS | TypeScript | Few by default. Security comes from added libraries | | Flexible, with more to get wrong |

**Where FastAPI fits.** You know FastAPI, and it is excellent for small services with many simultaneous connections. It could run the realtime service or a later recommendation service. As the core of this product it would mean assembling by hand the security pieces Django ships, and each hand-assembled piece is a place for a mistake.

## 7. Security design

### 7.1 What needs protecting

| Asset | What could go wrong | Main defenses |
|---|---|---|
| Check-ins and journals | An access bug exposes them to another member. A staff member browses them. A database copy leaks | Owner-only queries, field encryption, no default staff access, audit log |
| Member accounts | Stolen or guessed passwords, phishing | Passkeys, multi-factor sign-in, rate limits |
| The community | Spam, harassment, coordinated raids, predatory contact | Moderation pipeline, limits on new accounts, reporting and blocking |
| Availability | Traffic floods and bots | CloudFront, WAF, a private load balancer, autoscaling limits |
| Payments | Card theft | Card details go only to the payment provider's hosted checkout |
| Cloud account and secrets | Leaked keys, a vulnerable library, an open storage bucket | Narrow permissions, a secrets manager, scanning, reviewed infrastructure code |

### 7.2 Controls by layer

**Edge.** CloudFront and AWS WAF, using the AWS managed rule groups plus rate limits on sign-in, sign-up and posting. TLS everywhere. The load balancer accepts traffic only from CloudFront.

**Network.** The load balancer, tasks and data stores all sit in private subnets. Security groups form a chain: load balancer to tasks, tasks to RDS Proxy, proxy to database. The database has no public address.

**Application.** Default-deny permissions. Record-level access checks through restricted queries. Serializers with explicit field lists. Throttles. A Content Security Policy. Uploads go to a private bucket through short-lived signed addresses. The application never fetches an address supplied by a member from inside the private network.

**Data.** Encryption at rest with AWS KMS on the database, cache, queue and buckets. TLS on every internal connection, including the one to the database. Automated backups with point-in-time recovery, and a restore that is practiced. Logs carry record IDs, never content.

**Staff access.** Single sign-on with multi-factor authentication. The admin site lives on a separate hostname restricted to staff. Moderators see reported content only. Every staff view of member content is written to an audit log.

**Build pipeline.** Pinned dependencies with automated vulnerability scanning. Static analysis for Python security mistakes. Container image scanning. Infrastructure defined in code and reviewed like code. No secrets in the repository.

**Detection and response.** Cloud audit logging and threat detection switched on. Alerts for sign-in anomalies and error spikes. A written incident plan that includes who must be notified and when.

### 7.3 Check-ins and journals

This is the data whose exposure would end the product, so it gets its own design.

- **One door.** All access goes through a single data-access class that requires the signed-in member and adds "owned by this member" to every query. A developer cannot forget the filter, because there is no way to query without it.
- **Encrypted fields.** Journal text is encrypted in the application before it is saved, with a key per member that is itself protected by AWS KMS. The database, its replicas and its backups hold only ciphertext. The cost is that the server cannot search journal text, which is acceptable.
- **Numbers stay usable.** Mood and stress scores are stored as numbers so a member can see their own trends. Any analysis across members uses data with identities removed.
- **No third parties.** No advertising or analytics code runs on screens that show this data, and the data is never shared or sold.
- **Real deletion.** Deleting an account deletes this data, and backups expire on a fixed schedule.
- **A test for every endpoint.** An automated test signs in as member B and requests member A's records. It must get "not found." The build fails if any endpoint lacks this test.

### 7.4 Sign-in

Use Amazon Cognito as the identity service.

- Members sign in on a Cognito-hosted page with a passkey, or with a password plus a second factor. Passwords never reach your servers.
- Web and mobile both use the OAuth 2.0 authorization code flow with PKCE, the standard flow for apps that cannot keep a secret.
- The API receives a short-lived access token on each request and verifies its signature, issuer, expiry and intended application.
- Django keeps its own member record linked to the Cognito identifier. Roles and permissions live in Django.
- On the web, keep tokens out of browser storage that scripts can read. Have the API complete the sign-in exchange and set the long-lived refresh token in a cookie marked HttpOnly, Secure and SameSite.

The alternative is to keep sign-in inside Django with the django-allauth package. That is one system instead of two, but password storage, reset flows and second factors become yours to secure. See section 11.

### 7.5 Production settings

```python
# settings/production.py (security-relevant lines only)
from django.utils.csp import CSP        # built in since Django 6.0

DEBUG = False
ALLOWED_HOSTS = ["api.example.com"]

# The load balancer ends TLS and tells Django the original scheme.
# Safe only because tasks are reachable solely through the load balancer.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000          # one year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

# Requires django.middleware.csp.ContentSecurityPolicyMiddleware in MIDDLEWARE.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "frame-ancestors": ["'none'"],
}

REST_FRAMEWORK = {
    # Closed by default: every endpoint requires a signed-in member.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {"user": "120/min", "anon": "20/min"},
}
```

Run `python manage.py check --deploy` in the build pipeline. It reports production security settings that are missing.

### 7.6 Community safety

A mental health community will attract people at difficult moments, and some people who want to exploit them. The safety system matters as much as the security system.

- **Every post is checked.** Automated checks run first: rate limits, blocked terms and a moderation classifier. A post that passes is published. A post that is flagged waits for a human.
- **New accounts start restricted.** Their posts are held for review, they can post less often, and they cannot include links, until they have a record of good behavior.
- **Members can report and block** any post and any member in two taps.
- **No private messages at launch.** Direct messages are where harassment and predatory contact concentrate, and they are the hardest surface to moderate.
- **Crisis language gets a response, not a penalty.** When a post or check-in suggests a member may be in danger, the app immediately shows that member crisis resources, and the post goes to the front of the human review queue. In the United States the resource is the 988 Suicide and Crisis Lifeline: call or text 988, or chat at 988lifeline.org. For members elsewhere, show the service for their country.
- **Say what the platform is.** It is peer support and education. It is not therapy and not an emergency service, and the app should say so where members will see it.
- **Moderators are trained, limited and audited.** They see reported content only, every action is logged, and members can appeal.
- **Decide the minimum age before launch.** Allowing members under 18 changes the safety design and the legal duties. Allowing children under 13 brings United States children's privacy law into play.

### 7.7 Privacy law

This is background, not legal advice. Have a privacy lawyer review the product before launch.

- **HIPAA,** the United States health privacy law, generally does not cover a consumer wellness app. It applies to healthcare providers, insurers and companies working on their behalf.
- **The FTC Health Breach Notification Rule does apply** to health apps outside HIPAA. After a breach of identifiable health information, the company must notify the affected people and the Federal Trade Commission, and in some cases the media. The rule counts an unauthorized disclosure as a breach, as well as a security break-in.
- **Washington State's My Health My Data Act** protects consumer health data that HIPAA does not. It requires opt-in consent, separate from general terms of use, before such data is collected or shared, and individuals can sue over violations.
- **In the European Union and the United Kingdom,** data-protection law treats health data as a special category that needs explicit consent.

The practical conclusion is to treat check-ins as health data from the first day: ask for explicit consent, publish a plain privacy notice for that data, keep third-party tracking away from it, and delete it on request.

## 8. How it will break

Every system fails somewhere. These are the failures this design should expect, roughly in the order they tend to arrive.

| Failure | What members see | Cause | Guardrail |
|---|---|---|---|
| A release goes wrong | Errors for a few minutes after a deploy | New code meets an old database layout, or a migration locks a large table | Rolling deploys with automatic rollback. Schema changes in two steps: add first, remove in a later release. A lock timeout on migrations |
| Private data reaches the wrong member | A member sees someone else's entry, or nobody notices at all | A new endpoint lacks an ownership check | Section 7.3: one data-access door, a cross-member test on every endpoint, encrypted fields |
| One slow query fills every worker | The whole API slows, then returns gateway errors | A missing index, or one query per row in a list | A statement timeout. Query-count tests. Tracing that shows the slowest queries. Pagination on every list |
| The database runs out of connections | Errors for everyone during a busy period | Each worker holds a connection, and autoscaling multiplies workers | RDS Proxy. A task maximum set from the connection budget |
| A notification stampede | The app hangs right after a push, or as a live session starts | Thousands of members arrive in the same minute, and autoscaling takes minutes | Send notifications in waves. Scale up on a schedule beforehand. Cache the first screen. Add a random delay in the app |
| The cache fails or empties | Sudden slowness everywhere | A cache node is lost, or a popular entry expires and every request rebuilds it at once | Treat the cache as optional. Vary expiry times. Let one request rebuild while others wait. Keep a replica |
| The job queue backs up | Late notifications, slow moderation | A burst of jobs, or a slow outside service | Separate queues by urgency, with moderation first. Autoscale on backlog. Timeouts and retries with increasing delay. Jobs that are safe to run twice |
| A reconnect storm | Live chat drops and struggles to return | After a deploy or a network blip, every client reconnects at once | Clients wait a random, growing interval before retrying. Tasks drain gradually |
| An abuse wave | Spam or harassment floods a space | Growth attracts bad actors | Limits on new accounts, slow mode, a one-click space lockdown, bot rules in the WAF |
| An outside service is down | One feature fails: video, sign-in, email, push or payments | A dependency you do not control | Short timeouts. Fail one feature, not the page. Signed-in members stay signed in. A status page |
| A zone or region fails | Brief slowness, or a full outage | A cloud infrastructure fault | Every tier runs in at least two zones, so a zone failure heals automatically. For a region failure: backups in a second region and a written restore plan |
| Data is lost by mistake | Missing posts or progress | A faulty migration or bulk update | Point-in-time recovery. Soft deletion for member content. A restore drill every quarter |
| Old app versions break | Crashes for members who have not updated | The API changed under a released mobile app | Version the API. Only add fields. A minimum-version check with a clear upgrade prompt |
| The bill spikes | Nothing, until the invoice | Video minutes, data transfer, runaway scaling, verbose logs | Budget alerts. Task maximums. Sampled logs. A cap on video resolution |

### What breaks first at each stage

- **At launch:** release mistakes and access bugs. Traffic is not yet a problem.
- **Around 100,000 monthly members:** slow queries, database connections, notification stampedes and the moderation queue.
- **Around 1,000,000:** realtime fan-out, very busy spaces and cost.

### What to watch

Put these on one dashboard with alerts: 95th-percentile response time, error rate, healthy task count, database connections and CPU, replica lag, age of the oldest queued job, open WebSocket connections, cache hit rate, and age of the oldest item awaiting moderation. Run a load test before each growth stage, and include the notification stampede in it.

## 9. Challenges

These are the hard parts that architecture does not solve.

1. **An empty community has no value.** Programs and lessons must be worth the visit alone. Cohorts that start a program on the same day create community without needing a crowd.
2. **Moderation is a staffing cost that grows with posts.** Budget for it from the start, and design to need less of it: small groups, prompted posts, no private messages.
3. **Members in distress will arrive.** Saying "this is not therapy" is accurate and does not remove the responsibility. The crisis flow needs review by a licensed clinician, and moderators need training and support of their own.
4. **Trust is the product.** Members will share more here than on a general social network, so their expectations are higher than the law's. One leak of check-in data would likely be fatal.
5. **Growth tactics conflict with the mission.** Endless feeds, streak pressure and frequent notifications raise usage numbers and work against members' wellbeing. Measure completed sessions and returning members, not time in the app.
6. **Content is the bottleneck for video,** more than technology. Credible lessons need qualified people, and video delivery is a cost that rises with success.
7. **Mobile adds rules you do not control.** Both app stores require reporting and blocking tools in apps with member-generated content, review health claims closely, and set terms for in-app subscriptions.
8. **One person operates all of this at first.** That is the reason for managed services and one deployable application. Every extra component is something that can wake you at night.
9. **Going international multiplies the work:** languages, crisis services by country, and privacy laws that differ by region. Launching in one country first keeps this contained.

## 10. Build order

| Phase | Build | Leave for later |
|---|---|---|
| 0. Foundations | Repository, infrastructure as code, build pipeline with security checks, staging and production environments, sign-in, health checks, logging and alerts | |
| 1. First release | Programs, video playback, progress, the reader for worksheets and books, encrypted check-ins, one Community space per program with posts reviewed before publishing, the moderation queue in the admin site, subscriptions. One API service and one worker service | Cohorts, realtime, mobile app |
| 2. Community | Spaces beyond one per program, cohorts, notifications, reporting and blocking, limits on new accounts, RDS Proxy, the first load test | Live sessions |
| 3. Live and mobile | Live sessions using a streaming provider and its chat, the Flutter app, and the realtime service if instant updates prove necessary | Instructor tools |
| 4. Scale | Read replicas, a search service, instructor publishing, a standby region | |

Four things to avoid in the first year: microservices, Kubernetes, a custom video pipeline and multiple active regions. Each solves a problem this platform does not have yet and adds failure modes it does not need.

## 11. Open decisions

These choices are yours, and each changes part of the design.

1. **Minimum age.** Adults only is the simplest. Allowing teenagers adds safety and legal work (section 7.6).
2. **Sign-in.** Amazon Cognito, as recommended, or sign-in inside Django with django-allauth (section 7.4).
3. **Video provider.** Mux, Cloudflare Stream, or an AWS-only pipeline built from S3, MediaConvert and CloudFront. Compare current prices for your expected minutes of video stored and watched.
4. **Live sessions.** Whether they belong in the first year at all. Amazon IVS offers two modes: low-latency streaming, with 3 to 5 seconds of delay for audiences in the millions, and real-time streaming, with under 300 ms of delay for up to 25,000 viewers. It also includes a chat service with moderation hooks.
5. **Launch countries.** Launching in the United States only keeps crisis resources and privacy law to one set.
6. **Moderation coverage.** Who reviews flagged posts, and during which hours. This sets how quickly a held post can appear.
7. **Product name.** Still subject to the trademark review discussed separately.

## 12. Sources

Checked on 9 December 2026.

**Django**

- [Supported versions and release schedule](https://www.djangoproject.com/download/)
- [Django 6.0 release notes](https://docs.djangoproject.com/en/6.0/releases/6.0/) (Content Security Policy, background tasks)
- [Django 5.1 release notes](https://docs.djangoproject.com/en/6.1/releases/5.1/) (PostgreSQL connection pool)
- [Security in Django](https://docs.djangoproject.com/en/stable/topics/security/)
- [Django overview](https://www.djangoproject.com/start/overview/) (sites named as using Django)
- [Django Channels documentation](https://channels.readthedocs.io/en/latest/)

**Who uses which framework**

- [Instagram Engineering: Web Service Efficiency at Instagram with Python](https://instagram-engineering.com/web-service-efficiency-at-instagram-with-python-4976d078e366)
- [QCon San Francisco 2016: Instagram's web tier](https://qconsf.com/sf2016/node/24447.html)
- [Websites built with Django, July 2026 survey](https://adminlte.io/blog/websites-built-with-django/)
- [Sentry customer story: Nextdoor](https://sentry.io/customers/nextdoor)
- [InfoQ: GitHub's journey from monolith to microservices](https://www.infoq.com/articles/github-monolith-microservices/)
- [Shopify Engineering: the Shopify monolith](https://shopify.engineering/shopify-monolith)
- [Netflix adopts Spring Boot as its core Java framework](https://hub.packtpub.com/netflix-adopts-spring-boot-as-its-core-java-framework)
- [InfoQ: Stack Overflow moves to .NET Core](https://www.infoq.com/news/2020/04/Stack-Overflow-New-Architecture)

**Security standards**

- [OWASP Top 10:2025, introduction](https://owasp.org/Top10/2025/0x00_2025-Introduction/)

**AWS**

- [Application Load Balancer: target group attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html) (routing algorithms, draining, zones, stickiness)
- [Application Load Balancer: load balancer attributes](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-load-balancer-attributes.html) (idle timeout)
- [Application Load Balancer: health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)
- [Amazon ECS: target tracking scaling](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/target-tracking-create-policy.html)
- [Amazon RDS Proxy](https://aws.amazon.com/rds/proxy/)
- [Amazon CloudFront: VPC origins](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html)
- [Amazon Cognito: passwordless sign-in](https://aws.amazon.com/about-aws/whats-new/2024/11/amazon-cognito-passwordless-authentication-low-friction-secure-logins)
- [Amazon IVS features](https://aws.amazon.com/ivs/features/)

**Video**

- [Cloudflare Stream](https://www.cloudflare.com/products/stream/)

**Safety and privacy**

- [SAMHSA: crisis help and the 988 Lifeline](https://www.samhsa.gov/find-support/in-crisis)
- [FTC: updated Health Breach Notification Rule](https://www.ftc.gov/business-guidance/blog/2024/04/updated-ftc-health-breach-notification-rule-puts-new-provisions-place-protect-users-health-apps)
- [Washington Attorney General: My Health My Data Act](https://atg.wa.gov/protecting-washingtonians-personal-health-data-and-privacy)

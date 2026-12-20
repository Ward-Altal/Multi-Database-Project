# Masar presentation guide

**20 minutes, followed by Q&A.** Each presenter has five slides and five minutes. The times beside each slide show elapsed time from the beginning of the talk. Use the PDF bookmarks to jump to a presenter.

| Presenter | Responsibility | Slides | Time |
| --- | --- | --- | --- |
| Laith | MongoDB | 1–5 | 0:00–5:00 |
| Maram | Redis & Cassandra | 6–10 | 5:00–10:00 |
| Doha | Neo4j | 11–15 | 10:00–15:00 |
| Ward | Integration & Prototype | 16–20 | 15:00–20:00 |

## Before class

1. **Ward** should run **Start Live.cmd** once before presentation day. On the day, start it at least five minutes early. Keep the terminal open. Use the standard live demo for the talk. The optional cluster has a separate launcher.
2. Open [Hisham’s Palace](http://127.0.0.1:8787/#site/s02). Check that **Behind the page** says **4 live databases**. Note the visit total, number of reviews and average rating. The original sample has 110 visits and two site reviews averaging 4.50. Earlier practice bookings can change these figures.
3. Keep the browser ready behind the slides. **Laith** will ask the opening question. **Maram** will explain the counters. **Doha** will show what Sara can discover. **Ward** will answer the question in the live demo.
4. Rehearse the three handoffs. If time runs short, skip the optional browser steps and return to slide 20 by 19:35.

[Open the slides on GitHub](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar.pdf) · [Project and setup instructions](https://github.com/Ward-Altal/Multi-Database-Project)

## Laith · MongoDB · Slides 1–5

### 1. Masar (0:00–0:35)

“Imagine Sara opens Hisham’s Palace twice but takes only one tour. How many visits should the municipality count?” Give the audience a moment. Introduce Masar as a Palestinian heritage tourism platform. Name the four presenters and explain that Ward will test the answer live.

### 2. A day in Jericho (0:35–1:20)

Point to the palace listing. Sara wants a guide, a nearby attraction and a guesthouse. The municipality wants to know which places people visited and how satisfied they were. Explain why opening a page, requesting a booking and completing a tour are three different events.

### 3. MongoDB documents (1:20–2:30)

Start with Sara’s profile. It holds lists of languages and interests. Providers store services and photo metadata. Compare the two booking examples on the slide. A tour needs a guide and site, while a stay needs a guesthouse and checkout date. Both use the same collection and status rules. PostgreSQL could simplify transactions across tables. We chose documents to keep the fields needed for each booking together.

### 4. Booking status (2:30–3:45)

Follow one booking through requested, confirmed and completed. A visitor can also cancel before completion. Point at the filter in the update. “What happens if I double-click Complete?” MongoDB checks the ID and current status in one atomic document update. The first request changes the status. A second request cannot match that confirmed state again. Two separate bookings still have different IDs.

### 5. Review query and indexes (3:45–5:00)

The booking owner can review a completed tour’s site and guide separately. The unique booking and review type index blocks a second review of the same type. A second index orders reviews by kind, target, rating and ID. Explain how `$facet` returns up to four top reviews and a count of all matches. Counting still requires processing the matches, and each new review updates the indexes.

**Hand off to Maram.** “We know what a completed booking means. Maram, what changes when Sara simply refreshes the page?”

## Maram · Redis & Cassandra · Slides 6–10

### 6. Sessions and cached listings (5:00–5:55)

Redis keeps the login active for 30 minutes after the last session activity. A Lua script checks that the session still exists before renewing it. A cache miss sends Python to MongoDB. A hit saves that listing read. The site lasts about five minutes and tours about two. A small random delay spreads out expirations. Longer lifetimes save reads but can keep old prices visible longer.

### 7. Where page views come from (5:55–7:05)

“The views come from successful requests for the site page, including repeat requests. We start with sample visits, but we collect page views as people use Masar.” For site `s02`, `ZINCRBY` adds one to its score in the daily sorted set. `ZUNIONSTORE` adds the available scores for today and the previous six dates. `ZREVRANGE` returns the top five. Repeated views by one person count separately. The Windows demo loses these rankings on restart. Redis gives us sorted sets that Memcached lacks.

### 8. Cassandra partitions (7:05–8:15)

A completed tour creates one event. The site page reads `visits_by_site` using site and month. The dashboard reads `visits_by_month` for each month and groups the results in Python. Never add the totals of both tables together. They store two copies of the same events. Separate partitions make each read predictable but increase storage and writes. A busy month could eventually need smaller date ranges. The scores table groups ratings by review type and target.

### 9. Interpreting the sample (8:15–9:05)

We combined 1,125 simulated 2025 visits, 17 graph visits and three completed tours. The Church of the Nativity leads with 186 visits. Autumn has 346, seven more than spring. The busiest date had 13 visits. Only 1,128 events have known booking dates, so only those contribute to the 12-day average. This is classroom data and cannot establish real tourism demand.

### 10. Three Cassandra nodes (9:05–10:00)

The optional lab runs three replicas on one PC. Two replies form a quorum. During a split, the isolated replica cannot satisfy a quorum request. That illustrates the availability cost in CAP. PACELC also asks what happens in normal operation. Waiting for two replies can add latency compared with reading from one. The lab survived a stopped process, but a laptop failure would take down all three.

**Hand off to Doha.** “We can measure visits now. Doha, how do we help Sara decide where to go next?”

## Doha · Neo4j · Slides 11–15

### 11. The heritage network (10:00–10:55)

Use Jericho as the starting point. A site and a guesthouse both link to a city. A guide covers sites. Visitors have interests and a history of visits. Each person or place is a node and each named relationship is an edge. Embedding lists in separate documents would mean maintaining several copies of the connections. Neo4j lets us follow those connections directly.

### 12. Nearby sites (10:55–12:00)

Point at the site ID in the Cypher query. A uniqueness constraint gives Neo4j an indexed starting point. During setup, the loader compares coordinates and stores one NEAR relationship per pair under 20 km apart. The query can follow it both ways. It returns up to four places, nearest first. Our sample has two matches, 1.4 km and 1.5 km away. These are straight-line distances. For a much larger catalogue we would use a spatial index to narrow the candidate pairs.

### 13. Guide coverage (12:00–12:55)

Read the query from the site back to its guides. Four guides have a COVERS relationship to the palace. Use Omar Haddad as an example. His graph ID is `g03`. A tour document with that guide and site gives us the two-hour duration and price of 75 shekels per guest. Changing the price does not require a new graph relationship.

### 14. Recommendations for Sara (12:55–14:10)

Sara likes archaeology and history. The first part of the query ranks other visitors by the number of distinct interests they share with her and keeps up to 20. The next part follows their VISITED relationships. It excludes the current site and places Sara has seen. Nine distinct people in the sample group visited Sebastia, seven visited Nablus Old City and four visited Hebron Old City. One person can count only once per site. Ask why Tell es-Sultan is missing. It is nearby, but Sara has already visited it.

### 15. Updating the graph (14:10–15:00)

A request creates a BOOKED_TOUR_WITH relationship between the visitor and guide. Confirmation changes its status. Completing the tour adds a VISITED relationship. The booking ID doubles as the event ID, so replaying that completion with MERGE finds the same relationship. A completed stay links Sara to a guesthouse.

**Hand off to Ward.** “The same booking now appears in several databases. Ward, how do we bring their answers together on one page?”

## Ward · Integration & Prototype · Slides 16–20

### 16. Architecture and shared IDs (15:00–15:35)

Follow the diagram from the browser to Python. Only the service talks to all four databases. Hisham’s Palace had the identifiers `1`, `s9` and `s02` in the original datasets. We matched the place and city, then mapped all three to `s02`. A shared ID lets a single request combine the correct records.

### 17. One site request (15:35–16:10)

“GET /api/site/s02 returns one response. Redis supplies cached listings. MongoDB fills any gaps and returns reviews and guesthouses. Neo4j supplies nearby sites and guides. Cassandra provides the visit total and average rating.” Point to the results. The cache can hit while the review count and visit total still change.

### 18. Partial failure (16:10–16:45)

Suppose MongoDB accepts the completion and Cassandra becomes unavailable. The dashboard may temporarily undercount. Startup replays completed tours with the same IDs to repair missed writes. No single transaction covers all four stores. In production, we would save pending events with the booking and have a worker retry failed deliveries.

### 19. Live demo (16:45–19:35)

1. **16:45–17:15** Switch to the palace page. Note the baseline. Expand **Behind the page** and select **Repeat query**. Point to **HIT** and the unchanged visit count.
2. **17:15–17:40** Select **Sign in**, then **Use demo visitor · Sara**. Skip sign-in if Sara is already active. Show a nearby site and a recommendation.
3. **17:40–18:20** Select **Book tour**, keep today’s date and choose **Send request**. In **My bookings**, select **Confirm**, then **Complete**. Explain that the buttons simulate the provider and the end of the visit.
4. **18:20–18:55** Choose **Review site**, give five stars and enter “The mosaic walk helped me understand the palace.” Select **Post review**, then **View site**. The original sample changes from 110 to 111 visits. Three scores of 5, 4 and 5 average 4.67.
5. **18:55–19:35** Open **Analytics** and compare the visit ranking with page views. If time allows, request a one-night stay in Jericho and cancel it. Return to slide 20.

**If the browser stalls**, show the completed booking on slide 19 and explain the expected changes. If you use Rehearsal.cmd, tell the audience it uses temporary in-memory data.

### 20. Repository and questions (19:35–20:00)

Show the clickable GitHub link and README. Close with “Two page loads add two views. Completing one tour adds one visit. The review changes the rating.” Invite questions.

## Questions for the whole team

**Why use four databases for a small project?** A single database would be easier to operate. This course prototype lets us compare flexible documents, expiring keys, partitioned event reads and graph traversals in the same workflow.

**Does a cache miss mean Redis failed?** A miss means the requested value is absent. Python can fetch the listing from MongoDB. An actual Redis outage can interrupt page reads and sessions.

**Can a cancelled booking receive a review?** No. The server checks ownership, completion, the review target, written text and a rating from 1 through 5.

**What stops duplicate visit counts?** MongoDB checks the current status. Neo4j and Cassandra reuse the event ID on replay. Two genuinely different bookings can produce two visits by the same person.

**Why exclude missing lead times?** A zero would imply a same-day booking. Those 17 events have unknown booking dates. We still count the visits.

**Why keep two Cassandra tables?** Each supports a different partition lookup. MongoDB aggregation would work at this sample size, but separate tables let us study how read patterns affect storage as event volume grows.

**What happens to Redis after a Windows demo restart?** The launcher disables persistence for Redis. Sessions and view rankings start over. The first site request begins recording views again. Completed bookings remain in MongoDB.

**What can safely lag?** Recommendations and dashboard figures can briefly lag a booking. A second status change must check the current booking in MongoDB.

**What would production need?** Provider permissions, inventory checks, payment handling, monitoring, reliable retries and replicas on separate hosts. The demo lets a visitor simulate provider actions and does not collect payments.

## Where to find the implementation

- **Laith** can show the booking and review rules in [app.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/app.py) and the indexes and aggregation in [stores.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/stores.py).
- **Maram** can show the page counters in [redis_store.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/redis_store.py) and the partition keys in [wide.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/wide.py).
- **Doha** can show the recommendation query and graph updates in [graph.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/graph.py).
- **Ward** can show the ID mapping in [catalog.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/catalog.py), the site_page function in [app.py](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/app.py) and the [test results](https://github.com/Ward-Altal/Multi-Database-Project/blob/main/Masar/VERIFICATION.md).

# Masar · 20-minute presentation and Q&A

| Presenter | Name | Role | Slides | Time |
|---|---|---|---|---|
| 1 |  |  | 1–5 | 0:00–5:00 |
| 2 |  |  | 6–9 | 5:00–10:00 |
| 3 |  |  | 10–12 | 10:00–15:00 |
| 4 |  |  | 13–16 | 15:00–20:00 |

## Before class

Start the databases at least five minutes early. Choose **Start Live.cmd** or **Start Cluster.cmd** in the repository root. Allow extra time to download dependencies on the first run. Use only one at a time. Wait for the browser to open. Confirm that Behind the page says **4 live databases**. Leave this window open and switch to the PDF. Use Rehearsal.cmd for practice without changing persistent data. The figures below refer to a fresh seed. If the class has already used the live app, announce the current count and predict an increase of one.

## 0:00–5:00 · Slides 1–5

**1.** Ask the room, “If Sara opens the palace page twice and takes one tour, how many visits should the municipality count?” Return to this during the demo.

**2.** Sara wants a guide in Jericho, a second place to visit and an overnight stay. The municipality needs a measure of completed visits. Explain why clicks and visits have different meanings.

**3.** Say what a single relational database would simplify. Then justify each model using one specific question from the table. Acknowledge that the dataset is small enough for a simpler design.

**4.** Follow the request from browser to Python. Hisham’s Palace had the IDs 1, s9 and s02. The team had to reconcile names and cities before combining records. Removing a leading zero would have returned a different place.

**5.** Explain the response in order. A cache hit saves a listing read. MongoDB still supplies reviews, Neo4j still supplies the neighborhood, and Cassandra still supplies visit counts. Hand off with “What stops two clicks from completing the same booking twice?”

## 5:00–10:00 · Slides 6–9

**6.** Walk through requested, confirmed and completed. Point out the cancellation branches. A database update matches the current status as well as the ID. Only one request can change a confirmed booking to completed. Each review belongs to an owner and one target.

**7.** Give the example of Tell es-Sultan, about 1.4 km from the palace in the sample. A guide may cover both sites. For recommendations, the graph finds shared interests and excludes places the current visitor has visited.

**8.** Explain the two Cassandra copies of a completed tour. One partition contains one site in one month, the other contains all sites in that month. The service adds up results across months. A single event ID makes replay safe.

**9.** Separate the 30-minute sliding session from the five-minute site and two-minute tour cache. Explain that the seven-day ranking sums page views. Hand off with “Let’s compare the numbers before and after Sara’s visit.”

## 10:00–15:00 · Slides 10–12 and live browser

**10, about 40 seconds.** Point to s02 in each operation. Explain how MongoDB can return a count and top reviews together. The Redis key holds the listing only.

**11, about 50 seconds.** The Church of the Nativity leads the sample. The autumn peak comes from simulated data. The service excludes 17 missing booking dates from the average. Those records still count as visits.

**12, about 3 minutes 30 seconds.** Switch to the browser.

1. Open Hisham’s Palace. Note 110 visits and two ratings averaging 4.50. Open Behind the page and choose Repeat query. Show HIT. The visit count stays put.
2. Choose Sign in, then Use demo visitor · Sara. Show the nearby sites, provider details and recommendations. If you are already signed in, skip the sign-in step.
3. Select Book tour, leave today selected and send the request. Open My bookings if needed. Choose Confirm, then Complete. These buttons simulate the provider and the passage of time.
4. Select Review site. Give five stars and write “The mosaic walk made the palace layout easy to understand.” Post the review. Mention that Review guide is separate.
5. Choose View site. Confirm that the total increased by one. The mean of 5, 4 and 5 is 4.67. A repeated query leaves the count unchanged.
6. Scroll to Stay in Jericho. Request one night, then cancel the request. Open Analytics and point to the separate page-view ranking. Return to the PDF.

If there is a delay, use the screenshot on slide 12. If you switch to rehearsal, tell the audience that data is now in memory.

## 15:00–20:00 · Slides 13–16

**13.** Suppose Cassandra is unavailable after MongoDB accepts the completion. A retry of the status change must fail, because the status is already completed. Restarting the service replays the stored event with the original ID. For production, describe a durable pending-event queue and retries.

**14.** Compare the MongoDB compound index with the Cassandra partition key. One accelerates a query over documents. The other determines data placement. Each extra index or copy increases write work.

**15.** With three replicas, two replies form a quorum. During a split, only a side that can reach two replicas can complete the request. Even without a split, waiting for two replies can increase latency. Explain how this relates to CAP and PACELC.

**16.** Point to the code and README. Finish by answering the opening question. Two page views, one completed visit. Invite questions.

## Quick answers for all four presenters

- **Can users rate a cancelled stay?** No. The server checks the owner, completed status, target, written text and a rating from 1 through 5. The unique index prevents a second review of the same booking and target.
- **Is a Redis miss a database failure?** No. The loader reads the primary data and caches it. An actual Redis outage can interrupt sessions and page reads in this prototype.
- **How do you avoid duplicate visits?** A guarded MongoDB transition and stable graph and Cassandra event keys protect against duplicate completions and replay. Two separate booking requests still count as two bookings.
- **Is every visit a unique person?** No. The system counts visit events. A repeat visitor can contribute more than one event.
- **Are the stores strongly consistent together?** No. The document update is atomic. The graph and visit tables can lag behind it.
- **Is this ready for real bookings?** It is a course prototype. Provider authorization, capacity checks, payment and robust recovery would be needed for operational use.
- **Why not treat a missing booking date as zero days?** That would count an unknown lead time as a same-day booking and bias the mean.
- **What does the cluster prove?** Three local processes can demonstrate replica coordination. All three share one physical computer.

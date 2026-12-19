// =====================================================================
// Palestine Heritage Tourism Platform - Neo4j (Member 2)
// Graph model: Heritage Network
// Run section by section in Neo4j Browser (or cypher-shell -f)
// =====================================================================
//
// GRAPH MODEL  (نموذج البيانات)
// ---------------------------------------------------------------------
// Nodes:
//   (:Visitor   {id, name, country, language})
//   (:Guide     {id, name, languages, rating})
//   (:Site      {id, name, type, location:point})
//   (:City      {id, name})
//   (:Guesthouse{id, name})
//   (:Interest  {name})
//
// Relationships:
//   (Site)-[:LOCATED_IN]->(City)
//   (Guide)-[:BASED_IN]->(City)
//   (Guesthouse)-[:LOCATED_IN]->(City)
//   (Site)-[:NEAR {distance_km}]->(Site)
//   (Guide)-[:COVERS]->(Site)
//   (Visitor)-[:VISITED {date, rating}]->(Site)
//   (Visitor)-[:BOOKED_TOUR_WITH {date, status}]->(Guide)
//   (Visitor)-[:STAYED_AT {date}]->(Guesthouse)
//   (Visitor)-[:INTERESTED_IN]->(Interest)
//   (Site)-[:TAGGED]->(Interest)
//
// Note: IDs (v1, g1, s1 ...) must match the keys used in the other
// databases (MongoDB / PostgreSQL / Redis) so the app can join results.
// =====================================================================


// ---------------------------------------------------------------------
// 0. CLEAN START (optional - careful, deletes everything)
// ---------------------------------------------------------------------
// MATCH (n) DETACH DELETE n;


// ---------------------------------------------------------------------
// 1. CONSTRAINTS & INDEXES  (الفهارس)
// ---------------------------------------------------------------------
CREATE CONSTRAINT visitor_id IF NOT EXISTS FOR (v:Visitor) REQUIRE v.id IS UNIQUE;
CREATE CONSTRAINT guide_id IF NOT EXISTS FOR (g:Guide) REQUIRE g.id IS UNIQUE;
CREATE CONSTRAINT site_id IF NOT EXISTS FOR (s:Site) REQUIRE s.id IS UNIQUE;
CREATE CONSTRAINT city_id IF NOT EXISTS FOR (c:City) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT guesthouse_id IF NOT EXISTS FOR (h:Guesthouse) REQUIRE h.id IS UNIQUE;
CREATE CONSTRAINT interest_name IF NOT EXISTS FOR (i:Interest) REQUIRE i.name IS UNIQUE;

CREATE INDEX site_name IF NOT EXISTS FOR (s:Site) ON (s.name);
CREATE POINT INDEX site_location IF NOT EXISTS FOR (s:Site) ON (s.location);


// ---------------------------------------------------------------------
// 2. LOAD NODES  (تحميل العقد)
// ---------------------------------------------------------------------

// --- Cities
UNWIND [
  {id:'c1', name:'Bethlehem'},
  {id:'c2', name:'Hebron'},
  {id:'c3', name:'Jericho'},
  {id:'c4', name:'Nablus'}
] AS row
MERGE (c:City {id: row.id})
SET c.name = row.name;

// --- Interests
UNWIND ['Archaeology','Religious','Food','Photography','Hiking','History'] AS name
MERGE (:Interest {name: name});

// --- Sites (latitude/longitude as spatial point)
UNWIND [
  {id:'s1',  name:'Church of the Nativity', type:'Religious',   lat:31.7040, lon:35.2074, city:'c1', tags:['Religious','History']},
  {id:'s2',  name:'Herodion',               type:'Archaeological', lat:31.6656, lon:35.2412, city:'c1', tags:['Archaeology','Hiking','History']},
  {id:'s3',  name:'Solomon\'s Pools',       type:'Historical',  lat:31.6773, lon:35.1830, city:'c1', tags:['History','Photography']},
  {id:'s4',  name:'Battir Terraces',        type:'Cultural Landscape', lat:31.7260, lon:35.1371, city:'c1', tags:['Hiking','Photography']},
  {id:'s5',  name:'Mar Saba Monastery',     type:'Religious',   lat:31.7048, lon:35.3314, city:'c1', tags:['Religious','Photography']},
  {id:'s6',  name:'Hebron Old City',        type:'Historical',  lat:31.5262, lon:35.1107, city:'c2', tags:['History','Food','Photography']},
  {id:'s7',  name:'Ibrahimi Mosque',        type:'Religious',   lat:31.5246, lon:35.1103, city:'c2', tags:['Religious','History']},
  {id:'s8',  name:'Tell es-Sultan',         type:'Archaeological', lat:31.8707, lon:35.4440, city:'c3', tags:['Archaeology','History']},
  {id:'s9',  name:'Hisham\'s Palace',       type:'Archaeological', lat:31.8836, lon:35.4428, city:'c3', tags:['Archaeology','Photography']},
  {id:'s10', name:'Nablus Old City',        type:'Historical',  lat:32.2211, lon:35.2594, city:'c4', tags:['Food','History']},
  {id:'s11', name:'Jacob\'s Well',          type:'Religious',   lat:32.2133, lon:35.2736, city:'c4', tags:['Religious']},
  {id:'s12', name:'Sebastia',               type:'Archaeological', lat:32.2763, lon:35.1938, city:'c4', tags:['Archaeology','Hiking','History']}
] AS row
MERGE (s:Site {id: row.id})
SET s.name = row.name,
    s.type = row.type,
    s.location = point({latitude: row.lat, longitude: row.lon})
WITH s, row
MATCH (c:City {id: row.city})
MERGE (s)-[:LOCATED_IN]->(c)
WITH s, row
UNWIND row.tags AS t
MATCH (i:Interest {name: t})
MERGE (s)-[:TAGGED]->(i);

// --- Guides
UNWIND [
  {id:'g1', name:'Khaled Mansour', languages:['Arabic','English'],            rating:4.8, city:'c1', sites:['s1','s2','s3','s5']},
  {id:'g2', name:'Rana Haddad',    languages:['Arabic','English','French'],    rating:4.6, city:'c1', sites:['s1','s4','s3']},
  {id:'g3', name:'Omar Jaber',     languages:['Arabic','English','German'],    rating:4.7, city:'c2', sites:['s6','s7']},
  {id:'g4', name:'Layla Nasser',   languages:['Arabic','English'],             rating:4.9, city:'c4', sites:['s10','s11','s12']},
  {id:'g5', name:'Yousef Barghouti', languages:['Arabic','English','Spanish'], rating:4.5, city:'c3', sites:['s8','s9']}
] AS row
MERGE (g:Guide {id: row.id})
SET g.name = row.name, g.languages = row.languages, g.rating = row.rating
WITH g, row
MATCH (c:City {id: row.city})
MERGE (g)-[:BASED_IN]->(c)
WITH g, row
UNWIND row.sites AS sid
MATCH (s:Site {id: sid})
MERGE (g)-[:COVERS]->(s);

// --- Guesthouses
UNWIND [
  {id:'h1', name:'Bethlehem Heritage Inn', city:'c1'},
  {id:'h2', name:'Hebron Old Town House',  city:'c2'},
  {id:'h3', name:'Nablus Soap Guesthouse', city:'c4'}
] AS row
MERGE (h:Guesthouse {id: row.id})
SET h.name = row.name
WITH h, row
MATCH (c:City {id: row.city})
MERGE (h)-[:LOCATED_IN]->(c);

// --- Visitors (+ interests)
UNWIND [
  {id:'v1', name:'Sara Ahmed',    country:'Jordan',  language:'Arabic',  interests:['Archaeology','History']},
  {id:'v2', name:'John Miller',   country:'USA',     language:'English', interests:['Religious','Photography']},
  {id:'v3', name:'Marie Dubois',  country:'France',  language:'French',  interests:['Archaeology','Hiking','Photography']},
  {id:'v4', name:'Hans Becker',   country:'Germany', language:'German',  interests:['History','Food']},
  {id:'v5', name:'Lina Khoury',   country:'Palestine', language:'Arabic', interests:['Archaeology','History','Hiking']},
  {id:'v6', name:'Carlos Ruiz',   country:'Spain',   language:'Spanish', interests:['Religious','Food']}
] AS row
MERGE (v:Visitor {id: row.id})
SET v.name = row.name, v.country = row.country, v.language = row.language
WITH v, row
UNWIND row.interests AS iname
MATCH (i:Interest {name: iname})
MERGE (v)-[:INTERESTED_IN]->(i);


// ---------------------------------------------------------------------
// 3. LOAD RELATIONSHIPS  (تحميل العلاقات)
// ---------------------------------------------------------------------

// --- NEAR relationships: computed from coordinates (sites within 20 km)
MATCH (a:Site), (b:Site)
WHERE a.id < b.id AND point.distance(a.location, b.location) < 20000
MERGE (a)-[r:NEAR]->(b)
SET r.distance_km = round(point.distance(a.location, b.location) / 1000.0, 1);

// --- VISITED (visitor -> site, with date & rating)
UNWIND [
  {v:'v1', s:'s2',  date:date('2026-03-12'), rating:5},
  {v:'v1', s:'s1',  date:date('2026-03-12'), rating:4},
  {v:'v1', s:'s8',  date:date('2026-04-02'), rating:5},
  {v:'v2', s:'s1',  date:date('2026-04-05'), rating:5},
  {v:'v2', s:'s5',  date:date('2026-04-06'), rating:4},
  {v:'v2', s:'s11', date:date('2026-04-09'), rating:4},
  {v:'v3', s:'s2',  date:date('2026-05-14'), rating:5},
  {v:'v3', s:'s4',  date:date('2026-05-15'), rating:5},
  {v:'v3', s:'s9',  date:date('2026-05-18'), rating:4},
  {v:'v4', s:'s6',  date:date('2026-06-01'), rating:4},
  {v:'v4', s:'s10', date:date('2026-06-03'), rating:5},
  {v:'v5', s:'s2',  date:date('2026-06-20'), rating:4},
  {v:'v5', s:'s8',  date:date('2026-06-22'), rating:5},
  {v:'v5', s:'s12', date:date('2026-06-25'), rating:5},
  {v:'v6', s:'s1',  date:date('2026-07-10'), rating:5},
  {v:'v6', s:'s7',  date:date('2026-07-12'), rating:4},
  {v:'v6', s:'s10', date:date('2026-07-14'), rating:4}
] AS row
MATCH (v:Visitor {id: row.v}), (s:Site {id: row.s})
MERGE (v)-[r:VISITED]->(s)
SET r.date = row.date, r.rating = row.rating;

// --- BOOKED_TOUR_WITH (visitor -> guide)
UNWIND [
  {v:'v1', g:'g1', date:date('2026-03-12'), status:'completed'},
  {v:'v2', g:'g1', date:date('2026-04-05'), status:'completed'},
  {v:'v3', g:'g2', date:date('2026-05-14'), status:'completed'},
  {v:'v4', g:'g3', date:date('2026-06-01'), status:'completed'},
  {v:'v5', g:'g4', date:date('2026-06-25'), status:'completed'},
  {v:'v6', g:'g4', date:date('2026-07-14'), status:'confirmed'}
] AS row
MATCH (v:Visitor {id: row.v}), (g:Guide {id: row.g})
MERGE (v)-[r:BOOKED_TOUR_WITH]->(g)
SET r.date = row.date, r.status = row.status;

// --- STAYED_AT (visitor -> guesthouse)
UNWIND [
  {v:'v1', h:'h1', date:date('2026-03-11')},
  {v:'v4', h:'h2', date:date('2026-05-31')},
  {v:'v6', h:'h3', date:date('2026-07-13')}
] AS row
MATCH (v:Visitor {id: row.v}), (h:Guesthouse {id: row.h})
MERGE (v)-[r:STAYED_AT]->(h)
SET r.date = row.date;


// =====================================================================
// 4. MAIN QUERIES  (الاستعلامات المطلوبة)
// =====================================================================

// ---------------------------------------------------------------------
// Q1. Nearby sites: "sites near this site"  (المواقع القريبة)
// Parameter: site id.  Direction ignored because NEAR is stored once per pair.
// ---------------------------------------------------------------------
:param siteId => 's1';

MATCH (s:Site {id: $siteId})-[r:NEAR]-(n:Site)
RETURN n.id AS id, n.name AS nearby_site, n.type AS type, r.distance_km AS distance_km
ORDER BY r.distance_km ASC
LIMIT 5;

// Q1 (alternative): live spatial query, no NEAR relationship needed
// MATCH (s:Site {id: $siteId}), (n:Site)
// WHERE n <> s AND point.distance(s.location, n.location) < 15000
// RETURN n.name, round(point.distance(s.location, n.location)/1000.0, 1) AS km
// ORDER BY km;


// ---------------------------------------------------------------------
// Q2. Guides who cover given sites  (المرشدون الذين يغطون مواقع معينة)
// Returns guides covering ALL of the requested sites, best rated first.
// ---------------------------------------------------------------------
:param siteIds => ['s1','s3'];

MATCH (g:Guide)-[:COVERS]->(s:Site)
WHERE s.id IN $siteIds
WITH g, collect(s.name) AS covered
WHERE size(covered) = size($siteIds)
RETURN g.id AS id, g.name AS guide, g.languages AS languages, g.rating AS rating, covered
ORDER BY g.rating DESC;

// Q2 (variant): guides covering ANY of the sites, with how many they cover
// MATCH (g:Guide)-[:COVERS]->(s:Site)
// WHERE s.id IN $siteIds
// RETURN g.name, count(s) AS sites_covered, collect(s.name) AS sites
// ORDER BY sites_covered DESC, g.rating DESC;


// ---------------------------------------------------------------------
// Q3. Similar visitors also visited  (الزوار ذوو الاهتمامات المتشابهة)
// Collaborative filtering: visitors sharing interests with v1,
// then recommend sites those visitors visited that v1 has not.
// ---------------------------------------------------------------------
:param visitorId => 'v1';

MATCH (me:Visitor {id: $visitorId})-[:INTERESTED_IN]->(i:Interest)<-[:INTERESTED_IN]-(other:Visitor)
WHERE other <> me
WITH me, other, count(i) AS shared_interests
ORDER BY shared_interests DESC
LIMIT 5
MATCH (other)-[v:VISITED]->(s:Site)
WHERE NOT (me)-[:VISITED]->(s)
RETURN s.id AS id, s.name AS recommended_site,
       count(DISTINCT other) AS similar_visitors,
       round(avg(v.rating), 1) AS avg_rating
ORDER BY similar_visitors DESC, avg_rating DESC
LIMIT 5;

// Q3 (variant): similarity based on shared VISITED sites
// MATCH (me:Visitor {id: $visitorId})-[:VISITED]->(s:Site)<-[:VISITED]-(other:Visitor)
// WHERE other <> me
// RETURN other.name, count(s) AS common_sites ORDER BY common_sites DESC;


// ---------------------------------------------------------------------
// Q4. Combined view for the site page (used by the integration demo)
// ---------------------------------------------------------------------
MATCH (s:Site {id: $siteId})-[:LOCATED_IN]->(c:City)
OPTIONAL MATCH (s)-[r:NEAR]-(n:Site)
OPTIONAL MATCH (g:Guide)-[:COVERS]->(s)
RETURN s.name AS site, c.name AS city,
       collect(DISTINCT {name: n.name, km: r.distance_km}) AS nearby,
       collect(DISTINCT {name: g.name, rating: g.rating}) AS guides;


// =====================================================================
// 5. CRUD OPERATIONS IN CYPHER
// =====================================================================

// ------------------------------ CREATE -------------------------------
// Create a new visitor with interests
CREATE (v:Visitor {id:'v7', name:'Nour Saleh', country:'Palestine', language:'Arabic'})
WITH v
MATCH (i:Interest) WHERE i.name IN ['Food','History']
CREATE (v)-[:INTERESTED_IN]->(i)
RETURN v;

// Create a new site and link it to a city
MATCH (c:City {id:'c1'})
CREATE (s:Site {id:'s13', name:'Rachel\'s Tomb', type:'Religious',
                location: point({latitude:31.7199, longitude:35.2022})})
CREATE (s)-[:LOCATED_IN]->(c)
RETURN s;

// Create a visit relationship
MATCH (v:Visitor {id:'v7'}), (s:Site {id:'s1'})
CREATE (v)-[:VISITED {date: date('2026-12-01'), rating: 5}]->(s);

// -------------------------------- READ -------------------------------
// Read one node
MATCH (v:Visitor {id:'v7'}) RETURN v;

// Read a visitor's full profile (interests, visits, tours)
MATCH (v:Visitor {id:'v1'})
OPTIONAL MATCH (v)-[:INTERESTED_IN]->(i:Interest)
OPTIONAL MATCH (v)-[vis:VISITED]->(s:Site)
OPTIONAL MATCH (v)-[b:BOOKED_TOUR_WITH]->(g:Guide)
RETURN v.name AS visitor,
       collect(DISTINCT i.name) AS interests,
       collect(DISTINCT {site: s.name, rating: vis.rating}) AS visits,
       collect(DISTINCT {guide: g.name, status: b.status}) AS tours;

// Read all sites in a city
MATCH (s:Site)-[:LOCATED_IN]->(:City {name:'Hebron'})
RETURN s.name, s.type;

// ------------------------------- UPDATE ------------------------------
// Update node properties
MATCH (g:Guide {id:'g2'})
SET g.rating = 4.7, g.languages = g.languages + 'Italian'
RETURN g;

// Update relationship properties (booking status flow)
MATCH (:Visitor {id:'v6'})-[r:BOOKED_TOUR_WITH]->(:Guide {id:'g4'})
SET r.status = 'completed'
RETURN r;

// Add a new guide coverage
MATCH (g:Guide {id:'g1'}), (s:Site {id:'s4'})
MERGE (g)-[:COVERS]->(s);

// ------------------------------- DELETE ------------------------------
// Delete a single relationship
MATCH (:Guide {id:'g1'})-[r:COVERS]->(:Site {id:'s4'})
DELETE r;

// Delete a node together with all of its relationships
MATCH (v:Visitor {id:'v7'})
DETACH DELETE v;

// Delete a property
MATCH (g:Guide {id:'g2'})
REMOVE g.rating;


// =====================================================================
// 6. HANDY CHECKS
// =====================================================================
// Count nodes by label
MATCH (n) RETURN labels(n)[0] AS label, count(*) AS total ORDER BY total DESC;

// Count relationships by type
MATCH ()-[r]->() RETURN type(r) AS rel, count(*) AS total ORDER BY total DESC;

// Show the schema
CALL db.schema.visualization();

// Inspect a query plan (indexing impact: compare with/without the index)
PROFILE MATCH (s:Site {id:'s1'})-[:NEAR]-(n) RETURN n.name;

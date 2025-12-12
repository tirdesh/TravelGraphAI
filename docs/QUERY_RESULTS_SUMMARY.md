# Query Results Summary - Complete with Cypher Queries

Complete results from Common Queries and Natural Language Queries executed on the WorldKG Knowledge Graph.


**Database**: myworld
**Date**: 2025-12-10
**Total Queries Executed**: 49 (49 successful, 0 failed)
- **Common Queries**: 20 (20 successful, 0 failed)
- **Natural Language Queries**: 29 (29 successful, 0 failed)

---

## 📊 COMMON QUERIES - All Queries with Results

### ✅ Successful Queries

#### 1. Database Statistics
**Query**:
```cypher
MATCH (n)
                WITH labels(n) as node_labels, count(n) as count
                UNWIND node_labels as label
                WITH label, sum(count) as total
                RETURN label, total
                ORDER BY total DESC
                LIMIT 20
```
**Result**: 20 results
1. {'label': 'Entity', 'total': 57877}
2. {'label': 'Attraction', 'total': 19883}
3. {'label': 'NaturalWater', 'total': 13765}
4. {'label': 'Restaurant', 'total': 4813}
5. {'label': 'Pond', 'total': 4167}
6. {'label': 'Park', 'total': 3802}
7. {'label': 'FastFood', 'total': 2395}
8. {'label': 'WaterwayRiver', 'total': 2345}
9. {'label': 'Information', 'total': 2105}
10. {'label': 'Beach', 'total': 2053}
   ... and 10 more results

#### 2. Top 10 Cities by Number of Attractions
**Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City)
                WITH city, count(poi) as poi_count
                RETURN city.name as city_name, 
                       city.state as state, 
                       poi_count
                ORDER BY poi_count DESC
                LIMIT 10
```
**Result**: 10 results
1. {'city_name': 'Boston', 'state': 'MA', 'poi_count': 1587}
2. {'city_name': 'Cambridge', 'state': 'MA', 'poi_count': 559}
3. {'city_name': 'Worcester', 'state': 'MA', 'poi_count': 368}
4. {'city_name': 'Plymouth', 'state': 'MA', 'poi_count': 327}
5. {'city_name': 'Provincetown', 'state': 'MA', 'poi_count': 299}
6. {'city_name': 'Salem', 'state': 'MA', 'poi_count': 292}
7. {'city_name': 'North', 'state': 'MA', 'poi_count': 272}
8. {'city_name': 'Brookline', 'state': 'MA', 'poi_count': 253}
9. {'city_name': 'Quincy', 'state': 'MA', 'poi_count': 220}
10. {'city_name': 'Somerville', 'state': 'MA', 'poi_count': 213}

#### 3. Restaurants in Boston
**Query**:
```cypher
MATCH (restaurant:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
                RETURN restaurant.name as name,
                       restaurant.cuisine as cuisine,
                       restaurant.website as website
                ORDER BY restaurant.name
                LIMIT 20
```
**Result**: 20 results
1. {'name': '163 Vietnamese Sandwich', 'cuisine': None, 'website': None}
2. {'name': '21st Amendment', 'cuisine': None, 'website': None}
3. {'name': '5 Spices House 五味七品棲', 'cuisine': None, 'website': None}
4. {'name': '75 Chestnut', 'cuisine': None, 'website': 'https://75chestnut.com/'}
5. {'name': 'A&B Kitchen • Bar', 'cuisine': None, 'website': 'https://www.anbburgers.com/boston/'}
6. {'name': "Abe & Louie's", 'cuisine': None, 'website': 'https://abeandlouies.com/'}
7. {'name': 'Aceituna Grill', 'cuisine': None, 'website': None}
8. {'name': 'Aceituna Grill', 'cuisine': None, 'website': None}
9. {'name': "Achilito's Taqueria", 'cuisine': None, 'website': 'https://www.achilitos.com/'}
10. {'name': 'Agavero Guac and Margs', 'cuisine': None, 'website': 'https://agaveroguacandmargs.com/'}
   ... and 10 more results

#### 4. Museums with Website Information
**Query**:
```cypher
MATCH (museum:Museum)
                WHERE museum.website IS NOT NULL
                OPTIONAL MATCH (museum)-[:LOCATED_IN]->(city:City)
                RETURN museum.name as name,
                       city.name as city,
                       museum.website as website
                ORDER BY museum.name
                LIMIT 20
```
**Result**: 20 results
1. {'name': '1749 Courthouse', 'city': 'Plymouth', 'website': 'https://www.facebook.com/1749CourtHouseMuseum/'}
2. {'name': '1749 Spooner House Museum', 'city': 'Plymouth', 'website': 'https://plymouthantiquarian.org/historic-sites/spooner-house/'}
3. {'name': 'Addison Gallery of American Art', 'city': 'Andover', 'website': 'https://addison.andover.edu/'}
4. {'name': "Amelia Park Children's Museum", 'city': 'Westfield', 'website': 'https://www.ameliaparkmuseum.org/'}
5. {'name': 'American Heritage Museum', 'city': 'Stow', 'website': 'https://www.americanheritagemuseum.org'}
6. {'name': 'Amherst History Museum', 'city': 'Amherst', 'website': 'https://amhersthistory.org/'}
7. {'name': 'Ancient and Honorable Artillery Company Museum', 'city': 'Boston', 'website': 'http://www.ahac.us.com/'}
8. {'name': 'Andover Center for History & Culture', 'city': 'Andover', 'website': 'https://andoverhistoryandculture.org/'}
9. {'name': 'Aquinnah Wampanoag History Museum', 'city': 'West Tisbury', 'website': 'https://www.aquinnah.org/museum'}
10. {'name': 'Armenian Museum of America', 'city': 'Watertown', 'website': 'https://www.armenianmuseum.org/'}
   ... and 10 more results

#### 5. Most Common Restaurant Cuisines
**Query**:
```cypher
MATCH (r:Restaurant)
                WHERE r.cuisine IS NOT NULL
                WITH r.cuisine as cuisine, count(r) as count
                RETURN cuisine, count
                ORDER BY count DESC
                LIMIT 15
```
**Result**: 15 results
1. {'cuisine': 'pizza', 'count': 23}
2. {'cuisine': 'american', 'count': 22}
3. {'cuisine': 'seafood', 'count': 15}
4. {'cuisine': 'mexican', 'count': 12}
5. {'cuisine': 'italian', 'count': 8}
6. {'cuisine': 'chinese', 'count': 7}
7. {'cuisine': 'asian', 'count': 4}
8. {'cuisine': 'burger', 'count': 4}
9. {'cuisine': 'indian', 'count': 3}
10. {'cuisine': 'barbecue', 'count': 3}
   ... and 5 more results

#### 6. Geographic Hierarchy: Cities in States
**Query**:
```cypher
MATCH (city:City)-[:IN_STATE]->(state:State)
                OPTIONAL MATCH (state)-[:IN_COUNTRY]->(country:Country)
                RETURN city.name as city, 
                       state.name as state,
                       country.name as country
                ORDER BY state.name, city.name
                LIMIT 20
```
**Result**: 20 results
1. {'city': 'Winsted', 'state': 'Ct', 'country': 'Us'}
2. {'city': 'Easthampton', 'state': 'MA', 'country': None}
3. {'city': 'Abington', 'state': 'Ma', 'country': 'Us'}
4. {'city': 'Acton', 'state': 'Ma', 'country': 'Us'}
5. {'city': 'Acushnet', 'state': 'Ma', 'country': 'Us'}
6. {'city': 'Adams', 'state': 'Ma', 'country': 'Us'}
7. {'city': 'Agawam', 'state': 'Ma', 'country': 'Us'}
8. {'city': 'Allston', 'state': 'Ma', 'country': 'Us'}
9. {'city': 'Amesbury', 'state': 'Ma', 'country': 'Us'}
10. {'city': 'Amherst', 'state': 'Ma', 'country': 'Us'}
   ... and 10 more results

#### 7. Attractions Known For Specific Features
**Query**:
```cypher
MATCH (poi:Entity:Attraction)-[:KNOWN_FOR]->(feature)
                RETURN poi.name as attraction,
                       feature as known_for
                LIMIT 20
```
**Result**: 20 results
1. {'attraction': 'New England Historic Genealogical Society', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78326' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'genealogy', 'id': 'rel_KNOWN_FOR_78326'}>}
2. {'attraction': 'John Glover', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78233' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'American Revolution', 'id': 'rel_KNOWN_FOR_78233'}>}
3. {'attraction': 'Samuel Eliot Morison', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78241' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Military history', 'id': 'rel_KNOWN_FOR_78241'}>}
4. {'attraction': 'Leif Ericson', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78245' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'First public sculpture to honor the Norse explorer in the New World', 'id': 'rel_KNOWN_FOR_78245'}>}
5. {'attraction': 'Burns Playground', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79168' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'pickup basketball games', 'id': 'rel_KNOWN_FOR_79168'}>}
6. {'attraction': 'Jackson Gardens', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78233' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'American Revolution', 'id': 'rel_KNOWN_FOR_78233'}>}
7. {'attraction': 'John Harvard Statue', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78453' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Statue of John Harvard', 'id': 'rel_KNOWN_FOR_78453'}>}
8. {'attraction': 'Chestnut Hill Historic District', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78770' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Historic architecture', 'id': 'rel_KNOWN_FOR_78770'}>}
9. {'attraction': 'Green Hill Historic District', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78740' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'historical residential housing', 'id': 'rel_KNOWN_FOR_78740'}>}
10. {'attraction': 'Beaconsfield Terraces Historic District', 'known_for': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78765' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'condominium ownership', 'id': 'rel_KNOWN_FOR_78765'}>}
   ... and 10 more results

#### 8. Restaurants with Website and Phone
**Query**:
```cypher
MATCH (r:Restaurant)
                WHERE r.website IS NOT NULL 
                  AND r.phone IS NOT NULL
                OPTIONAL MATCH (r)-[:LOCATED_IN]->(city:City)
                RETURN r.name as name,
                       city.name as city,
                       r.phone as phone,
                       r.website as website
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'The Sole Proprietor', 'city': 'Worcester', 'phone': '+1 508-798-3474', 'website': 'https://www.thesole.com/'}
2. {'name': 'Thai Time', 'city': 'Worcester', 'phone': '+1 508-756-7267', 'website': 'https://www.thaitimeworcester.com/'}
3. {'name': 'Millis House of Pizza', 'city': 'Millis', 'phone': '+1-508-376-8500', 'website': 'https://www.millishouseofpizza.com/'}
4. {'name': 'Harvard Club of Boston', 'city': 'Boston', 'phone': '+1-617-536-1260', 'website': 'https://www.harvardclub.com/'}
5. {'name': 'Vineripe grill', 'city': 'Jamaica Plain', 'phone': '+1 617-278-4000', 'website': 'https://www.vineripegrill.com/'}
6. {'name': 'Solea', 'city': 'Waltham', 'phone': '+1 781 894 1805', 'website': 'https://www.soleatapas.com'}
7. {'name': 'Punjab', 'city': 'Arlington', 'phone': '+1 781-643-0943', 'website': 'https://punjabarlington.com/'}
8. {'name': 'Venice Italian Kitchen', 'city': 'Arlington', 'phone': '+1-781-777-1719', 'website': 'http://luigisitaliankitchen.com/'}
9. {'name': 'Fusion Taste', 'city': 'Arlington', 'phone': '+1 781-641-2388; +1 781-641-2399', 'website': 'https://www.fusiontasterestaurant.com/'}
10. {'name': 'Mr Sushi', 'city': 'Arlington', 'phone': '+1-781-643-4175', 'website': 'http://mrsushima.com'}
   ... and 10 more results

#### 9. Historic Sites
**Query**:
```cypher
MATCH (h:Historic)
                OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)
                RETURN h.name as name,
                       city.name as city,
                       h.historic as historic_type
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Searles Castle', 'city': 'Great Barrington', 'historic_type': 'castle'}
2. {'name': 'French Cable Hut', 'city': 'Eastham', 'historic_type': 'building'}
3. {'name': 'Coast Guard Station', 'city': 'Eastham', 'historic_type': 'building'}
4. {'name': 'Former Cove School', 'city': 'Eastham', 'historic_type': 'building'}
5. {'name': None, 'city': 'Eastham', 'historic_type': 'building'}
6. {'name': None, 'city': 'Eastham', 'historic_type': 'building'}
7. {'name': None, 'city': 'Eastham', 'historic_type': 'building'}
8. {'name': 'Faneuil Hall', 'city': 'Boston', 'historic_type': 'building'}
9. {'name': 'Paramount Theatre', 'city': 'Boston', 'historic_type': 'building'}
10. {'name': 'Edwin Abbot House', 'city': 'Boston', 'historic_type': 'building'}
   ... and 10 more results

#### 10. Parks and Recreation Areas
**Query**:
```cypher
MATCH (p:Park)
                OPTIONAL MATCH (p)-[:LOCATED_IN]->(city:City)
                RETURN p.name as name,
                       city.name as city,
                       p.wheelchair as wheelchair_accessible
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Lilly Pond', 'city': 'Nantucket', 'wheelchair_accessible': None}
2. {'name': 'Legion Park', 'city': None, 'wheelchair_accessible': None}
3. {'name': 'Eliot Park', 'city': None, 'wheelchair_accessible': None}
4. {'name': 'Hyde Park', 'city': None, 'wheelchair_accessible': None}
5. {'name': 'Buffington Park', 'city': None, 'wheelchair_accessible': None}
6. {'name': 'Chew Playground', 'city': None, 'wheelchair_accessible': None}
7. {'name': 'Father Kelly Park', 'city': None, 'wheelchair_accessible': None}
8. {'name': 'Cathedral Camp', 'city': 'Plymouth', 'wheelchair_accessible': None}
9. {'name': 'Camp Interlocken', 'city': None, 'wheelchair_accessible': None}
10. {'name': 'Buttonwood Park', 'city': 'New Bedford', 'wheelchair_accessible': None}
   ... and 10 more results

#### 11. POIs with Opening Hours Information
**Query**:
```cypher
MATCH (poi:Entity)
                WHERE poi.openingHours IS NOT NULL
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
                RETURN poi.name as name,
                       city.name as city,
                       labels(poi) as types,
                       poi.openingHours as opening_hours
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Monsignor Keenan Park', 'city': None, 'types': ['Entity', 'Attraction', 'Park'], 'opening_hours': '(sunrise-01:00)-(sunset+01:00)'}
2. {'name': 'Fels Playground', 'city': None, 'types': ['Entity', 'Attraction', 'Park'], 'opening_hours': '(sunrise-01:00)-(sunset+01:00)'}
3. {'name': 'Angus Street Right of Way', 'city': None, 'types': ['Entity', 'Attraction', 'Park'], 'opening_hours': '(sunrise-01:00)-(sunset+01:00)'}
4. {'name': 'The Bell in Hand', 'city': 'Boston', 'types': ['Restaurant', 'Entity', 'Attraction'], 'opening_hours': '00:00-02:00, 11:00-00:00'}
5. {'name': 'North End Parks', 'city': 'Boston', 'types': ['Entity', 'Attraction', 'Viewpoint'], 'opening_hours': '00:00-23:59'}
6. {'name': 'Hyatt Place Boston Seaport District', 'city': 'Boston', 'types': ['Entity', 'Attraction', 'TourismHotel'], 'opening_hours': '00:00-23:59'}
7. {'name': 'Copley Square Fountain', 'city': 'Plymouth', 'types': ['Entity', 'Monument'], 'opening_hours': '00:00-23:59'}
8. {'name': "Dunkin' Donuts", 'city': 'Amesbury', 'types': ['Entity', 'FastFood'], 'opening_hours': '00:00-24:00'}
9. {'name': "Dunkin'", 'city': 'Danvers', 'types': ['Entity', 'FastFood'], 'opening_hours': '04:00-19:00'}
10. {'name': "Dunkin'", 'city': 'Newton', 'types': ['Entity', 'FastFood'], 'opening_hours': '04:00-19:00'}
   ... and 10 more results

#### 12. Popular Brands/Chains
**Query**:
```cypher
MATCH (poi:Entity)-[:BRANDED_AS|BRAND]->(brand:Brand)
                WITH brand.name as brand_name, count(poi) as location_count
                RETURN brand_name, location_count
                ORDER BY location_count DESC
                LIMIT 20
```
**Result**: 20 results
1. {'brand_name': "Dunkin'", 'location_count': 723}
2. {'brand_name': 'Starbucks', 'location_count': 265}
3. {'brand_name': "McDonald's", 'location_count': 249}
4. {'brand_name': 'Subway', 'location_count': 143}
5. {'brand_name': 'Burger King', 'location_count': 96}
6. {'brand_name': "Wendy's", 'location_count': 88}
7. {'brand_name': "Domino's", 'location_count': 72}
8. {'brand_name': 'Chipotle', 'location_count': 61}
9. {'brand_name': 'Panera Bread', 'location_count': 59}
10. {'brand_name': 'Taco Bell', 'location_count': 54}
   ... and 10 more results

#### 13. Activities Offered by POIs
**Query**:
```cypher
MATCH (poi:Entity)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
                RETURN activity as activity_type, count(poi) as poi_count
                ORDER BY poi_count DESC
                LIMIT 20
```
**Result**: 20 results
1. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65313' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'wheelchair users', 'id': 'rel_SUITABLE_FOR_65313'}>, 'poi_count': 2484}
2. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65344' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'dining', 'id': 'rel_OFFERS_ACTIVITY_65344'}>, 'poi_count': 774}
3. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65402' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'outdoor recreation', 'id': 'rel_OFFERS_ACTIVITY_65402'}>, 'poi_count': 442}
4. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65333' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'viewing exhibits', 'id': 'rel_OFFERS_ACTIVITY_65333'}>, 'poi_count': 180}
5. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65978' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'viewing art', 'id': 'rel_OFFERS_ACTIVITY_65978'}>, 'poi_count': 74}
6. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65862' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'watching sports', 'id': 'rel_OFFERS_ACTIVITY_65862'}>, 'poi_count': 19}
7. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65498' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'viewing exhibits, outdoor recreation', 'id': 'rel_OFFERS_ACTIVITY_65498'}>, 'poi_count': 10}
8. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78364' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Dining', 'id': 'rel_RECOMMENDED_ACTIVITY_78364'}>, 'poi_count': 9}
9. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78443' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Fitness classes', 'id': 'rel_OFFERS_ACTIVITY_78443'}>, 'poi_count': 8}
10. {'activity_type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65606' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'reading', 'id': 'rel_OFFERS_ACTIVITY_65606'}>, 'poi_count': 7}
   ... and 10 more results

#### 14. Highly Rated Attractions
**Query**:
```cypher
MATCH (poi:Entity)-[:RATED_AS]->(rating)
                WHERE rating IS NOT NULL
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
                RETURN poi.name as name,
                       city.name as city,
                       rating as rating,
                       labels(poi) as types
                ORDER BY rating DESC
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Faneuil Hall', 'city': 'Boston', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78535' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'Number 4', 'id': 'rel_RATED_AS_78535'}>, 'types': ['Entity', 'Attraction', 'Historic']}
2. {'name': 'Town of Brewster vacant structure', 'city': 'Orleans', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:78077' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '2.4/5.0', 'id': 'rel_RATED_AS_78077'}>, 'types': ['Entity', 'Attraction', 'Park']}
3. {'name': 'Hampden County Courthouse', 'city': 'Springfield', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:75613' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '2.2/5.0', 'id': 'rel_RATED_AS_75613'}>, 'types': ['Entity', 'Attraction', 'Historic']}
4. {'name': 'Edward P. Boland Memorial', 'city': 'Springfield', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:75557' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '2/5.0', 'id': 'rel_RATED_AS_75557'}>, 'types': ['Entity', 'Memorial', 'Attraction']}
5. {'name': 'Twin Brooks Golf Course', 'city': 'Hyannis', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:73960' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '2.6/5.0', 'id': 'rel_RATED_AS_73960'}>, 'types': ['Entity', 'Attraction', 'GolfCourse']}
6. {'name': 'SRIT Water in and upon the Earth', 'city': 'Great Barrington', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:72950' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1/5.0', 'id': 'rel_RATED_AS_72950'}>, 'types': ['Entity', 'Attraction', 'Viewpoint']}
7. {'name': 'Sewall Hill', 'city': 'Worcester', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:72950' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1/5.0', 'id': 'rel_RATED_AS_72950'}>, 'types': ['Entity', 'Attraction']}
8. {'name': 'Holcroft Park', 'city': 'Beverly', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:72950' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1/5.0', 'id': 'rel_RATED_AS_72950'}>, 'types': ['Entity', 'Attraction', 'Park']}
9. {'name': "March's Hill", 'city': 'Newburyport', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:72950' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1/5.0', 'id': 'rel_RATED_AS_72950'}>, 'types': ['Entity', 'Attraction', 'Park']}
10. {'name': "Guenther and Handel's Block", 'city': 'Springfield', 'rating': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:72950' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1/5.0', 'id': 'rel_RATED_AS_72950'}>, 'types': ['Entity', 'Attraction', 'Historic']}
   ... and 10 more results

#### 15. Wheelchair Accessible POIs
**Query**:
```cypher
MATCH (poi:Entity)
                WHERE poi.wheelchair = "yes"
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
                RETURN poi.name as name,
                       city.name as city,
                       labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'name': None, 'city': 'Nantucket', 'types': ['Entity', 'Attraction']}
2. {'name': "Dunkin'", 'city': 'Andover', 'types': ['Entity', 'FastFood']}
3. {'name': 'Starbucks', 'city': 'Andover', 'types': ['Entity', 'Cafe', 'Attraction']}
4. {'name': "Bertucci's Brick Oven Restaurant", 'city': 'Andover', 'types': ['Restaurant', 'Entity', 'Attraction']}
5. {'name': 'Boston King Cafe', 'city': None, 'types': ['Entity', 'Cafe', 'Attraction']}
6. {'name': 'Stow House of Pizza', 'city': 'Stow', 'types': ['Entity', 'Cafe', 'Attraction']}
7. {'name': 'Stow Cafe', 'city': 'Stow', 'types': ['Restaurant', 'Entity', 'Attraction']}
8. {'name': 'Capitol Theatre', 'city': 'Arlington', 'types': ['Entity', 'Cinema']}
9. {'name': 'George Washington Statue', 'city': 'Boston', 'types': ['Entity', 'Artwork', 'Attraction']}
10. {'name': 'Robsham Theater Arts Center', 'city': 'Boston', 'types': ['Entity', 'ArtsCentre']}
   ... and 10 more results

#### 16. Historic POIs by Establishment Date
**Query**:
```cypher
MATCH (poi:Entity)-[r:ESTABLISHED_IN|BUILT_IN]->(year)
                WHERE year IS NOT NULL
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
                RETURN poi.name as name,
                       city.name as city,
                       year as year,
                       type(r) as relation_type
                ORDER BY year DESC
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Mount Auburn', 'city': 'Cambridge', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79213' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1831', 'id': 'rel_ESTABLISHED_IN_79213'}>, 'relation_type': 'ESTABLISHED_IN'}
2. {'name': 'William C. Nell House', 'city': None, 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79179' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1803', 'id': 'rel_ESTABLISHED_IN_79179'}>, 'relation_type': 'ESTABLISHED_IN'}
3. {'name': 'Triton Babies Fountain', 'city': 'Boston', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79146' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1922', 'id': 'rel_BUILT_IN_79146'}>, 'relation_type': 'BUILT_IN'}
4. {'name': 'Mr. Bartley’s Gourmet Burgers', 'city': 'Cambridge', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79139' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1960', 'id': 'rel_ESTABLISHED_IN_79139'}>, 'relation_type': 'ESTABLISHED_IN'}
5. {'name': 'The Hiker', 'city': 'Cambridge', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79125' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1906', 'id': 'rel_BUILT_IN_79125'}>, 'relation_type': 'BUILT_IN'}
6. {'name': 'The Lotta Fountain', 'city': 'Cambridge', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79106' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1939', 'id': 'rel_BUILT_IN_79106'}>, 'relation_type': 'BUILT_IN'}
7. {'name': "Papa Gino's", 'city': 'Hamilton', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79086' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1961', 'id': 'rel_ESTABLISHED_IN_79086'}>, 'relation_type': 'ESTABLISHED_IN'}
8. {'name': "Papa Gino's", 'city': 'Hamilton', 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79086' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1961', 'id': 'rel_ESTABLISHED_IN_79086'}>, 'relation_type': 'ESTABLISHED_IN'}
9. {'name': 'Hale Family YMCA', 'city': None, 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79065' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1844', 'id': 'rel_ESTABLISHED_IN_79065'}>, 'relation_type': 'ESTABLISHED_IN'}
10. {'name': "Boston Young Men's Christian Union", 'city': None, 'year': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:79059' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': '1875', 'id': 'rel_BUILT_IN_79059'}>, 'relation_type': 'BUILT_IN'}
   ... and 10 more results

#### 17. POIs in Major Massachusetts Cities
**Query**:
```cypher
MATCH (poi:Entity:Attraction)-[:LOCATED_IN]->(city:City)
                WHERE city.name IN ["Boston", "Cambridge", "Somerville", "Quincy", "Worcester"]
                RETURN city.name as city,
                       poi.name as attraction,
                       labels(poi) as types
                ORDER BY city.name, poi.name
                LIMIT 30
```
**Result**: 30 results
1. {'city': 'Boston', 'attraction': '100 Years of Solitude', 'types': ['Entity', 'Artwork', 'Attraction']}
2. {'city': 'Boston', 'attraction': '140 Clarendon', 'types': ['Entity', 'Attraction', 'TourismHotel']}
3. {'city': 'Boston', 'attraction': '163 Vietnamese Sandwich', 'types': ['Restaurant', 'Entity', 'Attraction']}
4. {'city': 'Boston', 'attraction': '21st Amendment', 'types': ['Restaurant', 'Entity', 'Attraction']}
5. {'city': 'Boston', 'attraction': '401 Park', 'types': ['Entity', 'Attraction', 'Historic']}
6. {'city': 'Boston', 'attraction': '5 Spices House 五味七品棲', 'types': ['Restaurant', 'Entity', 'Attraction']}
7. {'city': 'Boston', 'attraction': '75 Chestnut', 'types': ['Restaurant', 'Entity', 'Attraction']}
8. {'city': 'Boston', 'attraction': 'A&B Kitchen • Bar', 'types': ['Restaurant', 'Entity', 'Attraction']}
9. {'city': 'Boston', 'attraction': 'A. Philip Randolph', 'types': ['Entity', 'Artwork', 'Attraction']}
10. {'city': 'Boston', 'attraction': 'AC Hotel', 'types': ['Entity', 'Attraction', 'TourismHotel']}
   ... and 20 more results

#### 18. Natural Features (Lakes, Rivers, Parks)
**Query**:
```cypher
MATCH (n)
                WHERE 'Lake' IN labels(n) 
                   OR 'WaterRiver' IN labels(n)
                   OR 'WaterBasin' IN labels(n)
                   OR 'NaturalBay' IN labels(n)
                OPTIONAL MATCH (n)-[:LOCATED_IN]->(city:City)
                RETURN labels(n) as types,
                       n.name as name,
                       city.name as city
                LIMIT 20
```
**Result**: 20 results
1. {'types': ['Entity', 'NaturalBay'], 'name': 'Dorchester Bay Basin', 'city': None}
2. {'types': ['Entity', 'NaturalBay'], 'name': 'Little Harbor', 'city': None}
3. {'types': ['Entity', 'NaturalBay'], 'name': 'Inner Harbor', 'city': None}
4. {'types': ['Entity', 'NaturalBay'], 'name': 'Menemsha Basin', 'city': None}
5. {'types': ['Entity', 'NaturalBay'], 'name': 'Sesuit Harbor', 'city': None}
6. {'types': ['Entity', 'NaturalBay'], 'name': 'Chatham Harbor', 'city': 'Chatham'}
7. {'types': ['Entity', 'NaturalBay'], 'name': 'Nantucket Harbor', 'city': None}
8. {'types': ['Entity', 'NaturalBay'], 'name': 'Briggs Harbor', 'city': None}
9. {'types': ['Entity', 'NaturalBay'], 'name': 'Western Harbor', 'city': None}
10. {'types': ['Entity', 'NaturalBay'], 'name': 'Little Harbor', 'city': None}
   ... and 10 more results

#### 19. Tourism Types Distribution
**Query**:
```cypher
MATCH (poi:Entity)-[:TOURISM_TYPE]->(tourism_type)
                RETURN tourism_type as type, count(poi) as count
                ORDER BY count DESC
                LIMIT 15
```
**Result**: 15 results
1. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65318' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'information', 'id': 'rel_TOURISM_TYPE_65318'}>, 'count': 198}
2. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65439' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'hotel', 'id': 'rel_TOURISM_TYPE_65439'}>, 'count': 172}
3. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65430' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'viewpoint', 'id': 'rel_TOURISM_TYPE_65430'}>, 'count': 162}
4. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65692' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'artwork', 'id': 'rel_TOURISM_TYPE_65692'}>, 'count': 162}
5. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65332' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'museum', 'id': 'rel_TOURISM_TYPE_65332'}>, 'count': 159}
6. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65306' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'attraction', 'id': 'rel_TOURISM_TYPE_65306'}>, 'count': 108}
7. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65426' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'motel', 'id': 'rel_TOURISM_TYPE_65426'}>, 'count': 69}
8. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65491' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'picnic_site', 'id': 'rel_TOURISM_TYPE_65491'}>, 'count': 56}
9. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:68856' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'camp_pitch', 'id': 'rel_TOURISM_TYPE_68856'}>, 'count': 55}
10. {'type': <Node element_id='4:7f741ed8-79a8-48ae-98d9-00838f6db129:65977' labels=frozenset({'Entity'}) properties={'color': '#A5ABB6', 'name': 'gallery', 'id': 'rel_TOURISM_TYPE_65977'}>, 'count': 52}
   ... and 5 more results

#### 20. Most Common Relationship Types
**Query**:
```cypher
MATCH ()-[r]->()
                RETURN type(r) as relationship_type, count(r) as count
                ORDER BY count DESC
                LIMIT 30
```
**Result**: 30 results
1. {'relationship_type': 'MEMBER_OF', 'count': 55131}
2. {'relationship_type': 'BRAND', 'count': 51678}
3. {'relationship_type': 'LOCATED_IN', 'count': 13519}
4. {'relationship_type': 'ADDRESS', 'count': 5405}
5. {'relationship_type': 'HAS_WEBSITE', 'count': 4125}
6. {'relationship_type': 'RATED_AS', 'count': 3280}
7. {'relationship_type': 'BRANDED_AS', 'count': 3013}
8. {'relationship_type': 'OPENING_HOURS', 'count': 2993}
9. {'relationship_type': 'SUITABLE_FOR', 'count': 2536}
10. {'relationship_type': 'OPERATED_BY', 'count': 2345}
   ... and 20 more results


---

## 💬 NATURAL LANGUAGE QUERIES - Real Questions People Ask

### ✅ Successful Queries

#### 1. Find Italian restaurants in Boston
**Natural Language Query**: *Find Italian restaurants in Boston*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
                WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian'
                RETURN r.name as name, r.cuisine as cuisine, r.website as website
                ORDER BY r.name
                LIMIT 20
```
**Result**: 0 results

#### 2. Show me cheap restaurants in Cambridge
**Natural Language Query**: *Show me cheap restaurants in Cambridge*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
                OPTIONAL MATCH (r)-[:PRICE_LEVEL]->(price)
                WHERE price.name IS NOT NULL AND (price.name = '$' OR toLower(price.name) CONTAINS 'cheap')
                RETURN r.name as name, price.name as price_level, r.cuisine as cuisine
                ORDER BY r.name
                LIMIT 15
```
**Result**: 15 results
1. {'name': '212 Kitchen', 'price_level': None, 'cuisine': None}
2. {'name': '5 Spices House', 'price_level': None, 'cuisine': None}
3. {'name': 'Aceituna Grill', 'price_level': None, 'cuisine': None}
4. {'name': 'Alden & Harlow', 'price_level': None, 'cuisine': None}
5. {'name': "Alfredo's Italian Kitchen;Alfredos Italian Kitchen - Cambridge", 'price_level': None, 'cuisine': None}
6. {'name': 'All Star Pizza Bar', 'price_level': None, 'cuisine': None}
7. {'name': 'All-Star Sandwich Bar', 'price_level': None, 'cuisine': None}
8. {'name': 'Althea', 'price_level': None, 'cuisine': None}
9. {'name': 'Amba Cambridge', 'price_level': None, 'cuisine': None}
10. {'name': "Amelia's Trattoria", 'price_level': None, 'cuisine': None}
   ... and 5 more results

#### 3. Find restaurants with outdoor seating in Somerville
**Natural Language Query**: *Find restaurants with outdoor seating in Somerville*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
                WHERE r.outdoorSeating = true OR r.outdoor_seating = 'yes'
                RETURN r.name as name, r.website as website
                LIMIT 15
```
**Result**: 0 results

#### 4. Where can I get pizza in Worcester?
**Natural Language Query**: *Where can I get pizza in Worcester?*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Worcester"})
                WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'pizza'
                RETURN r.name as name, r.address as address, r.phone as phone
                ORDER BY r.name
                LIMIT 20
```
**Result**: 0 results

#### 5. Find restaurants open late in Boston
**Natural Language Query**: *Find restaurants open late in Boston*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
                MATCH (r)-[:OPENING_HOURS]->(hours)
                WHERE hours.name IS NOT NULL 
                  AND (hours.name CONTAINS '22:00' OR hours.name CONTAINS '23:00' 
                       OR hours.name CONTAINS '24 hours' OR hours.name CONTAINS 'midnight')
                RETURN r.name as name, hours.name as hours
                LIMIT 15
```
**Result**: 3 results
1. {'name': 'Fogo de Chão', 'hours': 'Mo-Th 11:30-22:00; Fr,Sa 11:30-22:30; Su 11:30-21:00'}
2. {'name': "P.F. Chang's", 'hours': 'Mo-Su 11:00-22:00'}
3. {'name': 'Sumiao Hunan Kitchen', 'hours': 'Tu-Su 11:30-22:00'}

#### 6. Find family-friendly places in Plymouth
**Natural Language Query**: *Find family-friendly places in Plymouth*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Plymouth"})
                MATCH (poi)-[:FAMILY_FRIENDLY]->()
                RETURN poi.name as name, labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'name': 'Tenean Beach', 'types': ['Entity', 'Beach', 'Attraction']}
2. {'name': 'Herring Run Recreational Area', 'types': ['Entity', 'PicnicSite']}
3. {'name': 'Bourne Recreation Area', 'types': ['Entity', 'PicnicSite']}
4. {'name': 'Vietnam War Memorial', 'types': ['Entity', 'Monument']}
5. {'name': 'Pinewood Lodge & Campgrounds', 'types': ['Entity', 'CampSite']}
6. {'name': 'Brown Tomb', 'types': ['Entity', 'Tomb']}
7. {'name': 'Stone Grinding Mill Relic Monument', 'types': ['Entity', 'Monument']}
8. {'name': 'Stella Tirrell Picnic Table Area', 'types': ['Entity', 'PicnicSite']}
9. {'name': 'Showcase Cinema De Lux', 'types': ['Entity', 'Cinema']}
10. {'name': "Old Cemetery Potter's Field", 'types': ['Entity', 'Attraction', 'Park']}
   ... and 10 more results

#### 7. Show me parks suitable for kids in Quincy
**Natural Language Query**: *Show me parks suitable for kids in Quincy*
**Cypher Query**:
```cypher
MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Quincy"})
                OPTIONAL MATCH (p)-[:FAMILY_FRIENDLY|SUITABLE_FOR]->(activity)
                WHERE activity.name IS NOT NULL AND toLower(activity.name) CONTAINS 'children'
                RETURN p.name as park_name, activity.name as suitable_for
                LIMIT 15
```
**Result**: 10 results
1. {'park_name': 'Gibson Playground', 'suitable_for': None}
2. {'park_name': 'Rainsford Island', 'suitable_for': None}
3. {'park_name': 'Pond Meadow Park', 'suitable_for': None}
4. {'park_name': 'Peddocks Island', 'suitable_for': None}
5. {'park_name': 'Long Island', 'suitable_for': None}
6. {'park_name': 'Raccoon Island', 'suitable_for': None}
7. {'park_name': 'Dr. Loesch Family Park', 'suitable_for': None}
8. {'park_name': 'Dorchester Park', 'suitable_for': None}
9. {'park_name': 'Merrymount Park', 'suitable_for': None}
10. {'park_name': 'Wollaston Beach Playground', 'suitable_for': None}

#### 8. Find wheelchair accessible museums in Boston
**Natural Language Query**: *Find wheelchair accessible museums in Boston*
**Cypher Query**:
```cypher
MATCH (m:Museum)-[:LOCATED_IN]->(city:City {name: "Boston"})
                WHERE m.wheelchair = 'yes' OR m.wheelchair_accessible = true
                RETURN m.name as museum, m.website as website
                ORDER BY m.name
                LIMIT 20
```
**Result**: 4 results
1. {'museum': "Boston Children's Museum", 'website': 'https://www.bostonchildrensmuseum.org/'}
2. {'museum': 'Museum of Science', 'website': 'https://www.mos.org/'}
3. {'museum': 'Pierce/Hichborn House Museum', 'website': 'https://www.paulreverehouse.org/pierce-hichborn-house/'}
4. {'museum': 'The Sports Museum', 'website': 'https://www.sportsmuseum.org/'}

#### 9. Show me accessible attractions in Cambridge
**Natural Language Query**: *Show me accessible attractions in Cambridge*
**Cypher Query**:
```cypher
MATCH (poi:Entity:Attraction)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
                WHERE poi.wheelchair = 'yes'
                RETURN poi.name as attraction, labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'attraction': 'Sanders Theatre', 'types': ['Entity', 'Theatre', 'Attraction']}
2. {'attraction': 'MIT Museum', 'types': ['Entity', 'Museum', 'Attraction']}
3. {'attraction': 'Harvard Museum of Natural History', 'types': ['Entity', 'Museum', 'Attraction']}
4. {'attraction': 'Busch-Reisinger Museum', 'types': ['Entity', 'Museum', 'Attraction']}
5. {'attraction': 'MIT campus map', 'types': ['Entity', 'Information', 'Attraction']}
6. {'attraction': 'Lanner Noodles & Bar', 'types': ['Restaurant', 'Entity', 'Attraction']}
7. {'attraction': 'Central Square Theater', 'types': ['Entity', 'Theatre', 'Attraction']}
8. {'attraction': 'India Pavilion', 'types': ['Restaurant', 'Entity', 'Attraction']}
9. {'attraction': '1369 Coffee House', 'types': ['Entity', 'Cafe', 'Attraction']}
10. {'attraction': 'The Mad Monkfish', 'types': ['Restaurant', 'Entity', 'Attraction']}
   ... and 10 more results

#### 10. What free museums are in Massachusetts?
**Natural Language Query**: *What free museums are in Massachusetts?*
**Cypher Query**:
```cypher
MATCH (m:Museum)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
                WHERE state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma'
                  AND (m.fee = 'no' OR m.fee IS NULL)
                RETURN m.name as museum, city.name as city
                ORDER BY city.name, m.name
                LIMIT 25
```
**Result**: 25 results
1. {'museum': 'Discovery Museum', 'city': 'Acton'}
2. {'museum': 'Hosmer House Museum', 'city': 'Acton'}
3. {'museum': 'YV Art Museum', 'city': 'Acton'}
4. {'museum': 'Susan B. Anthony Birthplace Museum', 'city': 'Adams'}
5. {'museum': 'Bartlett Museum', 'city': 'Amesbury'}
6. {'museum': "Lowell's Boat Shop", 'city': 'Amesbury'}
7. {'museum': 'Amherst History Museum', 'city': 'Amherst'}
8. {'museum': 'Beneski Museum of Natural History', 'city': 'Amherst'}
9. {'museum': 'Bob Stiles House Museum', 'city': 'Amherst'}
10. {'museum': 'Emily Dickinson Museum', 'city': 'Amherst'}
   ... and 15 more results

#### 11. Find free parks near me in Boston
**Natural Language Query**: *Find free parks near me in Boston*
**Cypher Query**:
```cypher
MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Boston"})
                WHERE p.fee = 'no' OR p.fee IS NULL
                RETURN p.name as park_name, p.wheelchair as wheelchair_access
                LIMIT 20
```
**Result**: 20 results
1. {'park_name': 'Brookline Town Green Historic District', 'wheelchair_access': None}
2. {'park_name': 'Chestnut Hill Historic District', 'wheelchair_access': None}
3. {'park_name': 'Cypress Emerson Historic District', 'wheelchair_access': None}
4. {'park_name': 'Green Hill Historic District', 'wheelchair_access': None}
5. {'park_name': 'Longwood Historic District', 'wheelchair_access': None}
6. {'park_name': 'Strathmore Road Historic District', 'wheelchair_access': None}
7. {'park_name': 'Baxter Street Historic District', 'wheelchair_access': None}
8. {'park_name': 'Beaconsfield Terraces Historic District', 'wheelchair_access': None}
9. {'park_name': 'Fisher Hill Historic District', 'wheelchair_access': None}
10. {'park_name': 'Lincoln Historic District', 'wheelchair_access': None}
   ... and 10 more results

#### 12. Show me historic sites built before 1800
**Natural Language Query**: *Show me historic sites built before 1800*
**Cypher Query**:
```cypher
MATCH (h:Historic)-[r:BUILT_IN|ESTABLISHED_IN]->(year)
                WHERE year.name IS NOT NULL AND year.name < '1800'
                OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)
                RETURN h.name as historic_site, city.name as city, year.name as year, type(r) as type
                ORDER BY year.name
                LIMIT 20
```
**Result**: 2 results
1. {'historic_site': 'Faneuil Hall', 'city': 'Boston', 'year': '1742', 'type': 'ESTABLISHED_IN'}
2. {'historic_site': 'Kings Chapel', 'city': 'Boston', 'year': '1754', 'type': 'BUILT_IN'}

#### 13. What are the oldest buildings in Massachusetts?
**Natural Language Query**: *What are the oldest buildings in Massachusetts?*
**Cypher Query**:
```cypher
MATCH (h:Historic)-[r:BUILT_IN]->(year)
                OPTIONAL MATCH (h)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
                WHERE (state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma')
                  AND year.name IS NOT NULL
                RETURN h.name as building, city.name as city, year.name as year_built
                ORDER BY year.name ASC
                LIMIT 20
```
**Result**: 16 results
1. {'building': 'Kings Chapel', 'city': 'Boston', 'year_built': '1754'}
2. {'building': 'Charles Street Meeting House', 'city': 'Boston', 'year_built': '1804'}
3. {'building': 'African Meeting House', 'city': None, 'year_built': '1806'}
4. {'building': 'Charles Street Meeting House', 'city': 'Boston', 'year_built': '1807'}
5. {'building': 'Phillips School', 'city': 'Boston', 'year_built': '1824'}
6. {'building': 'Francis Parkman House', 'city': None, 'year_built': '1824'}
7. {'building': 'Hotel Agassiz', 'city': 'Boston', 'year_built': '1872'}
8. {'building': "Boston Young Men's Christian Union", 'city': None, 'year_built': '1875'}
9. {'building': 'Calf Pasture Pumping Station', 'city': None, 'year_built': '1883'}
10. {'building': 'Cyclorama Building', 'city': 'Boston', 'year_built': '1884'}
   ... and 6 more results

#### 14. Find beaches near Boston
**Natural Language Query**: *Find beaches near Boston*
**Cypher Query**:
```cypher
MATCH (b:Beach)-[:LOCATED_IN]->(city:City)
                WHERE city.name = "Boston" 
                   OR (city.latitude IS NOT NULL AND city.longitude IS NOT NULL
                       AND city.name IN ['Cambridge', 'Quincy', 'Revere', 'Somerville'])
                RETURN b.name as beach, city.name as city, b.wheelchair as wheelchair_access
                LIMIT 20
```
**Result**: 0 results

#### 15. Show me lakes for swimming
**Natural Language Query**: *Show me lakes for swimming*
**Cypher Query**:
```cypher
MATCH (l:Lake)
                OPTIONAL MATCH (l)-[:SUITABLE_FOR|OFFERS_ACTIVITY]->(activity)
                WHERE activity.name IS NOT NULL 
                  AND (toLower(activity.name) CONTAINS 'swimming' 
                       OR toLower(activity.name) CONTAINS 'swim')
                OPTIONAL MATCH (l)-[:LOCATED_IN]->(city:City)
                RETURN l.name as lake, city.name as city, activity.name as activity
                LIMIT 15
```
**Result**: 15 results
1. {'lake': 'Jamaica Pond', 'city': 'Boston', 'activity': None}
2. {'lake': 'Sunset Lake', 'city': None, 'activity': None}
3. {'lake': 'Lake Mansfield', 'city': None, 'activity': None}
4. {'lake': 'Silver Lake', 'city': None, 'activity': None}
5. {'lake': 'Captain Pond', 'city': None, 'activity': None}
6. {'lake': 'Sunset Lake', 'city': None, 'activity': None}
7. {'lake': 'Cliff Pond', 'city': None, 'activity': None}
8. {'lake': 'Limon Pond', 'city': None, 'activity': None}
9. {'lake': 'Arnold Pond', 'city': None, 'activity': None}
10. {'lake': 'Long Pond', 'city': None, 'activity': None}
   ... and 5 more results

#### 16. Find coffee shops open early in Cambridge
**Natural Language Query**: *Find coffee shops open early in Cambridge*
**Cypher Query**:
```cypher
MATCH (c:Cafe)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
                MATCH (c)-[:OPENING_HOURS]->(hours)
                WHERE hours.name IS NOT NULL 
                  AND (hours.name CONTAINS '06:00' OR hours.name CONTAINS '7:00' 
                       OR hours.name CONTAINS '6:00 AM')
                RETURN c.name as cafe, hours.name as opening_hours
                LIMIT 15
```
**Result**: 4 results
1. {'cafe': 'Caffè Nero', 'opening_hours': 'Mo-Fr 06:30-21:00; Sa-Su 07:00-21:00'}
2. {'cafe': 'Caffè Nero', 'opening_hours': 'Monday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Tuesday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Wednesday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Thursday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Friday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Saturday: 6:30\u202fAM\u2009–\u20097:00\u202fPM; Sunday: 6:30\u202fAM\u2009–\u20097:00\u202fPM'}
3. {'cafe': 'Tatte Bakery & Café', 'opening_hours': 'Mo-Sa 07:00-20:00; Su 08:00-19:00'}
4. {'cafe': 'Tatte Bakery & Café', 'opening_hours': 'Monday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Tuesday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Wednesday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Thursday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Friday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Saturday: 7:00\u202fAM\u2009–\u20098:00\u202fPM; Sunday: 8:00\u202fAM\u2009–\u20097:00\u202fPM'}

#### 17. Find hotels with good ratings in Boston
**Natural Language Query**: *Find hotels with good ratings in Boston*
**Cypher Query**:
```cypher
MATCH (h:TourismHotel)-[:LOCATED_IN]->(city:City {name: "Boston"})
                OPTIONAL MATCH (h)-[:RATED_AS]->(rating)
                WHERE rating.name IS NOT NULL 
                  AND (rating.name CONTAINS '4' OR rating.name CONTAINS '5'
                       OR toLower(rating.name) CONTAINS 'excellent')
                RETURN h.name as hotel, rating.name as rating, h.website as website
                ORDER BY h.name
                LIMIT 15
```
**Result**: 15 results
1. {'hotel': '140 Clarendon', 'rating': None, 'website': None}
2. {'hotel': 'AC Hotel', 'rating': None, 'website': None}
3. {'hotel': 'AC Hotel by Marriott Boston Downtown', 'rating': None, 'website': None}
4. {'hotel': 'Aloft Boston Seaport', 'rating': None, 'website': None}
5. {'hotel': 'Battery Wharf Hotel (Great Admiral Building)', 'rating': None, 'website': 'https://www.batterywharfhotelboston.com/'}
6. {'hotel': 'Battery Wharf Hotel (Sea Cloud Building)', 'rating': None, 'website': 'https://www.batterywharfhotelboston.com/'}
7. {'hotel': 'Beacon Hill Hotel and Bistro', 'rating': None, 'website': None}
8. {'hotel': 'Best Western Plus', 'rating': None, 'website': 'https://www.bestwestern.com/en_US/book/hotels-in-boston/best-western-plus-boston-hotel/propertyCode.22046.html'}
9. {'hotel': 'Boston Harbor Hotel', 'rating': None, 'website': 'https://www.bostonharborhotel.com/'}
10. {'hotel': 'Boston Marriott Copley Place', 'rating': None, 'website': 'https://www.marriott.com/hotels/travel/bosco-boston-marriott-copley-place'}
   ... and 5 more results

#### 18. What can I do for outdoor recreation in Worcester?
**Natural Language Query**: *What can I do for outdoor recreation in Worcester?*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Worcester"})
                MATCH (poi)-[:OFFERS_ACTIVITY|SUITABLE_FOR]->(activity)
                WHERE activity.name IS NOT NULL 
                  AND (toLower(activity.name) CONTAINS 'outdoor' 
                       OR toLower(activity.name) CONTAINS 'recreation'
                       OR toLower(activity.name) CONTAINS 'hiking'
                       OR toLower(activity.name) CONTAINS 'park')
                RETURN poi.name as place, activity.name as activity, labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'place': 'Burnside Memorial Fountain', 'activity': 'outdoor recreation', 'types': ['Entity', 'Memorial', 'Attraction']}
2. {'place': 'Bailey-Prouty Playground', 'activity': 'outdoor recreation', 'types': ['Entity', 'Attraction', 'Park']}
3. {'place': 'Turtle Boy', 'activity': 'outdoor recreation', 'types': ['Entity', 'Artwork', 'Attraction']}
4. {'place': 'Indian Amphitheater', 'activity': 'outdoor recreation', 'types': ['Entity', 'Theatre', 'Attraction']}
5. {'place': 'Boynton Park trails', 'activity': 'outdoor recreation', 'types': ['Entity', 'Information', 'Attraction']}
6. {'place': 'Hiking trails', 'activity': 'outdoor recreation', 'types': ['Entity', 'Information', 'Attraction']}
7. {'place': 'Bicycle Trails', 'activity': 'outdoor recreation', 'types': ['Entity', 'Information', 'Attraction']}
8. {'place': 'Cristoforo Colombo', 'activity': 'outdoor recreation', 'types': ['Entity', 'Monument']}
9. {'place': 'East Side Trail Start', 'activity': 'outdoor recreation', 'types': ['Entity', 'Information', 'Attraction']}
10. {'place': 'East Side Trail End', 'activity': 'outdoor recreation', 'types': ['Entity', 'Information', 'Attraction']}
   ... and 10 more results

#### 19. Find places to view art in Boston
**Natural Language Query**: *Find places to view art in Boston*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Boston"})
                MATCH (poi)-[:OFFERS_ACTIVITY|KNOWN_FOR]->(feature)
                WHERE feature.name IS NOT NULL 
                  AND (toLower(feature.name) CONTAINS 'art' 
                       OR toLower(feature.name) CONTAINS 'gallery'
                       OR toLower(feature.name) CONTAINS 'museum')
                RETURN poi.name as place, feature.name as feature, labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'place': 'Boston Center for the Arts', 'feature': 'viewing art', 'types': ['Entity', 'ArtsCentre']}
2. {'place': 'Boston Center for the Arts', 'feature': 'Arts education', 'types': ['Entity', 'ArtsCentre']}
3. {'place': 'Boston Center for the Arts', 'feature': 'Visual and performing arts', 'types': ['Entity', 'ArtsCentre']}
4. {'place': 'Boston Center for the Arts', 'feature': 'Affordable workspaces for artists', 'types': ['Entity', 'ArtsCentre']}
5. {'place': 'Community Art Center', 'feature': 'youth arts programs', 'types': ['Entity', 'ArtsCentre']}
6. {'place': 'Babcock Arboretum', 'feature': 'outdoor tree & plant museum', 'types': ['Entity', 'PicnicSite']}
7. {'place': 'Statler Fountain', 'feature': 'Art Deco style', 'types': ['Entity', 'Artwork', 'Attraction']}
8. {'place': 'Vose Galleries LLC', 'feature': 'viewing art', 'types': ['Entity', 'Attraction', 'Gallery']}
9. {'place': 'Pellas Gallery', 'feature': 'viewing art', 'types': ['Entity', 'Attraction', 'Gallery']}
10. {'place': 'Arden Gallery', 'feature': 'viewing art', 'types': ['Entity', 'Attraction', 'Gallery']}
   ... and 10 more results

#### 20. Where can I get seafood in Salem?
**Natural Language Query**: *Where can I get seafood in Salem?*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Salem"})
                WHERE r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'seafood'
                RETURN r.name as restaurant, r.website as website, r.phone as phone
                ORDER BY r.name
                LIMIT 15
```
**Result**: 1 results
- restaurant: Dire Wolf Tavern
- website: None
- phone: None

#### 21. Find vegetarian-friendly restaurants
**Natural Language Query**: *Find vegetarian-friendly restaurants*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)
                WHERE r.vegetarianFriendly = true 
                   OR r.servesVegetarianFood = true
                   OR r.cuisine IS NOT NULL AND toLower(r.cuisine) IN ['vegetarian', 'vegan']
                OPTIONAL MATCH (r)-[:LOCATED_IN]->(city:City)
                RETURN r.name as restaurant, city.name as city, r.cuisine as cuisine
                LIMIT 20
```
**Result**: 0 results

#### 22. What's open on Sunday in Cambridge?
**Natural Language Query**: *What's open on Sunday in Cambridge?*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
                MATCH (poi)-[:OPENING_HOURS]->(hours)
                WHERE hours.name IS NOT NULL 
                  AND (hours.name CONTAINS 'Sunday' OR hours.name CONTAINS 'Su'
                       OR hours.name CONTAINS '7' OR hours.name CONTAINS 'Sun')
                RETURN poi.name as place, hours.name as hours, labels(poi) as types
                LIMIT 20
```
**Result**: 20 results
1. {'place': 'Burns Playground', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Attraction', 'Park']}
2. {'place': 'John Harvard Statue', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Memorial', 'Artwork']}
3. {'place': 'Compton Gallery', 'hours': 'Monday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Tuesday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Wednesday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Thursday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Friday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Saturday: 10:00\u202fAM\u2009–\u20094:00\u202fPM; Sunday: 10:00\u202fAM\u2009–\u20094:00\u202fPM', 'types': ['Entity', 'Attraction', 'Gallery']}
4. {'place': 'List Visual Arts Center', 'hours': 'Monday: Closed; Tuesday: 12:00\u2009–\u20096:00\u202fPM; Wednesday: 12:00\u2009–\u20097:00\u202fPM; Thursday: 12:00\u2009–\u20097:00\u202fPM; Friday: 12:00\u2009–\u20096:00\u202fPM; Saturday: 12:00\u2009–\u20096:00\u202fPM; Sunday: 12:00\u2009–\u20096:00\u202fPM', 'types': ['Entity', 'ArtsCentre']}
5. {'place': 'Harvard Museum of Natural History', 'hours': 'Monday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Tuesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Wednesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Thursday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Friday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Saturday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Sunday: 9:00\u202fAM\u2009–\u20095:00\u202fPM', 'types': ['Entity', 'Museum', 'Attraction']}
6. {'place': 'Harvard Museum of Natural History', 'hours': 'Mo-Su 09:00-17:00', 'types': ['Entity', 'Museum', 'Attraction']}
7. {'place': 'Harvard Geological and Mineral Museum', 'hours': 'Monday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Tuesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Wednesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Thursday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Friday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Saturday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Sunday: 9:00\u202fAM\u2009–\u20095:00\u202fPM', 'types': ['Entity', 'Museum', 'Attraction']}
8. {'place': 'MIT campus map', 'hours': 'Monday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Tuesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Wednesday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Thursday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Friday: 9:00\u202fAM\u2009–\u20095:00\u202fPM; Saturday: Closed; Sunday: Closed', 'types': ['Entity', 'Information', 'Attraction']}
9. {'place': 'J.P. Licks', 'hours': 'Mo-Th 09:00-23:00, Fr-Sa 09:00-00:000, Su 10:00-23:00', 'types': ['Entity', 'AmenityIceCream']}
10. {'place': 'J.P. Licks', 'hours': 'Monday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Tuesday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Wednesday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Thursday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Friday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Saturday: 9:00\u202fAM\u2009–\u200911:00\u202fPM; Sunday: 10:00\u202fAM\u2009–\u200911:00\u202fPM', 'types': ['Entity', 'AmenityIceCream']}
   ... and 10 more results

#### 23. Find places open 24 hours in Boston
**Natural Language Query**: *Find places open 24 hours in Boston*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:LOCATED_IN]->(city:City {name: "Boston"})
                MATCH (poi)-[:OPENING_HOURS]->(hours)
                WHERE hours.name IS NOT NULL 
                  AND (hours.name CONTAINS '24 hours' OR hours.name CONTAINS '24:00'
                       OR hours.name CONTAINS 'Open 24')
                RETURN poi.name as place, hours.name as hours, labels(poi) as types
                LIMIT 15
```
**Result**: 15 results
1. {'place': 'Leif Ericson', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Memorial', 'Attraction']}
2. {'place': 'William Ellery Channing Statue', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Artwork', 'Attraction']}
3. {'place': 'Green Hill Historic District', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Attraction', 'Park']}
4. {'place': "J.J. Foley's Cafe", 'hours': 'Mo-Su 00:00-02:00, 10:30-24:00', 'types': ['Entity', 'Bar', 'Attraction']}
5. {'place': 'Fort Andrews', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Closed', 'types': ['Entity', 'Fort']}
6. {'place': "Dunkin'", 'hours': 'Mo-Fr 06:30-16:00; Sa 07:00-14:00; Su 00:00-24:00', 'types': ['Entity', 'FastFood']}
7. {'place': 'HI Boston', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Hostel']}
8. {'place': 'Paul Revere Statue', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Artwork', 'Attraction']}
9. {'place': 'Omni Parker House', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Attraction', 'TourismHotel']}
10. {'place': 'Copley Square Hotel', 'hours': 'Monday: Open 24 hours; Tuesday: Open 24 hours; Wednesday: Open 24 hours; Thursday: Open 24 hours; Friday: Open 24 hours; Saturday: Open 24 hours; Sunday: Open 24 hours', 'types': ['Entity', 'Attraction', 'TourismHotel']}
   ... and 5 more results

#### 24. What attractions are near Faneuil Hall?
**Natural Language Query**: *What attractions are near Faneuil Hall?*
**Cypher Query**:
```cypher
MATCH (poi1:Entity {name: "Faneuil Hall"})-[:LOCATED_IN]->(city:City)
                MATCH (poi2:Entity:Attraction)-[:LOCATED_IN]->(city)
                WHERE poi1 <> poi2
                  AND poi1.latitude IS NOT NULL AND poi1.longitude IS NOT NULL
                  AND poi2.latitude IS NOT NULL AND poi2.longitude IS NOT NULL
                WITH poi1, poi2, 
                     6371 * 2 * asin(sqrt(
                        sin(radians(poi1.latitude - poi2.latitude) / 2) ^ 2 +
                        cos(radians(poi2.latitude)) *
                        cos(radians(poi1.latitude)) *
                        sin(radians(poi1.longitude - poi2.longitude) / 2) ^ 2
                     )) AS distance_km
                WHERE distance_km <= 2
                RETURN poi2.name as attraction, distance_km, labels(poi2) as types
                ORDER BY distance_km
                LIMIT 15
```
**Result**: 15 results
1. {'attraction': 'Ancient and Honorable Artillery Company Museum', 'distance_km': 0.01295899642161287, 'types': ['Entity', 'Museum', 'Attraction']}
2. {'attraction': 'Samuel Adams', 'distance_km': 0.044535755580047555, 'types': ['Entity', 'Artwork', 'Attraction']}
3. {'attraction': 'Salty Dog', 'distance_km': 0.04755262397456473, 'types': ['Restaurant', 'Entity', 'Attraction']}
4. {'attraction': 'Samuel Adams Taproom', 'distance_km': 0.04862025829016322, 'types': ['Entity', 'Bar', 'Attraction']}
5. {'attraction': 'Anthem', 'distance_km': 0.06501945648271769, 'types': ['Restaurant', 'Entity', 'Attraction']}
6. {'attraction': 'Salty Dog Seafood Grille & Bar', 'distance_km': 0.06715604474821286, 'types': ['Restaurant', 'Entity', 'Attraction']}
7. {'attraction': "Bertucci's", 'distance_km': 0.08162464625169047, 'types': ['Restaurant', 'Entity', 'Attraction']}
8. {'attraction': 'Boston Chowda', 'distance_km': 0.08459546710809435, 'types': ['Restaurant', 'Entity', 'Attraction']}
9. {'attraction': "Clarke's", 'distance_km': 0.08932789475880906, 'types': ['Restaurant', 'Entity', 'Attraction']}
10. {'attraction': 'Blackstone Grill', 'distance_km': 0.10329678421326685, 'types': ['Restaurant', 'Entity', 'Attraction']}
   ... and 5 more results

#### 25. Show me places with parking
**Natural Language Query**: *Show me places with parking*
**Cypher Query**:
```cypher
MATCH (poi:Entity)
                WHERE poi.parking = 'yes' OR poi.parkingOptions IS NOT NULL
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)
                RETURN poi.name as place, city.name as city, labels(poi) as types
                LIMIT 20
```
**Result**: 2 results
1. {'place': 'The Eliot Hotel', 'city': 'Boston', 'types': ['Entity', 'Attraction', 'TourismHotel']}
2. {'place': None, 'city': 'Provincetown', 'types': ['Entity', 'CampPitch']}

#### 26. What annual events happen in Massachusetts?
**Natural Language Query**: *What annual events happen in Massachusetts?*
**Cypher Query**:
```cypher
MATCH (poi:Entity)-[:HOSTS_ANNUAL_EVENT]->(event)
                OPTIONAL MATCH (poi)-[:LOCATED_IN]->(city:City)-[:IN_STATE]->(state:State)
                WHERE state.name = 'Massachusetts' OR state.name = 'MA' OR state.name = 'Ma'
                RETURN poi.name as venue, event.name as annual_event, city.name as city
                LIMIT 15
```
**Result**: 15 results
1. {'venue': 'American Repertory Theater', 'annual_event': 'Theater productions', 'city': 'Cambridge'}
2. {'venue': 'Lizard Lounge', 'annual_event': 'open mic night (Monday)', 'city': 'Cambridge'}
3. {'venue': 'Lizard Lounge', 'annual_event': 'poetry slam (Sunday)', 'city': 'Cambridge'}
4. {'venue': 'Co|So: Copley Society of Art', 'annual_event': 'Fresh Paint auction', 'city': 'Boston'}
5. {'venue': 'Boston Marathon Finish Line', 'annual_event': 'Boston Marathon', 'city': 'Boston'}
6. {'venue': 'TD Garden', 'annual_event': 'Beanpot college hockey tournament', 'city': 'Boston'}
7. {'venue': 'TD Garden', 'annual_event': 'Hockey East Championships', 'city': 'Boston'}
8. {'venue': 'Alumni Stadium', 'annual_event': 'Football games (annual)', 'city': 'Boston'}
9. {'venue': 'Prospect Hill Tower', 'annual_event': 'American Revolutionary War reenactment flag-raising ceremony', 'city': 'Boston'}
10. {'venue': 'Boston Opera House', 'annual_event': 'Broadway shows', 'city': 'Boston'}
   ... and 5 more results

#### 27. Find highly rated restaurants in Somerville
**Natural Language Query**: *Find highly rated restaurants in Somerville*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Somerville"})
                OPTIONAL MATCH (r)-[:RATED_AS]->(rating)
                WHERE rating.name IS NOT NULL 
                  AND (rating.name CONTAINS '4' OR rating.name CONTAINS '5'
                       OR toLower(rating.name) CONTAINS 'excellent'
                       OR toLower(rating.name) CONTAINS 'high')
                RETURN r.name as restaurant, rating.name as rating
                ORDER BY r.name
                LIMIT 15
```
**Result**: 15 results
1. {'restaurant': "Alfredo's Italian Kitchen", 'rating': None}
2. {'restaurant': "Angelina's Pizzeria", 'rating': None}
3. {'restaurant': 'Avenue kitchen + bar', 'rating': None}
4. {'restaurant': 'Ball Square Cafe', 'rating': None}
5. {'restaurant': 'Barra', 'rating': None}
6. {'restaurant': 'Beacon Street Pizza', 'rating': None}
7. {'restaurant': 'Boston Burger Company', 'rating': None}
8. {'restaurant': 'Broadway Eatery', 'rating': None}
9. {'restaurant': 'Bronwyn', 'rating': None}
10. {'restaurant': 'Buk Kyung 북경반점（新）', 'rating': None}
   ... and 5 more results

#### 28. Find Italian restaurants with outdoor seating in Boston
**Natural Language Query**: *Find Italian restaurants with outdoor seating in Boston*
**Cypher Query**:
```cypher
MATCH (r:Restaurant)-[:LOCATED_IN]->(city:City {name: "Boston"})
                WHERE (r.cuisine IS NOT NULL AND toLower(r.cuisine) CONTAINS 'italian')
                  AND (r.outdoorSeating = true OR r.outdoor_seating = 'yes')
                RETURN r.name as restaurant, r.website as website
                ORDER BY r.name
                LIMIT 15
```
**Result**: 0 results

#### 29. Show me free, wheelchair accessible parks in Cambridge
**Natural Language Query**: *Show me free, wheelchair accessible parks in Cambridge*
**Cypher Query**:
```cypher
MATCH (p:Park)-[:LOCATED_IN]->(city:City {name: "Cambridge"})
                WHERE (p.fee = 'no' OR p.fee IS NULL)
                  AND (p.wheelchair = 'yes' OR p.wheelchair_accessible = true)
                RETURN p.name as park, p.wheelchair as wheelchair_access
                LIMIT 15
```
**Result**: 2 results
1. {'park': 'Hoyt Field', 'wheelchair_access': 'yes'}
2. {'park': 'Wilder-Lee Park', 'wheelchair_access': 'yes'}

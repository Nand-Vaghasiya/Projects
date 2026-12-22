-- Healthcare financing in India | SQLite 3.37 or later
-- Run the complete file in a fresh SQLite connection.
-- Example: sqlite3 -header -column :memory: < India_Healthcare_Financing.sql
-- Input data are embedded. All objects are temporary and removed at the end.
-- Run the statements through Q8 before the final rollback to explore the views.
-- Spending is nominal INR. Shares use 0 to 100, unlike the Excel fraction format.
-- Source [1] Table 1, rows 2, 5, 6 and 8. Fiscal years use the starting year.
-- https://nhsrcindia.org/sites/default/files/2026-11/NHA%20Report%202023-24.pdf#page=40
-- Source [2] Table A.6, two pages. FY 2023-24, selected locations.
-- https://nhsrcindia.org/sites/default/files/2026-11/NHA%20Report%202023-24.pdf#page=86
-- Source [3] Lok Sabha question 966, pp. 3-4. FY 2019-20 to 2022-23 combined.
-- https://sansad.in/getFile/loksabhaquestions/annex/1714/AU966.pdf?source=pqals#page=4
-- The PM-JAY amounts are authorisations. No settled claims appear here.

SAVEPOINT india_financing_study;

CREATE TEMP TABLE hf_years (
    fy INTEGER PRIMARY KEY CHECK(fy BETWEEN 2013 AND 2023),
    total_pc INTEGER NOT NULL CHECK(total_pc > 0),
    govt_pct REAL NOT NULL CHECK(govt_pct BETWEEN 0 AND 100),
    oop_pct REAL NOT NULL CHECK(oop_pct BETWEEN 0 AND 100),
    private_ins_pct REAL NOT NULL CHECK(private_ins_pct BETWEEN 0 AND 100)
) STRICT, WITHOUT ROWID;
INSERT INTO hf_years VALUES
    (2013, 3638, 28.6, 64.2, 3.4),
    (2014, 3826, 29, 62.6, 3.7),
    (2015, 4116, 30.6, 60.6, 4.2),
    (2016, 4381, 32.4, 58.7, 4.7),
    (2017, 4297, 40.8, 48.8, 5.8),
    (2018, 4470, 40.6, 48.2, 6.6),
    (2019, 4863, 41.4, 47.1, 7),
    (2020, 5436, 42.8, 44.4, 7.3),
    (2021, 6602, 48, 39.4, 7.4),
    (2022, 6373, 43.7, 43.4, 9.2),
    (2023, 6801, 43.5, 42.7, 10.2);

CREATE TEMP TABLE hf_states (
    location TEXT PRIMARY KEY CHECK(length(trim(location)) > 0),
    total_pc INTEGER NOT NULL CHECK(total_pc > 0),
    oop_pc INTEGER NOT NULL CHECK(oop_pc BETWEEN 0 AND total_pc),
    oop_pct REAL NOT NULL CHECK(oop_pct BETWEEN 0 AND 100)
) STRICT, WITHOUT ROWID;
INSERT INTO hf_states VALUES
    ('Assam', 3832, 1332, 34.8),
    ('Andhra Pradesh', 8147, 4362, 53.5),
    ('Bihar', 2338, 1099, 47),
    ('Chhattisgarh', 4936, 1589, 32.2),
    ('Gujarat', 5722, 2176, 38),
    ('Haryana', 8235, 3153, 38.3),
    ('Jammu and Kashmir', 5337, 1789, 33.5),
    ('Jharkhand', 4254, 2497, 58.7),
    ('Karnataka', 7734, 2208, 28.5),
    ('Kerala', 13605, 8870, 65.2),
    ('Madhya Pradesh', 4210, 1947, 46.2),
    ('Maharashtra', 9074, 3522, 38.8),
    ('Odisha', 6418, 2424, 37.8),
    ('Punjab', 6671, 4052, 60.7),
    ('Rajasthan', 5605, 2281, 40.7),
    ('Tamil Nadu', 6582, 2577, 39.1),
    ('Uttar Pradesh', 5090, 3413, 67.1),
    ('Uttarakhand', 6273, 1678, 26.7),
    ('West Bengal', 6924, 4362, 63),
    ('Telangana', 7706, 2917, 37.9),
    ('Himachal Pradesh', 9739, 4254, 43.7);

CREATE TEMP TABLE hf_pm (
    location TEXT PRIMARY KEY CHECK(length(trim(location)) > 0),
    admissions INTEGER NOT NULL CHECK(admissions > 0),
    authorised_inr INTEGER NOT NULL CHECK(authorised_inr >= 0)
) STRICT, WITHOUT ROWID;
INSERT INTO hf_pm VALUES
    ('Andaman and Nicobar Islands', 1950, 59111221),
    ('Andhra Pradesh', 4036484, 93715500000),
    ('Arunachal Pradesh', 2554, 43653855),
    ('Assam', 591116, 9121327210),
    ('Bihar', 562765, 5789541655),
    ('Chandigarh', 26819, 203106139),
    ('Chhattisgarh', 3300090, 35233665580),
    ('DNH and DD', 92431, 609558446),
    ('Goa', 1087, 25239450),
    ('Gujarat', 3428904, 70600880941),
    ('Haryana', 697764, 9358679746),
    ('Himachal Pradesh', 182173, 2260943577),
    ('Jammu and Kashmir', 754863, 12349671760),
    ('Jharkhand', 1425276, 16066493310),
    ('Karnataka', 4529792, 40885880146),
    ('Kerala', 4929266, 47076095206),
    ('Ladakh', 5691, 90635465),
    ('Lakshadweep', 466, 13660950),
    ('Madhya Pradesh', 2490207, 39790962111),
    ('Maharashtra', 793452, 20200918405),
    ('Manipur', 91773, 1200529633),
    ('Meghalaya', 578374, 4788729794),
    ('Mizoram', 81712, 955134277),
    ('Nagaland', 35546, 625322913),
    ('Puducherry', 40434, 298729402),
    ('Punjab', 1435224, 17308688659),
    ('Rajasthan', 4219095, 33421594612),
    ('Sikkim', 10687, 93856145),
    ('Tamil Nadu', 8624478, 48566978344),
    ('Telangana', 830459, 17844727985),
    ('Tripura', 203439, 1733802097),
    ('Uttar Pradesh', 1912429, 24195002841),
    ('Uttarakhand', 676618, 12740607809);

-- Q1. National trend and year-over-year change. The first difference is null.
CREATE TEMP VIEW hf_trend AS
SELECT *, total_pc * oop_pct / 100.0 AS estimated_oop_pc,
       oop_pct - LAG(oop_pct) OVER (ORDER BY fy) AS change_pp
FROM hf_years;
SELECT fy, total_pc, govt_pct, oop_pct, private_ins_pct,
       ROUND(estimated_oop_pc, 2) AS estimated_oop_pc,
       ROUND(change_pp, 1) AS annual_change_pp
FROM hf_trend ORDER BY fy;

-- Q2. Explain the change by updating total spending first, then the share.
-- The split depends on this order. The net change does not.
SELECT ROUND(b.oop_pct-a.oop_pct, 1) AS share_change_pp,
       ROUND((b.total_pc-a.total_pc)*a.oop_pct/100.0, 3) AS total_effect_inr,
       ROUND(b.total_pc*(b.oop_pct-a.oop_pct)/100.0, 3) AS share_effect_inr,
       ROUND(b.estimated_oop_pc-a.estimated_oop_pc, 3) AS net_change_inr
FROM hf_trend AS a CROSS JOIN hf_trend AS b
WHERE a.fy=2013 AND b.fy=2023;

-- Q3. Least-squares regression with intercept, calculated from centred sums.
CREATE TEMP VIEW hf_fit AS
WITH spans(first_fy) AS (VALUES (2013),(2019)),
centred AS (
    SELECT s.first_fy, y.fy-AVG(y.fy) OVER w AS x,
           y.oop_pct-AVG(y.oop_pct) OVER w AS y
    FROM spans s JOIN hf_years y ON y.fy >= s.first_fy
    WINDOW w AS (PARTITION BY s.first_fy)
)
SELECT first_fy, COUNT(*) AS n,
       SUM(x*y)/NULLIF(SUM(x*x),0) AS slope_pp,
       SUM(x*y)*SUM(x*y)/NULLIF(SUM(x*x)*SUM(y*y),0) AS r_squared
FROM centred GROUP BY first_fy;
SELECT first_fy, n, ROUND(slope_pp,4) AS pp_per_year,
       ROUND(r_squared,4) AS r_squared FROM hf_fit ORDER BY first_fy;

-- Q4. State comparisons use the published national share, not a state average.
CREATE TEMP VIEW hf_gaps AS
SELECT s.*, s.oop_pct-y.oop_pct AS gap_pp
FROM hf_states s JOIN hf_years y ON y.fy=2023;
SELECT location, total_pc, oop_pc, oop_pct, ROUND(gap_pp,1) AS gap_pp
FROM hf_gaps ORDER BY gap_pp DESC, location;

-- Q5. Compare the direct amount and financing share on the same basis.
SELECT b.oop_pc-a.oop_pc AS haryana_minus_gujarat_inr,
       ROUND(100.0*(b.oop_pc-a.oop_pc)/a.oop_pc,1) AS pct_above_gujarat,
       ROUND(b.oop_pct-a.oop_pct,1) AS share_gap_pp
FROM hf_states a CROSS JOIN hf_states b
WHERE a.location='Gujarat' AND b.location='Haryana';

-- Q6. Count admissions rather than unique people. Use the pooled weighted mean.
CREATE TEMP VIEW hf_totals AS
SELECT SUM(admissions) AS n, SUM(authorised_inr) AS amount FROM hf_pm;
CREATE TEMP VIEW hf_mix AS
SELECT p.*, 1.0*p.authorised_inr/p.admissions AS mean_inr,
       100.0*p.admissions/t.n AS volume_pct, 100.0*p.authorised_inr/t.amount AS value_pct
FROM hf_pm p CROSS JOIN hf_totals t;
SELECT location, admissions, authorised_inr, ROUND(mean_inr,2) AS mean_inr,
       ROUND(volume_pct,4) AS volume_pct, ROUND(value_pct,4) AS value_pct
FROM hf_mix ORDER BY admissions DESC, location;

-- Q7. Quantify how including Gujarat in the benchmark affects the comparison.
SELECT ROUND(g.mean_inr,2) AS gujarat_inr,
       ROUND(1.0*t.amount/t.n,2) AS pooled_inr,
       ROUND(1.0*(t.amount-g.authorised_inr)/(t.n-g.admissions),2) AS other_32_inr,
       ROUND(100*(g.mean_inr*t.n/t.amount-1),1) AS pct_above_pooled,
       ROUND(100*(g.mean_inr*(t.n-g.admissions)/(t.amount-g.authorised_inr)-1),1) AS pct_above_others
FROM hf_mix g CROSS JOIN hf_totals t WHERE location='Gujarat';

-- Q8. Source controls. Every row should return zero exceptions.
-- Allow half a rupee on each per-capita amount and 0.05 points on the share.
-- A row fails when the two rounding intervals do not overlap.
CREATE TEMP VIEW hf_checks AS
SELECT 'Year coverage' AS test, ABS(COUNT(*)-11) AS exceptions FROM hf_years
UNION ALL SELECT 'State coverage', ABS(COUNT(*)-21) FROM hf_states
UNION ALL SELECT 'PM-JAY coverage', ABS(COUNT(*)-33) FROM hf_pm
UNION ALL SELECT 'State share rounding', COUNT(*) FROM hf_states
    WHERE 100.0*(oop_pc-0.5)/(total_pc+0.5) > oop_pct+0.05
       OR 100.0*(oop_pc+0.5)/(total_pc-0.5) < oop_pct-0.05
UNION ALL SELECT 'Admission count difference', ABS(n-46593418) FROM hf_totals
UNION ALL SELECT 'Authorised INR difference', ABS(amount-567269229684) FROM hf_totals
UNION ALL SELECT 'Unbalanced shares', COUNT(*) FROM (
    SELECT SUM(volume_pct) AS vol, SUM(value_pct) AS val FROM hf_mix
) WHERE ABS(vol-100)>0.000001 OR ABS(val-100)>0.000001;
SELECT * FROM hf_checks;

ROLLBACK TO india_financing_study;
RELEASE india_financing_study;

# Healthcare financing in India

How can households pay a smaller share of health spending and still spend more per person? How much does Gujarat’s own admission volume affect the benchmark used to assess its hospital funding?

**[Read the two-page research brief](India_Healthcare_Financing_Brief.pdf)** · [Download the Excel workbook](https://github.com/Nand-Vaghasiya/Projects/raw/refs/heads/main/india-healthcare-financing/India_Healthcare_Financing.xlsx) · [Explore the SQL](India_Healthcare_Financing.sql)

## Findings

| Question | Evidence | Interpretation |
| --- | --- | --- |
| Did direct payments fall? | From FY 2013–14 to FY 2023–24, households’ out-of-pocket share fell from 64.2% to 42.7%. Estimated spending per person rose from ₹2,336 to ₹2,904 in current rupees. | The total grew enough to offset the smaller share. Assessing affordability also requires inflation and income data. |
| How do states compare? | In FY 2023–24, Gujarat and Haryana differed by only 0.3 percentage points in household share. Haryana’s direct spending was ₹977 higher per person. | A hospital evaluating a location should examine local fees, incomes and service use alongside the financing share. |
| Which benchmark should a hospital use? | Under PM-JAY, Gujarat’s mean authorised amount was ₹20,590 per admission. The pooled mean fell from ₹12,175 to ₹11,506 when Gujarat was excluded. | For comparison with other locations, exclude Gujarat from the reference group. A like-for-like comparison also needs the mix of procedures. |

## Reproduce the results

In Excel, select a location in **B8** on the **States** and **PMJAY** tabs. The two menus work independently. The **India** sheet compares the 11-year and five-year linear trends. The **Sources** sheet maps each input range to a publication and table.

The SQL file includes the data. Run it from this folder with SQLite 3.37 or later.

```sh
sqlite3 -header -column :memory: < India_Healthcare_Financing.sql
```

Queries 1–3 cover national spending and regression. Queries 4–5 compare 21 states and union territories. Queries 6–7 calculate weighted mean authorisations across 33 reporting locations and repeat the comparison excluding Gujarat. Query 8 checks coverage, rounding, shares and totals. Each of its seven exception counts should be zero.

## Sources and scope

- [National Health Accounts Estimates for India 2023–24, Table 1](https://nhsrcindia.org/sites/default/files/2026-11/NHA%20Report%202023-24.pdf#page=40) and [Table A.6](https://nhsrcindia.org/sites/default/files/2026-11/NHA%20Report%202023-24.pdf#page=86). National estimates use the published national series. The state comparison covers only the locations listed in Table A.6.
- [Lok Sabha question 966, Annexure I, 8 December 2023](https://sansad.in/getFile/loksabhaquestions/annex/1714/AU966.pdf?source=pqals#page=4). The 46,593,418 authorised admissions cover FY 2019–20 through FY 2022–23 combined. One patient may account for several admissions.
- [Ministry of Health and Family Welfare, 23 March 2026](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2243769&lang=2&reg=48). The ministry describes claim settlement windows. The approvals data alone cannot establish amounts paid to hospitals or payment delays.

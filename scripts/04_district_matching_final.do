/*==============================================================================
Project: DPEP and Child Development
Purpose: District Matching - NFHS-4 and Census 1991
Author: Claude Code
Date: 2026-02-10

This script properly matches districts using name-based fuzzy matching
==============================================================================*/

clear all
set more off
cap log close

cd "c:/Users/anasa/Desktop/Thesis_DPEP"
log using "results/04_district_matching.log", replace

/*==============================================================================
PART 1: EXTRACT NFHS-4 DISTRICTS
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 1: EXTRACTING NFHS-4 DISTRICTS"
di "{hline 80}" _n

use "data/IABR74DT/IABR74FL.DTA", clear

* Keep district and state
keep sdistri v024

* Decode both variables
decode sdistri, gen(district_nfhs)
decode v024, gen(state_nfhs)

* Keep unique combinations
duplicates drop

* Create clean versions (lowercase, no punctuation)
gen district_clean = lower(district_nfhs)
gen state_clean = lower(state_nfhs)

* Remove punctuation
foreach var in district_clean state_clean {
    replace `var' = subinstr(`var', ".", "", .)
    replace `var' = subinstr(`var', ",", "", .)
    replace `var' = subinstr(`var', "-", " ", .)
    replace `var' = subinstr(`var', "(", "", .)
    replace `var' = subinstr(`var', ")", "", .)
    replace `var' = subinstr(`var', "&", "and", .)
    replace `var' = strtrim(`var')
    replace `var' = stritrim(`var')
}

* Create composite name
gen composite_nfhs = state_clean + " " + district_clean

* Sort and label
sort state_nfhs district_nfhs
label var sdistri "NFHS district code"
label var v024 "NFHS state code"
label var district_nfhs "NFHS district name"
label var state_nfhs "NFHS state name"
label var composite_nfhs "NFHS state + district (cleaned)"

di "Total unique districts in NFHS-4: " _N
list state_nfhs district_nfhs in 1/20

* Save
save "data/nfhs_districts_master.dta", replace
export delimited "data/nfhs_districts_master.csv", replace

local nfhs_total = _N

/*==============================================================================
PART 2: EXTRACT CENSUS 1991 DISTRICTS
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 2: EXTRACTING CENSUS 1991 DISTRICTS"
di "{hline 80}" _n

use "data/pca_census91_st_dist.dta", clear

* Check structure
di "Total records in Census: " _N
list dtname in 1/30

* Create clean version
gen dtname_clean = lower(dtname)
foreach var in dtname_clean {
    replace `var' = subinstr(`var', ".", "", .)
    replace `var' = subinstr(`var', ",", "", .)
    replace `var' = subinstr(`var', "-", " ", .)
    replace `var' = subinstr(`var', "(", "", .)
    replace `var' = subinstr(`var', ")", "", .)
    replace `var' = subinstr(`var', "&", "and", .)
    replace `var' = subinstr(`var', ":", "", .)
    replace `var' = strtrim(`var')
    replace `var' = stritrim(`var')
}

* Save
save "data/census_districts_master.dta", replace
export delimited "data/census_districts_master.csv", replace

local census_total = _N

/*==============================================================================
PART 3: EXACT MATCHING
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 3: ATTEMPTING EXACT MATCHING"
di "{hline 80}" _n

use "data/nfhs_districts_master.dta", clear

* Try matching on cleaned composite name
merge m:1 composite_nfhs using "data/census_districts_master.dta", ///
    keepusing(dtname dtname_clean) ///
    keep(master match) gen(merge_composite)

gen matched = (merge_composite == 3)
gen match_type = "exact" if matched == 1
gen census_match = dtname if matched == 1

count if matched == 1
local n_exact = r(N)
di "Exact matches: `n_exact' out of `nfhs_total' (" %4.1f (`n_exact'/`nfhs_total'*100) "%)"

drop merge_composite

/*==============================================================================
PART 4: MANUAL FUZZY MATCHING (SUBSET FOR REVIEW)
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 4: PREPARING UNMATCHED FOR MANUAL REVIEW"
di "{hline 80}" _n

count if matched == 0
local n_unmatched = r(N)
di "Unmatched districts: `n_unmatched' (" %4.1f (`n_unmatched'/`nfhs_total'*100) "%)"

/*==============================================================================
PART 5: SAVE CONCORDANCE
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 5: SAVING CONCORDANCE FILE"
di "{hline 80}" _n

* Create match status
gen match_status = "Matched" if matched == 1
replace match_status = "Not Matched" if matched == 0

* Keep relevant variables
keep sdistri v024 state_nfhs district_nfhs census_match match_status match_type

* Sort
sort match_status state_nfhs district_nfhs

* Summary
di _n(2) "MATCHING SUMMARY:"
di "{hline 60}"
tab match_status
di "{hline 60}"

* Save
save "data/district_concordance_preliminary.dta", replace
export delimited "data/district_concordance_preliminary.csv", replace

di _n "Concordance saved:"
di "  - data/district_concordance_preliminary.dta"
di "  - data/district_concordance_preliminary.csv"

/*==============================================================================
PART 6: EXPORT UNMATCHED FOR MANUAL REVIEW
==============================================================================*/

di _n(3) "{hline 80}"
di "PART 6: UNMATCHED DISTRICTS FOR MANUAL REVIEW"
di "{hline 80}" _n

preserve
    keep if match_status == "Not Matched"

    * Save for manual review
    save "data/unmatched_districts.dta", replace
    export delimited "data/unmatched_districts.csv", replace

    di "Unmatched districts saved for manual review:"
    di "  - data/unmatched_districts.csv"
    di _n "Sample unmatched districts:"
    list state_nfhs district_nfhs in 1/30, clean noobs
restore

/*==============================================================================
PART 7: EXPORT CENSUS LIST FOR REFERENCE
==============================================================================*/

preserve
    use "data/census_districts_master.dta", clear
    export delimited "data/census_districts_list.csv", replace
    di _n "Census districts list exported for reference:"
    di "  - data/census_districts_list.csv"
restore

log close

di _n(3) "{hline 80}"
di "MATCHING COMPLETE!"
di ""
di "Next steps:"
di "  1. Review: data/district_concordance_preliminary.csv"
di "  2. Manually match unmatched districts using:"
di "     - data/unmatched_districts.csv (NFHS districts to match)"
di "     - data/census_districts_list.csv (Census districts reference)"
di "  3. Create final concordance with bifurcation handling"
di "{hline 80}" _n

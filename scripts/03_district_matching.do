/*==============================================================================
Project: DPEP and Child Development - Replication
Purpose: Name-based fuzzy matching of NFHS-4 and Census 1991 districts
Author: Claude Code
Date: 2026-02-10

STRATEGY:
1. Extract and clean district names from both datasets
2. Create standardized names (lowercase, remove punctuation, trim)
3. Attempt exact matching first
4. Fuzzy match unmatched districts
5. Create concordance file for manual review
==============================================================================*/

clear all
set more off
set maxvar 10000

* Set working directory
cd "c:/Users/anasa/Desktop/Thesis_DPEP"

* Create log file
cap log close
log using "results/03_district_matching.log", replace

/*==============================================================================
STEP 1: EXTRACT AND CLEAN NFHS-4 DISTRICT NAMES
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 1: EXTRACTING NFHS-4 DISTRICT NAMES"
di "{hline 80}" _n

use "data/IABR74DT/IABR74FL.DTA", clear

* Keep only district and state identifiers
keep sdistri sstate

* Remove duplicates
duplicates drop

* Decode to get names
decode sdistri, gen(district_nfhs_raw)
decode sstate, gen(state_nfhs_raw)

* Create composite name (state + district)
gen name_composite_raw = state_nfhs_raw + " " + district_nfhs_raw

* Clean names: lowercase, remove special chars, trim spaces
gen district_clean = lower(district_nfhs_raw)
gen state_clean = lower(state_nfhs_raw)
gen name_composite_clean = lower(name_composite_raw)

* Remove punctuation and extra spaces
foreach var of varlist *_clean {
    replace `var' = subinstr(`var', ".", "", .)
    replace `var' = subinstr(`var', ",", "", .)
    replace `var' = subinstr(`var', "-", " ", .)
    replace `var' = subinstr(`var', "(", "", .)
    replace `var' = subinstr(`var', ")", "", .)
    replace `var' = subinstr(`var', "&", "and", .)
    replace `var' = strtrim(`var')
    replace `var' = stritrim(`var')
}

* Keep relevant variables
keep sdistri sstate district_nfhs_raw state_nfhs_raw name_composite_raw ///
     district_clean state_clean name_composite_clean

* Label variables
label var sdistri "NFHS district code"
label var sstate "NFHS state code"
label var district_nfhs_raw "NFHS district name (original)"
label var state_nfhs_raw "NFHS state name (original)"
label var name_composite_raw "NFHS composite name (original)"
label var district_clean "NFHS district name (cleaned)"
label var state_clean "NFHS state name (cleaned)"
label var name_composite_clean "NFHS composite name (cleaned)"

* Sort and display
sort state_nfhs_raw district_nfhs_raw
di "Total unique districts in NFHS-4: " _N
list state_nfhs_raw district_nfhs_raw in 1/30, clean

* Save
save "data/nfhs_districts_cleaned.dta", replace
export delimited "data/nfhs_districts_cleaned.csv", replace

local nfhs_count = _N
di _n "NFHS-4 districts extracted: `nfhs_count'"

/*==============================================================================
STEP 2: EXTRACT AND CLEAN CENSUS 1991 DISTRICT NAMES
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 2: EXTRACTING CENSUS 1991 DISTRICT NAMES"
di "{hline 80}" _n

use "data/pca_census91_st_dist.dta", clear

* Check structure
di "Total observations in Census 1991: " _N
di _n "First 10 observations:"
list dtname in 1/10, clean

* Keep only name variable (and any literacy vars for later)
keep dtname

* Create clean version
gen census_name_raw = dtname
gen census_name_clean = lower(dtname)

* Remove punctuation and extra spaces
replace census_name_clean = subinstr(census_name_clean, ".", "", .)
replace census_name_clean = subinstr(census_name_clean, ",", "", .)
replace census_name_clean = subinstr(census_name_clean, "-", " ", .)
replace census_name_clean = subinstr(census_name_clean, "(", "", .)
replace census_name_clean = subinstr(census_name_clean, ")", "", .)
replace census_name_clean = subinstr(census_name_clean, "&", "and", .)
replace census_name_clean = subinstr(census_name_clean, ":", "", .)
replace census_name_clean = strtrim(census_name_clean)
replace census_name_clean = stritrim(census_name_clean)

* Label variables
label var dtname "Census 1991 district name (original)"
label var census_name_raw "Census district name (raw)"
label var census_name_clean "Census district name (cleaned)"

* Sort and display
sort census_name_raw
di "Total districts in Census 1991: " _N
list census_name_raw in 1/30, clean

* Save
save "data/census_districts_cleaned.dta", replace
export delimited "data/census_districts_cleaned.csv", replace

local census_count = _N
di _n "Census 1991 districts extracted: `census_count'"

/*==============================================================================
STEP 3: EXACT MATCHING (COMPOSITE NAME)
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 3: ATTEMPTING EXACT MATCH ON CLEANED NAMES"
di "{hline 80}" _n

* Load NFHS districts
use "data/nfhs_districts_cleaned.dta", clear

* Generate match ID
gen match_id = _n
gen match_type = ""
gen census_match = ""

* Save for merging
tempfile nfhs_temp
save `nfhs_temp'

* Load Census districts
use "data/census_districts_cleaned.dta", clear
tempfile census_temp
save `census_temp'

* Back to NFHS
use `nfhs_temp', clear
gen matched = 0

* Try exact match on composite name
merge m:1 name_composite_clean using `census_temp', ///
    keepusing(census_name_raw census_name_clean) ///
    keep(master match) gen(merge_exact)

replace matched = 1 if merge_exact == 3
replace match_type = "exact_composite" if merge_exact == 3
replace census_match = census_name_raw if merge_exact == 3
drop merge_exact

count if matched == 1
local exact_matches = r(N)
di _n "Exact matches (composite): `exact_matches' out of `nfhs_count'"
di "Match rate: " %4.1f (`exact_matches'/`nfhs_count'*100) "%"

/*==============================================================================
STEP 4: EXACT MATCHING (DISTRICT NAME ONLY) - FOR UNMATCHED
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 4: EXACT MATCH ON DISTRICT NAME ONLY (UNMATCHED DISTRICTS)"
di "{hline 80}" _n

* For unmatched, try matching on district name only
preserve
    keep if matched == 0

    merge m:1 district_clean using `census_temp', ///
        keepusing(census_name_raw census_name_clean) ///
        keep(master match) gen(merge_district)

    list district_nfhs_raw census_name_raw if merge_district == 3, clean

    local district_only_matches = r(N)
    di _n "Additional exact matches (district only): `district_only_matches'"
restore

* Apply district-only matches
merge m:1 district_clean using `census_temp', ///
    keepusing(census_name_raw census_name_clean) ///
    keep(master match) gen(merge_district) update

replace matched = 1 if merge_district == 3 & matched == 0
replace match_type = "exact_district_only" if merge_district == 3 & match_type == ""
replace census_match = census_name_raw if merge_district == 3 & census_match == ""
drop merge_district

count if matched == 1
local total_exact = r(N)
di _n "Total exact matches: `total_exact' out of `nfhs_count'"
di "Match rate: " %4.1f (`total_exact'/`nfhs_count'*100) "%"

count if matched == 0
local unmatched = r(N)
di "Remaining unmatched: `unmatched'"

/*==============================================================================
STEP 5: PREPARE FUZZY MATCHING FOR UNMATCHED DISTRICTS
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 5: PREPARING FUZZY MATCH FOR UNMATCHED DISTRICTS"
di "{hline 80}" _n

* Save current progress
save "data/matching_progress.dta", replace

* Extract unmatched NFHS districts
preserve
    keep if matched == 0
    keep match_id sdistri sstate district_nfhs_raw state_nfhs_raw ///
         name_composite_clean district_clean

    save "data/nfhs_unmatched.dta", replace
    export delimited "data/nfhs_unmatched.csv", replace

    local n_unmatched = _N
    di "Unmatched NFHS districts saved: `n_unmatched'"
    list district_nfhs_raw state_nfhs_raw in 1/30, clean
restore

* Create Census lookup for fuzzy matching
use `census_temp', clear
gen census_id = _n
save "data/census_for_fuzzy.dta", replace

/*==============================================================================
STEP 6: MANUAL FUZZY MATCHING USING STRING SIMILARITY
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 6: FUZZY MATCHING (STRING SIMILARITY)"
di "{hline 80}" _n

* Note: This uses basic string comparison
* For each unmatched NFHS district, find best Census match

use "data/nfhs_unmatched.dta", clear

if _N > 0 {
    gen census_match_fuzzy = ""
    gen similarity_score = .
    gen match_method = ""

    local n_unmatched = _N

    * Load census names into mata for faster processing
    preserve
        use "data/census_for_fuzzy.dta", clear
        local n_census = _N
        levelsof census_name_clean, local(census_names)
    restore

    * For each unmatched NFHS district
    forvalues i = 1/`n_unmatched' {

        local nfhs_name = name_composite_clean[`i']
        local nfhs_dist = district_clean[`i']

        * Find best match using substring matching
        local best_match = ""
        local best_score = 0

        foreach census_name of local census_names {

            * Calculate simple similarity (presence of common words)
            local score = 0

            * If census name contains NFHS district name
            if strpos("`census_name'", "`nfhs_dist'") > 0 {
                local score = `score' + 10
            }

            * If NFHS composite contains census name words
            if strpos("`nfhs_name'", "`census_name'") > 0 {
                local score = `score' + 5
            }

            * Update best match
            if `score' > `best_score' {
                local best_match = "`census_name'"
                local best_score = `score'
            }
        }

        * Save best match if found
        if `best_score' > 0 {
            replace census_match_fuzzy = "`best_match'" in `i'
            replace similarity_score = `best_score' in `i'
            replace match_method = "fuzzy_substring" in `i'
        }

        * Progress indicator
        if mod(`i', 10) == 0 {
            di "." _continue
        }
    }

    di _n "Fuzzy matching complete"

    * Show fuzzy matches
    list district_nfhs_raw census_match_fuzzy similarity_score ///
        if census_match_fuzzy != "", clean

    count if census_match_fuzzy != ""
    local fuzzy_matches = r(N)
    di _n "Potential fuzzy matches found: `fuzzy_matches'"

    * Save fuzzy matches for review
    save "data/fuzzy_matches.dta", replace
    export delimited "data/fuzzy_matches.csv", replace
}
else {
    di "All districts matched exactly! No fuzzy matching needed."
}

/*==============================================================================
STEP 7: CREATE MASTER CONCORDANCE FILE FOR REVIEW
==============================================================================*/

di _n(3) "{hline 80}"
di "STEP 7: CREATING MASTER CONCORDANCE FILE"
di "{hline 80}" _n

use "data/matching_progress.dta", clear

* Add fuzzy matches if they exist
cap merge 1:1 match_id using "data/fuzzy_matches.dta", ///
    keepusing(census_match_fuzzy similarity_score match_method) ///
    nogen update

* Consolidate matches
replace census_match = census_match_fuzzy if matched == 0 & census_match_fuzzy != ""
replace match_type = match_method if matched == 0 & match_method != ""
replace matched = 2 if matched == 0 & census_match_fuzzy != "" // 2 = fuzzy match

* Create status variable
gen match_status = "Not Matched" if matched == 0
replace match_status = "Exact Match" if matched == 1
replace match_status = "Fuzzy Match - REVIEW" if matched == 2

* Order variables
order match_id sdistri sstate district_nfhs_raw state_nfhs_raw ///
      census_match match_status match_type similarity_score

* Sort
sort match_status state_nfhs_raw district_nfhs_raw

* Summary statistics
di _n(2) "{hline 80}"
di "MATCHING SUMMARY:"
di "{hline 80}"
tab match_status
di "{hline 80}"

count if match_status == "Exact Match"
local n_exact = r(N)
count if match_status == "Fuzzy Match - REVIEW"
local n_fuzzy = r(N)
count if match_status == "Not Matched"
local n_unmatched = r(N)

di _n "Total NFHS-4 districts: `nfhs_count'"
di "Exact matches: `n_exact' (" %4.1f (`n_exact'/`nfhs_count'*100) "%)"
di "Fuzzy matches (need review): `n_fuzzy' (" %4.1f (`n_fuzzy'/`nfhs_count'*100) "%)"
di "Not matched: `n_unmatched' (" %4.1f (`n_unmatched'/`nfhs_count'*100) "%)"
di "{hline 80}"

* Save concordance
save "data/district_concordance_preliminary.dta", replace
export delimited "data/district_concordance_preliminary.csv", replace

* Show unmatched districts
di _n(2) "{hline 80}"
di "UNMATCHED DISTRICTS (need manual matching):"
di "{hline 80}"
list state_nfhs_raw district_nfhs_raw if match_status == "Not Matched", ///
    clean noobs

* Show fuzzy matches that need review
di _n(2) "{hline 80}"
di "FUZZY MATCHES (need manual verification):"
di "{hline 80}"
list state_nfhs_raw district_nfhs_raw census_match similarity_score ///
    if match_status == "Fuzzy Match - REVIEW", clean noobs

log close

di _n(3) "{hline 80}"
di "MATCHING COMPLETE!"
di ""
di "Output files created:"
di "  1. data/district_concordance_preliminary.dta"
di "  2. data/district_concordance_preliminary.csv"
di "  3. results/03_district_matching.log"
di ""
di "Next steps:"
di "  1. Review fuzzy matches in the CSV file"
di "  2. Manually match remaining unmatched districts"
di "  3. Identify bifurcated districts (new districts post-1991)"
di "{hline 80}" _n

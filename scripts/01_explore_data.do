/*==============================================================================
Project: DPEP and Child Development - Replication
Purpose: Explore NFHS-4 and Census 1991 data structure
Author: Claude Code
Date: 2026-02-10
==============================================================================*/

clear all
set more off
set maxvar 10000

* Set working directory
cd "c:/Users/anasa/Desktop/Thesis_DPEP"

* Create log file
cap log close
log using "results/01_explore_data.log", replace

/*==============================================================================
PART 1: EXPLORE NFHS-4 BIRTH RECODE DATA
==============================================================================*/

di _n(3) "{hline 80}"
di "EXPLORING NFHS-4 BIRTH RECODE DATA"
di "{hline 80}" _n

use "data/IABR74DT/IABR74FL.DTA", clear

* Basic info
describe, short
di _n "Total observations: " _N

* Check district identifiers
di _n(2) "{hline 60}"
di "DISTRICT IDENTIFIER VARIABLES:"
di "{hline 60}"

* Look for district-related variables
lookfor district
lookfor state
lookfor sdistrict
lookfor v024

* Check what district variables exist and their labels
ds v0*, alpha
foreach var of varlist v0* {
    local lab : variable label `var'
    if regexm("`lab'", "[Dd]istrict") | regexm("`lab'", "[Ss]tate") {
        di "`var': `lab'"
    }
}

* Count unique districts and states
cap confirm variable v024
if !_rc {
    di _n "Variable v024 (typically district):"
    codebook v024, compact
    tab v024, m
}

cap confirm variable sdist
if !_rc {
    di _n "Variable sdist (district):"
    codebook sdist, compact
}

cap confirm variable sstate
if !_rc {
    di _n "Variable sstate (state):"
    codebook sstate, compact
}

* Get district and state names if they exist
cap decode v024, gen(district_name_nfhs)
cap decode sdist, gen(district_name_nfhs2)
cap decode sstate, gen(state_name_nfhs)

* List first 20 districts
di _n(2) "{hline 60}"
di "SAMPLE OF DISTRICT NAMES IN NFHS-4:"
di "{hline 60}"
preserve
    cap keep if !mi(district_name_nfhs)
    cap bysort district_name_nfhs: keep if _n==1
    cap list district_name_nfhs state_name_nfhs in 1/20, clean noobs
restore

* Count unique districts
preserve
    cap keep if !mi(district_name_nfhs)
    cap bysort district_name_nfhs: keep if _n==1
    cap count
    di _n "Total unique districts in NFHS-4: " r(N)
restore

/*==============================================================================
PART 2: EXPLORE CENSUS 1991 DATA
==============================================================================*/

di _n(3) "{hline 80}"
di "EXPLORING CENSUS 1991 DATA"
di "{hline 80}" _n

use "data/pca_census91_st_dist.dta", clear

* Basic info
describe, short
di _n "Total observations (districts): " _N

* Look at all variables
describe

* Check for literacy variables
di _n(2) "{hline 60}"
di "LOOKING FOR LITERACY VARIABLES:"
di "{hline 60}"
lookfor literacy
lookfor female
lookfor literate

* Check for district/state names
di _n(2) "{hline 60}"
di "DISTRICT AND STATE IDENTIFIERS:"
di "{hline 60}"
lookfor district
lookfor state
lookfor name

* List first 20 districts with key variables
di _n(2) "{hline 60}"
di "SAMPLE OF DISTRICTS IN CENSUS 1991:"
di "{hline 60}"
list in 1/20

* Summary statistics
summarize

* Count districts and states
preserve
    cap bysort state*: gen state_count = _N
    cap bysort state*: keep if _n==1
    cap count
    di _n "Total unique states in Census 1991: " r(N)
restore

di _n "Total districts in Census 1991: " _N

/*==============================================================================
PART 3: EXPLORE SHRUG DATA (might have concordance)
==============================================================================*/

di _n(3) "{hline 80}"
di "EXPLORING SHRUG PCA 1991 DATA"
di "{hline 80}" _n

* Check the district-level file
use "data/shrug-pca91-dta/pc91_pca_clean_pc91dist.dta", clear

describe, short
di _n "Total observations: " _N

* Look at variables
describe

* Look for district names and literacy
lookfor district
lookfor literacy
lookfor name

* Sample data
list in 1/10

/*==============================================================================
SAVE DISTRICT LISTS FOR REVIEW
==============================================================================*/

di _n(3) "{hline 80}"
di "CREATING DISTRICT NAME LISTS FOR MATCHING"
di "{hline 80}" _n

* Extract NFHS-4 district list
use "data/IABR74DT/IABR74FL.DTA", clear
cap decode v024, gen(district_name_nfhs)
cap decode sstate, gen(state_name_nfhs)
cap keep district_name_nfhs state_name_nfhs v024 sstate
cap duplicates drop
cap count
di "NFHS-4 unique districts: " r(N)
cap save "data/temp_nfhs_districts.dta", replace

* Extract Census 1991 district list
use "data/pca_census91_st_dist.dta", clear
cap keep *district* *state* *literacy* *name*
cap count
di "Census 1991 districts: " r(N)
cap save "data/temp_census_districts.dta", replace

log close

di _n(3) "{hline 80}"
di "EXPLORATION COMPLETE!"
di "Please review the log file: results/01_explore_data.log"
di "{hline 80}" _n

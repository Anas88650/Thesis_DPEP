/*==============================================================================
Project: DPEP and Child Development - Replication
Purpose: Extract and clean district names from NFHS-4 and Census 1991
Author: Claude Code
Date: 2026-02-10
==============================================================================*/

clear all
set more off

* Set working directory
cd "c:/Users/anasa/Desktop/Thesis_DPEP"

* Create log file
cap log close
log using "results/02_extract_districts.log", replace

/*==============================================================================
PART 1: EXTRACT NFHS-4 DISTRICT LIST
==============================================================================*/

di _n(3) "{hline 80}"
di "EXTRACTING NFHS-4 DISTRICT NAMES"
di "{hline 80}" _n

use "data/IABR74DT/IABR74FL.DTA", clear

* Keep only district and state identifiers
keep sdistri sstate

* Decode to get names
decode sdistri, gen(district_name)
decode sstate, gen(state_name)

* Keep unique districts
duplicates drop

* Sort
sort state_name district_name

* Display
di "Total unique districts in NFHS-4: " _N
list state_name district_name sdistri in 1/30

* Save
save "data/nfhs_districts_raw.dta", replace
export delimited "data/nfhs_districts_raw.csv", replace

/*==============================================================================
PART 2: EXTRACT CENSUS 1991 DISTRICT LIST
==============================================================================*/

di _n(3) "{hline 80}"
di "EXTRACTING CENSUS 1991 DISTRICT NAMES"
di "{hline 80}" _n

use "data/pca_census91_st_dist.dta", clear

* Check what variables exist
describe, short
di _n "Variables in Census 1991:"
describe

* Look for state variable
lookfor state
lookfor st

* Look for literacy variables
di _n(2) "Literacy-related variables:"
lookfor literacy
lookfor female
lookfor lit

* Display first observations to see structure
list in 1/30

* Count districts
di _n "Total districts in Census 1991: " _N

/*==============================================================================
PLACEHOLDER: Will create matching after confirming variable names
==============================================================================*/

di _n(3) "{hline 80}"
di "NEXT STEP: Confirm Census 1991 variable names for:"
di "  - State name variable (stname? state?)"
di "  - Female literacy rate variable"
di "{hline 80}" _n

log close

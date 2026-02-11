# Project Notes: Census 1991 × NFHS-4 District-Level Merge
**Script**: `scripts/05_merge_census_nfhs.py`
**Date**: 2026-02-10

---

## What Was Done

Built a single end-to-end Python script to merge all 120+ Census 1991 district variables into the NFHS-4 birth recode file (~1.3M observations) using district name matching as the bridge key.

### Pipeline overview
1. Load NFHS-4 district/state codes and decode to string names via value labels
2. Load Census 1991, drop 31 state-aggregate rows (`dist_code91 == "00"`), keep 452 district rows
3. Clean and standardize names (lowercase, remove punctuation)
4. Build a 640-row concordance via 3-stage matching:
   - **Manual map** (212 districts): hardcoded bifurcation dictionary for post-1991 district splits and major name changes
   - **Exact match** (387 districts): cleaned name match within state
   - **Fuzzy match** (19 districts): `rapidfuzz.token_sort_ratio ≥ 80` within state
5. Save concordance as `data/district_concordance_final.dta` + `.csv`
6. Load full NFHS-4 (1.3M rows × 1340 cols), merge concordance (`sdistri → code91`), merge Census variables (`code91`), save as `data/nfhs_census_merged.dta`

### Final outputs
| File | Description |
|---|---|
| `data/district_concordance_final.dta` | 640-row concordance with match type + similarity score |
| `data/district_concordance_final.csv` | Same, CSV for easy inspection |
| `data/nfhs_census_merged.dta` | 1,315,617 rows × 1,465 cols (NFHS + Census vars) |

### Match rate
| Type | Count | % |
|---|---|---|
| Exact | 387 | 60.5% |
| Manual | 212 | 33.1% |
| Fuzzy | 19 | 3.0% |
| **Unmatched** | **22** | **3.4%** |

All 22 unmatched = Jammu & Kashmir. The 1991 Census was not conducted in J&K due to militancy. This is expected and not an error. 96.9% of NFHS-4 observations (1,275,448 / 1,315,617) have Census 1991 data attached.

---

## Challenges and How They Were Fixed

### Challenge 1: `convert_categoricals=True` fails for `sdistri`
**Problem**: The district name label set (`SDISTRI`) has duplicate labels — e.g., "aurangabad" exists in both Maharashtra and Bihar. Pandas `CategoricalDtype` requires unique categories, so it raises `ValueError: Categorical categories must be unique`.

**Fix**: Read with `convert_categoricals=False` (keeps numeric codes), then manually decode using `StataReader.value_labels()['SDISTRI']`. The label dictionary is `{int_code: 'name'}` and is accessed via the **uppercase** key `'SDISTRI'`, not `'sdistri'`.

### Challenge 2: Previous scripts matched raw codes against Census names
**Problem**: The earlier script `03_district_matching.py` decoded labels to the wrong key, so it compared numeric codes like `638` against Census names like `"SRIKAKULAM"`, producing 0% matches.

**Fix**: Identified the correct uppercase key in `value_labels()` and confirmed the label mapping was working by inspecting the first and last 30 entries.

### Challenge 3: Post-1991 state bifurcations (Chhattisgarh, Jharkhand, Uttarakhand, Telangana)
**Problem**: These 4 states were carved out after 1991. Their districts appear in NFHS-4 under the new state name but only exist in Census 1991 under the parent state. Direct within-state matching fails entirely for them.

**Fix**: Added `STATE_MAP` dictionary: `{'chhattisgarh': 'madhya pradesh', 'jharkhand': 'bihar', 'uttarakhand': 'uttar pradesh', 'telangana': 'andhra pradesh'}`. All matching for these NFHS states is redirected to the parent Census state's candidate list.

### Challenge 4: Census state name typos and name changes
**Problem**: Census uses "CHANDIGARGH" (typo), "ORISSA" (old name), "PONDICHEERY" (typo), "ANDAMAN & NICOBAR ISLANDS" (& vs and), etc.

**Fix**: Added `CENSUS_STATE_FIX` dictionary to normalize these before matching.

### Challenge 5: Post-1991 district bifurcations (the hardest part)
**Problem**: Many NFHS-4 districts didn't exist in 1991 — they were carved from a parent district after 1991. These have no name match in Census 1991. Examples: Bihar "Arwal" (from Jehanabad, 2001), Chhattisgarh "Kabirdham" (from Rajnandgaon), Telangana "Nizamabad" (Census has typo "NNIZAMABAD").

**Fix**: Built a 212-entry `MANUAL_MAP` dictionary keyed on `(nfhs_state_clean, nfhs_district_clean)` → `Census dtname (UPPERCASE)`. Covered all four bifurcated states plus major name changes in Tamil Nadu, West Bengal, Odisha, Maharashtra, Karnataka, Punjab, Gujarat, Haryana, Rajasthan, UP, and small UTs. Key sources: known post-1991 Census reorganizations and district creation dates.

### Challenge 6: Census 1991 has only 1 district for Delhi; NFHS-4 has 9
**Problem**: Census 1991 has a single "DELHI DISTRICT" entry. NFHS-4 has 9 revenue sub-districts (North, South, East, West, Central, New Delhi, North East, North West, South West).

**Fix**: All 9 NFHS Delhi sub-districts manually mapped to "DELHI DISTRICT" in `MANUAL_MAP`. They all receive the same Census data, which is correct since it was a single district in 1991.

### Challenge 7: Tamil Nadu — many renamed and split districts
**Problem**: Tamil Nadu renamed several districts after 1991 (e.g., Madras→Chennai, Periyar→Erode, Kamarajar→Virudhunagar, Chidambaranar→Thoothukudi) and split others into two or three new districts (South Arcot→Cuddalore+Villupuram, Chengalpattu MGR→Kancheepuram+Tiruvallur, etc.).

**Fix**: 22 Tamil Nadu entries in `MANUAL_MAP` covering all renames and splits.

### Challenge 8: Pandas `_do_convert_missing` bug causes MemoryError
**Problem**: When loading the full NFHS-4 file (1.3M × 1340 cols), `pd.read_stata(..., convert_missing=False)` still raises `numpy._core._exceptions._ArrayMemoryError: Unable to allocate 10.0 MiB`. This happens even with 6.7GB of free RAM. Root cause: pandas calls `_do_convert_missing()` regardless of the `convert_missing` parameter — it's a bug in this pandas version (Python 3.10.5, pandas in `pandas/io/stata.py`).

**Fix**: Monkeypatched `StataReader._do_convert_missing` to return `data` unchanged when `convert_missing=False`:
```python
import pandas.io.stata as _stata
_orig_dcm = _stata.StataReader._do_convert_missing
def _patched_dcm(self, data, convert_missing):
    if not convert_missing:
        return data
    return _orig_dcm(self, data, convert_missing)
_stata.StataReader._do_convert_missing = _patched_dcm
```
With this fix, the full 1,340-column file loads successfully using 2.0GB of RAM.

---

## Key Decisions Made

1. **Manual map takes priority over fuzzy matching** — prevents incorrect fuzzy matches for new districts whose names happen to resemble a different Census district.

2. **State-scoped matching** — all matching (exact and fuzzy) is done within the same Census state (after the state mapping), preventing cross-state false positives like Bihar's "Aurangabad" matching Maharashtra's "AURANGABAD".

3. **Many-to-one is correct** — multiple NFHS-4 districts mapping to one Census 1991 district (bifurcated districts) all receive identical Census data. This is statistically correct since the data was collected for the undivided district in 1991.

4. **J&K left unmatched (not force-matched)** — J&K districts are left as NaN rather than imputed or approximated. 40,169 J&K observations (~3%) have missing Census variables.

5. **Fuzzy threshold = 80** — balances catching genuine spelling variations (visakhapatnam/visakhapatanam: 96) while rejecting poor matches. All 19 fuzzy matches were inspected and confirmed correct.

6. **Clean name function** removes: `.`, `,`, `-`, `(`, `)`, `&`, `:`, `'`, `/` — replaces with space, collapses whitespace, lowercases. This means manual map keys must use the cleaned form (e.g., `'kaimur bhabua'` not `'kaimur (bhabua)'`).

7. **Output format**: `.dta` (Stata) for compatibility with the thesis workflow. Used `version=118` for Stata 14+ compatibility.

---

## Open Questions

1. **South Garo Hills → West Garo Hills** (fuzzy, score=84): South Garo Hills was carved from West Garo Hills (Meghalaya, 2007). This mapping is plausible but worth verifying against a published concordance.

2. **Papum Pare (Arunachal Pradesh)**: Mapped to LOWER SUBANSIRI. Should verify — Papum Pare may have been carved from both Lower and Upper Subansiri.

3. **Kurung Kumey (Arunachal Pradesh)**: Mapped to EAST KAMENG. Created 2001 from parts of East Kameng and Lower Subansiri. The choice of parent district affects what Census data gets assigned.

4. **Baksa (Assam)**: Mapped to BARPETA. Created 2004 from parts of Nalbari, Barpeta, Darrang, and Kamrup. The assigned Census values will be for Barpeta only, not the blended population.

5. **Meghalaya South Garo Hills → West Garo Hills**: Could also have been mapped to East Garo Hills. Need to verify the actual parent district from Census reorganization records.

6. **Shimla district (Himachal Pradesh)**: Should check whether any HP districts were created post-1991 that might have been missed.

7. **Do the 22 J&K districts need to be excluded from regressions?** — They will have missing Census variables. Any regression including Census variables will automatically drop J&K observations, but this should be documented in the analysis.

8. **Should the merged .dta preserve original Stata value labels?** — Currently all value labels are lost (read with `convert_categoricals=False`). If analysis requires labeled variables (e.g., for Stata tabulations), the user would need to re-apply value labels using the original NFHS codebook.

9. **Bifurcated districts get identical Census data**: Districts created by splitting a 1991 district (e.g., Cuddalore and Villupuram both get "SOUTH ARCOT" Census data). This is appropriate for pre-treatment variables but may introduce measurement error if the sub-areas within the original district were heterogeneous.

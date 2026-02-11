# CLAUDE.md — Project Instructions and Lessons Learned
## DPEP Thesis Project

---

## Data Loading Rules

### Reading NFHS-4 (.DTA) files

**NEVER** use `convert_categoricals=True` when reading the full NFHS-4 file or any
file with `sdistri`. The `SDISTRI` label set has duplicate values (e.g., "aurangabad"
appears in both Maharashtra and Bihar), which crashes pandas with:
```
ValueError: Categorical categories must be unique
```

**Correct pattern** for decoding district/state names:
```python
with pd.io.stata.StataReader(path) as reader:
    vl = reader.value_labels()

sdistri_labels = vl['SDISTRI']   # key is UPPERCASE
v024_labels    = vl['V024']      # key is UPPERCASE

df = pd.read_stata(path, columns=['sdistri', 'v024'], convert_categoricals=False)
df['district_name'] = df['sdistri'].map(sdistri_labels)
df['state_name']    = df['v024'].map(v024_labels)
```

### Loading the full NFHS-4 file (all 1340 columns)

Pandas has a bug where `_do_convert_missing` is called even when
`convert_missing=False`, causing a spurious `MemoryError` on large files.
**Always apply this monkeypatch before loading the full file:**

```python
import pandas.io.stata as _stata
_orig_dcm = _stata.StataReader._do_convert_missing
def _patched_dcm(self, data, convert_missing):
    if not convert_missing:
        return data
    return _orig_dcm(self, data, convert_missing)
_stata.StataReader._do_convert_missing = _patched_dcm

nfhs = pd.read_stata(path, convert_categoricals=False, convert_missing=False)
```

The full file loads in ~2GB RAM with this fix.

---

## District Matching Rules (NFHS-4 ↔ Census 1991)

When merging Census 1991 data into NFHS-4 at the district level:

### 1. State bifurcations — always handle first
Four NFHS-4 states did not exist in 1991. Their districts must be looked up
under the Census 1991 parent state:

| NFHS-4 state | Census 1991 parent state |
|---|---|
| chhattisgarh | madhya pradesh |
| jharkhand | bihar |
| uttarakhand | uttar pradesh |
| telangana | andhra pradesh |

### 2. Census state name fixes
The Census 1991 file has typos and old names that must be corrected:

| Census raw name | Correct name |
|---|---|
| CHANDIGARGH | chandigarh |
| ORISSA | odisha |
| PONDICHEERY | puducherry |
| ANDAMAN & NICOBAR ISLANDS | andaman and nicobar islands |
| DADRA & NAGAR HAVELI | dadra and nagar haveli |
| DAMAN & DIU | daman and diu |

### 3. Jammu & Kashmir — never in Census 1991
J&K was not enumerated in the 1991 Census (boycott/militancy). All 22 J&K
districts in NFHS-4 will have missing Census variables. **This is expected —
do not attempt to force-match them.**

### 4. Matching order: Manual → Exact → Fuzzy
Always run the manual bifurcation map BEFORE exact/fuzzy matching. Many new
districts have names that would fuzzy-match the wrong Census district without
the manual override.

### 5. Delhi
Census 1991 has a single "DELHI DISTRICT". NFHS-4 has 9 sub-districts.
All 9 must be manually mapped to "DELHI DISTRICT".

### 6. The full manual map is in `scripts/05_merge_census_nfhs.py`
212 manual mappings are documented there, covering all post-1991 district
splits and major name changes across all states.

---

## General Python/Pandas Notes

- **Windows console encoding**: avoid Unicode characters like `→` in print
  statements. Use `->` instead. The cp1252 codec will crash on these characters.
- **Stata value label keys are UPPERCASE** in `reader.value_labels()` even if
  the column name is lowercase (e.g., column `sdistri` → key `'SDISTRI'`).
- **Chunked reading works** if the full-file monkeypatch is not sufficient:
  `pd.read_stata(path, convert_categoricals=False, chunksize=50000)` succeeds
  even when loading the full file at once fails.

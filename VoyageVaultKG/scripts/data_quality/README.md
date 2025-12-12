# Data Quality Scripts

Scripts to fix data quality issues and maintain data integrity.

## Available Scripts

### Normalization

#### `fix_normalization_issues.py`
Fixes data normalization problems.
- Standardizes formats
- Fixes inconsistencies
- Normalizes values

**Usage:**
```bash
python3 scripts/data_quality/fix_normalization_issues.py
```

#### `check_city_state_normalization.py`
Checks city and state normalization status.
- Reports normalization issues
- Shows inconsistencies

**Usage:**
```bash
python3 scripts/data_quality/check_city_state_normalization.py
```

### Duplicate Handling

#### `find_duplicate_cities.py`
Finds duplicate city nodes.
- Identifies duplicates
- Reports potential merges

**Usage:**
```bash
python3 scripts/data_quality/find_duplicate_cities.py
```

#### `merge_duplicate_cities.py`
Merges duplicate city nodes.
- Combines duplicate cities
- Preserves relationships
- Updates properties

**Usage:**
```bash
python3 scripts/data_quality/merge_duplicate_cities.py
```

### Relationship Fixes

#### `ensure_poi_city_relationships.py`
Ensures all POIs have LOCATED_IN relationships to cities.
- Creates missing relationships
- Verifies all connections

**Usage:**
```bash
python3 scripts/data_quality/ensure_poi_city_relationships.py
```

#### `fix_incorrect_city_relationships.py`
Fixes incorrect city relationships.
- Corrects wrong relationships
- Updates connections

**Usage:**
```bash
python3 scripts/data_quality/fix_incorrect_city_relationships.py
```

#### `link_missing_city_relationships.py`
Links missing city relationships.
- Creates missing LOCATED_IN relationships
- Connects orphaned nodes

**Usage:**
```bash
python3 scripts/data_quality/link_missing_city_relationships.py
```

### Data Updates

#### `update_missing_city_data.py`
Updates missing city data.
- Fills in missing properties
- Completes city information

**Usage:**
```bash
python3 scripts/data_quality/update_missing_city_data.py
```

## When to Use

- **After import:** Run normalization and duplicate checks
- **Before enrichment:** Ensure data quality first
- **Maintenance:** Run periodically to maintain data integrity
- **Troubleshooting:** Fix specific issues as they arise

## Prerequisites

- Neo4j database with imported data
- Configuration file: `config/neo4j_config.py`

## ⚠️ Important Notes

- **Backup first:** Always backup your database before running fix scripts
- **Test on small dataset:** Test scripts on a small subset first
- **Review changes:** Review what will be changed before applying fixes
- **Run in order:** Some scripts depend on others (check → fix)

## Recommended Workflow

1. **Check:** Run diagnostic scripts to identify issues
2. **Analyze:** Review the issues found
3. **Fix:** Run appropriate fix scripts
4. **Verify:** Re-run diagnostic scripts to confirm fixes

## Safety

Most scripts use safe operations:
- MERGE instead of CREATE (prevents duplicates)
- Conditional updates (only updates if needed)
- Transaction-based (rollback on errors)

However, always:
- Review script code before running
- Test on a backup first
- Have a database backup ready

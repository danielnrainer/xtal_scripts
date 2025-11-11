# xtal_scripts

Utility scripts for 3D ED (electron diffraction) crystallography data management and analysis.

---

## checkcif_alerts.py

CLI tool to retrieve checkCIF alert explanations from the IUCr (International Union of Crystallography) validation page.

Fetches alert codes with their Type, Purpose, and SUMMATION information from https://journals.iucr.org/services/cif/datavalidation.html

### Usage examples

- Look up a single alert code:

    python checkcif_alerts.py ABSMU01

- Look up multiple alerts with detailed SUMMATION (fetches from individual detail pages):

    python checkcif_alerts.py ABSMU01 PLAT020 --fetch-summation

- Search for alerts related to a topic:

    python checkcif_alerts.py --search "absorption"

- List all available alert codes:

    python checkcif_alerts.py --list-all

- Case-insensitive lookup:

    python checkcif_alerts.py absmu01

### Options
- --fetch-summation, -f: Fetch detailed SUMMATION from individual alert pages (slower but more complete)
- --list-all, -l: List all available alert codes
- --search, -s QUERY: Search for alerts matching query in code or purpose
- --verbose, -v: Verbose output
- --no-cache: Do not use cached data
- --refresh, -r: Force refresh from web
- --cache-info: Show cache file location

### Notes
- The script caches alert data locally in `~/.cache/checkcif_alerts.json` to speed up subsequent lookups
- Use `--fetch-summation` to retrieve the full SUMMATION text for each alert (requires fetching individual detail pages)
- Alert codes are case-insensitive
- Uses only Python standard library (no external dependencies required)

---

## cif_stripper.py

Generate "stripped" CIF files containing only essential crystallographic data (symmetry, cell parameters, atomic coordinates). Removes all metadata, experimental details, and publication information.

### Usage

Interactive mode (prompts for input):
```
python cif_stripper.py input.cif output_stripped.cif
```

With options:
```
python cif_stripper.py input.cif output.cif --no-header
python cif_stripper.py input.cif --validate-only
python cif_stripper.py --list-fields
```

As a Python module:
```python
from cif_stripper import StrippedCIFGenerator
generator = StrippedCIFGenerator()
generator.generate_stripped_cif_from_file("input.cif", "output.cif")
```

### Notes
- Fully standalone - uses only Python standard library
- Optionally includes a custom header file
- Creates minimal CIFs suitable for structure visualization and analysis

---

## cif_to_table.py

Generate crystallographic tables from CIF files for inclusion in reports. Exports data to Excel format with proper formatting.

### Usage examples

- Generate table from a single CIF file:

    python cif_to_table.py structure.cif

- Generate table from merged dataset with individual collection data:

    python cif_to_table.py m_971_973_974_978_980_981.cif --exp-root ./data

- Specify custom output filename:

    python cif_to_table.py structure.cif --output report_table.xlsx

- Skip the merged collections table:

    python cif_to_table.py merged.cif --no-merged-table

### Options
- --output, -o: Specify output Excel filename (default: `<cif_name>_table.xlsx`)
- --merged, -m: Force treat as merged dataset (auto-detected by default)
- --exp-root: Root directory containing `exp_#` folders with `.cif_od` files (default: current directory)
- --no-merged-table: Skip generating the merged collections table

### Notes
- Auto-detects merged datasets by looking for "List of Runs" in the CIF file
- For merged datasets, the script extracts experiment numbers from the CIF filename (e.g., `m_971_973_974_978_980_981.cif` → experiments 971, 973, 974, 978, 980, 981)
- Looks for corresponding `exp_#/exp_#.cif_od` files to generate the "Distinct Data Collections" table
- Outputs properly formatted Excel file with:
  - Main crystallographic data table (identification code, cell parameters, refinement statistics, etc.)
  - Optional merged collections table showing cell parameters for each individual data collection
- Requires openpyxl: `pip install openpyxl`

---

## unpaired_electrons.py

Calculate the number of unpaired electrons for elements in different oxidation states. Handles high-spin and low-spin configurations for transition metal complexes.

### Usage

Run interactively:
```
python unpaired_electrons.py
```

The script will:
- Show examples for common ions (Fe²⁺, Fe³⁺, Cu²⁺)
- Enter interactive mode where you can query any element/oxidation state
- For d-block elements, specify high-spin, low-spin, or both configurations

### Notes
- Uses only Python standard library
- Particularly useful for transition metals in crystallography
- Accounts for high-spin vs low-spin electronic configurations

---

## replace_user_tag (PowerShell & Python)

Search recursively for `experiment_results.xmlinfo` files and replace the `<__USER__>...</__USER__>` tag content. Optionally also updates `exp_*_sample.ini` files in the `[User]` section.

### Usage

**PowerShell:**
```powershell
.\replace_user_tag.ps1
```

**Python:**
```
python replace_user_tag.py
```

Both scripts will prompt for:
- Directory to search (defaults to current directory)
- Replacement user name
- Whether to also update INI files (default: no)
- Whether to create `.bak` backups (default: yes)

**Python CLI args (non-interactive):**
```
python replace_user_tag.py --dir "C:\path" --user "New User" --update-ini
```

### Notes
- **Python version** uses only standard library
- Both versions create `.bak` backups by default
- INI file updates are opt-in (must explicitly confirm)
- Updates `name="..."` line in `[User]` section of `exp_*_sample.ini` files

---
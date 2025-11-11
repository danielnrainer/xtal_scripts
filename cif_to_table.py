#!/usr/bin/env python3
"""
cif_to_table.py

Generate crystallographic tables from CIF files for inclusion in reports.
Exports data to Excel format with proper formatting.

Usage examples:
  python cif_to_table.py structure.cif --output report_table.xlsx
  python cif_to_table.py merged.cif --merged --exp-root ./data --output table.xlsx
  python cif_to_table.py structure.cif  # auto-detect merged dataset

"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, Border, Side
    from openpyxl.utils import get_column_letter
except ImportError:
    print("Error: openpyxl is required. Install with: pip install openpyxl", file=sys.stderr)
    sys.exit(1)


class CIFParser:
    """Parser for CIF (Crystallographic Information File) format."""
    
    def __init__(self, filepath: Path):
        self.filepath = filepath
        self.data = {}
        self._parse()
    
    def _parse(self):
        """Parse the CIF file and extract key-value pairs."""
        with open(self.filepath, 'r', encoding='utf-8', errors='replace') as f:
            content = f.read()
        
        # Extract data block name
        data_match = re.search(r'^data_(\S+)', content, re.MULTILINE)
        if data_match:
            self.data['_data_name'] = data_match.group(1)
        
        # Parse multiline text blocks first (format: _key\n;\ntext\n;)
        multiline_pattern = re.compile(r'^(_[\w.-]+)\s*\n;\s*\n(.*?)\n;\s*$', re.MULTILINE | re.DOTALL)
        for match in multiline_pattern.finditer(content):
            key = match.group(1)
            value = match.group(2).strip()
            self.data[key] = value
        
        # Parse simple key-value pairs (format: _key value)
        # Keys can contain letters, numbers, dots, hyphens, and underscores
        pattern = re.compile(r'^(_[\w.-]+)\s+(.+?)$', re.MULTILINE)
        for match in pattern.finditer(content):
            key = match.group(1)
            # Skip if already parsed as multiline
            if key in self.data:
                continue
            value = match.group(2).strip()
            # Remove quotes if present
            if value.startswith("'") and value.endswith("'"):
                value = value[1:-1]
            elif value.startswith('"') and value.endswith('"'):
                value = value[1:-1]
            self.data[key] = value
    
    def get(self, key: str, default: str = '?') -> str:
        """Get a value from the CIF data."""
        return self.data.get(key, default)
    
    def has_merged_runs(self) -> bool:
        """Check if this CIF contains merged data collections."""
        measurement_details = self.get('_diffrn_measurement_details', '')
        return 'List of Runs' in measurement_details
    
    def get_formula_weight(self) -> str:
        """Get formula weight with proper formatting."""
        fw = self.get('_chemical_formula_weight')
        try:
            return f"{float(fw):.3f}"
        except ValueError:
            return fw
    
    def get_radiation_info(self) -> str:
        """Get radiation type and wavelength formatted."""
        rad_type = self.get('_diffrn_radiation_probe')
        wavelength = self.get('_diffrn_radiation_wavelength')
        if rad_type != '?' and wavelength != '?':
            return f"{rad_type} (λ = {wavelength})"
        return rad_type
    
    def get_theta_range(self) -> str:
        """Get 2θ range for data collection."""
        theta_min = self.get('_diffrn_reflns_theta_min')
        theta_max = self.get('_diffrn_reflns_theta_max')
        
        if theta_min != '?' and theta_max != '?':
            try:
                # Values are in radians (theta), display as 2theta in radians
                theta_min_val = float(theta_min)
                theta_max_val = float(theta_max)
                two_theta_min = theta_min_val * 2
                two_theta_max = theta_max_val * 2
                return f"{two_theta_min:.2f} to {two_theta_max:.2f}"
            except ValueError:
                pass
        return f"{theta_min} to {theta_max}"
    
    def get_index_ranges(self) -> str:
        """Get Miller index ranges."""
        h_min = self.get('_diffrn_reflns_limit_h_min')
        h_max = self.get('_diffrn_reflns_limit_h_max')
        k_min = self.get('_diffrn_reflns_limit_k_min')
        k_max = self.get('_diffrn_reflns_limit_k_max')
        l_min = self.get('_diffrn_reflns_limit_l_min')
        l_max = self.get('_diffrn_reflns_limit_l_max')
        
        return f"{h_min} ≤ h ≤ {h_max}, {k_min} ≤ k ≤ {k_max}, {l_min} ≤ l ≤ {l_max}"
    
    def get_independent_reflections(self) -> str:
        """Get independent reflections with R values."""
        n_total = self.get('_reflns_number_total')
        rint = self.get('_diffrn_reflns_av_R_equivalents')
        rsigma = self.get('_diffrn_reflns_av_unetI/netI')
        
        return f"{n_total} [Rint = {rint}, Rsigma = {rsigma}]"
    
    def get_data_restraints_params(self) -> str:
        """Get data/restraints/parameters."""
        data = self.get('_refine_ls_number_reflns')
        restraints = self.get('_refine_ls_number_restraints')
        params = self.get('_refine_ls_number_parameters')
        
        return f"{data}/{restraints}/{params}"
    
    def get_final_r_i(self) -> str:
        """Get final R indexes for I>=2σ(I)."""
        r1 = self.get('_refine_ls_R_factor_gt')
        wr2 = self.get('_refine_ls_wR_factor_gt')
        
        return f"R1 = {r1}, wR2 = {wr2}"
    
    def get_final_r_all(self) -> str:
        """Get final R indexes for all data."""
        r1 = self.get('_refine_ls_R_factor_all')
        wr2 = self.get('_refine_ls_wR_factor_ref')
        
        return f"R1 = {r1}, wR2 = {wr2}"
    
    def get_diff_density(self) -> str:
        """Get difference density max/min."""
        max_dens = self.get('_refine_diff_density_max')
        min_dens = self.get('_refine_diff_density_min')
        
        return f"{max_dens}/{min_dens}"


def parse_cif_od(filepath: Path) -> Dict[str, str]:
    """Parse a .cif_od file to extract cell parameters for individual collections."""
    data = {}
    
    with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
        content = f.read()
    
    # Parse key-value pairs (keys can contain letters, numbers, dots, hyphens, underscores)
    pattern = re.compile(r'^(_[\w.-]+)\s+(.+?)$', re.MULTILINE)
    for match in pattern.finditer(content):
        key = match.group(1)
        value = match.group(2).strip()
        if value.startswith("'") and value.endswith("'"):
            value = value[1:-1]
        elif value.startswith('"') and value.endswith('"'):
            value = value[1:-1]
        data[key] = value
    
    return data


def find_exp_folders(root_dir: Path, cif_name: str) -> List[int]:
    """Find exp_# folders that correspond to this merged CIF file.
    
    Extract experiment numbers from CIF filename (e.g., m_971_973_974... -> [971, 973, 974, ...])
    """
    # Extract numbers from filename like "m_971_973_974_978_980_981"
    numbers = re.findall(r'\d+', cif_name)
    exp_numbers = [int(n) for n in numbers]
    
    # Verify these folders exist
    existing = []
    for num in exp_numbers:
        exp_folder = root_dir / f"exp_{num}"
        if exp_folder.exists() and exp_folder.is_dir():
            existing.append(num)
    
    return existing


def collect_merged_data(root_dir: Path, exp_numbers: List[int]) -> List[Dict[str, str]]:
    """Collect cell parameters from individual .cif_od files."""
    collections = []
    
    for exp_num in exp_numbers:
        exp_folder = root_dir / f"exp_{exp_num}"
        
        if not exp_folder.exists():
            print(f"Warning: Folder not found: {exp_folder}", file=sys.stderr)
            continue
        
        # Look for .cif_od files that start with exp_{exp_num}
        # This handles cases like exp_971.cif_od or exp_971_s1e397.cif_od
        cif_od_files = list(exp_folder.glob(f"exp_{exp_num}*.cif_od"))
        
        if not cif_od_files:
            print(f"Warning: No .cif_od file found in {exp_folder}", file=sys.stderr)
            continue
        
        if len(cif_od_files) > 1:
            print(f"Warning: Multiple .cif_od files found in {exp_folder}, using: {cif_od_files[0].name}", file=sys.stderr)
        
        cif_od_file = cif_od_files[0]
        print(f"  Loading: {cif_od_file.name}")
        data = parse_cif_od(cif_od_file)
        collections.append(data)
    
    return collections


def create_main_table(cif: CIFParser) -> List[Tuple[str, str]]:
    """Create the main crystallographic data table."""
    # Format cell parameters with uncertainty
    def format_cell_param(key):
        val = cif.get(key)
        return val.replace('(', '(') if val != '?' else val
    
    table_data = [
        ("Identification code", cif.get('_data_name', cif.data.get('_data_name', '?'))),
        ("Empirical formula", cif.get('_chemical_formula_sum')),
        ("Formula weight", cif.get_formula_weight()),
        ("Temperature/K", cif.get('_cell_measurement_temperature')),
        ("Crystal system", cif.get('_space_group_crystal_system')),
        ("Space group", cif.get('_space_group_name_H-M_alt')),
        ("a/Å", format_cell_param('_cell_length_a')),
        ("b/Å", format_cell_param('_cell_length_b')),
        ("c/Å", format_cell_param('_cell_length_c')),
        ("α/°", format_cell_param('_cell_angle_alpha')),
        ("β/°", format_cell_param('_cell_angle_beta')),
        ("γ/°", format_cell_param('_cell_angle_gamma')),
        ("Volume/Å³", format_cell_param('_cell_volume')),
        ("Z", cif.get('_cell_formula_units_Z')),
        ("ρcalcg/cm³", cif.get('_exptl_crystal_density_diffrn')),
        ("F(000)", cif.get('_exptl_crystal_F_000')),
        ("Radiation", cif.get_radiation_info()),
        ("2Θ range for data collection/°", cif.get_theta_range()),
        ("Index ranges", cif.get_index_ranges()),
        ("Reflections collected", cif.get('_diffrn_reflns_number')),
        ("Independent reflections", cif.get_independent_reflections()),
        ("Refinement theory", "kinematical"),  # Default for electron diffraction
        ("Data/restraints/parameters", cif.get_data_restraints_params()),
        ("Goodness-of-fit on F²", cif.get('_refine_ls_goodness_of_fit_ref')),
        ("Final R indexes [I>=2σ (I)]", cif.get_final_r_i()),
        ("Final R indexes [all data]", cif.get_final_r_all()),
        ("Δρmax, Δρmin (as output by Olex2.refine)", cif.get_diff_density()),
    ]
    
    return table_data


def create_merged_table(collections: List[Dict[str, str]]) -> Tuple[List[str], List[List[str]]]:
    """Create the merged collections table with cell parameters."""
    headers = [""] + [f"Collection {i+1}" for i in range(len(collections))]
    
    rows = []
    params = [
        ("a/Å", '_cell_length_a'),
        ("b/Å", '_cell_length_b'),
        ("c/Å", '_cell_length_c'),
        ("α/°", '_cell_angle_alpha'),
        ("β/°", '_cell_angle_beta'),
        ("γ/°", '_cell_angle_gamma'),
        ("Volume/Å³", '_cell_volume'),
        ("h (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_h_min', '?')}, {d.get('_diffrn_reflns_limit_h_max', '?')}"),
        ("k (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_k_min', '?')}, {d.get('_diffrn_reflns_limit_k_max', '?')}"),
        ("l (min, max)", lambda d: f"{d.get('_diffrn_reflns_limit_l_min', '?')}, {d.get('_diffrn_reflns_limit_l_max', '?')}"),
    ]
    
    for label, key_or_func in params:
        row = [label]
        for collection in collections:
            if callable(key_or_func):
                value = key_or_func(collection)
            else:
                value = collection.get(key_or_func, '?')
            row.append(value)
        rows.append(row)
    
    return headers, rows


def write_excel(output_path: Path, main_table: List[Tuple[str, str]], 
                merged_table: Optional[Tuple[List[str], List[List[str]]]] = None):
    """Write tables to Excel file with formatting."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Crystallographic Data"
    
    # Styling
    header_font = Font(bold=True)
    border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    
    # Write main table
    ws['A1'] = "Crystallographic Data"
    ws['A1'].font = Font(bold=True, size=14)
    ws.merge_cells('A1:B1')
    
    current_row = 3
    for label, value in main_table:
        ws.cell(row=current_row, column=1, value=label)
        ws.cell(row=current_row, column=2, value=value)
        ws.cell(row=current_row, column=1).font = Font(bold=True)
        ws.cell(row=current_row, column=1).border = border
        ws.cell(row=current_row, column=2).border = border
        current_row += 1
    
    # Adjust column widths
    ws.column_dimensions['A'].width = 45
    ws.column_dimensions['B'].width = 50
    
    # Write merged table if present
    if merged_table:
        headers, rows = merged_table
        
        current_row += 2
        ws.cell(row=current_row, column=1, value="Distinct Data Collections")
        ws.cell(row=current_row, column=1).font = Font(bold=True, size=14)
        
        current_row += 1
        # Write headers
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=current_row, column=col_idx, value=header)
            cell.font = header_font
            cell.border = border
            cell.alignment = Alignment(horizontal='center')
        
        # Write data rows
        current_row += 1
        for row_data in rows:
            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=current_row, column=col_idx, value=value)
                cell.border = border
                if col_idx == 1:
                    cell.font = Font(bold=True)
                else:
                    cell.alignment = Alignment(horizontal='center')
            current_row += 1
        
        # Adjust column widths for merged table
        for col_idx in range(2, len(headers) + 1):
            ws.column_dimensions[get_column_letter(col_idx)].width = 15
    
    wb.save(output_path)
    print(f"Excel file saved to: {output_path}")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description='Generate crystallographic tables from CIF files for reports',
        epilog='The script auto-detects merged datasets from "List of Runs" in the CIF.'
    )
    parser.add_argument('cif_file', type=Path, help='Input CIF file')
    parser.add_argument('--output', '-o', type=Path, help='Output Excel file (default: <cif_name>_table.xlsx)')
    parser.add_argument('--merged', '-m', action='store_true', 
                       help='Force treat as merged dataset (auto-detected by default)')
    parser.add_argument('--exp-root', type=Path, default=Path('.'),
                       help='Root directory containing exp_# folders (default: current directory)')
    parser.add_argument('--no-merged-table', action='store_true',
                       help='Skip generating the merged collections table')
    
    return parser.parse_args(argv)


def main(argv: List[str] | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    
    args = parse_args(list(argv))
    
    # Check CIF file exists
    if not args.cif_file.exists():
        print(f"Error: CIF file not found: {args.cif_file}", file=sys.stderr)
        return 1
    
    # Parse CIF file
    print(f"Parsing CIF file: {args.cif_file}")
    cif = CIFParser(args.cif_file)
    
    # Create main table
    main_table = create_main_table(cif)
    
    # Check for merged dataset
    is_merged = args.merged or cif.has_merged_runs()
    merged_table = None
    
    if is_merged and not args.no_merged_table:
        print("\n" + "="*60)
        print("Detected merged dataset (contains 'List of Runs')")
        print("="*60)
        
        # Prompt user for root directory if not already provided
        exp_root = args.exp_root
        if exp_root == Path('.'):
            print("\nTo generate the 'Distinct Data Collections' table, please provide")
            print("the root directory containing exp_# folders with .cif_od files.")
            user_input = input("Enter root directory path (or press Enter to skip): ").strip()
            
            if user_input:
                exp_root = Path(user_input)
                if not exp_root.exists():
                    print(f"Warning: Directory does not exist: {exp_root}", file=sys.stderr)
                    print("Skipping merged collections table.", file=sys.stderr)
                    exp_root = None
            else:
                print("Skipping merged collections table.")
                exp_root = None
        
        if exp_root:
            print(f"\nLooking for individual collections in: {exp_root}")
            
            # Find experiment numbers from CIF filename
            cif_stem = args.cif_file.stem
            exp_numbers = find_exp_folders(exp_root, cif_stem)
            
            if exp_numbers:
                print(f"Found {len(exp_numbers)} experiment folders: {exp_numbers}")
                collections = collect_merged_data(exp_root, exp_numbers)
                
                if collections:
                    merged_table = create_merged_table(collections)
                    print(f"Collected data from {len(collections)} individual collections")
                else:
                    print("Warning: No .cif_od files found in experiment folders", file=sys.stderr)
            else:
                print("Warning: Could not find experiment folders for merged dataset", file=sys.stderr)
                print(f"  Expected folders like: exp_971, exp_973, etc. in {exp_root}", file=sys.stderr)
    
    # Determine output filename
    if args.output:
        output_path = args.output
    else:
        output_path = args.cif_file.parent / f"{args.cif_file.stem}_table.xlsx"
    
    # Write Excel file
    write_excel(output_path, main_table, merged_table)
    
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""
Stripped CIF Generator - Create minimal CIF files with essential crystallographic data

This module provides functionality to generate "stripped" CIF files that contain only
the fundamental structural information needed for crystallographic analysis, removing
all metadata and additional information required for database deposition.

USAGE:
------
Command Line:
    # Basic usage - strip a CIF file
    python cif_stripper.py input.cif output_stripped.cif
    
    # Strip without header
    python cif_stripper.py input.cif output_stripped.cif --no-header
    
    # Use custom header file
    python cif_stripper.py input.cif output_stripped.cif --header custom_header.txt
    
    # Validate a CIF before stripping (no output file created)
    python cif_stripper.py input.cif --validate-only
    
    # List all essential fields that are retained
    python cif_stripper.py --list-fields

In Python Code:
    from cif_stripper import StrippedCIFGenerator
    
    # Create generator (optionally with header file)
    generator = StrippedCIFGenerator(header_file_path="ncs_header.txt")
    
    # Generate stripped CIF from file
    success = generator.generate_stripped_cif_from_file(
        "input.cif", 
        "output_stripped.cif",
        include_header=True
    )
    
    # Or work with CIF content directly
    with open("input.cif") as f:
        cif_content = f.read()
    
    stripped_content = generator.generate_stripped_cif(cif_content)
    
    # Validate CIF suitability for stripping
    validation = generator.validate_cif_for_stripping(cif_content)
    if validation['is_suitable']:
        print("CIF is suitable for stripping!")

WHAT GETS KEPT:
---------------
The stripped CIF contains only:
- Structure name (data_ block)
- Symmetry information (space group, cell setting, Hall symbol)
- Symmetry operators
- Unit cell parameters
- Atomic coordinates with displacement parameters

All metadata, experimental details, refinement information, publication data,
and other non-essential fields are removed.

DEPENDENCIES:
-------------
This script is fully standalone and requires only standard Python libraries.
No external packages or modules are needed.

Classes:
    CIFField: Simple container for CIF field data
    SimpleCIFParser: Minimal CIF parser for non-loop fields
    StrippedCIFGenerator: Main class for generating stripped CIF files
"""

import os
import re
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path


class CIFField:
    """Simple container for CIF field data."""
    def __init__(self, name: str, value: Optional[str] = None, is_multiline: bool = False):
        self.name = name
        self.value = value
        self.is_multiline = is_multiline


class SimpleCIFParser:
    """
    Minimal CIF parser that extracts simple key-value pairs (non-loop fields).
    Loop fields are handled separately by the StrippedCIFGenerator.
    """
    
    def parse_file(self, cif_content: str) -> Dict[str, CIFField]:
        """
        Parse a CIF file and extract non-loop fields.
        
        Args:
            cif_content: CIF file content as string
            
        Returns:
            Dictionary mapping field names to CIFField objects
        """
        fields = {}
        lines = cif_content.splitlines()
        i = 0
        
        while i < len(lines):
            line = lines[i].strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                i += 1
                continue
            
            # Skip loop constructs (handled separately)
            if line.startswith('loop_'):
                i = self._skip_loop(lines, i)
                continue
            
            # Skip data_ blocks, global_, save_ constructs
            if line.startswith(('data_', 'global_', 'save_')):
                i += 1
                continue
            
            # Parse field starting with underscore
            if line.startswith('_'):
                field = self._parse_field(lines, i)
                if field:
                    fields[field.name] = field
                    # Skip additional lines if multiline
                    if field.is_multiline:
                        i = self._find_end_of_multiline(lines, i)
                    else:
                        i += 1
                else:
                    i += 1
            else:
                i += 1
        
        return fields
    
    def _parse_field(self, lines: List[str], line_idx: int) -> Optional[CIFField]:
        """Parse a single field from CIF lines."""
        line = lines[line_idx].strip()
        
        # Split field name from value
        parts = line.split(None, 1)
        if not parts:
            return None
        
        field_name = parts[0]
        
        # No value on same line - might be multiline
        if len(parts) == 1:
            # Check if next line starts with semicolon (multiline value)
            if line_idx + 1 < len(lines) and lines[line_idx + 1].strip() == ';':
                value_lines = []
                i = line_idx + 2
                while i < len(lines):
                    if lines[i].strip() == ';':
                        break
                    value_lines.append(lines[i])
                    i += 1
                value = '\n'.join(value_lines)
                return CIFField(field_name, value, is_multiline=True)
            else:
                # Field with no value
                return CIFField(field_name, None, is_multiline=False)
        
        # Value on same line
        value = parts[1].strip()
        
        # Check for multiline indicator
        if value == ';':
            value_lines = []
            i = line_idx + 1
            while i < len(lines):
                if lines[i].strip() == ';':
                    break
                value_lines.append(lines[i])
                i += 1
            value = '\n'.join(value_lines)
            return CIFField(field_name, value, is_multiline=True)
        
        # Remove quotes if present
        if (value.startswith("'") and value.endswith("'")) or \
           (value.startswith('"') and value.endswith('"')):
            value = value[1:-1]
        
        return CIFField(field_name, value, is_multiline=False)
    
    def _skip_loop(self, lines: List[str], loop_start_idx: int) -> int:
        """Skip over a loop construct and return the next index to process."""
        i = loop_start_idx + 1  # Skip 'loop_' line
        
        # Skip field definitions (lines starting with _)
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                i += 1
                continue
            if line.startswith('_'):
                i += 1
            else:
                break
        
        # Skip data rows
        while i < len(lines):
            line = lines[i].strip()
            
            # Stop if we hit another CIF construct
            if line.startswith(('_', 'loop_', 'data_', 'global_', 'save_')):
                break
            
            i += 1
        
        return i
    
    def _find_end_of_multiline(self, lines: List[str], start_idx: int) -> int:
        """Find the line index after a multiline field ends."""
        i = start_idx + 1
        
        # Skip to opening semicolon
        while i < len(lines) and lines[i].strip() != ';':
            i += 1
        
        if i >= len(lines):
            return i
        
        # Skip to closing semicolon
        i += 1
        while i < len(lines) and lines[i].strip() != ';':
            i += 1
        
        return i + 1 if i < len(lines) else i


class StrippedCIFGenerator:
    """
    Generator for creating stripped CIF files containing only essential crystallographic data.
    
    A stripped CIF includes only the fundamental structural information:
    - Data block name
    - Symmetry information
    - Unit cell parameters  
    - Atomic coordinates and displacement parameters
    
    All metadata, experimental details, and publication information are removed.
    """
    
    # Fields to retain in stripped CIF
    ESSENTIAL_FIELDS = {
        # Symmetry information
        '_symmetry_cell_setting',
        '_symmetry_space_group_name_H-M',
        '_symmetry_space_group_name_H_M',  # Alternative format
        '_symmetry_Int_Tables_number',
        '_space_group_name_Hall',
        '_space_group_name_H-M_alt',
        '_space_group_IT_number',
        
        # Symmetry operators (loop)
        '_symmetry_equiv_pos_site_id',
        '_symmetry_equiv_pos_as_xyz',
        '_space_group_symop_operation_xyz',  # Alternative format
        '_space_group_symop_id',
        
        # Unit cell parameters
        '_cell_length_a',
        '_cell_length_b', 
        '_cell_length_c',
        '_cell_angle_alpha',
        '_cell_angle_beta',
        '_cell_angle_gamma',
        '_cell_volume',
        
        # Atomic coordinates (loop)
        '_atom_site_label',
        '_atom_site_type_symbol',
        '_atom_site_fract_x',
        '_atom_site_fract_y',
        '_atom_site_fract_z',
        '_atom_site_U_iso_or_equiv',
        '_atom_site_adp_type',  # Use adp_type instead of thermal_displace_type
        '_atom_site_thermal_displace_type',  # Also keep this variant
        
        # Anisotropic displacement parameters (loop)
        '_atom_site_aniso_label',
        '_atom_site_aniso_U_11',
        '_atom_site_aniso_U_22',
        '_atom_site_aniso_U_33',
        '_atom_site_aniso_U_23',
        '_atom_site_aniso_U_13',
        '_atom_site_aniso_U_12',
    }
    
    def __init__(self, header_file_path: Optional[str] = None):
        """
        Initialize the stripped CIF generator.
        
        Args:
            header_file_path: Optional path to a header file to include at the top of stripped CIFs
        """
        self.parser = SimpleCIFParser()
        self.header_file_path: Optional[str] = header_file_path
        self._header_content: Optional[str] = None
        
        if header_file_path and os.path.exists(header_file_path):
            self._load_header()
    
    def _load_header(self) -> None:
        """Load header content from file (safe with Optional path)."""
        if not self.header_file_path:
            return
        try:
            with open(self.header_file_path, 'r', encoding='utf-8') as f:
                self._header_content = f.read().strip()
        except Exception as e:
            print(f"Warning: Could not load header file {self.header_file_path}: {e}")
            self._header_content = None
    
    def generate_stripped_cif(self, cif_content: str, include_header: bool = True) -> str:
        """
        Generate a stripped CIF from the input CIF content.
        
        Args:
            cif_content: The original CIF content as a string
            include_header: Whether to include the NCS header (if available)
            
        Returns:
            Stripped CIF content as a string
        """
        # Parse the input CIF
        fields = self.parser.parse_file(cif_content)
        
        # Extract data block name
        data_block_name = self._extract_data_block_name(cif_content)
        
        # Filter essential fields
        essential_fields = self._filter_essential_fields(fields)
        
        # Identify and extract loops
        symmetry_loop, atom_site_loop, aniso_loop = self._extract_loops(cif_content, essential_fields)
        
        # Generate the stripped CIF content
        stripped_content = self._build_stripped_cif(
            data_block_name, essential_fields, symmetry_loop, atom_site_loop, aniso_loop, include_header
        )
        
        return stripped_content
    
    def generate_stripped_cif_from_file(self, input_file_path: str, output_file_path: str, 
                                      include_header: bool = True) -> bool:
        """
        Generate a stripped CIF from an input file and save to output file.
        
        Args:
            input_file_path: Path to the input CIF file
            output_file_path: Path where the stripped CIF will be saved
            include_header: Whether to include the NCS header (if available)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Read input file
            with open(input_file_path, 'r', encoding='utf-8') as f:
                cif_content = f.read()
            
            # Generate stripped CIF
            stripped_content = self.generate_stripped_cif(cif_content, include_header)
            
            # Write output file
            with open(output_file_path, 'w', encoding='utf-8') as f:
                f.write(stripped_content)
            
            return True
            
        except Exception as e:
            print(f"Error generating stripped CIF: {e}")
            return False
    
    def _extract_data_block_name(self, cif_content: str) -> str:
        """Extract the data block name from CIF content."""
        lines = cif_content.splitlines()
        for line in lines:
            line = line.strip()
            if line.startswith('data_'):
                return line
        return 'data_stripped'  # Default if not found
    
    def _filter_essential_fields(self, fields: Dict[str, CIFField]) -> Dict[str, CIFField]:
        """Filter fields to keep only essential ones."""
        essential = {}
        for field_name, field in fields.items():
            if field_name.lower() in {f.lower() for f in self.ESSENTIAL_FIELDS}:
                essential[field_name] = field
        return essential
    
    def _extract_loops(self, cif_content: str, essential_fields: Dict[str, CIFField]) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """
        Extract loop structures for symmetry operations, atomic coordinates, and anisotropic displacement parameters.
        
        Args:
            cif_content: Original CIF content
            essential_fields: Dictionary of essential fields
            
        Returns:
            Tuple of (symmetry_loop_content, atom_site_loop_content, aniso_loop_content)
        """
        lines = cif_content.splitlines()
        symmetry_loop = None
        atom_site_loop = None
        aniso_loop = None
        
        i = 0
        while i < len(lines):
            line = lines[i].strip()
            
            if line == 'loop_':
                # Extract the complete loop
                loop_content, lines_consumed = self._extract_single_loop(lines, i)
                
                # Determine loop type based on field names
                if self._is_symmetry_loop(loop_content):
                    symmetry_loop = loop_content
                elif self._is_aniso_loop(loop_content):
                    # Keep aniso loop as-is (all fields are essential)
                    aniso_loop = loop_content
                elif self._is_atom_site_loop(loop_content):
                    # Filter atom site loop to only include essential fields
                    atom_site_loop = self._filter_atom_site_loop(loop_content)
                
                i += lines_consumed
            else:
                i += 1
        
        return symmetry_loop, atom_site_loop, aniso_loop
    
    def _extract_single_loop(self, lines: List[str], start_index: int) -> Tuple[str, int]:
        """Extract a complete loop structure starting from loop_ keyword."""
        loop_lines = []
        i = start_index
        
        # Add the loop_ line
        loop_lines.append(lines[i])
        i += 1
        
        # Collect field names (lines starting with _)
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                loop_lines.append(lines[i])
                i += 1
                continue
            if line.startswith('_'):
                loop_lines.append(lines[i])
                i += 1
            else:
                break
        
        # Collect data rows
        while i < len(lines):
            line = lines[i].strip()
            
            # Stop if we hit another CIF construct
            if (line.startswith('_') or line.startswith('loop_') or 
                line.startswith('data_') or line.startswith('global_') or 
                line.startswith('save_')):
                break
            
            # Add the data line
            loop_lines.append(lines[i])
            i += 1
        
        return '\n'.join(loop_lines), i - start_index
    
    def _is_symmetry_loop(self, loop_content: str) -> bool:
        """Check if a loop contains symmetry operation fields."""
        symmetry_indicators = [
            '_symmetry_equiv_pos_site_id',
            '_symmetry_equiv_pos_as_xyz',
            '_space_group_symop_operation_xyz',
            '_space_group_symop_id'
        ]
        return any(indicator in loop_content for indicator in symmetry_indicators)
    
    def _is_atom_site_loop(self, loop_content: str) -> bool:
        """Check if a loop contains atomic coordinate fields."""
        # Look for the core atom site fields that define actual atomic coordinates
        core_atom_site_indicators = [
            '_atom_site_label',
            '_atom_site_type_symbol',
            '_atom_site_fract_x',
            '_atom_site_fract_y',
            '_atom_site_fract_z'
        ]
        
        # Must have at least 3 of the core fields to be considered an atom site loop
        matches = sum(1 for indicator in core_atom_site_indicators if indicator in loop_content)
        
        # Also exclude restraint loops which may contain atom_site in field names
        restraint_indicators = [
            '_restr_',
            '_restraint_',
            '_RIGU_',
            '_DELU_',
            '_SIMU_',
            '_DFIX_'
        ]
        
        # If it looks like a restraint loop, it's not an atom site loop
        if any(indicator in loop_content for indicator in restraint_indicators):
            return False
            
        return matches >= 3
    
    def _is_aniso_loop(self, loop_content: str) -> bool:
        """Check if a loop contains anisotropic displacement parameter fields."""
        aniso_indicators = [
            '_atom_site_aniso_label',
            '_atom_site_aniso_U_11',
            '_atom_site_aniso_U_22',
            '_atom_site_aniso_U_33'
        ]
        # Must have at least 3 of the aniso fields to be considered an aniso loop
        matches = sum(1 for indicator in aniso_indicators if indicator in loop_content)
        return matches >= 3
    
    def _filter_atom_site_loop(self, loop_content: str) -> str:
        """Filter atom site loop to include only essential fields in the correct order."""
        lines = loop_content.splitlines()
        
        # Essential atom site fields in the desired order
        essential_atom_fields = [
            '_atom_site_label',
            '_atom_site_type_symbol',
            '_atom_site_fract_x',
            '_atom_site_fract_y',
            '_atom_site_fract_z',
            '_atom_site_U_iso_or_equiv',
            '_atom_site_thermal_displace_type',  # Keep this as primary
            '_atom_site_adp_type'  # Also support this variant
        ]
        
        # Alternative field names that should be mapped to essential fields
        field_aliases = {}
        # Note: We now list both variants as essential, so no aliasing needed
        
        # Find the start of field definitions (after loop_)
        field_start = 1  # Skip the 'loop_' line
        
        # Collect all field names and their positions
        original_fields = []
        field_positions = {}
        
        i = field_start
        while i < len(lines):
            line = lines[i].strip()
            if not line:
                i += 1
                continue
            if line.startswith('_'):
                original_fields.append(line)
                field_positions[line.lower()] = len(original_fields) - 1
                i += 1
            else:
                break
        
        # Start of data rows
        data_start = i
        
        # Build filtered loop
        filtered_lines = ['loop_']
        
        # Add only essential fields that exist in the original loop
        present_essential_fields = []
        for field in essential_atom_fields:
            field_lower = field.lower()
            if field_lower in field_positions:
                filtered_lines.append(field)
                present_essential_fields.append((field, field_lower))
            else:
                # Check for aliases
                for alias, target in field_aliases.items():
                    if target.lower() == field_lower and alias.lower() in field_positions:
                        filtered_lines.append(field)  # Use the standard name
                        present_essential_fields.append((field, alias.lower()))
                        break
        
        # If no essential fields found, return the original loop content
        if not present_essential_fields:
            return loop_content
        
        # Process data rows
        for i in range(data_start, len(lines)):
            line = lines[i].strip()
            if not line:
                continue
            
            # Parse data row - handle quoted values properly
            data_values = []
            in_quotes = False
            current_value = ""
            quote_char = None
            
            j = 0
            while j < len(line):
                char = line[j]
                if not in_quotes:
                    if char in ("'", '"'):
                        in_quotes = True
                        quote_char = char
                        current_value = ""
                    elif char.isspace():
                        if current_value:
                            data_values.append(current_value)
                            current_value = ""
                    else:
                        current_value += char
                else:
                    if char == quote_char:
                        in_quotes = False
                        data_values.append(current_value)
                        current_value = ""
                        quote_char = None
                    else:
                        current_value += char
                j += 1
            
            # Add the last value if there is one
            if current_value:
                data_values.append(current_value)
            
            if len(data_values) >= len(present_essential_fields):
                # Extract only values for essential fields
                filtered_values = []
                for field_name, lookup_name in present_essential_fields:
                    field_pos = field_positions[lookup_name]
                    if field_pos < len(data_values):
                        filtered_values.append(data_values[field_pos])
                
                if filtered_values:
                    filtered_lines.append(' '.join(filtered_values))
        
        return '\n'.join(filtered_lines)
    
    def _build_stripped_cif(self, data_block_name: str, essential_fields: Dict[str, CIFField],
                           symmetry_loop: Optional[str], atom_site_loop: Optional[str],
                           aniso_loop: Optional[str], include_header: bool) -> str:
        """Build the final stripped CIF content."""
        lines = []
        
        # Add header if requested and available
        if include_header and self._header_content:
            lines.append(self._header_content)
            lines.append('')
        
        # Add data block name
        lines.append(data_block_name)
        lines.append('')
        
        # Add symmetry information (non-loop fields)
        symmetry_fields = self._get_symmetry_fields(essential_fields)
        if symmetry_fields:
            for field in symmetry_fields.values():
                lines.extend(self._format_field(field))
            lines.append('')
        
        # Add symmetry operations loop
        if symmetry_loop:
            lines.append(symmetry_loop.strip())
            lines.append('')
        
        # Add unit cell parameters
        cell_fields = self._get_cell_fields(essential_fields)
        if cell_fields:
            for field in cell_fields.values():
                lines.extend(self._format_field(field))
            lines.append('')
        
        # Add atomic coordinates loop
        if atom_site_loop:
            lines.append(atom_site_loop.strip())
            lines.append('')
        
        # Add anisotropic displacement parameters loop (if present)
        if aniso_loop:
            lines.append(aniso_loop.strip())
            lines.append('')
        
        # Add END marker
        lines.append('#END')
        
        return '\n'.join(lines).strip() + '\n'
    
    def _get_symmetry_fields(self, essential_fields: Dict[str, CIFField]) -> Dict[str, CIFField]:
        """Get symmetry-related fields (excluding loop fields)."""
        symmetry_field_names = {
            '_symmetry_cell_setting',
            '_symmetry_space_group_name_H-M',
            '_symmetry_space_group_name_H_M',
            '_symmetry_Int_Tables_number',
            '_space_group_name_Hall',
            '_space_group_name_H-M_alt',
            '_space_group_IT_number'
        }
        
        return {name: field for name, field in essential_fields.items() 
                if name.lower() in {f.lower() for f in symmetry_field_names}}
    
    def _get_cell_fields(self, essential_fields: Dict[str, CIFField]) -> Dict[str, CIFField]:
        """Get unit cell parameter fields."""
        cell_field_names = {
            '_cell_length_a',
            '_cell_length_b',
            '_cell_length_c',
            '_cell_angle_alpha',
            '_cell_angle_beta',
            '_cell_angle_gamma',
            '_cell_volume'
        }
        
        return {name: field for name, field in essential_fields.items()
                if name.lower() in {f.lower() for f in cell_field_names}}
    
    def _format_field(self, field: CIFField) -> List[str]:
        """Format a single field for output."""
        if field.value is None:
            return [field.name]
        
        # Check if we need multiline format
        if field.is_multiline or '\n' in str(field.value):
            return [field.name, ';', str(field.value), ';']
        else:
            # Single line format
            value = str(field.value)
            # Add quotes if needed
            if (' ' in value or value.startswith(';') or value.startswith('#') or
                value.startswith("'") or value.startswith('"')):
                value = f"'{value}'"
            
            return [f"{field.name}    {value}"]
    
    def set_header_file(self, header_file_path: str):
        """Set a new header file path and load its content."""
        self.header_file_path = header_file_path
        if not header_file_path:
            self._header_content = None
            return
        if os.path.exists(header_file_path):
            self._load_header()
        else:
            print(f"Warning: Header file {header_file_path} does not exist")
            self._header_content = None
    
    def get_essential_fields_list(self) -> List[str]:
        """Get a list of all essential field names that are retained in stripped CIFs."""
        return sorted(list(self.ESSENTIAL_FIELDS))
    
    def validate_cif_for_stripping(self, cif_content: str) -> Dict[str, Any]:
        """
        Validate if a CIF contains sufficient information for creating a meaningful stripped version.
        
        Args:
            cif_content: The CIF content to validate
            
        Returns:
            Dictionary with validation results including missing critical fields
        """
        fields = self.parser.parse_file(cif_content)
        
        # Critical fields that should be present
        critical_fields = {
            '_cell_length_a', '_cell_length_b', '_cell_length_c',
            '_atom_site_label', '_atom_site_fract_x', '_atom_site_fract_y', '_atom_site_fract_z'
        }
        
        present_fields = set(fields.keys())
        missing_critical = critical_fields - {f.lower() for f in present_fields}
        
        # Check for atomic coordinates loop
        has_atom_loop = any('_atom_site_' in field.lower() for field in present_fields)
        
        # Check for symmetry information
        has_symmetry = any('_symmetry_' in field.lower() or '_space_group_' in field.lower() 
                          for field in present_fields)
        
        result = {
            'is_suitable': len(missing_critical) == 0 and has_atom_loop,
            'missing_critical_fields': list(missing_critical),
            'has_atomic_coordinates': has_atom_loop,
            'has_symmetry_info': has_symmetry,
            'total_essential_fields_present': len(self._filter_essential_fields(fields)),
            'recommendations': []
        }
        
        if not has_atom_loop:
            result['recommendations'].append("No atomic coordinates found - stripped CIF will be incomplete")
        if not has_symmetry:
            result['recommendations'].append("No symmetry information found - consider adding space group details")
        if missing_critical:
            result['recommendations'].append(f"Missing critical fields: {', '.join(missing_critical)}")
        
        return result


def main():
    """Command-line interface for the StrippedCIFGenerator."""
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(
        description="Generate stripped CIF files containing only essential crystallographic data",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Strip a CIF file with default NCS header
  python cif_stripper.py input.cif output_stripped.cif
  
  # Strip without header
  python cif_stripper.py input.cif output_stripped.cif --no-header
  
  # Use custom header file
  python cif_stripper.py input.cif output_stripped.cif --header custom_header.txt
  
  # Validate a CIF before stripping
  python cif_stripper.py input.cif --validate-only
  
  # List essential fields
  python cif_stripper.py --list-fields
        """
    )
    
    parser.add_argument(
        'input_file',
        nargs='?',
        help='Input CIF file to strip'
    )
    
    parser.add_argument(
        'output_file', 
        nargs='?',
        help='Output file for stripped CIF'
    )
    
    parser.add_argument(
        '--header',
        help='Path to custom header file (default: ncs_header.txt in same directory)'
    )
    
    parser.add_argument(
        '--no-header',
        action='store_true',
        help='Do not include any header in the stripped CIF'
    )
    
    parser.add_argument(
        '--validate-only',
        action='store_true',
        help='Only validate the CIF for stripping suitability, do not generate output'
    )
    
    parser.add_argument(
        '--list-fields',
        action='store_true',
        help='List all essential fields that are retained in stripped CIFs'
    )
    
    args = parser.parse_args()
    
    # Handle --list-fields option
    if args.list_fields:
        print("Essential fields retained in stripped CIFs:")
        print("=" * 50)
        
        # Get the directory of this script for default header
        script_dir = Path(__file__).parent
        default_header = script_dir / "ncs_header.txt"
        generator = StrippedCIFGenerator(str(default_header) if default_header.exists() else None)
        
        essential_fields = generator.get_essential_fields_list()
        
        # Group fields by category
        symmetry_fields = [f for f in essential_fields if 'symmetry' in f.lower() or 'space_group' in f.lower()]
        cell_fields = [f for f in essential_fields if 'cell_' in f.lower()]
        atom_fields = [f for f in essential_fields if 'atom_site' in f.lower()]
        
        print(f"\nSymmetry fields ({len(symmetry_fields)}):")
        for field in symmetry_fields:
            print(f"  {field}")
        
        print(f"\nUnit cell fields ({len(cell_fields)}):")
        for field in cell_fields:
            print(f"  {field}")
        
        print(f"\nAtomic coordinate fields ({len(atom_fields)}):")
        for field in atom_fields:
            print(f"  {field}")
        
        print(f"\nTotal: {len(essential_fields)} essential fields")
        return
    
    # Require input file for other operations
    if not args.input_file:
        parser.error("Input file is required (unless using --list-fields)")
    
    if not os.path.exists(args.input_file):
        print(f"Error: Input file '{args.input_file}' does not exist")
        sys.exit(1)
    
    # Set up header file
    script_dir = Path(__file__).parent
    if args.no_header:
        header_file_path = None
    elif args.header:
        header_file_path = args.header
        if not os.path.exists(header_file_path):
            print(f"Warning: Custom header file '{header_file_path}' does not exist")
            header_file_path = None
    else:
        # Use default header
        default_header = script_dir / "ncs_header.txt"
        header_file_path = str(default_header) if default_header.exists() else None
        if not default_header.exists():
            print("Warning: Default header file 'ncs_header.txt' not found in utils directory")
    
    # Create generator
    generator = StrippedCIFGenerator(header_file_path)
    
    # Read input file
    try:
        with open(args.input_file, 'r', encoding='utf-8') as f:
            cif_content = f.read()
    except Exception as e:
        print(f"Error reading input file: {e}")
        sys.exit(1)
    
    # Validate CIF
    print(f"Analyzing CIF file: {args.input_file}")
    validation = generator.validate_cif_for_stripping(cif_content)
    
    print(f"Validation results:")
    print(f"  Suitable for stripping: {'✓' if validation['is_suitable'] else '✗'}")
    print(f"  Has atomic coordinates: {'✓' if validation['has_atomic_coordinates'] else '✗'}")
    print(f"  Has symmetry information: {'✓' if validation['has_symmetry_info'] else '✗'}")
    print(f"  Essential fields present: {validation['total_essential_fields_present']}")
    
    if validation['missing_critical_fields']:
        print(f"  Missing critical fields: {', '.join(validation['missing_critical_fields'])}")
    
    if validation['recommendations']:
        print("  Recommendations:")
        for rec in validation['recommendations']:
            print(f"    - {rec}")
    
    # Handle --validate-only option
    if args.validate_only:
        print(f"\nValidation complete. CIF is {'suitable' if validation['is_suitable'] else 'not suitable'} for stripping.")
        return

    # Determine output file path.
    # If no output was provided, default to the input file's directory and
    # use the input stem with suffix '_stripped.cif'. If the user supplies an
    # existing directory (or a path that ends with a separator), place the
    # default-named file inside that directory.
    input_path = Path(args.input_file)
    input_dir = input_path.parent
    default_name = f"{input_path.stem}_stripped.cif"

    if not args.output_file:
        output_path = input_dir / default_name
        print(f"No output file provided. Using default: {output_path}")
    else:
        candidate = Path(args.output_file)
        # If candidate is an existing directory, or looks like a directory (ends with separator), use it
        looks_like_dir = str(args.output_file).endswith(os.path.sep) or str(args.output_file).endswith('/') or str(args.output_file).endswith('\\')
        if candidate.exists() and candidate.is_dir() or looks_like_dir:
            output_path = candidate / default_name
        else:
            # Treat candidate as a file path. If it is a directory that does not exist,
            # fall back to using it as a file path (will raise on write if invalid).
            output_path = candidate

    # Ensure parent directory exists for the output (do not create unexpectedly, just warn)
    if not output_path.parent.exists():
        print(f"Warning: Output directory '{output_path.parent}' does not exist. Writing may fail.")
    
    # Generate stripped CIF
    print(f"\nGenerating stripped CIF...")
    try:
        include_header = not args.no_header and header_file_path is not None
        stripped_content = generator.generate_stripped_cif(cif_content, include_header)
        
        # Write output file (use computed output_path)
        out_path_str = str(output_path)
        with open(out_path_str, 'w', encoding='utf-8') as f:
            f.write(stripped_content)
        
        print(f"✓ Stripped CIF saved to: {out_path_str}")
        print(f"  Header included: {'✓' if include_header else '✗'}")
        print(f"  Original file size: {len(cif_content)} characters")
        print(f"  Stripped file size: {len(stripped_content)} characters")
        print(f"  Size reduction: {100 * (1 - len(stripped_content) / len(cif_content)):.1f}%")
        
    except Exception as e:
        print(f"Error generating stripped CIF: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

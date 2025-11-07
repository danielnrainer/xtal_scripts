"""
replace_user_tag.py

Search recursively for files named 'experiment_results.xmlinfo' and replace the
contents of the <__USER__>...</__USER__> tag with a user-supplied value.
Optionally also update exp_*_sample.ini files in the [User] section.

Usage (interactive):
    python replace_user_tag.py
    The script will prompt for the directory to search, the replacement string,
    whether to update INI files, and whether to create backups.

Usage (CLI args):
    python replace_user_tag.py --dir "C:\path\to\folder" --user "New User"
    python replace_user_tag.py --dir . --user "New User" --no-backup --update-ini

Behavior:
    - Finds files named exactly 'experiment_results.xmlinfo'
    - Replaces all occurrences of <__USER__>...</__USER__> (DOTALL) with the new value
    - Optionally finds exp_*_sample.ini files and updates the name="" line in [User] section
    - Creates a .bak backup of each modified file by default (disable with --no-backup)

This script uses only the Python standard library.
"""

import os
import re
import argparse
import shutil
import sys

TAG_PATTERN = re.compile(r'<__USER__>.*?</__USER__>', re.DOTALL)
INI_NAME_PATTERN = re.compile(r'^(name\s*=\s*")[^"]*(")', re.MULTILINE)


def process_file(path: str, replacement: str, backup: bool = True) -> bool:
    """Read file, replace tag content, write back. Returns True if modified."""
    with open(path, 'r', encoding='utf-8') as fh:
        content = fh.read()

    new_content = TAG_PATTERN.sub(f'<__USER__>{replacement}</__USER__>', content)

    if new_content != content:
        if backup:
            shutil.copy2(path, path + '.bak')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(new_content)
        return True
    return False


def process_ini_file(path: str, replacement: str, backup: bool = True) -> bool:
    """Replace name= line in [User] section of INI file. Returns True if modified."""
    with open(path, 'r', encoding='utf-8') as fh:
        lines = fh.readlines()
    
    modified = False
    in_user_section = False
    new_lines = []
    
    for line in lines:
        stripped = line.strip()
        if stripped == '[User]':
            in_user_section = True
            new_lines.append(line)
        elif stripped.startswith('[') and stripped.endswith(']'):
            in_user_section = False
            new_lines.append(line)
        elif in_user_section and stripped.startswith('name'):
            new_line = INI_NAME_PATTERN.sub(rf'\g<1>{replacement}\g<2>', line)
            if new_line != line:
                modified = True
            new_lines.append(new_line)
        else:
            new_lines.append(line)
    
    if modified:
        if backup:
            shutil.copy2(path, path + '.bak')
        with open(path, 'w', encoding='utf-8') as fh:
            fh.writelines(new_lines)
    
    return modified


def find_and_replace(directory: str, replacement: str, backup: bool = True, update_ini: bool = False) -> tuple:
    """Walk directory and replace tags in matching files. Returns (xmlinfo_modified, ini_modified)."""
    xmlinfo_modified = 0
    ini_modified = 0
    directory = os.path.abspath(directory)
    
    # Process experiment_results.xmlinfo files
    for root, dirs, files in os.walk(directory):
        for fn in files:
            if fn == 'experiment_results.xmlinfo':
                path = os.path.join(root, fn)
                try:
                    changed = process_file(path, replacement, backup)
                    if changed:
                        print(f"Replaced in: {path}")
                        xmlinfo_modified += 1
                    else:
                        print(f"No <__USER__> tag found or no change needed in: {path}")
                except Exception as e:
                    print(f"Error processing {path}: {e}")
    
    # Process exp_*_sample.ini files if requested
    if update_ini:
        print("\nSearching for exp_*_sample.ini files...")
        for root, dirs, files in os.walk(directory):
            for fn in files:
                if fn.startswith('exp_') and fn.endswith('_sample.ini'):
                    path = os.path.join(root, fn)
                    try:
                        changed = process_ini_file(path, replacement, backup)
                        if changed:
                            print(f"Replaced in: {path}")
                            ini_modified += 1
                        else:
                            print(f"No change needed or no [User] section in: {path}")
                    except Exception as e:
                        print(f"Error processing {path}: {e}")
    
    return xmlinfo_modified, ini_modified


def main():
    parser = argparse.ArgumentParser(description='Replace <__USER__> tags in experiment_results.xmlinfo files')
    parser.add_argument('--dir', '-d', help='Directory to search (recursive)')
    parser.add_argument('--user', '-u', help='Replacement string for the <__USER__> tag')
    parser.add_argument('--no-backup', action='store_true', help="Don't create .bak backups")
    parser.add_argument('--update-ini', action='store_true', help="Also update exp_*_sample.ini files")

    args = parser.parse_args()

    directory = args.dir
    replacement = args.user
    
    # If running interactively (no CLI args), prompt for all inputs including backup and INI update
    interactive = not args.dir or not args.user

    if not directory:
        directory = input('Enter directory to search (leave empty for current directory): ').strip() or os.getcwd()

    if not replacement:
        replacement = input('Enter replacement string for <__USER__> tag: ').strip()

    # Only prompt for INI update if running interactively and --update-ini wasn't specified
    if interactive and not args.update_ini:
        ini_prompt = input('Also update exp_*_sample.ini files? (y/N) [N]: ').strip().lower()
        update_ini = ini_prompt in ('y', 'yes')
    else:
        update_ini = args.update_ini

    # Only prompt for backup if running interactively and --no-backup wasn't specified
    if interactive and not args.no_backup:
        backup_prompt = input('Create .bak backup for each file? (Y/n) [Y]: ').strip().lower()
        backup = backup_prompt in ('', 'y', 'yes')
    else:
        backup = not args.no_backup

    if not os.path.isdir(directory):
        print(f"Error: directory does not exist: {directory}")
        sys.exit(1)

    print(f"Searching in: {directory}")
    print(f"Replacement: {replacement}")
    print(f"Update INI files: {update_ini}")
    print(f"Backups enabled: {backup}")

    xmlinfo_count, ini_count = find_and_replace(directory, replacement, backup=backup, update_ini=update_ini)
    print(f"\nDone. Modified {xmlinfo_count} experiment_results.xmlinfo file(s).")
    if update_ini:
        print(f"Modified {ini_count} exp_*_sample.ini file(s).")


if __name__ == '__main__':
    main()

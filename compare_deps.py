import subprocess
import os

def get_installed():
    try:
        # Use full path to conda if possible, or just rely on environment
        res = subprocess.run(['conda', 'list', '-n', 'finbot-env'], capture_output=True, text=True)
        if res.returncode != 0:
            print(f"DEBUG: conda list failed with return code {res.returncode}")
            print(f"DEBUG: stderr: {res.stderr}")
            return {}
        
        installed = {}
        for line in res.stdout.splitlines():
            if line.startswith('#') or not line:
                continue
            parts = line.split()
            if len(parts) >= 1:
                pkg = parts[0].strip().lower().replace('_', '-')
                installed[pkg] = parts[1] if len(parts) > 1 else "unknown"
        return installed
    except Exception as e:
        print(f"Error getting installed packages: {e}")
        return {}

def get_required(req_file):
    required = []
    if not os.path.exists(req_file):
        print(f"DEBUG: {req_file} not found")
        return []
    try:
        with open(req_file, 'r') as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                # Split on common version specifiers
                original_line = line
                for spec in ['==', '>=', '<=', '>', '<', '~=']:
                    if spec in line:
                        line = line.split(spec)[0]
                        break
                pkg = line.strip().lower().replace('_', '-')
                required.append((pkg, original_line))
        return required
    except Exception as e:
        print(f"Error reading requirements file: {e}")
        return []

installed = get_installed()
required = get_required('requirements.txt')

print(f"DEBUG: Found {len(installed)} installed packages")
print(f"DEBUG: Found {len(required)} required packages")

missing = []
for pkg, full_req in required:
    # Special cases for naming differences
    name_map = {
        'curl-cffi': 'curl-cffi',
        'curl_cffi': 'curl-cffi',
        'google-generativeai': 'google-generativeai',
        'jinja2': 'jinja2',
        'markup既safe': 'markupsafe',
    }
    
    check_pkg = name_map.get(pkg, pkg)
    
    if check_pkg not in installed:
        missing.append(full_req)

if missing:
    print("MISSING_PACKAGES:")
    for m in missing:
        print(f"- {m}")
else:
    print("ALL_DEPENDENCIES_MET")

# Also check for version mismatches (optional but good)

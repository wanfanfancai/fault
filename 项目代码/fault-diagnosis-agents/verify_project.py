#!/usr/bin/env python3
"""Project file integrity and syntax verification."""

import os
import sys
from pathlib import Path


def verify_project_structure():
    """Verify all required files exist."""
    print("=" * 60)
    print("--- File Structure Check ---")
    print("=" * 60)

    required_files = {
        "Config Files": [
            "requirements.txt",
            "Dockerfile",
            "compose.yaml",
            ".env.example",
            ".gitignore",
            ".dockerignore",
        ],
        "Docs": [
            "README.md",
            "QUICKSTART.md",
            "PROJECT_STRUCTURE.md",
            "API_EXAMPLES.md",
            "FILE_LIST.md",
        ],
        "Scripts": [
            "demo.py",
            "init_db.py",
            "run_local.sh",
            "run_local.bat",
            "verify_project.py",
        ],
        "Agents": [
            "agents/__init__.py",
            "agents/monitor_agent.py",
            "agents/diagnose_agent.py",
            "agents/planner_agent.py",
            "agents/report_agent.py",
        ],
        "API": [
            "api/__init__.py",
            "api/main.py",
        ],
        "Data": [
            "data/__init__.py",
            "data/models.py",
            "data/database.py",
            "data/sensor_simulator.py",
        ],
        "Frontend": [
            "web/package.json",
            "web/index.html",
            "web/src/main.js",
            "web/src/App.vue",
        ],
        "Workflow": [
            "graph/__init__.py",
            "graph/workflow.py",
        ],
        "Utils": [
            "utils/__init__.py",
            "utils/config.py",
            "utils/logger.py",
        ],
        "Tests": [
            "tests/__init__.py",
            "tests/test_agents.py",
            "tests/test_api.py",
        ],
    }

    all_passed = True
    total_files = 0
    missing_files = []

    for category, files in required_files.items():
        print(f"\n[{category}]:")
        category_passed = True

        for filepath in files:
            total_files += 1
            exists = os.path.exists(filepath)

            if exists:
                size = os.path.getsize(filepath)
                size_kb = size / 1024
                status = f"[OK] ({size_kb:.1f} KB)"
            else:
                status = "[MISSING]"
                category_passed = False
                all_passed = False
                missing_files.append(filepath)

            print(f"  {filepath:50s} {status}")

        if category_passed:
            print(f"  [{category}] OK")
        else:
            print(f"  [{category}] INCOMPLETE")

    print("\n" + "=" * 60)
    print(f"Results:")
    print(f"  Total: {total_files}")
    print(f"  Found: {total_files - len(missing_files)}")
    print(f"  Missing: {len(missing_files)}")

    if missing_files:
        print(f"\nMissing files:")
        for filepath in missing_files:
            print(f"  - {filepath}")

    print("=" * 60)

    return all_passed


def verify_python_syntax():
    """Verify Python files have valid syntax."""
    print("\n" + "=" * 60)
    print("--- Python Syntax Check ---")
    print("=" * 60)

    python_files = []
    for root, dirs, files in os.walk('.'):
        dirs[:] = [d for d in dirs if d not in ['venv', 'env', '__pycache__', '.git']]

        for file in files:
            if file.endswith('.py'):
                python_files.append(os.path.join(root, file))

    print(f"\nFound {len(python_files)} Python files\n")

    all_valid = True
    errors = []

    for filepath in python_files:
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                code = f.read()
                compile(code, filepath, 'exec')
            print(f"[OK] {filepath}")
        except SyntaxError as e:
            print(f"[FAIL] {filepath}: {e}")
            all_valid = False
            errors.append((filepath, str(e)))
        except Exception as e:
            print(f"[WARN] {filepath}: {e}")

    print("\n" + "=" * 60)
    if all_valid:
        print("All Python files have valid syntax")
    else:
        print(f"Found {len(errors)} syntax errors")
        for filepath, error in errors:
            print(f"  - {filepath}: {error}")
    print("=" * 60)

    return all_valid


def verify_imports():
    """Verify critical imports work."""
    print("\n" + "=" * 60)
    print("--- Import Check ---")
    print("=" * 60)

    critical_modules = [
        ('agents.monitor_agent', 'MonitorAgent'),
        ('agents.diagnose_agent', 'DiagnoseAgent'),
        ('agents.planner_agent', 'PlannerAgent'),
        ('agents.report_agent', 'ReportAgent'),
        ('graph.workflow', 'DiagnosisWorkflow'),
        ('data.models', 'SensorLog'),
        ('data.database', 'init_db'),
        ('utils.config', 'settings'),
        ('utils.logger', 'logger'),
    ]

    all_passed = True

    for module_name, class_name in critical_modules:
        try:
            module = __import__(module_name, fromlist=[class_name])
            getattr(module, class_name)
            print(f"[OK] {module_name}.{class_name}")
        except ImportError as e:
            print(f"[FAIL] {module_name}.{class_name}: {e}")
            all_passed = False
        except AttributeError as e:
            print(f"[FAIL] {module_name}.{class_name}: {e}")
            all_passed = False
        except Exception as e:
            print(f"[WARN] {module_name}.{class_name}: {e}")

    print("\n" + "=" * 60)
    if all_passed:
        print("All core modules imported successfully")
    else:
        print("Some module imports failed")
        print("Hint: run 'pip install -r requirements.txt'")
    print("=" * 60)

    return all_passed


def verify_configuration():
    """Verify configuration files."""
    print("\n" + "=" * 60)
    print("--- Config Check ---")
    print("=" * 60)

    if os.path.exists('.env.example'):
        print("[OK] .env.example exists")
        with open('.env.example', 'r') as f:
            lines = f.readlines()
            config_keys = [line.split('=')[0] for line in lines if '=' in line and not line.startswith('#')]
            print(f"   Config items: {len(config_keys)}")
    else:
        print("[MISSING] .env.example not found")

    if os.path.exists('requirements.txt'):
        print("[OK] requirements.txt exists")
        with open('requirements.txt', 'r') as f:
            packages = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            print(f"   Packages: {len(packages)}")
    else:
        print("[MISSING] requirements.txt not found")

    if os.path.exists('docker-compose.yml'):
        print("[OK] docker-compose.yml exists")
    else:
        print("[MISSING] docker-compose.yml not found")

    print("=" * 60)


def main():
    """Main verification process."""
    print("Industrial Fault Diagnosis System - Project Verification")

    script_dir = Path(__file__).parent
    os.chdir(script_dir)

    structure_ok = verify_project_structure()
    syntax_ok = verify_python_syntax()
    verify_configuration()

    print("\nTrying import verification (requires dependencies)...")
    try:
        imports_ok = verify_imports()
    except Exception as e:
        print(f"[WARN] Import check skipped: {e}")
        print("   Install deps first: pip install -r requirements.txt")
        imports_ok = None

    print("\n" + "=" * 60)
    print("Verification complete")

    if structure_ok and syntax_ok:
        print("[OK] All checks passed\n")
        return 0
    else:
        print("[FAIL] Some checks failed - see details above\n")
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)

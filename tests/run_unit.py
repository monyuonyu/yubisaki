"""pytest が無くても単体の試験を走らせる: python3 tests/run_unit.py"""
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
failed = total = 0
for f in sorted(os.listdir(here)):
    if not (f.startswith("test_") and f.endswith(".py")):
        continue
    spec = importlib.util.spec_from_file_location(f[:-3], os.path.join(here, f))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    for n in sorted(x for x in dir(m) if x.startswith("test_")):
        total += 1
        try:
            getattr(m, n)()
            print("PASS", f, n)
        except AssertionError as e:
            failed += 1
            print("FAIL", f, n, e)
print(f"{total - failed}/{total} 通過")
sys.exit(1 if failed else 0)

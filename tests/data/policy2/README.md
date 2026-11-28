The cell runner and policy file of policy version 2 exactly as they are on main at commit 692b10e. No package was
released with them (the last package, 0.2.3, has no policy.py; it is kept away from newer cells by the frozen
index.json, see RELEASING.md "Moving from 0.2.3" and tests/test_index_freeze.py). Used only by tests/test_policy_v3.py
to check what an install with the version 2 checker does with a version 3 cell. Do not edit; the test checks their hashes.

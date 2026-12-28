"""Do the mix figures for Nifty 500 names hold (F-604)? Rule: docs/QUANT_RULE.md, committed first. Writes reports/mix500_study.json, once.
Reads nothing on or after the holdout start (2025-12-16). Run: python3 scripts/run_mix500_study.py"""
import hashlib
import json
import sys

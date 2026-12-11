# check_setup.py
# Checks that the CleanClaim environment is set up correctly.

import sys

print("Python is running from:")
print(sys.executable)

import pandas
import requests

print("pandas version:", pandas.__version__)
print("requests version:", requests.__version__)

print("Setup looks good!")
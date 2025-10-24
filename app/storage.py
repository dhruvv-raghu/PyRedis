import threading

"""
Global Data Store.
"""
DATA_STORE= {}

"""
Lock to prevent Race Conditions 
"""
DATA_LOCK = threading.Lock()
"""Isolated database driver; leaves accepted model/bootstrap modules unchanged."""
import integration_bootstrap
from integration_bootstrap import BASE
import sys
sys.path.insert(0,str(BASE.parent/'.runtime/database'))

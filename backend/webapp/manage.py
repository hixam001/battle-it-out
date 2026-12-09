# SPDX-License-Identifier: AGPL-3.0-only
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.webapp.settings')
from django.core.management import execute_from_command_line
from backend.services import env_file
if __name__ == '__main__':
    # Tests, and the processes they start, must never pick up a developer's real database or data.
    if sys.argv[1:2] == ['test']:
        os.environ['BIO_ENV_FILE'] = ''
    env_file.load()
    execute_from_command_line(sys.argv)

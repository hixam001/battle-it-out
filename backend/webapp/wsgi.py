# SPDX-License-Identifier: AGPL-3.0-only
import os
from django.core.wsgi import get_wsgi_application
from backend.services import env_file
env_file.load()
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'backend.webapp.settings')
application = get_wsgi_application()

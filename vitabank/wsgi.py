"""
WSGI config for Vita Blood Bank project.
"""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vitabank.settings')
application = get_wsgi_application()

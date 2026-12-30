"""Da importare prima di `conceptlib`: i test non leggono e non cambiano le impostazioni e le note di chi li lancia."""
import atexit
import os
import shutil
import tempfile

HOME = tempfile.mkdtemp(prefix='concept-home-')
os.environ['CONCEPT_CODE_HOME'] = HOME
atexit.register(shutil.rmtree, HOME, True)

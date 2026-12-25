import os
import tempfile

os.environ["KP_DATA"] = tempfile.mkdtemp(prefix="khoya-test-")
os.environ.pop("SARVAM_API_KEY", None)

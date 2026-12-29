"""Docker build ke time multi-language gaali list download karta hai."""
import io
import os
import tarfile
import urllib.request

URL = ("https://github.com/LDNOOBW/List-of-Dirty-Naughty-Obscene-and-"
       "Otherwise-Bad-Words/archive/refs/heads/master.tar.gz")

os.makedirs("badwords", exist_ok=True)
data = urllib.request.urlopen(URL, timeout=60).read()
count = 0
with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
    for item in tar.getmembers():
        name = os.path.basename(item.name)
        # sirf language code wali files: en, hi, fil...
        if item.isfile() and name.isalpha() and name.islower() and len(name) <= 3:
            with open(os.path.join("badwords", name), "wb") as f:
                f.write(tar.extractfile(item).read())
            count += 1
if not count:
    raise SystemExit("Word list download nahi hui")
print(f"{count} language lists download hui")

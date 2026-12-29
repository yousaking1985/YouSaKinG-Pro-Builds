#!/bin/bash
# Run inside Google Cloud Shell, where gcloud is already signed in as the project owner:
#   GH_TOKEN=<token> bash <(curl -sL https://raw.githubusercontent.com/yousaking1985/YouSaKinG-Pro-Builds/main/tools/setsecret.sh)
# It creates one Firebase Admin SDK key, stores it as FCM_SA_JSON on the Pro builds repo through the GitHub
# API (sealed with the repo's public key), and deletes the file. The key never leaves this machine.
set -e

PROJECT=yousaking-updates
SA=firebase-adminsdk-fbsvc@${PROJECT}.iam.gserviceaccount.com
REPO=${GH_REPO:-yousaking1985/YouSaKinG-Pro-Builds}
NAME=FCM_SA_JSON
KEY=/tmp/yk-fcm-key.json

echo "project $PROJECT, service account $SA, repo $REPO, secret $NAME"
gcloud iam service-accounts keys create "$KEY" --iam-account="$SA" --project="$PROJECT"
python3 -c "import json;d=json.load(open('$KEY'));print('key for', d.get('client_email'), 'project', d.get('project_id'))"

pip install --quiet pynacl requests >/dev/null 2>&1 || pip3 install --quiet pynacl requests >/dev/null 2>&1 || true

python3 - "$REPO" "$NAME" "$KEY" <<'PY'
import base64, json, os, sys
import requests
from nacl import encoding, public

repo, name, path = sys.argv[1], sys.argv[2], sys.argv[3]
token = os.environ.get("GH_TOKEN", "")
if not token:
    raise SystemExit("GH_TOKEN is not set")
h = {"Authorization": "token " + token, "Accept": "application/vnd.github+json"}
pk = requests.get("https://api.github.com/repos/%s/actions/secrets/public-key" % repo, headers=h, timeout=30)
pk.raise_for_status()
pk = pk.json()
sealed = public.SealedBox(public.PublicKey(pk["key"].encode(), encoding.Base64Encoder())).encrypt(
    open(path, "rb").read())
r = requests.put("https://api.github.com/repos/%s/actions/secrets/%s" % (repo, name), headers=h,
                 json={"encrypted_value": base64.b64encode(sealed).decode(), "key_id": pk["key_id"]},
                 timeout=30)
print("secret", name, "on", repo, "->", r.status_code)
r.raise_for_status()
PY

rm -f "$KEY"
echo SECRET_DONE

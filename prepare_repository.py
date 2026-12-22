"""Set HACS publishing metadata before committing to your own GitHub repo."""
import argparse
import json
from pathlib import Path
import re

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("repository", help="GitHub owner/repository")
parser.add_argument("--maintainer", help="GitHub user (defaults to owner)")
args = parser.parse_args()
if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", args.repository):
    parser.error("Expected owner/repository")
maintainer = args.maintainer or args.repository.split("/")[0]
if not re.fullmatch(r"[A-Za-z0-9-]+", maintainer):
    parser.error("Invalid maintainer")
path = Path(__file__).parent / "custom_components/hdmi_matrix/manifest.json"
manifest = json.loads(path.read_text())
manifest.update(
    documentation=f"https://github.com/{args.repository}",
    issue_tracker=f"https://github.com/{args.repository}/issues",
    codeowners=[f"@{maintainer}"],
)
path.write_text(json.dumps(manifest, indent=2) + "\n")
print(f"Updated {path}")

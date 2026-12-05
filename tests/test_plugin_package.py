import json
import subprocess
import sys
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]


def test_submission_package_is_reproducible_and_contains_workflow():
    subprocess.run([sys.executable, str(ROOT / "scripts/build_plugin.py")], check=True)
    built = ROOT / "dist/ev-charging-restaurant-finder.zip"
    first = built.read_bytes()
    subprocess.run([sys.executable, str(ROOT / "scripts/build_plugin.py")], check=True)
    assert built.read_bytes() == first
    with ZipFile(built) as archive:
        assert archive.read("skills/ev-dining/references/workflow.txt") == (ROOT / "chatgpt_instructions_short.txt").read_bytes()
        assert archive.read("assets/icon.png") == (ROOT / "assets/restaurant-ev-charging-icon.png").read_bytes()
        manifest = json.loads(archive.read("plugin.json"))
        mcp = json.loads(archive.read("mcp.json"))
        assert len(mcp["mcpServers"]) == 1
        server = next(iter(mcp["mcpServers"].values()))
        assert server["url"] == "https://restaurant-ev-charging.up.railway.app/mcp"
        assert server["type"] == "streamable-http"
        review = manifest["extensions"]["com.openai"]["review"]["test_cases"]
        assert len(review["positive"]) == 5
        assert len(review["negative"]) == 3
        tools = {"find_dining_chargers", "geocode_location", "route"}
        for case in review["positive"]:
            assert all(isinstance(case[k], str) and case[k] for k in ("description", "prompt", "tools_triggered", "expected_behavior"))
            assert set(case["tools_triggered"].split(", ")) <= tools
        for case in review["negative"]:
            assert all(isinstance(case[k], str) and case[k] for k in ("description", "prompt"))

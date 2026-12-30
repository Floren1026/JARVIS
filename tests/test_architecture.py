"""Check dependency direction, headless startup and registered capabilities."""
import ast
import sys
from jarvis.paths import ROOT, RUNTIME, DATA, PROFILE_ROOT, active_profile
from jarvis.runtime.session import Harness
from jarvis.core.policy import Policy
from jarvis.core.identity import PROFILE
from jarvis.core.reminders import DB
from jarvis.tools.registry import TOOLS

assert PROFILE_ROOT == RUNTIME == ROOT / ".runtime"
assert PROFILE.parent == DB.parent == DATA == active_profile(PROFILE_ROOT)
assert set(TOOLS) == Policy().tools()
assert "PySide6" not in sys.modules
assert Harness("", "", "").turn("现在几点了").tools == ("jarvis_clock",)
for layer in ("core","tools","engines","runtime"):
    for source in (ROOT/"jarvis"/layer).rglob("*.py"):
        tree=ast.parse(source.read_text(encoding="utf8"))
        for node in ast.walk(tree):
            if isinstance(node,ast.ImportFrom):
                name=node.module or ""
                assert not name.startswith(("jarvis.ui","jarvis.voice")),source
                if layer=="core":
                    assert not name.startswith(("jarvis.engines","jarvis.tools","jarvis.runtime","PySide6")),source
            if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and layer!="core":
                assert node.func.attr!="sql",source
print("Package boundaries and headless startup passed")


# Shared controls cannot reach the session, the current user profile or services.
for source in (ROOT/"jarvis/ui/components").rglob("*.py"):
    for node in ast.walk(ast.parse(source.read_text(encoding="utf8"))):
        if isinstance(node,ast.ImportFrom):
            assert node.level==0 and (node.module or "").startswith(("PySide6.","jarvis.ui.components.")),source
        if isinstance(node,ast.Import):
            assert all(a.name.startswith(("PySide6.","jarvis.ui.components.")) for a in node.names),source

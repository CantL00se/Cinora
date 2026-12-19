from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
app_gradle = project / "app/build.gradle.kts"
root_gradle = project / "build.gradle.kts"

if not app_gradle.is_file() or not root_gradle.is_file():
    raise SystemExit("Gradle project files are missing")

app = app_gradle.read_text(encoding="utf-8")
root = root_gradle.read_text(encoding="utf-8")

app_plugin = '    id("org.jetbrains.kotlin.android")\n'
root_plugin = '    id("org.jetbrains.kotlin.android") version "2.3.21" apply false\n'

changed = False
if app_plugin in app:
    app = app.replace(app_plugin, "", 1)
    app_gradle.write_text(app, encoding="utf-8")
    changed = True

if root_plugin in root:
    root = root.replace(root_plugin, "", 1)
    root_gradle.write_text(root, encoding="utf-8")
    changed = True

if 'id("org.jetbrains.kotlin.android")' in app or 'id("org.jetbrains.kotlin.android")' in root:
    raise SystemExit("Kotlin Android Gradle plugin remains applied with AGP 9 built-in Kotlin")

if changed:
    print("Removed redundant Kotlin Android plugin; AGP 9 built-in Kotlin remains enabled")
else:
    print("AGP 9 built-in Kotlin migration already applied")

from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
app_gradle = project / "app/build.gradle.kts"
root_gradle = project / "build.gradle.kts"
properties_file = project / "gradle.properties"

for path in (app_gradle, root_gradle, properties_file):
    if not path.is_file():
        raise SystemExit(f"Required Gradle file is missing: {path.name}")

app = app_gradle.read_text(encoding="utf-8")
root = root_gradle.read_text(encoding="utf-8")
properties = properties_file.read_text(encoding="utf-8")

# Keep the project's Kotlin Android and Kapt plugins. AGP 9 currently
# requires its built-in Kotlin/new DSL modes to be disabled for this legacy setup.
if 'id("org.jetbrains.kotlin.android")' not in app:
    marker = '    id("com.android.application")\n'
    if marker not in app:
        raise SystemExit("Android application plugin anchor missing")
    app = app.replace(marker, marker + '    id("org.jetbrains.kotlin.android")\n', 1)

root_line = '    id("org.jetbrains.kotlin.android") version "2.3.21" apply false\n'
if root_line not in root:
    marker = '    id("com.android.application") version "9.1.0" apply false\n'
    if marker not in root:
        raise SystemExit("Root Android Gradle plugin anchor missing")
    root = root.replace(marker, marker + root_line, 1)

required = {
    "android.builtInKotlin": "false",
    "android.newDsl": "false",
    # Room compiler currently crashes inside Kapt incremental wrappers
    # with processingEnv == null in this CI toolchain.
    "kapt.incremental.apt": "false",
}
lines = [line for line in properties.splitlines() if not any(line.startswith(key + "=") for key in required)]
lines.extend(f"{key}={value}" for key, value in required.items())
properties = "\n".join(lines).rstrip() + "\n"

app_gradle.write_text(app, encoding="utf-8")
root_gradle.write_text(root, encoding="utf-8")
properties_file.write_text(properties, encoding="utf-8")
print("Kept Kotlin Android + Kapt; disabled AGP 9 built-in Kotlin/new DSL compatibility modes")

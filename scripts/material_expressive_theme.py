from pathlib import Path
import sys

ui = Path(sys.argv[1]) / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
source = ui.read_text(encoding="utf-8")
for line, anchor in [
    ("import androidx.compose.material3.MaterialExpressiveTheme\n", "import androidx.compose.material3.MaterialTheme\n"),
    ("import androidx.compose.material3.ExperimentalMaterial3ExpressiveApi\n", "import androidx.compose.material3.MaterialExpressiveTheme\n"),
    ("import androidx.compose.material3.MotionScheme\n", "import androidx.compose.material3.MaterialExpressiveTheme\n"),
    ("import androidx.compose.material3.LinearProgressIndicator\n", "import androidx.compose.material3.CircularProgressIndicator\n"),
]:
    if line.strip() not in source:
        if anchor not in source:
            raise SystemExit("Material Expressive import anchor missing: " + anchor.strip())
        source = source.replace(anchor, anchor + line, 1)

old = "    MaterialTheme(\n        colorScheme = darkColorScheme("
new = "    MaterialExpressiveTheme(\n        colorScheme = darkColorScheme("
if old in source:
    source = source.replace(old, new, 1)
elif "    MaterialExpressiveTheme(\n        colorScheme = darkColorScheme(" not in source:
    raise SystemExit("Material theme wrapper anchor missing")

if "motionScheme = MotionScheme.expressive()" not in source:
    anchor = "        shapes = Shapes(\n"
    if anchor not in source:
        raise SystemExit("Expressive shapes anchor missing")
    source = source.replace(anchor, "        motionScheme = MotionScheme.expressive(),\n" + anchor, 1)

if "@OptIn(ExperimentalMaterial3ExpressiveApi::class)" not in source:
    source = source.replace("@Composable\nfun LumenApp(", "@OptIn(ExperimentalMaterial3ExpressiveApi::class)\n@Composable\nfun LumenApp(", 1)

ui.write_text(source, encoding="utf-8")
print("Material 3 Expressive theme and expressive motion enabled.")

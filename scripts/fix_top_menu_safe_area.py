from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
ui = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
if not ui.is_file():
    raise SystemExit(f"Required CINORA UI file is missing: {ui}")

source = ui.read_text(encoding="utf-8")
import_line = "import androidx.compose.foundation.layout.statusBarsPadding\\n"
if import_line.strip() not in source:
    anchor = "import androidx.compose.foundation.layout.padding\\n"
    if anchor not in source:
        raise SystemExit("Could not locate Compose layout imports")
    source = source.replace(anchor, anchor + import_line, 1)

start = source.find("private fun TopBar(")
if start < 0:
    raise SystemExit("TopBar composable was not found")
end = source.find("\\n@Composable", start)
if end < 0:
    end = len(source)
block = source[start:end]

if ".statusBarsPadding()" not in block:
    anchor = ".border(width = 1.dp, color = Color(0xFF202230))"
    if anchor not in block:
        raise SystemExit("TopBar background/border anchor changed; refusing unsafe edit")
    block = block.replace(anchor, anchor + "\\n            .statusBarsPadding()", 1)
    source = source[:start] + block + source[end:]

if "private fun TopBar(" not in source or ".statusBarsPadding()" not in source[start:start + len(block) + 200]:
    raise SystemExit("Top menu safe-area validation failed")

ui.write_text(source, encoding="utf-8")
print("CINORA top navigation now respects Android status-bar insets on phones and tablets.")

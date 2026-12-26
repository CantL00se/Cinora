from pathlib import Path
import re, sys

project = Path(sys.argv[1]).resolve()
ui_path = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
vm_path = project / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
ui = ui_path.read_text(encoding="utf-8")

def function_block(source, marker):
    start = source.find(marker)
    if start < 0:
        raise SystemExit("Required UI composable not found: " + marker)
    end = source.find("\n@Composable", start + len(marker))
    return start, len(source) if end < 0 else end

def style_text_call(block, expression, color, size, weight):
    pos = block.find("Text(" + expression)
    if pos < 0:
        pos = block.find("Text(\n" + expression)
    if pos < 0:
        return block, False
    open_pos = block.find("(", pos)
    depth = 0
    quote = None
    escaped = False
    close_pos = -1
    for i in range(open_pos, len(block)):
        ch = block[i]
        if quote:
            if escaped: escaped = False
            elif ch == "\\\\": escaped = True
            elif ch == quote: quote = None
            continue
        if ch in ('"', "'"):
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                close_pos = i
                break
    if close_pos < 0:
        raise SystemExit("Could not parse Text call for " + expression)
    call = block[pos:close_pos + 1]
    if "color =" in call:
        call = re.sub(r"color\\s*=\\s*[^,\\n]+", "color = " + color, call, count=1)
    else:
        call = call[:-1] + ", color = " + color + ")"
    if "fontSize =" not in call:
        call = call[:-1] + ", fontSize = " + size + ")"
    if "fontWeight =" not in call:
        call = call[:-1] + ", fontWeight = " + weight + ")"
    if "maxLines =" not in call:
        call = call[:-1] + ", maxLines = 2, overflow = TextOverflow.Ellipsis)"
    return block[:pos] + call + block[close_pos + 1:], True

# Poster cards: request a sharper source image and make the title unmistakable.
card_start, card_end = function_block(ui, "private fun MediaCard(")
card = ui[card_start:card_end]
card = card.replace("optimizedImageRequest(item.posterUrl, 240, 360)", "optimizedImageRequest(item.posterUrl, 360, 540)")
card, title_found = style_text_call(card, "item.title", "Color(0xFFF7F4FF)", "13.sp", "FontWeight.SemiBold")
if not title_found:
    raise SystemExit("MediaCard title Text(item.title) not found; refusing to create a potentially misplaced overlay")
ui = ui[:card_start] + card + ui[card_end:]

# Detail page: high-contrast title and readable synopsis, with responsive typography.
detail_candidates = [m.start() for m in re.finditer(r"private fun \\w*(?:Detail|Details)\\w*\\(", ui)]
if not detail_candidates:
    raise SystemExit("Movie/series detail composable not found")
detail_start = detail_candidates[0]
detail_end = ui.find("\n@Composable", detail_start + 1)
if detail_end < 0: detail_end = len(ui)
detail = ui[detail_start:detail_end]
detail, detail_title = style_text_call(detail, "item.title", "Color(0xFFFFFFFF)", "30.sp", "FontWeight.Bold")
if not detail_title:
    detail, detail_title = style_text_call(detail, "details.title", "Color(0xFFFFFFFF)", "30.sp", "FontWeight.Bold")
if not detail_title:
    raise SystemExit("Detail title binding not found; refusing an unsafe typography patch")
for expr in ("item.overview", "details.overview"):
    detail, _ = style_text_call(detail, expr, "Color(0xFFE0DDEC)", "14.sp", "FontWeight.Normal")
ui = ui[:detail_start] + detail + ui[detail_end:]

# Episode screens are capped per render to prevent a huge season from creating
# hundreds of Compose nodes at once. The ViewModel's season/episode cache remains.
if "episodes.take(60).forEach { episode ->" in ui:
    ui = ui.replace("episodes.take(60).forEach { episode ->", "episodes.take(24).forEach { episode ->", 1)
elif "episodes.take(24).forEach { episode ->" not in ui and "episodes.forEach { episode ->" in ui:
    ui = ui.replace("episodes.forEach { episode ->", "episodes.take(24).forEach { episode ->", 1)
elif "episodes.take(24).forEach { episode ->" not in ui:
    raise SystemExit("Episode rendering loop not found; refusing to guess its layout")

# Avoid decoding poster art at thumbnail resolution when it is displayed larger.
ui_path.write_text(ui, encoding="utf-8")

# Keep season navigation responsive and prevent overlapping requests.
vm = vm_path.read_text(encoding="utf-8")
if "episodesCache" in vm:
    if "episodesJob?.cancel()" not in vm:
        raise SystemExit("Episode request cancellation guard missing")
    if "while (episodesCache.size > 24)" not in vm:
        raise SystemExit("Episode cache bound missing")
else:
    raise SystemExit("Season cache is missing; refusing to change the ViewModel blindly")

print("CINORA readability pass: sharper posters, high-contrast titles/synopsis, bounded episode rendering and validated season cache.")

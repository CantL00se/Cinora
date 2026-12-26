from pathlib import Path
import sys

project = Path(sys.argv[1]).resolve()
ui_path = project / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
vm_path = project / "app/src/main/java/ru/lumen/tv/ui/AppViewModel.kt"
ui = ui_path.read_text(encoding="utf-8")

state_anchor = '    var selectedSeason by remember(item.id) { mutableStateOf<Int?>(null) }'
state_patch = state_anchor + '''
    var visibleEpisodeCount by remember(item.id) { mutableStateOf(12) }
    LaunchedEffect(selectedSeason) { visibleEpisodeCount = 12 }'''
if "var visibleEpisodeCount by remember(item.id)" not in ui:
    if state_anchor not in ui:
        raise SystemExit("Selected season state not found; no UI changes made")
    ui = ui.replace(state_anchor, state_patch, 1)

loop_old = "episodes.take(24).forEach { episode ->"
loop_new = "episodes.take(visibleEpisodeCount).forEach { episode ->"
if loop_new not in ui:
    if loop_old not in ui:
        raise SystemExit("Bounded episode loop not found; refusing unsafe replacement")
    ui = ui.replace(loop_old, loop_new, 1)

marker = loop_new
start = ui.find(marker)
line_end = ui.find("\n", start)
indent = "                        "
close_line = None
cursor = line_end + 1
while cursor < len(ui):
    next_end = ui.find("\n", cursor)
    if next_end < 0:
        next_end = len(ui)
    line = ui[cursor:next_end]
    if line == indent + "}":
        close_line = next_end
        break
    cursor = next_end + 1
if close_line is None:
    raise SystemExit("Could not locate end of episode item loop")
load_more = '''
                        if (episodes.size > visibleEpisodeCount) {
                            OutlinedButton(
                                onClick = {
                                    visibleEpisodeCount = (visibleEpisodeCount + 12).coerceAtMost(episodes.size)
                                }
                            ) {
                                Text("Показать ещё серии (\u0024{episodes.size - visibleEpisodeCount})")
                            }
                        }'''
if "Показать ещё серии (" not in ui:
    ui = ui[:close_line + 1] + load_more + ui[close_line + 1:]

ui_path.write_text(ui, encoding="utf-8")

vm = vm_path.read_text(encoding="utf-8")
prop_anchor = "    private var episodesJob: Job? = null"
if "private var activeEpisodesKey: String? = null" not in vm:
    if prop_anchor not in vm:
        raise SystemExit("Episode job field not found")
    vm = vm.replace(prop_anchor, prop_anchor + "\n    private var activeEpisodesKey: String? = null", 1)

load_anchor = "        episodesJob?.cancel()\n        val cached = episodesCache[key]"
if "activeEpisodesKey = key" not in vm:
    if load_anchor not in vm:
        raise SystemExit("Episode loading anchor not found")
    vm = vm.replace(load_anchor, "        episodesJob?.cancel()\n        activeEpisodesKey = key\n        val cached = episodesCache[key]", 1)

result_anchor = "                _state.update { it.copy(episodes = result) }"
if "activeEpisodesKey == key" not in vm:
    if result_anchor not in vm:
        raise SystemExit("Episode result update anchor not found")
    vm = vm.replace(result_anchor, "                if (activeEpisodesKey == key && _state.value.details?.id == item.id) {\n                    _state.update { it.copy(episodes = result) }\n                }", 1)
vm_path.write_text(vm, encoding="utf-8")
print("Lazy episode batches: initial 12, incremental batches of 12, season reset, stale-response guard; no full-season Compose expansion.")

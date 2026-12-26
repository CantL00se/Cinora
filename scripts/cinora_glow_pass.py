from pathlib import Path
import sys

ui = Path(sys.argv[1]) / "app/src/main/java/ru/lumen/tv/ui/AppUi.kt"
s = ui.read_text(encoding="utf-8")

def once(old, new, label):
    global s
    if old in s:
        if s.count(old) != 1:
            raise SystemExit(label + ": duplicate anchor")
        s = s.replace(old, new, 1)
    elif new not in s:
        raise SystemExit(label + ": anchor missing")

once(
'''Modifier.width(if (LocalConfiguration.current.screenWidthDp < 600) 116.dp else 150.dp).scale(scale)
            .onFocusChanged''',
'''Modifier.width(if (LocalConfiguration.current.screenWidthDp < 600) 116.dp else 150.dp).scale(scale)
            .shadow(14.dp, RoundedCornerShape(15.dp), clip = false,
                ambientColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.30f else 0.08f),
                spotColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.24f else 0.06f))
            .onFocusChanged''',
"Poster card glow"
)
once(
'''Modifier.width(260.dp).scale(scale)
            .onFocusChanged''',
'''Modifier.width(260.dp).scale(scale)
            .shadow(12.dp, RoundedCornerShape(15.dp), clip = false,
                ambientColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.26f else 0.07f),
                spotColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.20f else 0.05f))
            .onFocusChanged''',
"Continue watching card glow"
)
once(
'''modifier = Modifier.scale(scale).onFocusChanged { focused = it.isFocused },
            shape = RoundedCornerShape(11.dp),''',
'''modifier = Modifier.scale(scale).shadow(8.dp, RoundedCornerShape(24.dp), clip = false,
                ambientColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.24f else 0.06f),
                spotColor = Color(0xFF936BFF).copy(alpha = if (focused) 0.18f else 0.04f))
                .onFocusChanged { focused = it.isFocused },
            shape = RoundedCornerShape(24.dp),''',
"Settings action glow"
)
once(
'''Box(Modifier.fillMaxSize().background(Background)) {''',
'''Box(Modifier.fillMaxSize().background(
                Brush.radialGradient(
                    colors = listOf(Color(0xFF211936), Color(0xFF11131F), Background),
                    radius = 1500f
                )
            )) {''',
"Ambient application background"
)
ui.write_text(s, encoding="utf-8")
print("CINORA soft violet glow added to posters, continue-watching cards, settings actions and app background.")

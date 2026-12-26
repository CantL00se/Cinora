#!/usr/bin/env python3
"""Apply production-only Android release hardening to the extracted CINORA project."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: prepare_release.py ANDROID_PROJECT_ROOT")

root = Path(sys.argv[1]).resolve()
gradle = root / "app/build.gradle.kts"
manifest = root / "app/src/main/AndroidManifest.xml"
rules = root / "app/proguard-rules.pro"
for path in (gradle, manifest, rules):
    if not path.is_file():
        raise SystemExit(f"Required file missing: {path}")

text = gradle.read_text(encoding="utf-8")

def block_end(source: str, opening: int) -> int:
    depth = 0
    in_string = False
    escaped = False
    for i in range(opening, len(source)):
        c = source[i]
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                in_string = False
            continue
        if c == '"':
            in_string = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
    raise SystemExit("Unbalanced Gradle braces")

if 'create("release")' not in text:
    marker = "    signingConfigs {"
    start = text.find(marker)
    if start < 0:
        raise SystemExit("Could not locate android.signingConfigs")
    open_brace = text.find("{", start)
    end = block_end(text, open_brace)
    release_signing = '''
        create("release") {
            val storePath = System.getenv("CINORA_RELEASE_STORE_FILE")
            val storePass = System.getenv("CINORA_RELEASE_STORE_PASSWORD")
            val alias = System.getenv("CINORA_RELEASE_KEY_ALIAS")
            val keyPass = System.getenv("CINORA_RELEASE_KEY_PASSWORD")
            if (!storePath.isNullOrBlank() && !storePass.isNullOrBlank() &&
                !alias.isNullOrBlank() && !keyPass.isNullOrBlank()) {
                storeFile = file(storePath)
                storeType = "PKCS12"
                storePassword = storePass
                keyAlias = alias
                keyPassword = keyPass
            }
        }
'''
    text = text[:end] + release_signing + text[end:]

if 'getByName("release")' not in text:
    marker = "    buildTypes {"
    start = text.find(marker)
    if start < 0:
        raise SystemExit("Could not locate android.buildTypes")
    open_brace = text.find("{", start)
    end = block_end(text, open_brace)
    release_type = '''
        getByName("release") {
            isMinifyEnabled = true
            isShrinkResources = true
            isDebuggable = false
            signingConfig = signingConfigs.getByName("release")
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
'''
    text = text[:end] + release_type + text[end:]

gradle.write_text(text, encoding="utf-8")

manifest_text = manifest.read_text(encoding="utf-8")
manifest_text = manifest_text.replace('android:allowBackup="true"', 'android:allowBackup="false"')
if 'android:allowBackup="false"' not in manifest_text:
    manifest_text = manifest_text.replace("<application", '<application android:allowBackup="false"', 1)
manifest.write_text(manifest_text, encoding="utf-8")

rule_text = rules.read_text(encoding="utf-8")
hardening = """
# Release obfuscation metadata: retain runtime annotations used by reflection/Room/Gson.
-keepattributes Signature,InnerClasses,EnclosingMethod,RuntimeVisibleAnnotations,RuntimeVisibleParameterAnnotations,AnnotationDefault
-renamesourcefileattribute SourceFile
"""
if "-renamesourcefileattribute SourceFile" not in rule_text:
    rules.write_text(rule_text.rstrip() + "\n" + hardening, encoding="utf-8")

print("CINORA release hardening configured: R8, resource shrinking, non-debuggable release, backup disabled.")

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
    """Find a matching Kotlin DSL brace while ignoring comments and string literals."""
    depth = 0
    i = opening
    state = "code"
    while i < len(source):
        if state == "line_comment":
            if source[i] == "\n":
                state = "code"
            i += 1
            continue
        if state == "block_comment":
            if source.startswith("*/", i):
                state = "code"
                i += 2
            else:
                i += 1
            continue
        if state == "string":
            if source[i] == "\\":
                i += 2
            elif source[i] == '"':
                state = "code"
                i += 1
            else:
                i += 1
            continue
        if state == "triple_string":
            if source.startswith('"""', i):
                state = "code"
                i += 3
            else:
                i += 1
            continue
        if source.startswith("//", i):
            state = "line_comment"
            i += 2
            continue
        if source.startswith("/*", i):
            state = "block_comment"
            i += 2
            continue
        if source.startswith('"""', i):
            state = "triple_string"
            i += 3
            continue
        c = source[i]
        if c == '"':
            state = "string"
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise SystemExit("Unbalanced Gradle braces in Kotlin DSL block")

def find_block(source: str, pattern: str):
    import re
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        return None
    opening = source.find("{", match.start(), match.end())
    return opening, block_end(source, opening)

android_block = find_block(text, r"^\\s*android\\s*\\{")
if android_block is None:
    raise SystemExit("Could not locate android block in app/build.gradle.kts")
android_open, android_close = android_block

if 'create("release")' not in text:
    signing_block = find_block(text, r"^\\s*signingConfigs\\s*\\{")
    release_signing = '''
        signingConfigs {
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
        }
'''
    if signing_block is not None:
        _, end = signing_block
        text = text[:end] + '''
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
        ''' + text[end:]
    else:
        text = text[:android_close] + "\\n" + release_signing + text[android_close:]

if 'getByName("release")' not in text:
    build_block = find_block(text, r"^\\s*buildTypes\\s*\\{")
    release_type = '''
        buildTypes {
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
        }
'''
    if build_block is not None:
        _, end = build_block
        text = text[:end] + '''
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
        ''' + text[end:]
    else:
        # Recalculate android block after signing config insertion.
        _, android_close = find_block(text, r"^\\s*android\\s*\\{")
        text = text[:android_close] + "\\n" + release_type + text[android_close:]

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

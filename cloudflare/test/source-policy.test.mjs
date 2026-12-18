import test from "node:test";
import assert from "node:assert/strict";
import { SOURCE_REGISTRY, isAllowedArchiveLicense } from "../src/source-registry.mjs";

test("accepts only explicitly approved public-domain and CC BY licenses", () => {
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/publicdomain/mark/1.0/"), true);
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/publicdomain/zero/1.0/"), true);
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/licenses/by/4.0/"), true);
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/licenses/by-sa/3.0/"), true);
});

test("rejects missing, non-canonical, and incompatible license claims", () => {
  assert.equal(isAllowedArchiveLicense(""), false);
  assert.equal(isAllowedArchiveLicense(null), false);
  assert.equal(isAllowedArchiveLicense("public domain"), false);
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/licenses/by-nc/4.0/"), false);
  assert.equal(isAllowedArchiveLicense("https://creativecommons.org/licenses/by-nd/4.0/"), false);
  assert.equal(isAllowedArchiveLicense("https://notcreativecommons.org/licenses/by/4.0/"), false);
  assert.equal(isAllowedArchiveLicense("javascript:alert(1)"), false);
});

test("source registry contains only reviewed HTTPS domains", () => {
  const approvedHosts = new Set(["archive.org", "www.youtube.com"]);
  assert.ok(SOURCE_REGISTRY.length > 0);
  for (const source of SOURCE_REGISTRY) {
    const url = new URL(source.base_url);
    assert.equal(url.protocol, "https:");
    assert.ok(approvedHosts.has(url.hostname), "Unreviewed source host: " + url.hostname);
  }
});

test("only Internet Archive is enabled for playback; YouTube stays disabled until integrated", () => {
  const enabled = SOURCE_REGISTRY.filter(source => source.enabled && source.allowed);
  assert.deepEqual(enabled.map(source => source.id), ["internet_archive"]);
  const youtube = SOURCE_REGISTRY.find(source => source.id === "youtube");
  assert.ok(youtube);
  assert.equal(youtube.enabled, false);
  assert.equal(youtube.allowed, false);
});

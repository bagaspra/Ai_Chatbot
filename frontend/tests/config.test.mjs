import assert from "node:assert/strict";
import test from "node:test";
import { QUESTION_CATEGORIES, resolveApiBaseUrl } from "../src/lib/workspace-meta.mjs";

test("resolveApiBaseUrl falls back to localhost:8000 and strips trailing slashes", () => {
  assert.equal(resolveApiBaseUrl(undefined), "http://localhost:8000");
  assert.equal(resolveApiBaseUrl("   "), "http://localhost:8000");
  assert.equal(resolveApiBaseUrl("http://localhost:8000///"), "http://localhost:8000");
});

test("QUESTION_CATEGORIES covers all five operational categories A through E", () => {
  assert.equal(QUESTION_CATEGORIES.length, 5);
  assert.deepEqual(
    QUESTION_CATEGORIES.map((item) => item.code),
    ["A", "B", "C", "D", "E"],
  );
});

test("starter prompts use natural, polite Indonesian without slang", () => {
  const corpus = QUESTION_CATEGORIES.map((item) => item.sample).join(" ").toLowerCase();
  for (const marker of ["bisa bantu", "tolong", "saya", "bagaimana", "apa bedanya"]) {
    assert.ok(corpus.includes(marker), `missing natural/polite marker: ${marker}`);
  }
  for (const slang of ["sih", "nggak", "dong", "kok", "gimana", "jelasin", "bandingin"]) {
    assert.ok(!new RegExp(`\\b${slang}\\b`).test(corpus), `slang found: ${slang}`);
  }
  assert.ok(QUESTION_CATEGORIES.every((item) => item.sample.length > 40));
});

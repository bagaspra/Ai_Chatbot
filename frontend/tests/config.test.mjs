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

import { expect, it } from "vitest";
import { rules } from "./test/styles";

it("never caps a description narrower than its window", () => {
  const capped = rules()
    .filter(({ selector }) => /\.(hint|intro|empty)\b/.test(selector))
    .filter(({ body }) => /max-width/.test(body))
    .map(({ where }) => where);
  expect(capped).toEqual([]);
});

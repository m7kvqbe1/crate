import { expect, it } from "vitest";
import { rules } from "./test/styles";

it("never lets a scrolling area move sideways", () => {
  const sideways = rules()
    .filter(({ body }) => /overflow-y:\s*(auto|scroll)/.test(body))
    .filter(({ body }) => !/overflow-x:\s*hidden/.test(body))
    .map(({ where }) => where);
  expect(sideways).toEqual([]);
});

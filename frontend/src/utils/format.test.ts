import { describe, expect, it } from "vitest";
import { formatDateIN, formatINR, multiplyDecimalToPaise, paiseToString } from "./format";

describe("format utilities", () => {
  it("formats INR with Indian numbering system", () => {
    expect(formatINR("123456.78")).toContain("1,23,456.78");
  });

  it("formats ISO dates as DD/MM/YYYY", () => {
    expect(formatDateIN("2026-12-09")).toBe("09/12/2026");
  });

  it("multiplies decimal quantities and rates without float drift", () => {
    const paise = multiplyDecimalToPaise("1.25", "20.10");
    expect(paiseToString(paise)).toBe("25.13");
  });
});

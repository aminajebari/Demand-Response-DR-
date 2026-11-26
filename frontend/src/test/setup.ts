import "@testing-library/jest-dom/vitest";
import { configure } from "@testing-library/react";

// Pages are lazy-loaded: allow more than the default 1 s for async queries so the
// suite stays reliable on a loaded machine (one timing failure was observed once).
configure({ asyncUtilTimeout: 5000 });

// Recharts' ResponsiveContainer relies on ResizeObserver (absent in jsdom).
class RO { observe() {} unobserve() {} disconnect() {} }
(globalThis as unknown as { ResizeObserver: typeof RO }).ResizeObserver = RO;

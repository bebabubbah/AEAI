import clsx, { type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Teach tailwind-merge about Al Ramsa's custom colour palette and shadows so overrides
// like <Card className="bg-emerald-900"> win over the component default.
const twMerge = extendTailwindMerge({
  extend: {
    theme: { color: ["emerald", "ivory", "ink", "saffron", "coral", "sky"] },
    classGroups: { shadow: [{ shadow: ["soft", "lift", "ring"] }] },
  },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

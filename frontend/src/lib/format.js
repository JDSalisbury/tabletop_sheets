// Formatting shared by every game's pages.
export const signed = (n) => (n >= 0 ? `+${n}` : `${n}`);
export const capString = (s) => s && s.charAt(0).toUpperCase() + s.slice(1);

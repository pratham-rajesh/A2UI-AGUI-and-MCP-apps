// The scripted model: a line with a number where a string belongs, then the corrected line.
export const GOOD = 'root = MetricCard("Cups sold this week", "142", "+8%")';
export const BAD = 'root = MetricCard("Cups sold this week", 142)';
export const PROMPT = 'How many cups did we sell this week?';
export const REPLIES = [BAD, GOOD];

// The scripted model: a program with a missing definition first, a complete one second.
export const PROGRAM = `root = Stack([title, sales, week, show, hide])
title = Text("Lemonade this week", "heading")
sales = MetricCard("Cups sold", "142", "+8%")
week = Chart("line", days, [24, 31, 27, 22, 38])
show = Button("Show details", "show_details")
hide = Button("Hide details", "hide_details")
days = ["Mon", "Tue", "Wed", "Thu", "Fri"]
`;

const BROKEN = PROGRAM.replace(/^days = .*\n/m, '');

export const PROMPT = "Show me this week's lemonade dashboard";
export const REPLIES = [BROKEN, PROGRAM];

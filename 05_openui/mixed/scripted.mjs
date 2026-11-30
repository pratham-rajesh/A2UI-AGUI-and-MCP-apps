// The scripted model: catalog lines first, the one HtmlArtifact line last.
import { EXPLORER } from '../../04_json_render/mixed/scripted.mjs';

export { EXPLORER };

export const CATALOG_PART = `root = Stack([title, picked, demand, clear, explorer])
title = Text("Plan the price of a cup", "heading")
picked = MetricCard("Selected price", "none yet")
demand = Table(["Price", "Cups sold"], [["$2", 32], ["$2.5", 24], ["$3", 14]])
clear = Button("Clear pick", "reset_pick")
`;

export const PROGRAM = CATALOG_PART + `explorer = HtmlArtifact("revenue explorer", ${JSON.stringify(EXPLORER)})\n`;

export const PROMPT = 'Help me choose a price per cup';
export const REPLIES = [PROGRAM];

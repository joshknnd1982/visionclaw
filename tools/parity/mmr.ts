// Copyright (C) 2026 Josh Kennedy
// This file is licensed under the GNU General Public License, version 2 or later.
// See LICENSE for the full terms.
//
// VisionClaw - the parity harness, for development only (docs/skillschain.md, Part 10, section 2). It runs
// SmallClaw's OWN function for putting found lines in order (mmrRerank, in the reference clone's
// src/tools/memory-mmr.ts, MIT, by XposeMarket) on the cases of mmr-cases.json and writes the order it gives for
// each as one line of JSON. tests/parity_mmr.py then holds VisionClaw's Python port (claw/mmr.py) against it.
//
// Nothing of the add-on needs this file, Node or TypeScript: the add-on is Python. It is run by a developer:
//
//   npx tsx tools/parity/mmr.ts tools/parity/mmr-cases.json
//
// It reads one file and writes to standard output. It changes nothing and goes nowhere online. It imports only
// SmallClaw's one pure module, which itself imports nothing, so SmallClaw's packages need not be installed.
//
// NOT RUN YET: Node is not on the owner's computer and is installed only with his yes (2026-11-21).

import { readFileSync } from 'node:fs';
import { mmrRerank } from '../../SmallClaw/src/tools/memory-mmr';

interface CaseItem {
  score: number;
  text: string;
}

interface Case {
  name: string;
  items: CaseItem[];
  max?: number;
  lambda?: number;
}

interface Answer {
  name: string;
  order: number[];
}

function main(): void {
  const path = process.argv[2];
  if (!path) {
    process.stderr.write('Give the file of cases, as in: npx tsx tools/parity/mmr.ts tools/parity/mmr-cases.json\n');
    process.exit(2);
  }
  const cases: Case[] = JSON.parse(readFileSync(path, 'utf8')).cases;
  const answers: Answer[] = cases.map((one) => {
    const items = one.items.map((item, at) => ({ id: String(at), score: item.score, content: item.text }));
    // SmallClaw's own weight unless the case names another; the case's limit, or every item.
    const ranked = mmrRerank(items, { lambda: one.lambda ?? 0.7, max: one.max ?? items.length });
    return { name: one.name, order: ranked.map((item) => Number(item.id)) };
  });
  process.stdout.write(JSON.stringify(answers) + '\n');
}

main();

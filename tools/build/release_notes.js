#!/usr/bin/env node
// Builds release notes from the matching "### vX.Y.Z" section of README.md "What's new".
//   usage: node tools/build/release_notes.js vX.Y.Z [README path]
'use strict';
const fs = require('fs'), path = require('path');
const root = path.resolve(__dirname, '..', '..');

const INSTALL = [
  'MAIDRUN desktop build.',
  '',
  '- **Windows**: \x60MAIDRUN-*-portable.exe\x60 runs without installing; \x60MAIDRUN-*-setup.exe\x60 is an installer. The builds are unsigned, so Windows SmartScreen may warn: click *More info* then *Run anyway*.',
  '- **Linux**: \x60chmod +x MAIDRUN-*.AppImage && ./MAIDRUN-*.AppImage\x60 (some distros need \x60libfuse2\x60), or unpack the \x60.tar.gz\x60 and run \x60./maidrun\x60.',
  '',
  'Controls: [see the Controls section of the README](https://github.com/AzriallSNR/maidrun/blob/main/README.md#controls).'
].join('\n');

function extract(markdown, version) {
  if (!/^v\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?$/.test(version || '')) {
    throw new Error('Invalid release version "' + (version || '') + '". Expected a version such as v0.4.9.');
  }
  const lines = markdown.replace(/\r\n?/g, '\n').split('\n');
  let inWhatsNew = false, capturing = false, fence = null;
  const sections = [];
  let current = null;
  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const f = line.match(/^ {0,3}(\x60{3,}|~{3,})(.*)$/);
    let heading = null;
    if (fence) {
      if (f && f[1][0] === fence[0] && f[1].length >= fence.length && !f[2].trim()) fence = null;
    } else if (f) {
      fence = f[1];
    } else {
      const m = line.match(/^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*$/);
      if (m) heading = { level: m[1].length, text: (m[2] || '').replace(/[ \t]+#+[ \t]*$/, '').trim() };
    }
    if (heading) {
      if (capturing && heading.level <= 3) {
        capturing = false;
        current = null;
      }
      if (heading.level <= 2) {
        inWhatsNew = heading.level === 2 && heading.text === "What's new";
      } else if (inWhatsNew && heading.level === 3 && heading.text === version) {
        capturing = true;
        current = [];
        sections.push(current);
        continue;
      }
    }
    if (capturing) current.push(line);
  }
  if (sections.length === 0) {
    throw new Error('No release notes for ' + version + ': add a "### ' + version + '" section under "## What\'s new" in README.md before releasing.');
  }
  if (sections.length > 1) {
    throw new Error('README.md has more than one "### ' + version + '" section under "## What\'s new". Keep only one.');
  }
  const body = sections[0].join('\n').trim();
  if (!body) throw new Error('The "### ' + version + '" section in README.md is empty. Write the release notes before releasing.');
  return body;
}

function releaseNotes(markdown, version) {
  return "## What's new in " + version + '\n\n' + extract(markdown, version) + '\n\n' + INSTALL + '\n';
}

if (require.main === module) {
  try {
    const [version, readme, ...rest] = process.argv.slice(2);
    if (!version || rest.length) throw new Error('usage: node tools/build/release_notes.js vX.Y.Z [README path]');
    process.stdout.write(releaseNotes(fs.readFileSync(readme || path.join(root, 'README.md'), 'utf8'), version));
  } catch (e) {
    console.error('release_notes: ' + e.message);
    process.exit(1);
  }
}
module.exports = { extract, releaseNotes };

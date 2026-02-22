#!/usr/bin/env node
/**
 * gen_ref_docs.js
 *
 * Regenerate templates/ref/*.md from the registry and JSON schema.
 * Usage: node scripts/gen_ref_docs.js
 */

const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const registry = require(path.join(ROOT, 'templates', 'registry.js'));
const schema = JSON.parse(
  fs.readFileSync(path.join(ROOT, 'schema', 'config.schema.json'), 'utf-8')
);
const REF_DIR = path.join(ROOT, 'templates', 'ref');

// ── Category Chinese names ──
const CATEGORY_CN = {
  cover: '封面',
  text: '文本',
  list: '列表',
  compare: '对比',
  timeline: '时间线',
  kpi: '数据',
  quote: '引用',
  ending: '结尾',
};

// ── Parse schema allOf rules into a map: templateId -> { required, properties } ──
function buildSchemaMap() {
  const allOf = schema.definitions.slide.allOf || [];
  // Base properties available on every slide
  const baseProps = schema.definitions.slide.properties || {};
  const map = {}; // templateId -> { required: [...], properties: { field: type } }

  for (const rule of allOf) {
    if (!rule.if || !rule.then) continue;

    const typeProp = rule.if.properties && rule.if.properties.type;
    if (!typeProp) continue;

    // Collect template IDs this rule applies to
    let ids = [];
    if (typeProp.const) ids = [typeProp.const];
    else if (typeProp.enum) ids = typeProp.enum;
    else continue;

    // Collect required fields
    let required = rule.then.required || [];

    // Also collect from anyOf inside then (e.g. text.block has anyOf with required)
    let anyOfRequired = [];
    if (rule.then.anyOf) {
      for (const alt of rule.then.anyOf) {
        if (alt.required) anyOfRequired.push(...alt.required);
      }
    }

    // Collect property types from then.properties
    const thenProps = {};
    if (rule.then.properties) {
      for (const [k, v] of Object.entries(rule.then.properties)) {
        thenProps[k] = v.type || 'any';
      }
    }
    // Also from anyOf alternatives
    if (rule.then.anyOf) {
      for (const alt of rule.then.anyOf) {
        if (alt.properties) {
          for (const [k, v] of Object.entries(alt.properties)) {
            thenProps[k] = v.type || 'any';
          }
        }
      }
    }

    for (const id of ids) {
      if (!map[id]) map[id] = { required: [], anyOfRequired: [], properties: {} };
      map[id].required.push(...required);
      map[id].anyOfRequired.push(...anyOfRequired);
      Object.assign(map[id].properties, thenProps);
    }
  }

  return { map, baseProps };
}

// ── Group templates by category ──
function groupByCategory() {
  const groups = {};
  for (const [id, meta] of Object.entries(registry)) {
    const cat = meta.category;
    if (!groups[cat]) groups[cat] = [];
    groups[cat].push({ id, ...meta });
  }
  return groups;
}

// ── Format a single template section ──
function formatTemplate(tmpl, schemaInfo, baseProps) {
  const lines = [];
  lines.push(`## ${tmpl.id}`);

  // Required fields
  const info = schemaInfo[tmpl.id] || { required: [], anyOfRequired: [], properties: {} };
  const allProps = { ...info.properties };

  // Deduplicate required
  const requiredSet = new Set(info.required);
  // anyOfRequired are alternatives (either/or), show them specially
  const anyOfSet = new Set(info.anyOfRequired);
  // Remove 'type' from display — always implied
  requiredSet.delete('type');

  // Build required line
  const reqParts = [];
  for (const f of requiredSet) {
    const t = allProps[f] || baseProps[f]?.type || 'string';
    reqParts.push(`${f}(${t})`);
  }
  // anyOf required (alternatives)
  if (anyOfSet.size > 0) {
    const anyOfArr = [...anyOfSet].filter(f => !requiredSet.has(f));
    if (anyOfArr.length > 0) {
      const formatted = anyOfArr.map(f => {
        const t = allProps[f] || baseProps[f]?.type || 'string';
        return `${f}(${t})`;
      });
      reqParts.push(formatted.join(' | '));
    }
  }

  if (reqParts.length > 0) {
    lines.push(`- **必填**: ${reqParts.join(', ')}`);
  }

  // Optional common fields (title, subtitle, text) — only if not already required
  const commonOptional = ['title', 'subtitle', 'text'];
  const optParts = [];
  for (const f of commonOptional) {
    if (!requiredSet.has(f) && !anyOfSet.has(f)) {
      const t = baseProps[f]?.type || 'string';
      optParts.push(`${f}(${t})`);
    }
  }
  if (optParts.length > 0) {
    lines.push(`- **可选**: ${optParts.join(', ')}`);
  }

  // Limits
  const limits = [];
  if (tmpl.maxTitleChars) limits.push(`title ≤ ${tmpl.maxTitleChars} 字`);
  if (tmpl.maxSubtitleChars) limits.push(`subtitle ≤ ${tmpl.maxSubtitleChars} 字`);
  if (tmpl.maxItems) limits.push(`最多 ${tmpl.maxItems} 项`);
  if (tmpl.maxItemsPerSide) limits.push(`每侧最多 ${tmpl.maxItemsPerSide} 项`);
  if (tmpl.maxItemTextChars) limits.push(`每项 text ≤ ${tmpl.maxItemTextChars} 字`);
  if (limits.length > 0) {
    lines.push(`- **限制**: ${limits.join(', ')}`);
  }

  // bestFor
  if (tmpl.bestFor && tmpl.bestFor.length > 0) {
    lines.push(`- **适用**: ${tmpl.bestFor.join(', ')}`);
  }

  return lines.join('\n');
}

// ── Main ──
function main() {
  const { map: schemaMap, baseProps } = buildSchemaMap();
  const groups = groupByCategory();

  // Ensure ref dir exists
  fs.mkdirSync(REF_DIR, { recursive: true });

  const generated = [];

  for (const [cat, templates] of Object.entries(groups)) {
    const cn = CATEGORY_CN[cat] || cat;
    const header = `# ${cat} ${cn}（${templates.length} 个模板）`;
    const sections = templates.map(t => formatTemplate(t, schemaMap, baseProps));
    const content = [header, '', ...sections.flatMap(s => [s, ''])].join('\n');

    const outPath = path.join(REF_DIR, `${cat}.md`);
    fs.writeFileSync(outPath, content, 'utf-8');
    generated.push(`  ${cat}.md  (${templates.length} templates)`);
  }

  console.log(`Generated ${generated.length} ref docs in templates/ref/:`);
  for (const g of generated) console.log(g);
}

main();

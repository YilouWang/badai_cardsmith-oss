const fs = require('fs');
const path = require('path');
const { loadDotEnv } = require('../../env');
const { resolveConfigTarget, readJson } = require('../utils');
const { resolveScorePaths } = require('../../quality/score');

const NOTION_API_BASE = 'https://api.notion.com/v1';
const NOTION_VERSION = '2022-06-28';

function stripHtml(text) {
  return String(text || '')
    .replace(/<br\s*\/?>/gi, ' ')
    .replace(/<[^>]*>/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function cleanText(text, maxLen = 2000) {
  const t = String(text || '').trim();
  if (!t) return '';
  if (t.length <= maxLen) return t;
  return `${t.slice(0, maxLen - 1)}…`;
}

function parseFolderMeta(baseDir) {
  const name = path.basename(baseDir);
  const m = name.match(/^(\d{4}-\d{2}-\d{2})-(.+)$/);
  if (!m) {
    return { folderName: name, date: null, slug: name };
  }
  return { folderName: name, date: m[1], slug: m[2] };
}

function loadQuality(configFile) {
  const { jsonPath } = resolveScorePaths(configFile);
  if (!fs.existsSync(jsonPath)) return null;
  try {
    return JSON.parse(fs.readFileSync(jsonPath, 'utf-8'));
  } catch (err) {
    return null;
  }
}

function inferMeta(configFile, baseDir, config, options) {
  const folder = parseFolderMeta(baseDir);
  const firstTitle = stripHtml(config?.slides?.[0]?.title || '');
  const title = cleanText(options.title || firstTitle || folder.slug.replace(/[-_]+/g, ' '), 180);
  const quality = loadQuality(configFile);
  const relPath = path.relative(process.cwd(), baseDir).split(path.sep).join('/');
  return {
    title,
    series: config?.series || '',
    theme: config?.theme || '',
    slideCount: Array.isArray(config?.slides) ? config.slides.length : 0,
    date: folder.date,
    slug: folder.slug,
    folderName: folder.folderName,
    folderPath: relPath.startsWith('..') ? baseDir : relPath,
    qualityScore: quality?.overallScore ?? null,
    qualityGrade: quality?.grade ?? null
  };
}

async function notionRequest({ token, method, endpoint, body }) {
  const res = await fetch(`${NOTION_API_BASE}${endpoint}`, {
    method,
    headers: {
      Authorization: `Bearer ${token}`,
      'Notion-Version': NOTION_VERSION,
      'Content-Type': 'application/json'
    },
    body: body ? JSON.stringify(body) : undefined
  });
  const text = await res.text();
  const payload = text ? JSON.parse(text) : {};
  if (!res.ok) {
    const msg = payload?.message || text || `HTTP ${res.status}`;
    const err = new Error(`Notion API error (${res.status}): ${msg}`);
    err.status = res.status;
    err.payload = payload;
    throw err;
  }
  return payload;
}

async function resolveParent(token, targetId) {
  try {
    const database = await notionRequest({
      token,
      method: 'GET',
      endpoint: `/databases/${targetId}`
    });
    return { kind: 'database', id: targetId, database };
  } catch (err) {
    const msg = String(err?.payload?.message || err?.message || '');
    const looksLikePage = msg.includes('is a page, not a database');
    if (!looksLikePage) throw err;
  }

  const page = await notionRequest({
    token,
    method: 'GET',
    endpoint: `/pages/${targetId}`
  });
  return { kind: 'page', id: targetId, page };
}

function pickPropertyName(databaseProperties, names, allowTypes) {
  const props = databaseProperties || {};
  const entries = Object.entries(props);
  if (!entries.length) return null;

  if (Array.isArray(names) && names.length) {
    for (const target of names) {
      const lower = String(target).toLowerCase();
      for (const [name, def] of entries) {
        if (name.toLowerCase() === lower) {
          if (!allowTypes || allowTypes.includes(def.type)) return name;
        }
      }
    }
  }

  if (!allowTypes || !allowTypes.length) return null;
  const hit = entries.find(([, def]) => allowTypes.includes(def.type));
  return hit ? hit[0] : null;
}

function optionExists(options, name) {
  if (!Array.isArray(options)) return false;
  return options.some((x) => x && x.name === name);
}

function toPropertyValue(propDef, value) {
  if (!propDef) return null;
  if (value === undefined || value === null || value === '') return null;

  const type = propDef.type;
  const text = cleanText(value);

  if (type === 'title') {
    return { title: [{ type: 'text', text: { content: text } }] };
  }
  if (type === 'rich_text') {
    return { rich_text: [{ type: 'text', text: { content: text } }] };
  }
  if (type === 'number') {
    const n = Number(value);
    return Number.isFinite(n) ? { number: n } : null;
  }
  if (type === 'date') {
    if (!/^\d{4}-\d{2}-\d{2}$/.test(String(value))) return null;
    return { date: { start: String(value) } };
  }
  if (type === 'checkbox') {
    return { checkbox: Boolean(value) };
  }
  if (type === 'url') {
    return { url: String(value) };
  }
  if (type === 'select') {
    if (propDef.select && propDef.select.options && !optionExists(propDef.select.options, text)) return null;
    return { select: { name: text } };
  }
  if (type === 'status') {
    if (propDef.status && propDef.status.options && !optionExists(propDef.status.options, text)) return null;
    return { status: { name: text } };
  }
  if (type === 'multi_select') {
    const arr = Array.isArray(value) ? value : String(value).split(',').map((x) => x.trim()).filter(Boolean);
    if (!arr.length) return null;
    return { multi_select: arr.map((name) => ({ name })) };
  }
  return null;
}

function buildProperties(database, meta, options) {
  const dbProps = database.properties || {};
  const result = {};

  const titleProp = options.titleProp || pickPropertyName(dbProps, ['Name', '标题', 'Title'], ['title']);
  if (!titleProp) throw new Error('Target database has no title property.');
  result[titleProp] = toPropertyValue(dbProps[titleProp], meta.title);

  const maybeSet = (propName, value) => {
    if (!propName || value === null || value === undefined || value === '') return;
    const payload = toPropertyValue(dbProps[propName], value);
    if (payload) result[propName] = payload;
  };

  maybeSet(pickPropertyName(dbProps, ['Series', '系列'], ['rich_text', 'select', 'multi_select']), meta.series);
  maybeSet(pickPropertyName(dbProps, ['Theme', '主题'], ['rich_text', 'select']), meta.theme);
  maybeSet(pickPropertyName(dbProps, ['Date', '日期', 'Publish Date', '发布时间'], ['date', 'rich_text']), meta.date);
  maybeSet(pickPropertyName(dbProps, ['Slides', '页数', 'Slide Count'], ['number', 'rich_text']), meta.slideCount);
  maybeSet(pickPropertyName(dbProps, ['Score', '质量分', 'Quality Score'], ['number', 'rich_text']), meta.qualityScore);
  maybeSet(pickPropertyName(dbProps, ['Grade', '评级', '等级'], ['select', 'rich_text', 'status']), meta.qualityGrade);
  maybeSet(pickPropertyName(dbProps, ['Path', '路径', 'Folder', '目录'], ['rich_text', 'url']), meta.folderPath);
  maybeSet(pickPropertyName(dbProps, ['Slug', '标识', 'ID'], ['rich_text']), meta.slug);

  const statusValue = options.status || '';
  if (statusValue) {
    maybeSet(pickPropertyName(dbProps, ['Status', '状态'], ['status', 'select', 'rich_text']), statusValue);
  }

  return result;
}

function buildChildren(meta, options) {
  if (options.children === false) return undefined;
  const lines = [
    `Series: ${meta.series || '-'}`,
    `Theme: ${meta.theme || '-'}`,
    `Slides: ${meta.slideCount}`,
    `Quality: ${meta.qualityScore != null ? `${meta.qualityScore} (${meta.qualityGrade || '-'})` : 'N/A'}`,
    `Path: ${meta.folderPath}`
  ];
  return [
    {
      object: 'block',
      type: 'bulleted_list_item',
      bulleted_list_item: {
        rich_text: [{ type: 'text', text: { content: lines[0] } }]
      }
    },
    {
      object: 'block',
      type: 'bulleted_list_item',
      bulleted_list_item: {
        rich_text: [{ type: 'text', text: { content: lines[1] } }]
      }
    },
    {
      object: 'block',
      type: 'bulleted_list_item',
      bulleted_list_item: {
        rich_text: [{ type: 'text', text: { content: lines[2] } }]
      }
    },
    {
      object: 'block',
      type: 'bulleted_list_item',
      bulleted_list_item: {
        rich_text: [{ type: 'text', text: { content: lines[3] } }]
      }
    },
    {
      object: 'block',
      type: 'bulleted_list_item',
      bulleted_list_item: {
        rich_text: [{ type: 'text', text: { content: lines[4] } }]
      }
    }
  ];
}

async function notionSyncCommand(targetPath, options = {}) {
  if (!targetPath) {
    throw new Error('Please provide a config file or rednote folder path.');
  }

  loadDotEnv();
  const apiKey = options.apiKey || process.env.NOTION_API_KEY || process.env.NOTION_TOKEN;
  const databaseId = options.databaseId || process.env.NOTION_DATABASE_ID;

  if (!databaseId) throw new Error('Missing database id. Use --database-id or NOTION_DATABASE_ID.');
  if (!apiKey) throw new Error('Missing Notion API key. Use --api-key or NOTION_API_KEY.');

  const { configFile, baseDir } = resolveConfigTarget(targetPath);
  if (!fs.existsSync(configFile)) {
    throw new Error(`Config not found: ${configFile}`);
  }

  const config = readJson(configFile);
  const meta = inferMeta(configFile, baseDir, config, options);

  const parent = await resolveParent(apiKey, databaseId);
  let body;
  if (parent.kind === 'database') {
    const properties = buildProperties(parent.database, meta, options);
    body = {
      parent: { database_id: databaseId },
      properties
    };
  } else {
    body = {
      parent: { page_id: databaseId },
      properties: {
        title: {
          title: [{ type: 'text', text: { content: cleanText(meta.title, 180) } }]
        }
      }
    };
  }
  const children = buildChildren(meta, options);
  if (children && children.length) body.children = children;

  if (options.dryRun) {
    console.log(JSON.stringify(body, null, 2));
    return;
  }

  const page = await notionRequest({
    token: apiKey,
    method: 'POST',
    endpoint: '/pages',
    body
  });

  if (parent.kind === 'page') {
    console.log('Parent type: page (created as child page, non-database mode)');
  }
  console.log(`Notion synced: ${page.url}`);
  console.log(`Page id: ${page.id}`);
}

module.exports = notionSyncCommand;

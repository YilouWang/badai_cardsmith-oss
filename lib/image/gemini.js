const fs = require('fs');
const path = require('path');
const { loadDotEnv } = require('../env');

function ensureDir(dirPath) {
  fs.mkdirSync(dirPath, { recursive: true });
}

function extensionForMime(mimeType) {
  if (!mimeType) return 'png';
  if (mimeType.includes('jpeg')) return 'jpg';
  if (mimeType.includes('png')) return 'png';
  if (mimeType.includes('webp')) return 'webp';
  return 'png';
}

function ensureExtension(filePath, mimeType) {
  const ext = path.extname(filePath);
  if (ext) return filePath;
  return `${filePath}.${extensionForMime(mimeType)}`;
}

function findInlineData(payload) {
  const candidates = payload.candidates || [];
  for (const candidate of candidates) {
    const parts = (candidate.content && candidate.content.parts) || [];
    for (const part of parts) {
      const inlineData = part.inlineData || part.inline_data;
      if (inlineData && inlineData.data) {
        return { data: inlineData.data, mimeType: inlineData.mimeType || inlineData.mime_type };
      }
    }
  }
  return null;
}

async function generateGeminiImage(options) {
  loadDotEnv();
  const apiKey = options.apiKey || process.env.GEMINI_API_KEY;
  if (!apiKey) {
    throw new Error('Missing GEMINI_API_KEY. Put it in .env or pass --api-key.');
  }

  const model = options.model || 'gemini-3-pro-image-preview';
  const prompt = options.prompt;
  if (!prompt) throw new Error('Prompt is required.');

  const generationConfig = {
    responseModalities: ['TEXT', 'IMAGE']
  };
  if (options.aspectRatio || options.imageSize) {
    generationConfig.imageConfig = {};
    if (options.aspectRatio) generationConfig.imageConfig.aspectRatio = options.aspectRatio;
    if (options.imageSize) generationConfig.imageConfig.imageSize = options.imageSize;
  }

  const body = {
    contents: [
      {
        parts: [{ text: prompt }]
      }
    ],
    generationConfig
  };

  const endpoint = `https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`;
  const res = await fetch(endpoint, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'x-goog-api-key': apiKey
    },
    body: JSON.stringify(body)
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Gemini API error (${res.status}): ${text}`);
  }

  const payload = await res.json();
  const inline = findInlineData(payload);
  if (!inline || !inline.data) {
    throw new Error('Gemini API response did not include image data.');
  }

  const outPath = ensureExtension(options.outPath, inline.mimeType);
  ensureDir(path.dirname(outPath));
  const buffer = Buffer.from(inline.data, 'base64');
  fs.writeFileSync(outPath, buffer);

  return { outPath, mimeType: inline.mimeType, model };
}

module.exports = { generateGeminiImage };

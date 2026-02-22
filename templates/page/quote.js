const { wrapHtml, getWatermark } = require('../core/shared');

function quoteCard(data, theme, config) {
  const isMini = data.variant === 'mini';
  const cardColor = data.cardColor || 'var(--card-bg)';
  const css = `
    .quote-wrap {
      width: 100%;
      padding: ${isMini ? '40px 36px' : '80px 60px'};
      background: ${cardColor};
      border-radius: ${isMini ? '24px' : '36px'};
      position: relative;
    }
    .quote-mark {
      position: absolute;
      top: ${isMini ? '-24px' : '-40px'};
      left: ${isMini ? '18px' : '30px'};
      font-size: ${isMini ? '72px' : '120px'};
      color: var(--accent);
      opacity: 0.7;
    }
    .quote {
      font-size: ${isMini ? '32px' : '48px'};
      line-height: 1.6;
      font-weight: ${isMini ? '600' : '700'};
      text-align: left;
    }
    .author {
      margin-top: ${isMini ? '20px' : '40px'};
      text-align: right;
      font-size: ${isMini ? '22px' : '32px'};
      color: var(--text-muted);
    }
    .note {
      margin-top: ${isMini ? '14px' : '24px'};
      background: var(--accent);
      color: #0a0a0a;
      padding: ${isMini ? '8px 12px' : '12px 18px'};
      border-radius: 12px;
      font-size: ${isMini ? '20px' : '26px'};
      font-weight: 700;
      display: inline-block;
    }
  `;
  const html = `
    <div class="page-num">${data.pageNum || ''}</div>
    <div class="quote-wrap">
      <div class="quote-mark">"</div>
      <div class="quote">${data.quote || ''}</div>
      ${data.author ? `<div class="author">— ${data.author}</div>` : ''}
      ${data.note ? `<div class="note">${data.note}</div>` : ''}
    </div>
    <div class="watermark">${getWatermark(data, config)}</div>
  `;
  return wrapHtml(theme, css, html);
}

module.exports = { quoteCard };

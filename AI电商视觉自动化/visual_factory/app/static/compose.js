// Work on a copy. Remove only near-white pixels reachable from the outer edge.
function clearWhite(canvas) {
  const {width: w, height: h} = canvas;
  const ctx = canvas.getContext('2d');
  const pixels = ctx.getImageData(0, 0, w, h);
  const data = pixels.data;
  const queue = new Uint32Array(w * h);
  let end = 0;
  function visit(index) {
    const i = index * 4;
    if (data[i + 3] && Math.min(data[i], data[i + 1], data[i + 2]) >= 250) {
      data[i + 3] = 0;
      queue[end++] = index;
    }
  }
  for (let x = 0; x < w; x++) {
    visit(x);
    visit((h - 1) * w + x);
  }
  for (let y = 0; y < h; y++) {
    visit(y * w);
    visit(y * w + w - 1);
  }
  for (let start = 0; start < end; start++) {
    const i = queue[start];
    if (i % w) visit(i - 1);
    if (i % w < w - 1) visit(i + 1);
    if (i >= w) visit(i - w);
    if (i < (h - 1) * w) visit(i + w);
  }
  ctx.putImageData(pixels, 0, 0);
  let left = w, right = -1, top = h, bottom = -1;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      if (!data[(y * w + x) * 4 + 3]) continue;
      left = Math.min(left, x);
      top = Math.min(top, y);
      right = Math.max(right, x);
      bottom = y;
    }
  }
  if (right < left) throw Error('去白底后没有可见内容，请关闭去白底或调整裁切范围');
  return {x:left, y:top, w:right-left+1, h:bottom-top+1};
}

const photoCache = new Map();
const thumbnailCache = new Map();
export function assetUrl(project, id) {
  return '/api/projects/' + project + '/studio/assets/' + id;
}

async function prepare(url, layer) {
  const img = new Image();
  img.src = url;
  await img.decode().catch(() => { throw Error('无法打开素材，请检查原文件或更换图片'); });
  const source = document.createElement('canvas');
  const top = Math.round(img.height * layer.top / 100);
  const height = Math.max(1, Math.round(img.height * (100 - layer.top - layer.bottom) / 100));
  const ratio = Math.min(1, 2600 / Math.max(img.width, height));
  source.width = Math.max(1, Math.round(img.width * ratio));
  source.height = Math.max(1, Math.round(height * ratio));
  source.getContext('2d').drawImage(img, 0, top, img.width, height, 0, 0, source.width, source.height);
  const bounds = layer.cut ? clearWhite(source) : {x:0, y:0, w:source.width, h:source.height};
  return {source, ...bounds};
}

function product(project, layer, thumbnail) {
  const url = assetUrl(project, layer.asset) + (thumbnail ? "?thumb=true" : "");
  const key = [url,layer.top,layer.bottom,layer.cut].join(':');
  const cache = thumbnail ? thumbnailCache : photoCache;
  const photo = cache.get(key) || prepare(url, layer).catch(error => {
    cache.delete(key);
    throw error;
  });
  cache.delete(key);
  cache.set(key, photo);
  if (cache.size > (thumbnail ? 50 : 7)) cache.delete(cache.keys().next().value);
  return photo;
}

function text(ctx, page) {
  const [r,g,b] = page.background.slice(1).match(/../g).map(hex => parseInt(hex,16));
  const light = r * .299 + g * .587 + b * .114 > 145;
  const {width, height} = page;
  ctx.textAlign = page.align;
  ctx.textBaseline = 'top';
  const x = page.align === 'left' ? width * .072 : width / 2;
  let y = height * .071;
  for (const [line, size, weight] of [[page.title,.068,700],[page.subtitle,.034,400]]) {
    if (!line) continue;
    const font = ' "Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif';
    ctx.font = weight + ' ' + size * width + 'px' + font;
    const fitted = Math.min(1, width * .86 / ctx.measureText(line).width);
    ctx.font = weight + ' ' + size * width * fitted + 'px' + font;
    ctx.fillStyle = light ? '#162737' : '#ffffff';
    ctx.globalAlpha = weight === 700 ? 1 : .8;
    ctx.fillText(line, x, y);
    y += size * width * 1.38;
  }
  ctx.globalAlpha = 1;
}

export async function render(project, page, thumbnail=false) {
  if (thumbnail) {
    page = {...page, width:200, height:Math.round(page.height * 200 / page.width)};
  }
  const canvas = document.createElement('canvas');
  const {width, height} = page;
  canvas.width = width;
  canvas.height = height;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = page.background;
  ctx.fillRect(0, 0, width, height);
  ctx.imageSmoothingQuality = 'high';
  const boxes = [];
  for (const layer of page.layers) {
    if (layer.hidden || layer.opacity === 0) {
      boxes.push(null);
      continue;
    }
    const image = await product(project, layer, thumbnail);
    const factor = Math.min(width / image.w, height / image.h) * layer.scale;
    const w = image.w * factor, h = image.h * factor;
    const angle = layer.angle * Math.PI / 180;
    const x = layer.x * width, y = layer.y * height;
    ctx.save();
    ctx.globalAlpha = layer.opacity ?? 1;
    ctx.translate(x, y);
    ctx.rotate(angle);
    if (layer.shadow) {
      ctx.shadowColor = '#0b14272e';
      ctx.shadowBlur = width * .024;
      ctx.shadowOffsetY = width * .012;
    }
    ctx.drawImage(image.source, image.x, image.y, image.w, image.h, -w/2, -h/2, w, h);
    ctx.restore();
    boxes.push({x,y,w,h,angle});
  }
  text(ctx, page);
  return {canvas, boxes};
}

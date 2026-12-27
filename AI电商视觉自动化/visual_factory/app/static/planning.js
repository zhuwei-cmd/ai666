// Deliberately deterministic. Product facts, SKU names and quantities are never inferred.
export const categories = {
  hero:'主图', angle:'多角度', detail:'细节', packaging:'包装', scene:'场景',
  sku:'SKU', background:'背景', reference:'参考', other:'待分类',
};
export const types = {main:'主图', detail:'详情', sku:'SKU'};
export const styles = {
  clean:{name:'纯白陈列', background:'#ffffff', align:'center', shadow:false},
  warm:{name:'暖白画册', background:'#f6f1e8', align:'center', shadow:true},
  dark:{name:'深蓝特写', background:'#182b42', align:'left', shadow:true},
  sage:{name:'青灰对照', background:'#e0e8e4', align:'left', shadow:true, columns:2},
};
export const productPhoto = a => !['background','reference'].includes(a.kind);
export const visible = p => p.layers.some(l => !l.hidden && l.opacity !== 0);
export const uid = () => Array.from(crypto.getRandomValues(new Uint32Array(4)), n => n.toString(16)).join('-');
export const newLayer = asset => ({
  asset, x:.5, y:.5, scale:.78, angle:0, cut:true, shadow:false, top:0, bottom:0,
  locked:false, hidden:false, opacity:1,
});
export function normalize(p) {
  return {...p, pageId:p.pageId || uid(), kind:p.kind || (p.height > p.width ? 'detail' : 'main'),
    layers:p.layers.map(l => ({...newLayer(l.asset), ...l}))};
}

function kindOf(s, index) {
  if (/^(sku|s\d)/i.test(s.image_no) || /SKU/i.test(s.role)) return 'sku';
  if (/^D/i.test(s.image_no) || /详情/.test(s.role)) return 'detail';
  if (/^M/i.test(s.image_no) || /主图/.test(s.role)) return 'main';
  return index < 5 ? 'main' : 'detail';
}

function suggest(spec, kind, photos, index) {
  const text = [spec.role,spec.composition,spec.copy?.title].join(' ').toLowerCase();
  const category = kind === 'sku' ? 'sku' : /特写|细节|局部/.test(text) ? 'detail'
    : /包装|盒装/.test(text) ? 'packaging' : /场景|使用/.test(text) ? 'scene'
    : /背面|侧面/.test(text) ? 'angle' : 'hero';
  const candidates = kind === 'sku' ? photos.filter(a => a.kind === 'sku') : photos;
  const score = a => {
    const name = a.filename.toLowerCase();
    const tokens = new Set();
    for (const m of text.matchAll(/(?=([\u4e00-\u9fff]{2}))/g)) tokens.add(m[1]);
    return (a.kind === category ? 4 : 0) + [...tokens].filter(t => t && name.includes(t)).length * 3;
  };
  const ranked = candidates.map(a => [a,score(a)]).sort((a,b) => b[1]-a[1]);
  const best = ranked.filter(r => r[1] === ranked[0][1]);
  const chosen = best.length && best[0][1] ? best[index % best.length][0] : null;
  return {ids:[chosen?.id || ''], reason:chosen ? '分类 / 文件名建议' : '待选择素材'};
}

export function matchPlan(specs, assets) {
  const photos = assets.filter(productPhoto);
  const ordered = [...specs].sort((a,b) => {
    const rank = s => /^M/i.test(s.image_no) ? 0 : /^S/i.test(s.image_no) ? 2 : 1;
    return rank(a)-rank(b) || a.image_no.localeCompare(b.image_no,'zh',{numeric:true});
  });
  return ordered.map((s,i) => {
    const kind = kindOf(s,i);
    const title = String(s.copy?.title || s.message || s.role).slice(0,80);
    const subtitle = String(s.copy?.subtitle || '').slice(0,120);
    const label = s.image_no + ' · ' + s.role;
    // Only the explicit product reference segment is parsed, never competitor photo numbers.
    const numbers = s.proof?.match(/(?:实拍|素材|产品图)\s*(?:编号)?\s*[:：]?\s*((?:A?\d{1,4}[、,，\s]*)+)/i)?.[1];
    const refs = numbers?.match(/A?\d+/gi);
    let selection;
    if (refs) {
      const ids = refs.map(ref => {
        const matches = photos.filter(a => /^A/i.test(ref) ? a.code === ref.toUpperCase() : a.source === +ref);
        return matches.length === 1 ? matches[0].id : '';
      });
      selection = {ids, reason:'实拍 ' + refs.join('、') + (ids.includes('') ? ' · 缺失或重号' : '')};
    } else selection = suggest(s,kind,photos,i);
    const pending = /待确认|待核实|待补/.test([s.composition,s.message,title,subtitle,s.proof].join(' '));
    return {kind,title,subtitle,label,pending,specId:s.id, ...selection};
  });
}

export function arrange(page, style) {
  const {width:w,height:h,layers} = page;
  const n = layers.length;
  const top = page.title || page.subtitle ? .235 : .06;
  const columns = Math.min(n,style.columns || Math.ceil(Math.sqrt(n*w/h)));
  const rows = Math.ceil(n / columns);
  const dy = (.96-top)/rows;
  // Constrain both axes even for very wide or very tall source photos.
  const scale = .91 * Math.min(1/columns,dy);
  return {...page, align:style.align, background:style.background,
    layers:layers.map((layer,i) => {
      const count = Math.min(columns,n-Math.floor(i/columns)*columns);
      return {...layer, scale, x:.5+(i%columns-(count-1)/2)/columns, y:top+dy*(Math.floor(i/columns)+.5),
        angle:0, shadow:style.shadow};
    })};
}

export function applyLayout(page, layout) {
  if (layout.layers.length !== page.layers.length) throw Error('素材数量与模板图层数不一致');
  return {...page, ...layout, layers:layout.layers.map((slot,i) => ({...slot, asset:page.layers[i].asset}))};
}

export function buildPage(row, style, platform) {
  const spec = platform?.[row.kind] || platform?.main;
  const page = normalize({width:spec?.width || 800, height:spec?.height || (row.kind === 'detail' ? 1050 : 800),
    title:row.title, subtitle:row.subtitle, kind:row.kind, specId:row.specId || '', layers:row.ids.map(newLayer)});
  return style.layers ? applyLayout(page,style) : arrange(page,style);
}

// Reuse a previous manual crop only for the same project, shot set and aspect ratio.
// Each source keeps its own geometry and stacking order, even if the brief lists it last.
export function reuseComposition(pages, next) {
  const signature = p => JSON.stringify(p.layers.map(l => l.asset).sort());
  const previous = pages.find(p => p.kind === next.kind && p.width*next.height === next.width*p.height &&
    p.layers.every(l => !l.hidden && l.opacity !== 0) && signature(p) === signature(next) &&
    (!p.specId || p.specId === next.specId) && Boolean(p.title) === Boolean(next.title));
  if (!previous) return next;
  return {...next, background:previous.background, align:previous.align,
    layers:previous.layers.map(l => ({...l,locked:false}))};
}

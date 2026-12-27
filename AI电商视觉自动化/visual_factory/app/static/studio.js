import {assetUrl, render} from './compose.js';

import {categories, types, newLayer, normalize, uid, visible, productPhoto} from './planning.js';
import {connect} from './workflow.js';

const $ = id => document.getElementById(id);
const canvas = $('canvas');
const settings = ['scale', 'angle', 'top', 'bottom','opacity'];
let needsUpgrade = false;
let reviews = [], savedPages = new Map();
let pendingFiles = [], specs = [];
let project, assets = [], pages = [], current = 0, selected = -1, revision = 0;
let undo = [], redo = [], saved, busy = false, drawing = 0, boxes = [], drag, timer;
const page = () => pages[current];
const layer = () => page()?.layers[selected];
const snapshot = () => JSON.stringify({pages, current, selected});
const dirty = () => project && JSON.stringify(pages) !== saved;
const clamp = n => Math.max(0, Math.min(1, n));
const filename = id => assets.find(a => a.id === id)?.filename || '素材已丢失';
const blank = () => normalize({width:1600, height:1600, background:'#ffffff', align:'center', title:'', subtitle:'', layers:[]});
const labels = {approved:'已通过', rework:'待返工', submitted:'待复审', pending:'待审图'};
function verdict(item) {
  const last = reviews.find(r => r.pageId === item.pageId);
  if (last?.decision === 'rework') return 'rework';
  if (!last?.current || savedPages.get(item.pageId) !== JSON.stringify(item)) return 'pending';
  return last.decision;
}
function markSaved() {
  needsUpgrade = false;
  saved = JSON.stringify(pages);
  savedPages = new Map(pages.map(p => [p.pageId,JSON.stringify(p)]));
}
function updateBadge(item,i) {
  const decision = verdict(item);
  const button = $('pages').children[i];
  if (button) {
    button.classList.remove(...Object.keys(labels));
    button.classList.add(decision);
    button.title = [item.title,types[item.kind],labels[decision]].join(' · ');
    button.lastChild.textContent = types[item.kind] + String(i+1).padStart(2,'0');
  }
  if (current === i) {
    $('review').textContent = '审图 · ' + labels[decision];
    $('review').className = decision;
  }
}
$('kind').replaceChildren(new Option('自动分类','auto'),...Object.entries(categories).map(([k,v]) => new Option(v,k)));
$('filter').replaceChildren(new Option('全部分类',''),...Object.entries(categories).map(([k,v]) => new Option(v,k)));
$('pageKind').replaceChildren(...Object.entries(types).map(([k,v]) => new Option(v,k)));
$('pageKind').onchange = () => { remember(); page().kind = $('pageKind').value; status(); };

function notify(message) {
  clearTimeout(timer);
  $('notice').textContent = message;
  $('notice').hidden = false;
  timer = setTimeout(() => $('notice').hidden = true, 5000);
}

async function request(path, options) {
  const res = await fetch('/api/projects' + path, options);
  if (!res.ok) {
    const problem = await res.json().catch(() => ({}));
    throw Error(typeof problem.detail === 'string' ? problem.detail : '请求失败，请检查输入内容和服务状态');
  }
  return res;
}

function json(method, content) {
  return {method, headers:{'Content-Type':'application/json'}, body:JSON.stringify(content)};
}

async function locked(action) {
  if (busy) return;
  busy = true;
  document.querySelector('main').inert = document.querySelector('header').inert = true;
  try {
    return await action();
  } catch (err) {
    notify(err.message);
  } finally {
    document.querySelector('main').inert = document.querySelector('header').inert = false;
    busy = false;
    status();
  }
}

function status() {
  $('state').textContent = !project ? '' : dirty() ? '有未保存的修改' : revision ? '已保存' : '新草稿';
  $('save').disabled = !project || !dirty();
  $('download').disabled = !project || !visible(page());
  for (const id of ['review','versions','templates','plan','organize','deliver']) $(id).disabled = !project;
  if (project) updateBadge(page(),current);
  const hasBlank = pages.some(p => !visible(p));
  $('bundle').disabled = !project || !pages.length || hasBlank;
  $('bundle').title = hasBlank ? '请为每一页添加素材，或删除空白页' : '下载全部页面';
  $('undo').disabled = !undo.length;
  $('redo').disabled = !redo.length;
  $('batch').disabled = !assets.some(productPhoto);
  $('duplicate').disabled = !project || pages.length >= 32;
  $('removePage').disabled = !project || (pages.length === 1 && !page()?.layers.length && !page()?.title && !page()?.subtitle);
  $('settings').disabled = !project;
  $('pageNumber').textContent = project ? (current + 1) + ' / ' + pages.length : '';
  $('project').disabled = !project;
}

function remember() {
  undo.push(snapshot());
  if (undo.length > 50) undo.shift();
  redo = [];
}

function restore(from, to) {
  if (!from.length) return;
  to.push(snapshot());
  ({pages, current, selected} = JSON.parse(from.pop()));
  refresh();
}

function addButton(parent, label, fn) {
  const button = document.createElement('button');
  button.textContent = label;
  button.onclick = fn;
  parent.append(button);
  return button;
}

function thumbnail(button, id) {
  const img = new Image();
  img.src = assetUrl(project.id, id) + '?thumb=true';
  img.alt = '';
  img.loading = 'lazy';
  button.prepend(img);
  button.title = filename(id);
}

async function openProject(id) {
  const list = await (await request('')).json();
  const target = list.find(p => p.id === id) || list[0];
  let draft = null, files = [], roles = [], history = [];
  if (target) {
    [draft, files, roles] = await Promise.all(['/studio/draft','/studio/catalog','/image-specs'].map(async path =>
      (await request('/' + target.id + path)).json()));
    history = await (await request('/'+target.id+'/studio/reviews?revision='+(draft?.revision || 0))).json();
  }
  project = target;
  reviews = history;
  setSpecs(roles);
  $('filter').value = '';
  $('kind').value = 'auto';
  $('project').replaceChildren(...list.map(p => new Option(p.name,p.id)));
  if (project) {
    $('project').value = project.id;
    localStorage.setItem('vf.project', project.id);
    $('manage').href = '/manage?project=' + project.id;
  }
  revision = draft?.revision || 0;
  pages = draft?.pages.map(normalize) || [blank()];
  markSaved();
  needsUpgrade = draft?.pages.some(p=>!p.pageId) || false;
  current = 0;
  selected = page().layers.length - 1;
  undo = [];
  redo = [];
  showAssets(files);
  refresh();
}

function setSpecs(roles) {
  specs = roles;
  $('spec').hidden = !roles.length;
  $('spec').replaceChildren(new Option('从项目分镜填入文案…',''),
    ...roles.map(s => new Option(s.image_no + ' · ' + s.role, s.id)));
}
$('filter').onchange = () => showAssets(assets);
function showAssets(files) {
  assets = files.filter(a => a.width && a.height);
  const shown = assets.filter(a => !$('filter').value || $('filter').value === a.kind);
  $('count').textContent = shown.length + ' / ' + assets.length + ' 张';
  $('assets').replaceChildren();
  for (const asset of shown) {
    const button = addButton($('assets'), asset.filename, () => addLayer(asset.id));
    const line = document.createElement('strong');
    line.textContent = asset.code + ' · ' + (categories[asset.kind] || '其他');
    button.prepend(line);
    thumbnail(button, asset.id);
  }
}

function addLayer(id) {
  if (page().layers.length >= 10) return notify('每页最多放 10 张素材');
  remember();
  const item = newLayer(id);
  if (assets.find(a => a.id === id)?.kind === 'background') item.cut = false;
  if (page().title || page().subtitle) {
    item.y = .6;
    item.scale = .67;
  }
  if (page().layers.length) {
    item.scale = .45;
    item.y = .7;
  }
  selected = page().layers.push(item) - 1;
  refresh();
}

function upload(files) {
  if (!files.length) return;
  if (!project) {
    pendingFiles = files;
    $('dialog').showModal();
    return;
  }
  locked(async () => {
    const added = [], errors = [];
    for (const file of files) {
      $('state').textContent = '上传 ' + (added.length + errors.length + 1) + '/' + files.length;
      try {
        const form = new FormData();
        form.append('file', file);
        const result = await request('/' + project.id + '/assets?kind=' + $('kind').value + '&image_only=true',
          {method:'POST', body:form});
        added.push(await result.json());
      } catch (error) { errors.push(file.name + ' ' + error.message); }
    }
    $('filter').value = '';
    showAssets(await api('/studio/catalog'));
    const first = added.find(productPhoto);
    if (first && !page().layers.length) addLayer(first.id);
    notify('已上传 ' + added.length + ' 张' + (errors.length ? '，失败 ' + errors.length + ' 张。' + errors[0] : ''));
    $('files').value = '';
  });
}

function fit() {
  const factor = Math.min(($('stage').clientWidth-48)/canvas.width, ($('stage').clientHeight-48)/canvas.height);
  canvas.style.width = canvas.width * factor + 'px';
  canvas.style.height = canvas.height * factor + 'px';
}

function copyCanvas(target, original, ratio=1) {
  target.width = Math.round(original.width * ratio);
  target.height = Math.round(original.height * ratio);
  target.getContext('2d').drawImage(original, 0, 0, target.width, target.height);
}

let paintFrame;
function paint() {
  status();
  const token = ++drawing;
  boxes = [];
  cancelAnimationFrame(paintFrame);
  $('empty').hidden = Boolean(page().layers.length);
  if (!$('empty').hidden) {
    const preview = $('pages').querySelector('.active canvas');
    if (preview) preview.width = 0;
  }
  canvas.hidden = !$('empty').hidden;
  $('hint').textContent = !project ? '创建项目后，可将多张商品图放在同一画布上。' :
    assets.length ? '点击素材添加到画布，拖动调整位置。' : '可一次选择多张商品照片。';
  $('start').textContent = !project ? '新建项目' : assets.length ? '添加第一张' : '选择实拍图';
  if (canvas.hidden) return;
  paintFrame = requestAnimationFrame(async () => {
    try {
      const result = await render(project.id, structuredClone(page()));
      if (token !== drawing) return;
      boxes = result.boxes;
      copyCanvas(canvas, result.canvas);
      fit();
      const preview = $('pages').querySelector('.active canvas');
      copyCanvas(preview, canvas, 100 / canvas.width);
    } catch (error) {
      if (token === drawing) {
        canvas.getContext('2d').clearRect(0,0,canvas.width,canvas.height);
        notify(error.message);
      }
    }
  });
}

function showLayers() {
  $('layers').replaceChildren();
  $('layerCount').textContent = page().layers.length + ' / 10';
  page().layers.forEach((item,i) => {
    const prefix = (item.hidden ? '隐 · ' : '') + (item.locked ? '锁 · ' : '');
    const button = addButton($('layers'), prefix + filename(item.asset), () => {
      selected = i;
      showLayers();
    });
    thumbnail(button,item.asset);
    button.classList.toggle('active', selected === i);
  });
  $('edit').hidden = !layer();
  if (!layer()) return;
  $('hide').textContent = layer().hidden ? '显示' : '隐藏';
  $('lock').textContent = layer().locked ? '解锁' : '锁定';
  $('transform').disabled = layer().locked;
  $('hide').disabled = layer().locked;
  $('copyLayer').disabled = page().layers.length >= 10;
  $('replace').replaceChildren(...assets.map(a => new Option(a.code+' · '+a.filename,a.id)));
  $('replace').value = layer().asset;
  $('lower').disabled = selected === 0 || !!page().layers[selected-1]?.locked;
  $('raise').disabled = selected === page().layers.length - 1 || !!page().layers[selected+1]?.locked;
  for (const id of ['cut','shadow']) $(id).checked = layer()[id];
  for (const id of settings) {
    $(id).value = ['scale','opacity'].includes(id) ? Math.round(100 * layer()[id]) : layer()[id];
    $(id + 'Value').value = $(id).value + (id === 'angle' ? '°' : '%');
  }
}

let strip = 0;
function showPages() {
  const token = ++strip;
  $('pages').replaceChildren();
  if (!project) return;
  const previews = pages.map((item,i) => {
    const button = addButton($('pages'), String(i+1).padStart(2,'0'), () => {
      current = i;
      selected = page().layers.length - 1;
      refresh(false);
    });
    const mini = document.createElement('canvas');
    button.prepend(mini);
    updateBadge(item,i);
    return mini;
  });
  const add = addButton($('pages'),'＋',() => insert(blank()));
  add.className = 'add';
  add.title = '添加空白页';
  add.disabled = pages.length >= 32;
  // Build thumbnails sequentially to bound memory for large sets.
  (async () => {
    for (const [index,item] of pages.entries()) {
      if (token !== strip) break;
      if (!item.layers.length || index === current) continue;
      try {
        const result = await render(project.id, structuredClone(item), true);
        if (token === strip && index !== current) copyCanvas(previews[index], result.canvas, 100 / result.canvas.width);
      } catch { previews[index].parentNode.title = '请检查该页素材'; }
    }
  })();
}

function refresh(rebuild=true) {
  if (rebuild) showPages();
  Array.from($('pages').children).forEach((b,i) => b.classList.toggle('active', i === current));
  $('pages').querySelector('.active')?.scrollIntoView({inline:'nearest',block:'nearest'});
  $('spec').value = page().specId || '';
  showDirections();
  $('pageKind').value = page().kind;
  const size = page().width + 'x' + page().height;
  if (![...$('size').options].some(o => o.value === size)) $('size').add(new Option(size,size));
  $('size').value = size;
  $('align').textContent = page().align === 'center' ? '居中' : '靠左';
  $('title').value = page().title;
  $('subtitle').value = page().subtitle;
  $('custom').value = page().background;
  for (const b of document.querySelectorAll('[data-color]')) b.classList.toggle('active', b.dataset.color === page().background);
  showLayers();
  paint();
}

function insert(item) {
  if (pages.length >= 32) return notify('每个项目最多 32 页');
  remember();
  pages.splice(++current,0,item);
  selected = item.layers.length - 1;
  refresh();
}

function point(event) {
  const bounds = canvas.getBoundingClientRect();
  return [(event.clientX - bounds.left)/bounds.width, (event.clientY - bounds.top)/bounds.height];
}

canvas.onpointerdown = event => {
  const [x,y] = point(event);
  const index = boxes.findLastIndex((box,i) => {
    if (!box || page().layers[i].locked) return false;
    const dx = x * page().width - box.x, dy = y * page().height - box.y;
    const c = Math.cos(box.angle), s = Math.sin(box.angle);
    return Math.abs(c*dx + s*dy) <= box.w/2 && Math.abs(c*dy - s*dx) <= box.h/2;
  });
  if (index < 0) return;
  selected = index;
  showLayers();
  drag = {x:x-layer().x, y:y-layer().y, moved:false};
  canvas.setPointerCapture(event.pointerId);
};
canvas.onpointermove = event => {
  if (!drag) return;
  if (!drag.moved) remember();
  drag.moved = true;
  const [x,y] = point(event);
  layer().x = clamp(x-drag.x);
  layer().y = clamp(y-drag.y);
  paint();
};
canvas.onlostpointercapture = () => drag = null;

function download(blob, filename) {
  const link = document.createElement('a');
  link.download = filename;
  link.href = URL.createObjectURL(blob);
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}

async function exportPages(all) {
  const files = new FormData();
  for (const [index,item] of (all ? pages : [page()]).entries()) {
    $('state').textContent = all ? '导出 ' + (index + 1) + '/' + pages.length : '正在导出';
    const result = await render(project.id, item);
    const blob = await new Promise(resolve => result.canvas.toBlob(resolve,'image/jpeg',.95));
    if (!blob) throw Error('图片导出失败');
    const name = (item.title || project.name).replace(/[\\/:*?"<>|]/g,'_');
    if (!all) return download(blob, (current + 1) + '_' + name + '.jpg');
    files.append('files',blob,name + '.jpg');
  }
  const response = await request('/' + project.id + '/studio/zip', {method:'POST',body:files});
  download(await response.blob(), project.name + '.zip');
}

$('download').onclick = () => locked(() => exportPages(false));
$('bundle').onclick = () => locked(() => exportPages(true));
async function api(path, method='GET', data) {
  const options = method === 'GET' ? undefined : json(method,data);
  return (await request('/'+project.id+path,options)).json();
}
async function save() {
  const result = await api('/studio/draft','PUT',{revision,pages});
  revision = result.revision;
  markSaved();
  reviews = await api('/studio/reviews?revision='+revision);
  pages.forEach(updateBadge);
}
$('save').onclick = () => locked(save);
$('project').onchange = event => {
  const target = event.target.value;
  event.target.value = project.id;
  if (!dirty() || confirm('放弃未保存的修改并切换项目？')) locked(() => openProject(target));
};
$('newProject').onclick = () => $('dialog').showModal();
$('cancel').onclick = () => { pendingFiles = []; $('dialog').close(); };
$('dialog').oncancel = () => { pendingFiles = []; };
$('form').onsubmit = async event => {
  event.preventDefault();
  const name = $('name').value.trim();
  if (!name || busy) return;
  if (dirty() && !confirm('放弃未保存的修改并新建项目？')) return;
  $('dialog').close();
  await locked(async () => {
    const result = await request('',json('POST',{name,platform:$('platform').value.trim()}));
    await openProject((await result.json()).id);
    $('name').value = '';
  });
  if (project && pendingFiles.length) {
    const files = pendingFiles;
    pendingFiles = [];
    upload(files);
  }
};
$('start').onclick = () => {
  if (!project) $('dialog').showModal();
  else if (assets.length) addLayer(assets[0].id);
  else $('files').click();
};
$('files').onchange = () => upload([...$('files').files]);
$('drop').ondragover = e => { e.preventDefault(); $('drop').classList.add('drag'); };
$('drop').ondragleave = () => $('drop').classList.remove('drag');
$('drop').ondrop = event => {
  event.preventDefault();
  $('drop').classList.remove('drag');
  upload([...event.dataTransfer.files]);
};
$('batch').onclick = () => {
  const products = assets.filter(a => productPhoto(a) && (!$('filter').value || $('filter').value === a.kind));
  if (!products.length) return notify('当前分类没有可用的产品素材');
  if (products.length > 32) return notify('单次最多 32 页，可点击素材手动添加');
  if (pages.some(p => p.layers.length || p.title || p.subtitle) && !confirm('将当前套图替换为每张素材一页？可撤销。')) return;
  remember();
  const style = page();
  pages = products.map(a => ({...style, pageId:uid(), specId:'', layers:[{...newLayer(a.id),y:style.title || style.subtitle ? .61 : .5,scale:.72}]}));
  current = selected = 0;
  refresh();
};
$('undo').onclick = () => restore(undo,redo);
$('redo').onclick = () => restore(redo,undo);
$('duplicate').onclick = () => insert({...structuredClone(page()),pageId:uid()});
$('removePage').onclick = () => {
  remember();
  pages.splice(current,1);
  if (!pages.length) pages.push(blank());
  current = Math.min(current,pages.length-1);
  selected = page().layers.length - 1;
  refresh();
};
function showDirections() {
  const spec = specs.find(s => s.id === page().specId);
  $('directions').hidden = !spec;
  $('directions').textContent = spec ? [spec.composition,spec.proof].filter(Boolean).join(' · ') : '';
}

$('spec').onchange = () => {
  remember();
  const spec = specs.find(s => s.id === $('spec').value);
  page().specId = spec?.id || '';
  if (spec) {
    page().title = String(spec.copy.title || spec.message || spec.role).slice(0,80);
    page().subtitle = String(spec.copy.subtitle || '').slice(0,120);
  }
  refresh(false);
};
$('size').onchange = () => {
  remember();
  [page().width,page().height] = $('size').value.split('x').map(Number);
  paint();
};
$('align').onclick = () => {
  remember();
  page().align = page().align === 'center' ? 'left' : 'center';
  refresh(false);
};
for (const b of document.querySelectorAll('[data-color]')) {
  b.style.background = b.dataset.color;
  b.onclick = () => {
    remember();
    page().background = b.dataset.color;
    refresh(false);
  };
}
$('custom').oninput = () => {
  remember();
  page().background = $('custom').value;
  refresh(false);
};
for (const id of ['title','subtitle']) {
  $(id).oninput = () => {
    remember();
    page()[id] = $(id).value;
    paint();
  };
}
for (const id of ['cut','shadow']) {
  $(id).onchange = () => {
    remember();
    layer()[id] = $(id).checked;
    paint();
  };
}
for (const id of settings) {
  $(id).oninput = () => {
    remember();
    const input = $(id);
    if (id === 'top' || id === 'bottom') input.value = Math.min(+input.value, 95-layer()[id === 'top' ? 'bottom' : 'top']);
    layer()[id] = +input.value / (['scale','opacity'].includes(id) ? 100 : 1);
    $(id+'Value').value = input.value + (id === 'angle' ? '°' : '%');
    paint();
  };
}
for (const id of ['raise','lower','remove','reset']) {
  $(id).onclick = () => {
    remember();
    const items = page().layers;
    const [item] = items.splice(selected,1);
    if (id === 'remove') selected = Math.min(selected,items.length-1);
    else if (id === 'reset') items.splice(selected,0,newLayer(item.asset));
    else {
      selected += id === 'raise' ? 1 : -1;
      items.splice(selected,0,item);
    }
    showLayers();
    paint();
  };
}
for (const id of ['hide','lock','copyLayer','replace']) {
  $(id)[id === 'replace' ? 'onchange' : 'onclick'] = () => {
    remember();
    const item = layer();
    if (id === 'hide') item.hidden = !item.hidden;
    if (id === 'lock') item.locked = !item.locked;
    if (id === 'replace') item.asset = $('replace').value;
    if (id === 'copyLayer') {
      page().layers.splice(++selected,0,{...item, locked:false, x:clamp(item.x+.04), y:clamp(item.y+.04)});
    }
    showLayers();
    paint();
  };
}

connect({
  state:() => ({project, assets, specs, pages, current, revision, reviews, dirty:dirty() || needsUpgrade}),
  api,request,download,locked,notify,showAssets,setSpecs,save,verdict,labels,
  setReviews(items) { reviews = items; pages.forEach(updateBadge); },
  select(index) { current = index; selected = page().layers.length-1; refresh(false); },
  change(items,index=0) {
    remember();
    pages = items;
    current = index;
    selected = page().layers.length-1;
    refresh();
  },
});

new ResizeObserver(fit).observe($('stage'));
window.addEventListener('beforeunload', e => {
  if (dirty()) { e.preventDefault(); e.returnValue = ''; }
});
locked(() => openProject(new URLSearchParams(location.search).get('project') || localStorage.getItem('vf.project')));

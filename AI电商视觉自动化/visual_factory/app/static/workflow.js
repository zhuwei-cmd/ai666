import {assetUrl,render} from './compose.js';
import {applyLayout,arrange,buildPage,categories,matchPlan,normalize,productPhoto,reuseComposition,styles,types,visible} from './planning.js';

const $ = id => document.getElementById(id);
const panel = $('panel'), body = $('body'), actions = $('actions');
const stamp = time => new Date(time+'Z').toLocaleString('zh-CN',{hour12:false});
const close = () => panel.close();
let ctx;
function node(parent,tag,text='',className='') {
  const el = document.createElement(tag);
  el.textContent = text;
  el.className = className;
  parent.append(el);
  return el;
}
function line(parent=body,cls='line') { return node(parent,'div','',cls); }
function input(parent,placeholder,maxLength=80) {
  const el = node(parent,'input');
  el.placeholder = placeholder;
  el.maxLength = maxLength;
  el.setAttribute('aria-label',placeholder);
  return el;
}
function check(parent,text,checked=false) {
  const label = node(parent,'label','','check');
  const el = node(label,'input');
  el.type = 'checkbox';
  el.checked = checked;
  label.append(text);
  return el;
}
function select(parent,options,value,aria) {
  const el = node(parent,'select');
  el.setAttribute('aria-label',aria);
  for (const [k,v] of Object.entries(options)) el.add(new Option(v,k));
  if (value !== undefined) el.value = value;
  return el;
}
function photo(parent,id) {
  const img = node(parent,'img');
  img.alt = '';
  img.loading = 'lazy';
  if (id) img.src = assetUrl(ctx.state().project.id,id)+'?thumb=true';
  return img;
}
function button(parent,name,action,cls='') {
  const el = node(parent,'button',name,cls);
  el.onclick = () => run(action);
  return el;
}
function open(title) {
  $('panelTitle').textContent = title;
  body.replaceChildren();
  body.onchange = null;
  actions.replaceChildren();
  $('error').hidden = true;
  if (!panel.open) panel.showModal();
  body.scrollTop = 0;
}
async function run(action) {
  if (panel.inert) return;
  panel.inert = true;
  $('error').hidden = true;
  try { await action(); }
  catch (e) {
    if (panel.open) {
      $('error').textContent = e.message;
      $('error').hidden = false;
    } else ctx.notify(e.message);
  } finally { panel.inert = false; }
}
export function connect(context) {
  ctx = context;
  $('closePanel').onclick = close;
  panel.oncancel = e => { if (panel.inert) e.preventDefault(); };
  for (const [key,action] of Object.entries({organize,plan,templates,review,versions,deliver})) {
    $(key).onclick = () => ctx.locked(action);
  }
}

function organize() {
  const {assets} = ctx.state();
  open('素材编号与分类');
  node(body,'p','A 编号按项目上传顺序生成，原文件名不变。自动分类依据文件名，建议逐项核对。背景与参考图不参与自动配图。');
  const toolbar = line();
  const filter = select(toolbar,{'':'全部分类',...categories},'','整理范围');
  const all = check(toolbar,'全选本组');
  const list = node(body,'div');
  const picked = new Set();
  function draw() {
    const group = assets.filter(a => !filter.value || a.kind === filter.value);
    list.replaceChildren();
    const sync = () => {
      all.checked = !!group.length && group.every(a => picked.has(a.id));
      counter.textContent = '已选 '+picked.size+' 张';
    };
    all.onchange = () => {
      for (const a of group) all.checked ? picked.add(a.id) : picked.delete(a.id);
      draw();
    };
    for (const a of group) {
      const row = line(list,'row');
      const tick = check(row,a.code,picked.has(a.id));
      tick.onchange = () => { tick.checked ? picked.add(a.id) : picked.delete(a.id); sync(); };
      photo(row,a.id);
      const info = node(row,'div',a.filename,'grow');
      node(info,'small',a.width+' × '+a.height+' · 建议分类 '+categories[a.suggested]);
      node(row,'strong',categories[a.kind] || a.kind);
    }
    sync();
  }
  const counter = node(actions,'small','','grow');
  const tag = select(actions,{auto:'按文件名自动分类',...categories},'auto','修改分类');
  button(actions,'更新分类',async () => {
    if (!picked.size) throw Error('请先选择素材');
    const result = await ctx.api('/studio/catalog','PATCH',{ids:[...picked],kind:tag.value});
    $('filter').value = '';
    ctx.showAssets(result);
    close();
    ctx.notify('已整理 '+picked.size+' 张素材');
  },'primary');
  filter.onchange = () => { picked.clear(); draw(); };
  draw();
}

async function plan() {
  const {assets,project,pages} = ctx.state();
  const photos = assets.filter(productPhoto);
  const [specs,library,profiles] = await Promise.all(['/image-specs','/studio/templates','/studio/platforms'].map(path => ctx.api(path)));
  ctx.setSpecs(specs);
  open('按方案批量制图');
  if (!photos.length) {
    node(body,'p','请先上传产品图，或在「整理编号」中将旧项目的实拍图从参考分类转为产品素材。');
    button(actions,'整理编号',organize,'primary');
    return;
  }
  const toolbar = line();
  const mode = select(toolbar,{plan:'项目分镜',main:'逐张生成主图',detail:'逐张生成详情',sku:'逐款生成 SKU'},specs.length?'plan':'main','批量来源');
  const layouts = Object.fromEntries(Object.entries(styles).map(([k,v]) => [k,v.name]));
  for (const t of library) layouts[t.id] = t.name+' · '+t.layout.layers.length+' 层';
  const style = select(toolbar,{auto:'根据分镜选版',...layouts},'auto','排版模板');
  const profilesList = Object.keys(profiles);
  const platform = select(toolbar,Object.fromEntries(profilesList.map(k=>[k,k])),profiles[project.platform]?project.platform:profilesList[0],'出图平台');
  const reuse = check(line(),'同组实拍优先复用当前套图的构图和裁切（仅自动选版）',true);
  style.onchange = () => { reuse.disabled = style.value !== 'auto'; };
  const hint = node(body,'p');
  const countLine = line();
  const all = check(countLine,'全选');
  const count = node(countLine,'small');
  const list = node(body,'div');
  const how = select(actions,{append:'追加至末尾',replace:'替换整套（可撤销）'},'append','写入方式');
  const options = {'':'请选择素材',...Object.fromEntries(photos.map(a => [a.id,a.code+' '+a.filename]))};
  let rows;
  function sync() {
    const n = rows.filter(r => r.checked).length;
    count.textContent = '已选 '+n+' / '+rows.length+' 页';
    all.checked = n === rows.length && n > 0;
    all.indeterminate = n > 0 && n < rows.length;
  }
  function draw() {
    list.replaceChildren();
    if (mode.value === 'plan' && !specs.length) {
      button(list,'创建默认分镜',async () => { await ctx.api('/brief','POST'); await plan(); });
    }
    for (const item of rows) {
      const row = line(list,'row');
      const tick = check(row,'',item.checked);
      tick.setAttribute('aria-label',item.label);
      tick.onchange = () => { item.checked = tick.checked; sync(); };
      const text = line(row,'grow');
      node(text,'strong',item.label);
      node(text,'small',item.reason+(item.pending?' · 规格待确认':''),item.pending||item.ids.includes('')?'warn':'');
      const title = input(text,item.kind === 'sku'?'填写实际 SKU 名称':'标题');
      title.className = 'wide';
      title.value = item.title;
      title.oninput = () => { item.title = title.value; };
      const type = select(text,types,item.kind,'图片用途');
      type.onchange = () => { item.kind = type.value; };
      const choices = line(row,'choices');
      function slots() {
        choices.replaceChildren();
        item.ids.forEach((id,i) => {
          const slot = line(choices,'choice');
          const img = photo(slot,id);
          const choice = select(slot,options,id,'素材 '+(i+1));
          choice.onchange = () => {
            item.ids[i] = choice.value;
            if (choice.value) img.src = assetUrl(project.id,choice.value)+'?thumb=true';
            else img.removeAttribute('src');
          };
          if (item.ids.length>1) button(slot,'−',() => { item.ids.splice(i,1); slots(); });
        });
        if (item.ids.length<10) button(choices,'＋ 素材',() => { item.ids.push(''); slots(); });
      }
      slots();
    }
    sync();
  }
  function reset() {
    const kind = mode.value;
    hint.textContent = kind === 'plan' ? '优先采用分镜证据中的实拍编号，其次按文件名和分类建议。可替换、增减素材。待确认页默认跳过。'
      : kind === 'sku' ? '每个实售选项勾选一张，填写已确认的 SKU 名称。默认只选 SKU 类素材。' : '逐张勾选产品图，可编辑标题并为每页添加多层素材。';
    rows = kind === 'plan' ? matchPlan(specs,assets).map(r => ({...r,checked:!r.pending && !r.ids.includes('')})) :
      photos.map(a => ({ids:[a.id],kind,label:a.code+' · '+a.filename,title:kind === 'sku'?'':project.name.slice(0,80),
        subtitle:'',reason:categories[a.kind] || a.kind,checked:kind !== 'sku'||a.kind === 'sku'}));
    draw();
  }
  all.onchange = () => { rows.forEach(r => r.checked = all.checked); draw(); };
  mode.onchange = reset;
  reset();
  button(actions,'生成可编辑页面',() => {
    const selected = rows.filter(r => r.checked);
    if (!selected.length) throw Error('请选择要制作的页面');
    const keep = how.value === 'append' && pages.some(p=>p.layers.length||p.title||p.subtitle) ? pages : [];
    if (selected.length+keep.length>32) throw Error('每套最多 32 页，请减少勾选或改为替换');
    const items = selected.map(r => {
      if (r.ids.includes('') || r.ids.length>10) throw Error(r.label+' 请检查素材，每页最多 10 张');
      if (r.kind === 'sku' && !r.title.trim()) throw Error(r.label+' 请填写实际 SKU 名称');
      const auto = r.kind==='sku'?'clean':/深蓝|特写|细节/.test(r.label+' '+specs.find(s=>s.id===r.specId)?.composition)?'dark':'warm';
      const layout = styles[style.value==='auto'?auto:style.value] || library.find(t=>t.id===style.value).layout;
      const fresh = buildPage(r,layout,profiles[platform.value]);
      return style.value==='auto' && reuse.checked ? reuseComposition(pages,fresh) : fresh;
    });
    if (!keep.length && pages.some(p=>p.layers.length||p.title||p.subtitle) && !confirm('替换整套页面？保存前可撤销。')) return;
    ctx.change([...keep,...items],keep.length);
    close();
    ctx.notify('已生成 '+items.length+' 页，请核对文案、素材和规格后保存');
  },'primary');
}

async function templates() {
  const {pages,current} = ctx.state();
  const page = pages[current];
  const library = await ctx.api('/studio/templates');
  open('排版模板库');
  node(body,'p','内置版式按素材数量自动排布。自定义模板跨项目共享尺寸、色彩和图层参数，保留目标页的商品与文案。');
  const form = line();
  const name = input(form,'新模板名称',60);
  button(form,'保存当前页版式', async () => {
    if (!name.value.trim() || !visible(page)) throw Error('请填写名称并确保页面有可见商品');
    const {width,height,background,align,layers} = page;
    await ctx.api('/studio/templates','POST',{name:name.value.trim(),width,height,background,align,
      layers:layers.map(({asset,...slot})=>slot)});
    await templates();
  },'primary');
  const all = check(line(),'应用到整套匹配页（跳过锁定页和空白页）');
  const list = [...Object.values(styles).map(layout=>({name:layout.name,layout})),...library];
  for (const {id,name,layout} of list) {
    const row = line(body,'row');
    const tile = line(row,'tile');
    tile.style.background = layout.background;
    const slots = layout.layers || arrange({title:'图',width:800,height:800,layers:[{},{}]},layout).layers;
    for (const slot of slots) {
      const block = node(tile,'i');
      Object.assign(block.style,{left:slot.x*100+'%',top:slot.y*100+'%',width:slot.scale*72+'%',
        height:slot.scale*93+'%',transform:'translate(-50%,-50%) rotate('+slot.angle+'deg)'});
    }
    const info = node(row,'div',name,'grow');
    node(info,'small',id?layout.width+' × '+layout.height+' · '+layout.layers.length+' 层':'内置 · 自适应图层');
    if (id) button(row,'删除',async () => {
      if (!confirm('从共享模板库删除此版式？已制作页面不受影响。')) return;
      await ctx.api('/studio/templates/'+id,'DELETE');
      await templates();
    });
    button(row,'套用',() => {
      let count = 0;
      const result = pages.map((p,i) => {
        if ((!all.checked && i!==current)||!p.layers.length||p.layers.some(l=>l.locked)||
            (id && p.layers.length!==layout.layers.length)) return p;
        count++;
        return id?applyLayout(p,layout):arrange(p,layout);
      });
      if (!count) throw Error('没有可套用的页面，请检查图层数或解锁图层');
      ctx.change(result,current);
      close();
      ctx.notify('已套用 '+count+' 页');
    });
  }
}

async function versions() {
  const list = await ctx.api('/studio/versions');
  const {revision} = ctx.state();
  open('版本记录');
  node(body,'p','每次保存会保留一份整套快照。载入后可撤销，另存为新版本才会更新当前草稿。原图需保留在项目目录。');
  if (!list.length) node(body,'p','尚无历史版本。旧版项目会在下次保存时自动归档。');
  for (const v of list) {
    const row = line(body,'row');
    node(row,'strong','V'+v.revision+(v.revision===revision?' · 当前保存版':''));
    node(row,'small',stamp(v.created_at),'grow');
    button(row,'载入版本',async () => {
      const item = await ctx.api('/studio/versions/'+v.revision);
      ctx.change(item.pages.map(normalize));
      close();
      ctx.notify('已载入 V'+v.revision+'，共 '+item.pages.length+' 页');
    });
  }
}

async function review() {
  ctx.setReviews(await ctx.api('/studio/reviews?revision='+ctx.state().revision));
  const {project,pages,current,reviews,revision,dirty} = ctx.state();
  const item = pages[current];
  open('审图与返工');
  const bar = line();
  const selectPage = select(bar,Object.fromEntries(pages.map((p,i)=>[i,
    (i+1)+' · '+ctx.labels[ctx.verdict(p)]+' · '+(p.title || types[p.kind])])),current,'选择审图页');
  selectPage.className = 'grow';
  selectPage.onchange = () => run(async () => { ctx.select(+selectPage.value); await review(); });
  const tasks = pages.map((p,i)=>ctx.verdict(p)==='rework'?i:-1).filter(i=>i>=0);
  if (tasks.length) button(bar,'去返工 · '+tasks.length+' 页',() => {
    ctx.select(tasks.find(i=>i>current)??tasks[0]);
    close();
  });
  if (visible(item)) {
    const preview = (await render(project.id,item)).canvas;
    preview.className = 'preview';
    body.append(preview);
  }
  node(body,'p','核对包装文字、商品轮廓、规格数量和素材授权。意见写入保存版本，页面改动后需重新审核。');
  if (dirty || !revision) node(body,'p','提交审核意见时将先保存整套草稿。','warn');
  const form = line();
  const who = input(form,'审核人',100);
  who.value = localStorage.getItem('vf.reviewer') || '';
  const decision = select(form,{rework:'退回返工',submitted:'提交复审',approved:'审核通过'},undefined,'审核结论');
  const note = input(body,'修改要求或审核说明',1000);
  note.className = 'wide';
  node(body,'h2','本页记录');
  const history = reviews.filter(r=>r.pageId===item.pageId);
  if (!history.length) node(body,'small','尚未记录意见');
  for (const r of history) {
    node(body,'p','V'+r.revision+' · '+ctx.labels[r.decision]+' · '+r.reviewer+' · '+stamp(r.created_at)+'\n'+r.notes,'log');
  }
  button(actions,'返回编辑',close);
  button(actions,'提交记录',async () => {
    if (!visible(item)) throw Error('页面没有可见图层');
    if (!who.value.trim() || (decision.value==='rework' && !note.value.trim())) throw Error('请填写审核人和返工要求');
    if (ctx.state().dirty || !ctx.state().revision) await ctx.save();
    await ctx.api('/studio/reviews','POST',{revision:ctx.state().revision,pageId:item.pageId,
      reviewer:who.value,decision:decision.value,notes:note.value});
    localStorage.setItem('vf.reviewer',who.value);
    ctx.setReviews(await ctx.api('/studio/reviews?revision='+ctx.state().revision));
    close();
    ctx.notify('已记录 · '+ctx.labels[decision.value]);
  },'primary');
}

async function encode(canvas,limit) {
  for (const quality of [.95,.9,.84,.76,.65,.55,.45]) {
    const blob = await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',quality));
    if (blob && (!limit || blob.size <= limit*1024)) return blob;
  }
  throw Error('图片过大，请调整平台配置或简化画面');
}

async function deliver() {
  const config = await ctx.api('/studio/platforms');
  ctx.setReviews(await ctx.api('/studio/reviews?revision='+ctx.state().revision));
  const {pages,project} = ctx.state();
  open('多平台导出');
  node(body,'p','按页面类型和本地配置生成 JPG，整套等比适配，保留原稿。尺寸预设可在 config/platforms.json 修改，发布前请核对平台当前要求。');
  const formats = [];
  for (const [name,options] of Object.entries(config)) {
    const row = line(body,'row');
    const box = check(row,name,name===project.platform || (!config[project.platform] && !formats.length));
    const sizes = Object.entries(types).map(([key,label]) => {
      const s = options[key] || options.main;
      return label+' '+s.width+'×'+s.height;
    });
    node(row,'small',sizes.join('  /  '),'grow');
    formats.push({name,options,box});
  }
  const bar = line();
  const type = select(bar,{'':'所有类型',...types},'','导出类型');
  const approved = check(bar,'仅导出已通过页');
  const summary = node(body,'p');
  const selection = () => pages.filter(p=>(!type.value || p.kind===type.value) && (!approved.checked || ctx.verdict(p)==='approved'));
  function update() {
    const items = selection();
    const count = formats.filter(f=>f.box.checked).length;
    const pending = items.filter(p=>ctx.verdict(p)!=='approved').length;
    summary.textContent = count+' 个平台 × '+items.length+' 页，共 '+count*items.length+' 张。其中 '+pending+' 页未通过审核。';
    summary.className = pending?'warn':'';
  }
  body.onchange = update;
  update();
  button(actions,'一键导出 ZIP',async () => {
    const items = selection();
    const targets = formats.filter(f=>f.box.checked);
    if (!items.length || !targets.length) throw Error('请至少选择一个平台和一页图片');
    if (items.some(p=>!visible(p))) throw Error('所选范围中存在无可见图层的页面');
    const files = new FormData();
    let bytes = 0;
    for (const [i,item] of items.entries()) {
      const source = (await render(project.id,item)).canvas;
      for (const {name,options} of targets) {
        const spec = options[item.kind] || options.main;
        summary.textContent = '正在适配 '+name+' · '+(i+1)+' / '+items.length;
        const target = document.createElement('canvas');
        target.width = spec.width;
        target.height = spec.height;
        const paint = target.getContext('2d');
        paint.fillStyle = item.background;
        paint.fillRect(0,0,target.width,target.height);
        paint.imageSmoothingQuality = 'high';
        const ratio = Math.min(target.width/source.width,target.height/source.height);
        const w = source.width*ratio, h = source.height*ratio;
        paint.drawImage(source,(target.width-w)/2,(target.height-h)/2,w,h);
        const blob = await encode(target,spec.max_kb);
        bytes += blob.size;
        if (bytes>100*1024*1024) throw Error('整包超过 100 MB，请分平台或按类型导出');
        files.append('files',blob,(item.title || project.name)+'.jpg');
        files.append('platforms',name);
        files.append('kinds',item.kind);
      }
      source.width = 0;
    }
    const res = await ctx.request('/'+project.id+'/studio/zip',{method:'POST',body:files});
    ctx.download(await res.blob(),project.name+'_平台交付.zip');
    close();
    ctx.notify('已导出 '+items.length*targets.length+' 张');
  },'primary');
}

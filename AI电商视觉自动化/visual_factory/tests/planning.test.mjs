import {test} from 'node:test';
import assert from 'node:assert/strict';
import {applyLayout,buildPage,matchPlan,normalize,reuseComposition,styles,visible} from '../app/static/planning.js';

const assets = [
  {id:'ref',source:1,code:'A001',kind:'reference',filename:'01_竞品包装.jpg'},
  {id:'photo',source:1,code:'A002',kind:'packaging',filename:'01_包装正面.jpg'},
  {id:'bk',source:3,code:'A003',kind:'background',filename:'03_背景.jpg'},
];
const shot = {image_no:'M01',role:'包装展示',proof:'参考 主图03、SKU01，实拍 01'};
const row = {kind:'main',title:'组合',subtitle:'',ids:['x','y']};

test('实拍编号优先，参考和背景不进生产',()=>{
  const specs = [{image_no:'D02',role:'详情',proof:'素材 A002',composition:'规格待确认'},shot];
  const [main,detail] = matchPlan(specs,assets);
  assert.deepEqual(main.ids,['photo']);
  assert.deepEqual(detail.ids,['photo']);
  assert.equal(detail.pending,true);
  assert.equal(detail.kind,'detail');
  assert.deepEqual(matchPlan([{...shot,proof:'实拍 03'}],assets)[0].ids,['']);
});

test('重号不猜测，无编号时按分类和文件名匹配',()=>{
  assert.deepEqual(matchPlan([shot],[...assets,{...assets[1],id:'double'}])[0].ids,['']);
  assert.deepEqual(matchPlan([{...shot,proof:''}],assets)[0].ids,['photo']);
  assert.deepEqual(matchPlan([{image_no:'S01',role:'SKU'}],assets)[0].ids,['']);
});

test('套用模板不带入旧文案、页面标识或素材',()=>{
  const item = buildPage(row,styles.clean);
  const slot = {x:.1,y:.2,asset:'old'};
  const result = applyLayout(item,{layers:[slot,slot],background:'#eeeeee'});
  assert.equal(result.pageId,item.pageId);
  assert.equal(result.title,row.title);
  assert.deepEqual(result.layers.map(l=>l.asset),row.ids);
  assert.throws(()=>applyLayout(item,{layers:[slot]}));
  assert.equal(visible({...item,layers:[{hidden:true},{opacity:0}]}),false);
});

test('相同实拍可复用原裁切，不跨画幅、图种和项目',()=>{
  const item = buildPage(row,styles.clean);
  const manual = structuredClone(item);
  manual.layers.reverse();
  manual.layers[0].top = 48;
  const page = reuseComposition([manual],item);
  assert.equal(page.layers[0].asset,'y');
  assert.equal(page.layers[0].top,48);
  assert.equal(reuseComposition([{...manual,height:900}],item),item);
  assert.equal(reuseComposition([{...manual,kind:'sku'}],item),item);
  assert.equal(reuseComposition([manual],buildPage({...row,ids:['z']},styles.dark)).layers[0].asset,'z');
});

test('旧稿补齐图层属性，新页标识不重复',()=>{
  const original = {width:750,height:1050,layers:[{asset:'x',top:52}]};
  const p = normalize(original);
  assert.equal(p.kind,'detail');
  assert.equal(p.layers[0].opacity,1);
  assert.equal(p.layers[0].top,52);
  assert.notEqual(p.pageId,normalize(original).pageId);
  assert.deepEqual(normalize(p),p);
});

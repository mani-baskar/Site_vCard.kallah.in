// Run with node studio/api/vCard/tests/mosaic.cjs. No platform requests.
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const code = readFileSync(join(__dirname,'../web/mosaic.js'),'utf8');
const {packTiles,wallShape,isFilm,layoutGroupPair} = vm.runInNewContext(code+'\n;({packTiles,wallShape,isFilm,layoutGroupPair})',{
  pageSize:6, sourceFor:item=>item.state, platform:item=>item.platform
});
const reel={platform:'instagram',url:'https://www.instagram.com/reel/Sample/'};
assert.equal(wallShape(reel),'tall');
assert.equal(wallShape({...reel,state:{width:1280,height:720}}),'wide');
const post={...reel,url:'https://www.instagram.com/p/Sample/',kind:'video'};
assert.equal(wallShape(post),'square');
assert.equal(isFilm(post),false);
assert.equal(isFilm({...post,state:{mode:'photo',kind:'carousel'}}),false);
assert.equal(wallShape({...post,state:{kind:'video'}}),'tall');
assert.equal(wallShape({platform:'youtube',url:'https://www.youtube.com/shorts/UsI5U9WBMyU'}),'tall');
assert.equal(wallShape({platform:'youtube',url:'https://www.youtube.com/watch?v=UsI5U9WBMyU'}),'wide');
assert.equal(wallShape({platform:'linkedin',url:'https://www.linkedin.com/posts/example'}),'wide');

function check(shapes,cols,short=-1){
  const slots=packTiles(shapes,cols,short), used=new Set();
  assert.equal(slots.length,shapes.length);
  slots.forEach(({x,y,w,h},i)=>{
    assert.ok(x>=1&&y>=1&&x+w-1<=cols);
    if(i===short)assert.equal(x,1);
    if(shapes[i]==='tall')assert.deepEqual([w,h],[1,2]);
    if(shapes[i]==='wide')assert.deepEqual([w,h],[2,1]);
    for(let r=y;r<y+h;r++)for(let c=x;c<x+w;c++){
      const key=r+':'+c;
      assert.ok(!used.has(key));
      used.add(key);
    }
  });
}
for(const cols of [2,3,4,6]){
  for(let seed=0;seed<729;seed++){
    const items=Array.from({length:6},(_,i)=>['tall','square','wide'][Math.floor(seed/3**i)%3]);
    check(items,cols,cols===2?items.indexOf('tall'):-1);
  }
  for(let n=1;n<=60;n++){
    check(Array.from({length:n},(_,i)=>['wide','square','tall','tall'][i%4]),cols);
  }
}
console.log('Mosaic shapes and 3,156 packing cases passed');

for(const shapes of [['tall','wide'],['wide','tall'],['square','wide'],['wide','square']]){
  const grid={classList:{contains:s=>s==='group-results'},style:{}}, tiles=[{style:{}},{style:{}}];
  assert.ok(layoutGroupPair(grid,tiles,shapes,360,3));
  assert.deepEqual(tiles.map(t=>t.style.gridColumn),['1','1']);
  assert.deepEqual(tiles.map(t=>t.style.gridRow),['1','2']);
  assert.ok(layoutGroupPair(grid,tiles,shapes,920,3));
  assert.deepEqual(tiles.map(t=>t.style.gridColumn),['1','2']);
  assert.deepEqual(tiles.map(t=>t.style.gridRow),['1','1']);
  assert.equal(layoutGroupPair(grid,tiles,['wide','wide'],920,3),false);
  assert.equal(grid.style.gridTemplateRows,'');
}

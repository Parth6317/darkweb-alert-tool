const {test} = require('node:test');
const assert = require('node:assert/strict');
const {brief,analyze} = require('./static/analysis');
const target = {id:0,keyword:'Atlas',site:'sample',time:'2027-01-20',status:'Open',severity:'Unrated'};
function prior(id,severity,extra={}) {
  return {...target,id,severity,status:'Resolved',time:'2027-01-0'+id,...extra};
}
test('does not guess without enough examples',()=>{
  const records = [target,prior(1,'Low'),prior(2,'Low'),prior(3,'Low',{status:'False positive'}),
    prior(4,'Low',{keyword:'Atlas-2'}),prior(5,'Unrated')];
  const result = analyze(target,records);
  assert.equal(result.suggestion,null);
  assert.equal(result.examples.length,2);
  assert.match(result.summary,/false positive/);
});
test('two thirds agreement and case insensitive comparison',()=>{
  const records = [prior(1,'Low'),prior(2,'High'),prior(3,'High',{keyword:'ATLAS'})];
  const snapshot = JSON.stringify(records);
  assert.equal(analyze(target,records).suggestion,'High');
  assert.equal(JSON.stringify(records),snapshot);
});
test('no majority or closed review means no suggestion',()=>{
  const records = [prior(1,'Medium'),prior(2,'High'),prior(3,'Low')];
  assert.equal(analyze(target,records).suggestion,null);
  for (const status of ['Resolved','False positive']) {
    assert.equal(analyze({...target,status},[...records,prior(4,'High'),prior(5,'High'),prior(6,'High')]).suggestion,null);
  }
});
test('prefers same source and limits nearest records to five',()=>{
  const records = Array.from({length:7},(_,i)=>prior(i+1,'Medium',{site:'other'}));
  records.push(prior(8,'High',{time:'2026-01-01'}));
  const result = analyze(target,records);
  assert.deepEqual(result.examples.map(r=>r.id),[8,7,6,5,4]);
  assert.equal(result.suggestion,'Medium');
});
test('a narrow majority does not meet the agreement threshold',()=>{
  const rows=['High','High','Low','Low','High'].map((level,i)=>prior(i+1,level));
  assert.equal(analyze(target,rows).suggestion,null);
});
test('summary counts unresolved alerts only',()=>{
  const records=[target,prior(1,'High'),prior(2,'Critical',{status:'Investigating'}),
    prior(3,'Low',{status:'False positive'})];
  assert.deepEqual(brief(records),{total:4,active:2,urgent:1,unrated:1});
});

'use strict';

const test=require('node:test');
const assert=require('node:assert/strict');
const {parseFileText}=require('../static/journal-v3.js');
const duplicate=error=>error.message==='DUPLICATE_JOURNAL_KEY';

test('same decoded name cannot be overwritten at the root or inside a list',()=>{
 for(const data of [
  '{"entries":{},"entries":{}}',
  String.raw`{"profile":{"onsite":true,"ons\u0069te":false}}`,
  String.raw`[{"name":"first"},[{"label":"A","l\u0061bel":"B"}]]`
 ])assert.throws(()=>parseFileText(data),duplicate);
});

test('Unicode escape spellings compare by their actual JS strings, without case folding',()=>{
 assert.throws(()=>parseFileText(String.raw`{"ważne":1,"wa\u017cne":2}`),duplicate);
 assert.throws(()=>parseFileText(String.raw`{"🌱":1,"\ud83c\udf31":2}`),duplicate);
 const separate=String.raw`{"É":1,"é":2,"e\u0301":3}`;
 assert.deepEqual(parseFileText(separate),JSON.parse(separate));
});

test('quoted, newline and slash-escaped names are decoded, not compared as raw source',()=>{
 for(const pair of [
  String.raw`{"a\"b":1,"a\u0022b":2}`,
  String.raw`{"a\/b":1,"a/b":2}`,
  String.raw`{"p\\q":1,"p\u005cq":2}`,
  String.raw`{"a\nb":1,"a\u000ab":2}`
 ])assert.throws(()=>parseFileText(pair),duplicate);
});

test('names in separate objects are allowed even at nested array boundaries',()=>{
 const data={entries:[{done:true},{done:false,inner:{done:null}},[{'':1},{'':2}]],done:'x'};
 assert.deepEqual(parseFileText(JSON.stringify(data,null,2)),data);
});

test('braces, escaped quotes, and strings that look like members are values, not keys',()=>{
 const text='To tylko tekst: { "pole": 1, "pole": 2 }; \\ skrót; [}] "koniec"';
 const data={label:text,[text]:text,list:[text,null,true,74.5],sample:{label:'koniec'}};
 assert.deepEqual(parseFileText(JSON.stringify(data,null,2)),data);
 for(const literal of ['null','true','2.3','"tekst"','[]','{}'])assert.deepEqual(parseFileText(literal),JSON.parse(literal));
});

test('ordinary JSON whitespace between a key and colon cannot evade recognition',()=>{
 assert.throws(()=>parseFileText('{ "a"\t\r\n :1, "a" \n:2}'),duplicate);
});

test('large nesting is handled iteratively, without changing ordinary JSON values',()=>{
 const depth=10000;
 const wrap=s=>'{"nested":['.repeat(depth)+s+']}'.repeat(depth);
 let got=parseFileText(wrap('42'));
 for(let i=0;i<depth;i++)got=got.nested[0];
 assert.equal(got,42);
 assert.throws(()=>parseFileText(wrap(String.raw`{"v":1,"\u0076":2}`)),duplicate);
});

test('limit is measured in UTF-8 bytes and JSON syntax remains the platform parser’s job',()=>{
 const max=512*1024;
 assert.equal(parseFileText(' '.repeat(max-1)+'0'),0);
 assert.throws(()=>parseFileText(' '.repeat(max)+'0'),/format pliku/);
 assert.throws(()=>parseFileText('"'+ 'ł'.repeat(max/2)+'"'),/format pliku/);
 for(const bad of ['{"a":','{"a":1,}','{"a":true,"a":wrong}'])assert.throws(()=>parseFileText(bad),SyntaxError);
 assert.throws(()=>parseFileText({}),/format pliku/);
});

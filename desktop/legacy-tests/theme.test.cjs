const {test}=require('node:test');const assert=require('node:assert/strict');const T=require('../AI-Benchmarks/Appearance/theme.js');
test('defaults and clamping',()=>{assert.equal(T.normalize({}).minutes,5);assert.equal(T.normalize({opacity:200}).opacity,100);assert.equal(T.normalize({blur:0}).blur,0);assert.equal(T.normalize({preset:'bad'}).preset,'obsidian')});
test('rotation wraps and shuffle excludes current',()=>{let ids=Object.keys(T.presets);assert.equal(T.next(ids.at(-1),'sequential'),ids[0]);assert.notEqual(T.next(ids[0],'random',()=>0),ids[0]);assert.equal(T.next(ids[0],'off'),ids[0])});
test('invalid settings recover',()=>{assert.equal(T.normalize({minutes:'bad',opacity:null}).opacity,62);assert.equal(T.normalize({minutes:0}).minutes,1)});

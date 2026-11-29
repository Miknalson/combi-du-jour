const test=require('node:test'),assert=require('node:assert/strict'),C=require('../combi-sur-engine');
test('règles : 2 à 3 victoires, cote 1,50 à 2,20, sélections 70 % mini',()=>{
 assert.equal(C.rules.minOdds,1.50);assert.equal(C.rules.maxOdds,2.20);assert.equal(C.rules.minLegProbability,.70);assert.equal(C.rules.minLegs,2);assert.equal(C.rules.maxLegs,3);});
test('combiné de 2 ou 3 matchs différents, jamais un seul pari',()=>{
 const legs=[{id:'a',matchId:'a',home:'A',away:'B',o:1.25,p:.76},{id:'c',matchId:'c',home:'C',away:'D',o:1.22,p:.78},{id:'e',matchId:'e',home:'E',away:'F',o:1.55,p:.71}];
 const t=C.choose(legs);assert.ok(t);assert.ok(t.legs.length>=2&&t.legs.length<=3);assert.ok(t.odds>=1.5&&t.odds<=2.2);
 assert.equal(new Set(t.legs.map(l=>l.matchId)).size,t.legs.length);
 assert.equal(C.choose([legs[2]]),null);});
test('journal : un seul ticket par jour, méthode combi_sur',()=>{
 const j=C.append({records:[]},{day:'2026-11-29',ticket:null,candidates:0,source:null},Date.now());
 assert.equal(j.records[0].method,'combi_sur');assert.equal(j.records[0].status,'no_pick');
 assert.equal(C.append(j,{day:'2026-11-29',ticket:null},Date.now()).records.length,1);});

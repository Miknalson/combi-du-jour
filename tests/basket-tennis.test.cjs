const test=require('node:test'),assert=require('node:assert/strict'),T=require('../basket-tennis-engine');
const NOW=Date.parse('2026-11-30T07:30:00Z'),AS='2026-11-30T07:20:00Z';
function m(id,league,home,away,o1,o2,kickoff){return {id,sport:'basket',league,home,away,kickoff,bookKey:'winamax_fr',asOf:AS,markets:[{id:'h2h||None',family:'h2h',bookKey:'winamax_fr',asOf:AS,outcomes:[{code:'1',side:'1',label:'Victoire '+home,odds:o1},{code:'2',side:'2',label:'Victoire '+away,odds:o2}]}]};}
const doc={sport:'basket',status:'ok',bookKey:'winamax_fr',source:'OddsPapi (Winamax FR)',updatedAt:AS,matches:[
 m('a','USA · NBA','Boston Celtics','Utah Jazz',1.18,4.9,'2026-12-01T00:30:00Z'),
 m('b','USA · NBA','Denver Nuggets','Charlotte Hornets',1.28,3.6,'2026-12-01T02:00:00Z'),
 m('c','Spain · Liga ACB','Real Madrid','CB Breogan',1.05,8,'2026-11-30T19:00:00Z'),
 m('d','USA · NBA','Miami Heat','Chicago Bulls',1.5,2.6,'2026-11-29T23:00:00Z')]};
test('basket : victoires NBA à venir seulement, cote totale 1,50 à 2,20, ticket 50 % mini',()=>{
 const b=T.build(doc,NOW);assert.ok(b.ticket);assert.ok(b.ticket.odds>=1.5&&b.ticket.odds<=2.2);assert.ok(b.ticket.p>=.5);
 assert.ok(b.ticket.legs.every(l=>/NBA/.test(l.league)&&Date.parse(l.kickoff)>NOW));});
test('journal : un ticket par sport et par jour, méthode = sport',()=>{
 const b=T.build(doc,NOW);let j=T.append({records:[]},b,NOW);j=T.append(j,b,NOW);
 assert.equal(j.records.length,1);assert.equal(j.records[0].method,'basket');assert.equal(j.records[0].status,'pending');
 const t=T.append(j,{day:b.day,sport:'tennis',ticket:null,candidates:0,source:null},NOW);assert.equal(t.records[1].status,'no_pick');});
test('tennis : doubles et Challenger écartés',()=>{
 const d={...doc,sport:'tennis',matches:[{...m('x','ATP Challenger · Lima','A, B','C, D',1.2,4,'2026-11-30T12:00:00Z'),sport:'tennis'},{...m('y','WTA · Doha','Krawczyk D / Townsend T','Bondar A / Stollar F',1.2,4,'2026-11-30T12:00:00Z'),sport:'tennis'}]};
 assert.equal(T.candidates(d,NOW).length,0);});
test('résultats ESPN : NBA et tennis, gagnant retrouvé par le nom, annulé après 72 h sans résultat',()=>{
 const espn={events:[{competitions:[{date:'2026-12-01T00:30Z',status:{type:{completed:true}},competitors:[{winner:true,team:{displayName:'Boston Celtics'}},{winner:false,team:{displayName:'Utah Jazz'}}]}]},
  {groupings:[{competitions:[{date:'2026-11-30T12:00Z',status:{type:{completed:true}},competitors:[{winner:false,athlete:{displayName:'Diane Parry'}},{winner:true,athlete:{displayName:'Talia Gibson'}}]}]}]}]};
 const g=T.games(espn);assert.equal(g.length,2);
 const won=T.settle({status:'pending',sport:'basket',odds:1.18,legs:[{kickoff:'2026-12-01T00:30:00Z',home:'Boston Celtics',away:'Utah Jazz',code:'1',o:1.18}]},g,NOW+86400000);assert.equal(won.status,'won');
 const lost=T.settle({status:'pending',sport:'tennis',odds:1.56,legs:[{kickoff:'2026-11-30T12:00:00Z',home:'Parry, Diane',away:'Gibson, Talia',code:'1',o:1.56}]},g,NOW+86400000);assert.equal(lost.status,'lost');
 const rec={status:'pending',sport:'tennis',odds:1.56,legs:[{kickoff:'2026-11-30T12:00:00Z',home:'X, Y',away:'Z, W',code:'1',o:1.56}]};
 assert.equal(T.settle(rec,[],NOW+86400000).status,'pending');assert.equal(T.settle(rec,[],NOW+4*86400000).status,'void');});

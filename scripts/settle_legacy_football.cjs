// Cohortes anciennes : règlement seulement. Aucun nouveau choix ni réécriture des probabilités.
'use strict';
const fs=require('node:fs'),path=require('node:path'),Safe=require('../safe-multi-engine');
const root=path.resolve(__dirname,'..'),today=Safe.paris(Date.now());
for(const [file,engine] of [['reel-tests.json','reel-engine'],['combi-sur-tests.json','combi-sur-engine'],['tres-sur-tests.json','tres-sur-engine'],['tres-sur-bas-tests.json','tres-sur-bas-engine'],['safe-but-tests.json','safe-but-engine'],['simu-tests.json','simu-engine']]){
 const p=path.join(root,'data',file);if(!fs.existsSync(p))continue;
 const j=JSON.parse(fs.readFileSync(p,'utf8')),sc=[];
 for(const d of new Set(j.records.map(r=>r.day))){const f=path.join(root,'data/days',d+'.json');if(fs.existsSync(f))sc.push(...(JSON.parse(fs.readFileSync(f,'utf8')).matches||[]));}
 const E=require('../'+engine);j.records=j.records.map(r=>E.settle(r,sc,today));fs.writeFileSync(p,JSON.stringify(j,null,2)+'\n');
}
console.log('Anciens tickets football : résultats réglés ; aucune nouvelle proposition.');

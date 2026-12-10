'use strict';
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),cp=require('node:child_process'),assert=require('node:assert/strict');
const root=fs.mkdtempSync(path.join(os.tmpdir(),'rskms-test-')),cli=path.resolve(__dirname,'../src/cli.cjs');
const git=(...a)=>cp.execFileSync('git',['-C',root,...a],{encoding:'utf8'}).trim();
const cmd=(...a)=>cp.execFileSync(process.execPath,[cli,...a],{cwd:root,encoding:'utf8'});
try{
 git('init','-q');git('config','user.name','RSKMS fixture');git('config','user.email','test@example.invalid');fs.writeFileSync(path.join(root,'report.md'),'Synthetic signal count: 7; no causal evidence.\n');git('add','.');git('commit','-qm','fixture');
 const ref=git('rev-parse','HEAD'),blob=git('rev-parse','HEAD:report.md');
 cmd('init','fixture');
 const source={id:'s1',path:'report.md',ref,blob,title:'Fixture report',access:'REPO_METADATA_APPROVED'};
 const claim={id:'c1',subject:'signal',predicate:'count',scope:'fixture only',object:'7',statement:'Synthetic signal count 7',kind:'observation',review:'REVIEW_REQUIRED',limitations:'No causal evidence.',tags:['signal'],supersedes:[],evidence:[{source:'s1',anchor:'Synthetic signal count: 7',role:'SUPPORTS'}]};
 fs.writeFileSync(path.join(root,'delta.json'),JSON.stringify({sources:[source],claims:[claim]}));
 cmd('apply','delta.json');assert.deepEqual(JSON.parse(cmd('validate')).errors,[]);assert.equal(JSON.parse(cmd('search','signal count'))[0].id,'c1');
 assert.equal(JSON.parse(cmd('source-search','signal count')).results[0].id,'s1');assert.equal(JSON.parse(cmd('inventory','HEAD')).count,1);assert.equal(JSON.parse(cmd('graph')).edges.length,3);assert.match(cmd('render'),/Synthetic signal count 7/);
 fs.mkdirSync(path.join(root,'knowledge','evals'));fs.writeFileSync(path.join(root,'knowledge','evals','cases.json'),JSON.stringify({baseline_sources:['s1'],cases:[{id:'q1',query:'signal count',expected_sources:['s1'],expected_claims:['c1']}]}));
 assert.equal(JSON.parse(cmd('evaluate')).whole_document.claim_hits,1);git('add','knowledge');git('commit','-qm','memory');assert.equal(JSON.parse(cmd('gate',ref)).validation,'PASS');
 const before=git('rev-parse','HEAD');fs.writeFileSync(path.join(root,'report.md'),'Changed source.\n');git('add','report.md');git('commit','-qm','drift');
 const bad=cp.spawnSync(process.execPath,[cli,'validate'],{cwd:root,encoding:'utf8'});assert.equal(bad.status,1);assert.match(bad.stdout,/active source changed/);
 const gate=cp.spawnSync(process.execPath,[cli,'gate',before],{cwd:root,encoding:'utf8'});assert.equal(gate.status,1);
 console.log('CLI integration: PASS (real temporary Git repo, apply/search/render/graph/inventory/evaluate/gate/drift)');
}finally{fs.rmSync(root,{recursive:true,force:true});}

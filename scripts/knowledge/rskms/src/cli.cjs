#!/usr/bin/env node
'use strict';
const fs=require('node:fs'),path=require('node:path'),cp=require('node:child_process'),M=require('./core.cjs');
function git(root,args){return cp.execFileSync('git',['-C',root,...args],{encoding:'utf8',maxBuffer:64*1024*1024,stdio:['ignore','pipe','pipe']});}
function run(){
 const [cmd,...args]=process.argv.slice(2),root=path.resolve(process.env.RSKMS_ROOT||process.cwd()),dir=path.join(root,'knowledge'),file=path.join(dir,'ledger.json');
 const load=p=>JSON.parse(fs.readFileSync(p,'utf8'));
 const readCache=new Map();
 const read=(s,ref)=>{const key=ref+':'+s.path;if(readCache.has(key))return readCache.get(key);let out=null;try{const blob=git(root,['rev-parse','--verify',key]).trim();if(git(root,['cat-file','-t',blob]).trim()!=='blob')return null;const size=Number(git(root,['cat-file','-s',blob]));if(size>2*1024*1024)return null;out={blob,text:git(root,['cat-file','blob',blob])};}catch{}readCache.set(key,out);return out;};
 const print=x=>process.stdout.write(JSON.stringify(x,null,2)+'\n');
 function save(p,x){const temp=p+'.tmp-'+process.pid;try{fs.writeFileSync(temp,x,{flag:'wx',mode:0o600});fs.renameSync(temp,p);}finally{if(fs.existsSync(temp))fs.unlinkSync(temp);}}
 if(cmd==='inventory'){
   const ref=args.find(x=>x!=='--paths')||'HEAD',sha=git(root,['rev-parse','--verify',ref+'^{commit}']).trim(),rows=git(root,['ls-tree','-r','-l','-z',sha]).split('\0').filter(Boolean).map(s=>{const i=s.indexOf('\t'),[mode,type,blob,bytes]=s.slice(0,i).trim().split(/\s+/);return {path:s.slice(i+1),type,blob,bytes:bytes==='-'?null:Number(bytes)};});
   const byExtension={};for(const x of rows){const k=path.extname(x.path).toLowerCase()||'(none)';byExtension[k]=(byExtension[k]||0)+1;}print({ref:sha,count:rows.length,byExtension,...(args.includes('--paths')?{paths:rows}:{})});return;
 }
 if(cmd==='init'){
   const name=args.join(' ').trim();if(!name)throw Error('init requires a project name');fs.mkdirSync(dir,{recursive:true});if(fs.existsSync(file))throw Error('ledger already exists');
   fs.writeFileSync(file,JSON.stringify({schema_version:1,project:name,baseline:git(root,['rev-parse','HEAD']).trim(),sources:[],claims:[],conflicts:[]},null,2)+'\n',{flag:'wx'});return;
 }
 const l=load(file);
 if(cmd==='gate'){
   const base=args[0];if(!base||args.length!==1)throw Error('gate BASE_COMMIT');
   const sha=git(root,['rev-parse','--verify',base+'^{commit}']).trim();
   const v=M.validate(l,read);if(v.errors.length)throw Error(v.errors.join('\n'));
   let old=null;try{old=JSON.parse(git(root,['show',sha+':knowledge/ledger.json']));}catch(e){if(git(root,['ls-tree',sha,'knowledge/ledger.json']).trim())throw e;}
   const changes=git(root,['diff','--name-only','-z',sha,'HEAD']).split('\0').filter(Boolean);
   if(old){
     const issues=M.checkAppendOnly(old,l);if(issues.length)throw Error(issues.join('\n'));
     const watch=changes.filter(p=>/^(phases\/|manifests\/|ref-article\/|REVISIONS\.md$|REPORTING_ENTRY\.md$)/.test(p));
     const added=['sources','claims','conflicts'].some(k=>l[k].length>old[k].length);
     if(watch.length&&!added&&!changes.some(p=>/^knowledge\/history\/NO_DELTA_[A-Za-z0-9_.-]+\.md$/.test(p)))throw Error('research changes need an append-only knowledge delta or reviewed NO_DELTA note');
   }
   const views=[['wiki/CURRENT_CLAIMS.md',M.render(l)],['graph/graph.json',JSON.stringify(M.graph(l),null,2)+'\n']];
   for(const [rel,expected] of views){const p=path.join(dir,rel);if(fs.existsSync(p)&&fs.readFileSync(p,'utf8')!==expected)throw Error('stale generated view '+rel+'; regenerate');}
   print({base:sha,changed_paths:changes.length,initial_install:!old,validation:'PASS'});return;
 }
 if(cmd==='validate'){const v=M.validate(l,read);print(v);if(v.errors.length)process.exitCode=1;return;}
 if(cmd==='apply'){
   if(args.length!==1)throw Error('apply DELTA.json');const lock=file+'.lock';const fd=fs.openSync(lock,'wx',0o600);
   try{const n=M.append(load(file),load(path.resolve(args[0])),read);save(file,JSON.stringify(n,null,2)+'\n');print({sources:n.sources.length,claims:n.claims.length,conflicts:n.conflicts.length});}finally{fs.closeSync(fd);fs.unlinkSync(lock);}return;
 }
 const v=M.validate(l,read);
 if(v.errors.length)throw Error(v.errors.join('\n'));
 if(cmd==='search'){const hist=args.includes('--history'),q=args.filter(x=>x!=='--history').join(' ');if(!q)throw Error('search QUERY [--history]');print(M.search(l,q,5,hist));}
 else if(cmd==='graph')print(M.graph(l));
 else if(cmd==='neighbors')print(M.neighbors(l,args.join(' ')));
 else if(cmd==='render')process.stdout.write(M.render(l));
 else if(cmd==='source-search'){
   const q=args.join(' ').trim();if(!q)throw Error('source-search QUERY');
   const docs=l.sources.map(s=>({id:s.id,path:s.path,ref:s.ref,text:s.path+'\n'+read(s,s.ref).text}));
   print({warning:'Original source chunks may be historical; verify current claim and review state.',results:M.rank(q,M.chunks(docs),5)});
 }
 else if(cmd==='evaluate'){
   const spec=load(path.resolve(args[0]||path.join(dir,'evals','cases.json'))),byId=new Map(l.sources.map(s=>[s.id,s]));
   const docs=spec.baseline_sources.map(id=>{const s=byId.get(id);if(!s)throw Error('unknown baseline source '+id);const got=read(s,s.ref);if(!got||got.blob!==s.blob)throw Error('baseline source unavailable '+id);return {id,text:s.path+'\n'+got.text};});
   const whole=M.evaluate(l,docs,spec.cases,spec.k||3);const chunked=M.evaluate(l,M.chunks(docs,spec.chunk_chars||1200,spec.overlap_chars??160),spec.cases,spec.k||3);print({whole_document:whole,chunked_baseline:chunked});
 }else throw Error('Commands: init PROJECT, inventory [REF] [--paths], validate, gate BASE_COMMIT, apply DELTA.json, search QUERY [--history], source-search QUERY, graph, neighbors ENTITY, render, evaluate CASES.json');
}
try{run();}catch(e){process.stderr.write(e.message+'\n');process.exitCode=1;}

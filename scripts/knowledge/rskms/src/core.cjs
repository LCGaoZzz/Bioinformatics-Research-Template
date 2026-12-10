'use strict';
// Dependency-free scientific memory core. No network, model, or filesystem.
const VERSION = '0.1.0';
const KINDS = ['observation','method','limitation','decision','hypothesis','literature','project_status','correction','lesson'];
const REVIEWS = ['REPORTED','AUDIT_REPORTED','REVIEW_REQUIRED','HUMAN_REPORTED','NOT_REVIEWED'];
const arr=x=>Array.isArray(x)?x:[];
const nonempty=x=>typeof x==='string'&&x.trim().length>0;
const norm=x=>String(x??'').normalize('NFKC').toLowerCase().trim().replace(/\s+/g,' ');
const key=c=>JSON.stringify([norm(c.subject),norm(c.predicate),norm(c.scope)]);
const idok=x=>typeof x==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$/.test(x);
const shaok=x=>typeof x==='string'&&/^[0-9a-f]{40}$/.test(x);
const pathok=x=>typeof x==='string'&&x.length>0&&!/[\x00-\x1f\\]/.test(x)&&!x.startsWith('/')&&!x.split('/').some(y=>!y||y==='.'||y==='..'||y==='.git');
const json=x=>JSON.stringify(x);
function states(l) {
  const replaced=new Set(arr(l.claims).flatMap(c=>arr(c.supersedes)));
  const pairs=new Set(arr(l.conflicts).filter(c=>arr(c.claims).every(id=>!replaced.has(id))).flatMap(c=>arr(c.claims)));
  return Object.fromEntries(arr(l.claims).map(c=>[c.id,replaced.has(c.id)?'HISTORICAL':pairs.has(c.id)?'CONFLICT':'CURRENT']));
}
function validate(l,read) {
  const errors=[], warnings=[]; const err=(x)=>errors.push(x);
  if(!l||typeof l!=='object'||l.schema_version!==1)return {errors:['schema_version must equal 1'],warnings};
  if(!nonempty(l.project)||!shaok(l.baseline))err('project and immutable baseline required');
  for(const k of ['sources','claims','conflicts'])if(!Array.isArray(l[k]))err(k+' must be an array');
  if(errors.length)return {errors,warnings};
  if([...l.sources,...l.claims,...l.conflicts].some(x=>!x||typeof x!=='object'||Array.isArray(x)))return {errors:['invalid row'],warnings};
  const ids=new Set(), sm=new Map(), cm=new Map(), cited=new Set();
  for(const row of [...l.sources,...l.claims,...l.conflicts]){if(!idok(row.id)||ids.has(row.id))err('invalid/duplicate ID '+row.id);ids.add(row.id);}
  for(const s of l.sources){
    sm.set(s.id,s);
    if(!pathok(s.path)||!shaok(s.ref)||!shaok(s.blob)||!nonempty(s.title)||s.access!=='REPO_METADATA_APPROVED')err('invalid source '+s.id);
    if(!/\.(md|txt|tsv|csv|json|yaml|yml|rst)$/i.test(s.path))err('source not permitted text '+s.id);
    if(s.path.startsWith('knowledge/')||s.path.startsWith('.git/'))err('self-referential source '+s.id);
    if(read&&pathok(s.path)&&shaok(s.ref)&&shaok(s.blob)){
      const got=read(s,s.ref);
      if(!got||got.blob!==s.blob)err('missing or mismatched pinned source '+s.id);
    }
  }
  for(const c of l.claims){
    cm.set(c.id,c);
    if(!['subject','predicate','scope','object','statement','limitations'].every(k=>nonempty(c[k])))err('missing scientific scope/value/limitation '+c.id);
    if(!KINDS.includes(c.kind)||!REVIEWS.includes(c.review))err('invalid epistemic/review state '+c.id);
    if(!Array.isArray(c.tags)||!c.tags.every(nonempty)||!Array.isArray(c.supersedes)||!c.supersedes.every(idok))err('invalid tags/supersedes '+c.id);
    if(!Array.isArray(c.evidence)||!c.evidence.length)err('claim lacks evidence '+c.id);
    for(const e of arr(c.evidence)){
      if(!e||!sm.has(e.source)||!nonempty(e.anchor)||e.anchor.length<8||e.anchor.length>600||!['SUPPORTS','CONTEXT','CONTRADICTS'].includes(e.role)){err('invalid evidence '+c.id);continue;}
      cited.add(e.source);
      if(read){const s=sm.get(e.source); if(pathok(s.path)&&shaok(s.ref)){let got=read(s,s.ref);if(!got||!norm(got.text).includes(norm(e.anchor)))err('anchor not found '+c.id+' / '+e.source);}}
    }
    if(!arr(c.evidence).some(e=>e&&e.role==='SUPPORTS'))err('no supporting source '+c.id);
    if(c.kind==='hypothesis'&&c.review==='HUMAN_REPORTED')warnings.push('human-reported hypothesis is not validation '+c.id);
  }
  const replacing=new Map();
  for(const c of l.claims)for(const p of arr(c.supersedes)){
    const old=cm.get(p);
    if(!old||p===c.id||key(old)!==key(c))err('invalid supersession '+c.id+' -> '+p);
    if(!nonempty(c.revision_reason))err('missing revision reason '+c.id);
    if(replacing.has(p))err('multiple successors '+p);
    replacing.set(p,c.id);
  }
  for(const c of l.claims){let seen=new Set(), n=c.id;while(replacing.has(n)){if(seen.has(n)){err('supersession cycle '+c.id);break;}seen.add(n);n=replacing.get(n);}}
  const pairset=new Set();
  for(const x of l.conflicts){
    const p=arr(x.claims);
    if(p.length!==2||p[0]===p[1]||!p.every(y=>cm.has(y))||!nonempty(x.reason))err('invalid conflict '+x.id);
    else {if(key(cm.get(p[0]))!==key(cm.get(p[1])))err('cross-scope conflict '+x.id);pairset.add([...p].sort().join('|'));}
  }
  const st=states(l), active=l.claims.filter(c=>st[c.id]!=='HISTORICAL'), byKey=new Map();
  for(const c of active){const k=key(c);for(const other of byKey.get(k)||[])if(!pairset.has([other.id,c.id].sort().join('|')))err('competing claims without conflict/revision '+other.id+' '+c.id);byKey.set(k,[...(byKey.get(k)||[]),c]);}
  if(read){
    const live=new Set(active.flatMap(c=>arr(c.evidence).map(e=>e?.source)));
    for(const sid of live){const s=sm.get(sid);if(!s||!pathok(s.path))continue;let now=read(s,'HEAD');if(!now||now.blob!==s.blob)err('active source changed; review/re-anchor '+sid);}
  }else warnings.push('Source bytes not checked (structural validation only)');
  return {errors:[...new Set(errors)],warnings:[...new Set(warnings)]};
}
function checkAppendOnly(old,next){
 const errors=[];
 for(const k of ['schema_version','project','baseline'])if(json(old[k])!==json(next[k]))errors.push('immutable ledger field changed '+k);
 for(const k of ['sources','claims','conflicts'])if(!Array.isArray(next[k])||old[k].some((x,i)=>json(x)!==json(next[k][i])))errors.push('prior ledger rows changed/reordered '+k);
 return errors;
}
function append(l,delta,read){
  if(!delta||Object.keys(delta).some(k=>!['sources','claims','conflicts'].includes(k))||Object.values(delta).some(v=>!Array.isArray(v)))throw Error('delta may only append sources, claims, conflicts arrays');
  const next={...l,sources:[...l.sources,...arr(delta.sources)],claims:[...l.claims,...arr(delta.claims)],conflicts:[...l.conflicts,...arr(delta.conflicts)]};
  const v=validate(next,read);if(v.errors.length)throw Error(v.errors.join('\n'));return next;
}
function tokens(x){
  const a=norm(x).match(/[a-z0-9]+(?:[_.-][a-z0-9]+)*|[\p{Script=Han}]+/gu)||[];
  return a.flatMap(w=>/^\p{Script=Han}/u.test(w)?Array.from(w).flatMap((c,i,z)=>i+1<z.length?[c,c+z[i+1]]:[c]):[w,...(w.includes('-')||w.includes('_')||w.includes('.')?w.split(/[_.-]/):[])]);
}
function rank(query,docs,k=5){
  const q=[...new Set(tokens(query))];if(!q.length||!docs.length)return [];
  const d=docs.map(o=>{let t=tokens(o.text),f=new Map();for(const w of t)f.set(w,(f.get(w)||0)+1);return {o,f,n:t.length};});
  const avg=d.reduce((s,x)=>s+x.n,0)/d.length||1,df=new Map(q.map(t=>[t,d.filter(x=>x.f.has(t)).length]));
  return d.map(({o,f,n})=>{let score=0;for(const t of q){let tf=f.get(t)||0, idf=Math.log(1+(d.length-df.get(t)+0.5)/(df.get(t)+0.5));score+=idf*tf*2.2/(tf+1.2*(0.25+0.75*n/avg));}return {...o,score};}).filter(x=>x.score>0).sort((a,b)=>b.score-a.score||(a.id<b.id?-1:a.id>b.id?1:0)).slice(0,k);
}
function search(l,query,k=5,history=false){
  const st=states(l),sources=new Map(l.sources.map(s=>[s.id,s]));
  const docs=l.claims.filter(c=>history||st[c.id]!=='HISTORICAL').map(c=>({id:c.id,text:[c.subject,c.predicate,c.scope,c.object,c.statement,c.limitations,c.kind,c.tags.join(' ')].join(' '),claim:c}));
  return rank(query,docs,k).map(({claim:c,score})=>({id:c.id,state:st[c.id],score,kind:c.kind,review:c.review,scope:c.scope,statement:c.statement,limitations:c.limitations,supersedes:c.supersedes,revision_reason:c.revision_reason||null,conflicts:l.conflicts.filter(x=>x.claims.includes(c.id)&&x.claims.every(id=>st[id]!=='HISTORICAL')),evidence:c.evidence.map(e=>({...e,...sources.get(e.source),id:e.source}))}));
}
function graph(l){
  const st=states(l),nodes=new Map(),edges=[];
  const node=(id,label,type)=>{nodes.set(id,{id,label,type});return id;};
  const term=(type,x)=>'@'+type+':'+norm(x);
  for(const s of l.sources)node(s.id,s.title,'source');
  for(const c of l.claims){node(c.id,c.statement,'claim');const sub=node(term('entity',c.subject),c.subject,'entity'),obj=node(term('value',c.object),c.object,'value');edges.push({from:sub,to:c.id,type:'SUBJECT_OF'},{from:c.id,to:obj,type:c.predicate,scope:c.scope,state:st[c.id],kind:c.kind,review:c.review});for(const e of c.evidence)edges.push({from:e.source,to:c.id,type:e.role});for(const old of c.supersedes)edges.push({from:c.id,to:old,type:'SUPERSEDES'});}
  for(const x of l.conflicts)edges.push({from:x.claims[0],to:x.claims[1],type:'CONFLICTS_WITH',reason:x.reason});
  return {nodes:[...nodes.values()],edges};
}
function neighbors(l,query){
  const g=graph(l),match=new Set(g.nodes.filter(n=>norm(n.id)===norm(query)||norm(n.label)===norm(query)).map(n=>n.id));
  return {nodes:g.nodes.filter(n=>match.has(n.id)),edges:g.edges.filter(e=>match.has(e.from)||match.has(e.to)),related:g.nodes.filter(n=>g.edges.some(e=>(match.has(e.from)&&e.to===n.id)||(match.has(e.to)&&e.from===n.id)))};
}
function render(l){
  const st=states(l),sm=new Map(l.sources.map(s=>[s.id,s]));
  let lines=['# Current scientific memory','', 'Generated view; ledger.json is canonical. Current means not superseded, not scientific acceptance. Recheck original evidence.',''];
  for(const c of l.claims.filter(c=>st[c.id]!=='HISTORICAL')){lines.push('## '+c.id+' — '+c.subject+' / '+c.predicate,'',c.statement,'','Scope: '+c.scope+' | '+c.kind+' | '+c.review+' | '+st[c.id],'','Limitations: '+c.limitations,'');for(const e of c.evidence){const s=sm.get(e.source);lines.push('- '+e.role+': '+s.path+' @ '+s.ref+' ('+s.blob+') — '+e.anchor);}if(c.supersedes.length)lines.push('- Supersedes: '+c.supersedes.join(', ')+' — '+c.revision_reason);lines.push('');}
  return lines.join('\n').trimEnd()+'\n';
}
function chunks(docs,size=1200,overlap=160){
  if(!Number.isInteger(size)||size<200||!Number.isInteger(overlap)||overlap<0||overlap>=size)throw Error('invalid chunk sizes');
  return docs.flatMap(d=>{let a=[];for(let i=0;i<d.text.length;i+=size-overlap){a.push({...d,text:d.text.slice(i,i+size),offset:i});if(i+size>=d.text.length)break;}return a;});
}
function evaluate(l,docs,cases,k=3){
  let rows=[];
  for(const c of cases){
    const b=rank(c.query,docs,k),a=search(l,c.query,k);
    const ids=a.map(x=>x.id), refs=new Set(a.flatMap(x=>x.evidence.map(e=>e.source)));
    const expectedSources=c.expected_sources||[], expectedClaims=c.expected_claims||[], avoid=c.avoid_sources||[];
    const hitB=expectedSources.some(id=>b.some(x=>x.id===id)),hitA=expectedSources.some(id=>refs.has(id)),claimHit=expectedClaims.some(id=>ids.includes(id));
    rows.push({id:c.id,query:c.query,baseline_ids:b.map(x=>x.id),memory_ids:ids,baseline_hit:hitB,memory_hit:hitA,claim_hit:claimHit,baseline_stale_exposure:b.some(x=>avoid.includes(x.id)),memory_stale_exposure:a.some(x=>x.state==='HISTORICAL')||avoid.some(id=>refs.has(id)),baseline_chars:b.reduce((n,x)=>n+x.text.length,0),memory_chars:a.reduce((n,x)=>n+JSON.stringify(x).length,0)});
  }
  const n=rows.length,sum=k=>rows.reduce((a,x)=>a+Number(x[k]),0);
  return {k,n,baseline_hits:sum('baseline_hit'),memory_hits:sum('memory_hit'),claim_hits:sum('claim_hit'),baseline_stale_exposures:sum('baseline_stale_exposure'),memory_stale_exposures:sum('memory_stale_exposure'),baseline_chars:sum('baseline_chars'),memory_chars:sum('memory_chars'),rows};
}
module.exports={VERSION,validate,append,checkAppendOnly,states,tokens,rank,search,graph,neighbors,render,chunks,evaluate};

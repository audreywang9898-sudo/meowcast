// Meowcast Watchdog 3.1 - Cloudflare Workers
// Secret: GITHUB_TOKEN; Text variable: WATCHDOG_MODE=live
// Cron Trigger: */5 * * * * (UTC)
const API = 'https://api.github.com/repos/audreywang9898-sudo/meowcast/actions/workflows/';
const RAW = 'https://raw.githubusercontent.com/audreywang9898-sudo/meowcast-media/main/';
const CITIES = [
  {name:'taipei', tz:'Asia/Taipei', prefix:'latest', workflow:'daily.yml'},
  {name:'melbourne', tz:'Australia/Melbourne', prefix:'latest/melbourne', workflow:'melbourne.yml'}
];
const FB = 'facebook-recovery.yml';

function local(now, tz) {
  const p = Object.fromEntries(new Intl.DateTimeFormat('en-CA',{
    timeZone:tz, year:'numeric', month:'2-digit', day:'2-digit',
    hour:'2-digit', minute:'2-digit', hourCycle:'h23'
  }).formatToParts(now).map(x=>[x.type,x.value]));
  return {day:p.year+'-'+p.month+'-'+p.day, minute:Number(p.hour)*60+Number(p.minute)};
}
function edition(m) {
  if(m>=430 && m<=510) return {slot:'0700',period:'morning'};
  if(m>=995 && m<=1110) return {slot:'1630',period:'evening'};
  return null;
}
async function github(env, path, body) {
  if(!env.GITHUB_TOKEN) throw Error('GITHUB_TOKEN missing');
  const r = await fetch(API+path,{
    method:body?'POST':'GET',
    headers:{Authorization:'Bearer '+env.GITHUB_TOKEN, Accept:'application/vnd.github+json',
      'User-Agent':'meowcast-watchdog','X-GitHub-Api-Version':'2022-11-28','Content-Type':'application/json'},
    ...(body?{body:JSON.stringify(body)}:{})
  });
  if(!r.ok) throw Error('GitHub '+path.split('?')[0]+': HTTP '+r.status);
  return body? r.status : r.json();
}
async function receipt(path, optional=false) {
  const r=await fetch(RAW+path+'?watchdog='+Date.now(),{headers:{'Cache-Control':'no-cache'}});
  if(optional && r.status===404) return null;
  if(!r.ok) throw Error('Receipt '+path+': HTTP '+r.status);
  return r.json();
}
function isPublished(e, city, day, slot) {
  if(!e || e.status!=='published' || e.slot!==slot || (e.city && e.city!==city)
      || !/^\d{4}-\d{2}-\d{2}$/.test(e.date) || !/^\d+$/.test(String(e.media_id))
      || !e.container_id || !e.run_id || !Number.isFinite(Date.parse(e.published_at)))
    throw Error('Invalid IG receipt; stopped safely');
  if(e.date>day) throw Error('Future IG receipt; stopped safely');
  return e.date===day;
}
async function dispatch(env, workflow, inputs, cooldown=10) {
  const list=await github(env,workflow+'/runs?per_page=20');
  if(!Array.isArray(list.workflow_runs)) throw Error('Invalid run list');
  const runs=list.workflow_runs;
  if(runs.some(r=>r.status!=='completed')){
    console.log('WAIT active '+workflow); return;
  }
  if(runs.some(r=>r.event==='workflow_dispatch' &&
      Date.now()-Date.parse(r.created_at)<cooldown*60000)){
    console.log('WAIT cooldown '+workflow); return;
  }
  const status=await github(env,workflow+'/dispatches',{ref:'main',inputs});
  console.log('DISPATCHED '+workflow+' HTTP '+status);
}
async function cityTick(env, city, now) {
  const {day,minute}=local(now,city.tz);
  const s=edition(minute);
  console.log(city.name+' '+day+' minute='+minute+' slot='+(s?s.slot:'outside'));
  if(!s) return;
  const ig=await receipt(city.prefix+'/published-evidence-'+s.slot+'.json');
  if(!isPublished(ig,city.name,day,s.slot)){
    console.log('IG missing '+city.name+' '+day+' '+s.slot);
    const inputs={period:s.period,republish:false};
    if(city.name==='melbourne') inputs.publish=true;
    await dispatch(env,city.workflow,inputs);
    return;
  }
  console.log('IG published '+city.name+' '+day+' '+s.slot);
  if(city.name!=='taipei') return;
  const fb=await receipt('facebook/taipei/'+day+'/'+s.slot+'/'+ig.media_id+'.json',true);
  if(fb){
    if(String(fb.source_media_id)!==String(ig.media_id)||fb.date!==day||fb.slot!==s.slot)
      throw Error('FB receipt mismatch; stopped safely');
    if(fb.status==='published'){
      if(!fb.video_id||!fb.published_at) throw Error('Incomplete FB receipt');
      console.log('BOTH PUBLISHED taipei '+day+' '+s.slot); return;
    }
    if(!['prepared','started','uploading','uploaded','publishing'].includes(fb.status))
      throw Error('Unknown FB receipt state; stopped safely');
  }
  console.log('FB missing or pending taipei '+day+' '+s.slot);
  await dispatch(env,FB,{slot:s.slot,publish_date:day,source_run_id:String(ig.run_id),check_only:false},30);
}
async function tick(env, now=new Date()) {
  const mode=(env.WATCHDOG_MODE||'check').trim().toLowerCase();
  console.log('WATCHDOG 3.1 mode='+mode+' utc='+now.toISOString());
  if(mode==='check'){
    for(const w of [...CITIES.map(c=>c.workflow),FB]){
      const v=await github(env,w);
      if(v.state!=='active') throw Error(w+' is not active');
    }
    console.log('CHECK OK: read access only; no dispatch'); return;
  }
  if(mode!=='live') throw Error('Invalid WATCHDOG_MODE');
  const result=await Promise.allSettled(CITIES.map(c=>cityTick(env,c,now)));
  let failed=false;
  result.forEach((r,i)=>{
    if(r.status==='rejected'){
      failed=true;
      console.error('ERROR '+CITIES[i].name+': '+r.reason.message);
    }
  });
  if(failed) throw Error('One or more city checks failed; see logs');
}
export default {
  async scheduled(controller,env,ctx){
    console.log('CRON '+controller.cron+' scheduled='+new Date(controller.scheduledTime).toISOString());
    await tick(env);
  },
  async fetch(){
    return new Response('Meowcast Watchdog 3.1 - cron only');
  }
};

import * as H from '/home/hatch/workspace/steward-fix-dec4/live/harness.mjs';
const DIR='/home/hatch/workspace/week-dec11/proofbounty-milestone-3feat';
const log=H.makeLog(DIR+'/live/deploy.log');
const src=DIR+'/ProofBounty.py'; const sha=H.sha256File(src); log('source sha256',sha);
const mode=process.argv[2];
if(mode==='twin'){
  const t=await H.deployGuarded({lane:'proofbounty-milestone-3feat',mode:'twin',source:src,expectedSha:sha,
    args:[1000000000000000n,1000000000000000n,120n,120n,60n,25n,100000000000000n,60n],execute:true,log,
    outFile:DIR+'/live/deployment-twin.json',
    readback:{fn:'get_config',args:[],check:(o)=>{if(!String(o.milestone).includes('co-funding')||o.min_topup!=='100000000000000'||o.max_funders!=='25'||o.max_team!=='5')throw new Error('twin readback mismatch '+JSON.stringify(o));}}});
  log('TWIN',t.address,t.hash);
}else if(mode==='production'){
  const p=await H.deployGuarded({lane:'proofbounty-milestone-3feat',mode:'production',source:src,expectedSha:sha,
    args:[10000000000000000n,1000000000000000n,86400n,604800n,3600n,25n,1000000000000000n,86400n],execute:true,log,
    outFile:DIR+'/live/deployment-production.json',
    readback:{fn:'get_config',args:[],check:(o)=>{if(!String(o.milestone).includes('co-funding')||o.min_reward!=='10000000000000000'||o.reveal_window!=='86400'||o.grace_secs!=='86400')throw new Error('prod readback mismatch '+JSON.stringify(o));}}});
  log('PRODUCTION',p.address,p.hash);
}else throw new Error('usage: deploy.mjs twin|production');

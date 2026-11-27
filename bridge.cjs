const {EufySecurity,P2PConnectionType}=require('eufy-security-client');
const fs=require('fs'), readline=require('readline'), {spawn}=require('child_process');
const {processVideo,codecName}=require('./media.cjs');
let client, active, media, captchaId, busy=false;
const emit=(type, extra={})=>process.stdout.write(JSON.stringify({type,...extra})+'\n');
const err=e=>emit('error',{message:String(e?.message||e)});
async function stop(){const old=active;if(old)emit('log',{message:'P2P stop aangevraagd door Windows',id:old.id});active=null;if(media){media.stop();media=null;}if(old)try{await client.stopStationLivestream(old.sn);}catch(e){err(e);}}
async function start(m){if(active||busy)throw Error('Stream al actief');busy=true;const session={sn:m.sn,id:m.id,folder:m.folder,cast:m.cast,publish:m.publish||null,segmentSeconds:[1,2,3].includes(m.segment_seconds)?m.segment_seconds:3};active=session;try{const seconds=Math.min(180,Math.max(60,Number(m.duration||60)+45));if(typeof client.setCameraMaxLivestreamDuration==='function'){client.setCameraMaxLivestreamDuration(seconds);emit('log',{id:m.id,message:'Bibliotheek P2P-limiet: '+seconds+' seconden (alleen deze app).'});}else emit('log',{id:m.id,message:'P2P-limiet API ontbreekt; standaardlimiet blijft actief.'});await client.startStationLivestream(m.sn);}catch(e){if(active===session)active=null;throw e;}finally{busy=false;}}
const rl=readline.createInterface({input:process.stdin});
let chain=Promise.resolve();rl.on('line',line=>{chain=chain.then(async()=>{try{const m=JSON.parse(line);switch(m.cmd){case 'connect':{
if(client)throw Error('Al verbonden');fs.mkdirSync(m.cache,{recursive:true});
client=await EufySecurity.initialize({username:m.user,password:m.password,country:'NL',language:'nl',trustedDeviceName:'NestBridge',persistentDir:m.cache,p2pConnectionSetup:m.p2p_mode==='Alleen lokaal'?P2PConnectionType.ONLY_LOCAL:P2PConnectionType.QUICKEST,pollingIntervalMinutes:10,eventDurationSeconds:10,acceptInvitations:false});
client.on('connect',()=>emit('connected'));client.on('close',()=>emit('disconnected'));client.on('push connect',()=>emit('push'));client.on('push close',()=>emit('pushclose'));client.on('connection error',err);client.on('tfa request',()=>emit('tfa'));client.on('captcha request',(id,captcha)=>{captchaId=id;emit('captcha',{image:captcha});});
client.on('device added',d=>emit('device',{name:d.getName(),sn:d.getSerial()}));
client.on('device rings',(d,state)=>{if(state)emit('ring',{sn:d.getSerial(),name:d.getName()});});
client.on('station livestream start',(s,d,meta,video,audio)=>{const session=active;if(!session||d.getSerial()!==session.sn||media){video.resume();audio.resume();return;}const host=s.p2pSession?.connectAddress?.host;const local=typeof host==='string'&&/^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)/.test(host);emit('route',{id:session.id,host:host||'',route:host?(local?'Privé-IP (LAN-route aannemelijk)':'Extern / niet privé'):'Onbekend'});session.codec=meta.videoCodec;session.fps=meta.videoFPS;emit('metadata',{id:session.id,codec:codecName(meta.videoCodec)||'automatische detectie',width:meta.videoWidth,height:meta.videoHeight,fps:meta.videoFPS});emit('log',{id:session.id,message:'Eufy camera verbonden; codec '+meta.videoCodec+' = '+(codecName(meta.videoCodec)||'onbekend')+'; '+meta.videoWidth+'x'+meta.videoHeight+' @ '+meta.videoFPS+' fps'});audio.on('error',err);audio.resume();media=processVideo(video,session,emit);});
client.on('station livestream stop',(s,d)=>{if(active&&d.getSerial()===active.sn){const id=active.id;emit('log',{id,message:'HomeBase: station livestream stop ontvangen'});active=null;if(media){media.stop();media=null;}emit('ended',{id});}});await client.connect();break;}
case 'verify':await client.connect({verifyCode:m.code});break;
case 'captcha':await client.connect({captcha:{captchaId,captchaCode:m.code}});break;
case 'start':try{await start(m);}catch(e){emit('streamerror',{id:m.id,message:String(e?.message||e)});}break;
case 'cast':if(active&&active.id===m.id){active.cast=true;if(media)media.startCast(active.folder);}break;
case 'stop':await stop();break;
case 'quit':await stop();if(client)await client.close();process.exit(0);
}}catch(e){err(e);}});});
rl.on('close',async()=>{await stop();if(client)await client.close();process.exit(0);});

// Tanish Gurung · tanishg@bu.edu · Browser verification using Chrome's DevTools protocol.
// Run only against a disposable database; this script creates and deletes test records.
import assert from 'node:assert/strict';
import { writeFile, readFile } from 'node:fs/promises';
const origin = process.env.INTERNTRACK_TEST_URL || 'http://127.0.0.1:18751';
const debug = process.env.CHROME_DEBUG_URL || 'http://127.0.0.1:18753';
const pages = await (await fetch(debug+'/json/list')).json();
const page = pages.find(p=>p.type==='page');
const socket = new WebSocket(page.webSocketDebuggerUrl);
await new Promise(resolve=>socket.addEventListener('open',resolve,{once:true}));
let id=0; const pending=new Map(); const errors=[];
socket.addEventListener('message',event=>{const data=JSON.parse(event.data);if(data.id){const callback=pending.get(data.id);pending.delete(data.id);if(data.error)callback.reject(data.error);else callback.resolve(data.result);}else if(data.method==='Runtime.exceptionThrown'){errors.push(data.params.exceptionDetails.text);}});
function send(method,params={}){return new Promise((resolve,reject)=>{const number=++id;pending.set(number,{resolve,reject});socket.send(JSON.stringify({id:number,method,params}));});}
async function evaluate(expression){const result=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true});if(result.exceptionDetails)throw new Error(JSON.stringify(result.exceptionDetails));return result.result.value;}
async function until(expression){for(let attempt=0;attempt<100;attempt++){if(await evaluate(expression))return;await new Promise(resolve=>setTimeout(resolve,100));}throw new Error('Timed out waiting for '+expression);}
async function navigate(path){await send('Page.navigate',{url:origin+path});await until(`location.href===${JSON.stringify(origin+path)} && document.readyState==='complete'`);assert(!await evaluate(`document.body.innerText.includes('not a valid context variable.')`),'Missing template context');}
async function fill(fields){for(const [name,value] of Object.entries(fields)){await evaluate(`(()=>{const field=document.querySelector('[name="${name}"]');if(!field)throw Error('Missing field ${name}');field.value=${JSON.stringify(value)};field.dispatchEvent(new Event('change',{bubbles:true}));})()`);}}
async function submit(selector='main form'){const before=await evaluate('location.href');await evaluate(`document.querySelector(${JSON.stringify(selector)}).requestSubmit()`);await until(`location.href!==${JSON.stringify(before)} && document.readyState==='complete'`);}
async function screenshot(name){const result=await send('Page.captureScreenshot',{format:'png',captureBeyondViewport:true});await writeFile('/tmp/interntrack-'+name+'.png',Buffer.from(result.data,'base64'));}
try{
await send('Page.enable');await send('Runtime.enable');await send('Network.enable');await send('Network.setCacheDisabled',{cacheDisabled:true});await send('Network.deleteCookies',{name:'sessionid',url:origin});await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});
await navigate('/project/');assert(await evaluate(`document.querySelector('h1').innerText.includes('Big ambitions')`));await screenshot('home');
await navigate('/project/internships/?q=software&location=Boston');assert(await evaluate(`document.querySelectorAll('.listing-card').length>0`));assert.equal(await evaluate(`getComputedStyle(document.querySelector('.listing-grid')).display`),'grid');await screenshot('discovery');
const detail=await evaluate(`document.querySelector('.listing-card h2 a').pathname`);
await navigate('/project/register/');const username='browser_'+Date.now();
await fill({username,email:'synthetic@example.org',password1:'BrowserDemo!412Secure',password2:'BrowserDemo!412Secure',full_name:'Browser Verification',university:'Boston University',major:'Computer Science',graduation_year:'2028'});await submit();assert(await evaluate(`location.pathname==='/project/applications/'`));
await navigate('/project/profile/');assert.equal(await evaluate(`document.querySelector('[name=full_name]').value`),'Browser Verification');await fill({full_name:'Browser Review Student'});await submit();await navigate('/project/profile/');assert.equal(await evaluate(`document.querySelector('[name=full_name]').value`),'Browser Review Student');
await navigate('/project/interviews/new/');assert(await evaluate(`document.body.innerText.includes('Save an internship first')`));
await navigate(detail);await submit(`main form[action$='/save/']`);assert(await evaluate(`location.pathname.startsWith('/project/applications/')`));const applicationPath=await evaluate('location.pathname');
await navigate(applicationPath+'edit/');await fill({status:'applied',date_applied:new Date(Date.now()-86400000).toISOString().slice(0,10),notes:'Synthetic browser verification notes.'});await submit();assert(await evaluate(`document.body.innerText.includes('Synthetic browser verification notes.')`));
await navigate(applicationPath+'edit/');assert.equal(await evaluate(`document.querySelector('[name=date_applied]').value`),new Date(Date.now()-86400000).toISOString().slice(0,10));assert.equal(await evaluate(`document.querySelector('.actions a').pathname`),applicationPath);
await navigate('/project/interviews/new/');assert.equal(await evaluate(`document.querySelector('.actions a').pathname`),'/project/interviews/');const applicationId=applicationPath.split('/')[3];await fill({application:applicationId,event_type:'technical',scheduled_at:new Date(Date.now()+7*86400000).toISOString().slice(0,16),location:'Online',notes:'Synthetic preparation notes.'});await submit();const eventPath=await evaluate('location.pathname');assert(await evaluate(`document.querySelector('h1').innerText==='Technical Interview'`));
await navigate(eventPath+'edit/');assert.equal(await evaluate(`document.querySelector('.actions a').pathname`),eventPath);await evaluate(`document.querySelector('[name=completed]').checked=true`);await submit();assert(await evaluate(`document.querySelector('dl').innerText.includes('Completed')`));
await navigate('/project/applications/');await screenshot('tracker');
await navigate('/project/analytics/');await until(`document.querySelectorAll('.js-plotly-plot').length===4 && [...document.querySelectorAll('.js-plotly-plot')].every(node=>node._fullLayout)`);assert.equal(await evaluate(`document.querySelectorAll('.js-plotly-plot').length`),4);await screenshot('analytics');
await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await navigate('/project/');assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile home overflows');await screenshot('mobile');await navigate('/project/analytics/');await until(`document.querySelectorAll('.js-plotly-plot').length===4`);assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile analytics overflows');
await navigate('/project/gmail/');assert(await evaluate(`document.body.innerText.includes('not configured')`));
await navigate(eventPath+'delete/');await submit();assert(await evaluate(`location.pathname==='/project/interviews/'`));
await navigate(applicationPath+'delete/');await submit();assert(await evaluate(`location.pathname==='/project/applications/'`));
await submit(`header form[action$='/logout/']`);assert(await evaluate(`location.pathname==='/project/'`));await navigate('/project/login/');await fill({username,password:'BrowserDemo!412Secure'});await submit();assert(await evaluate(`location.pathname==='/project/applications/'`));
if(process.env.INTERNTRACK_DEMO_SESSION_FILE){
const demo=JSON.parse(await readFile(process.env.INTERNTRACK_DEMO_SESSION_FILE,'utf8'));
await send('Network.setCookie',{name:'sessionid',value:demo.sessionid,url:origin,httpOnly:true});
await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1050,deviceScaleFactor:1,mobile:false});
await navigate('/project/internships/?availability=demo');assert.equal(await evaluate(`document.querySelectorAll('.listing-card').length`),12);await screenshot('demo-discovery');
const demoDetail=await evaluate(`document.querySelector('.listing-card h2 a').pathname`);await navigate(demoDetail);assert(await evaluate(`document.body.innerText.includes('not a real opening')`));assert.equal(await evaluate(`document.querySelectorAll('a[href^="https://example.invalid"]').length`),0);
await navigate('/project/applications/');assert.equal(await evaluate(`document.querySelectorAll('tbody tr').length`),12);await screenshot('demo-tracker');
await navigate('/project/interviews/');assert.equal(await evaluate(`document.querySelectorAll('.listing-grid article').length`),3);assert.equal(await evaluate(`document.querySelector('[aria-current=page]').textContent`),'Upcoming');await screenshot('demo-interviews');
await navigate('/project/interviews/?show=completed');assert.equal(await evaluate(`document.querySelectorAll('.listing-grid article').length`),2);
await navigate('/project/analytics/');await until(`document.querySelectorAll('.js-plotly-plot').length===4 && [...document.querySelectorAll('.js-plotly-plot')].every(node=>node._fullLayout)`);await screenshot('demo-analytics');
await send('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});await navigate('/project/internships/?availability=demo');assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile demo discovery overflows');await screenshot('demo-mobile');
await navigate('/project/analytics/');await until(`document.querySelectorAll('.js-plotly-plot').length===4 && [...document.querySelectorAll('.js-plotly-plot')].every(node=>node._fullLayout)`);assert(await evaluate('document.documentElement.scrollWidth<=innerWidth'),'Mobile populated analytics overflows');await screenshot('demo-mobile-analytics');
}
assert.deepEqual(errors,[]);console.log(JSON.stringify({result:'PASS',flows:['homepage','filtered discovery','registration','student profile edit','empty event guidance','date retention and cancel links','save opportunity','application update','interview create/read/update/delete','application delete','Plotly charts rendered','desktop and mobile layouts','optional Gmail page','logout and login'],screenshots:['home','discovery','tracker','analytics','mobile'].map(name=>'/tmp/interntrack-'+name+'.png'),javascriptErrors:errors},null,2));
}finally{socket.close();}

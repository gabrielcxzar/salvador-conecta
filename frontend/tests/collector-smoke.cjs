const { chromium }=require('playwright');
(async()=>{
 const b=await chromium.launch({headless:true,...(process.env.CHROME_PATH ? {executablePath:process.env.CHROME_PATH} : {}),args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
 const c=await b.newContext({permissions:['camera','geolocation'],geolocation:{latitude:-12.97,longitude:-38.5,accuracy:12}});
 const p=await c.newPage();const errors=[];p.on('pageerror',e=>errors.push(e.message));await p.goto('http://127.0.0.1:5175/');
 const nav=p.locator('nav');
 await nav.getByRole('button',{name:'Monitoramento da Frota'}).click();await nav.getByRole('button',{name:'Ocorrências'}).click();await p.locator('.queue').waitFor({state:'visible'});if(!await nav.getByRole('button',{name:'Ocorrências'}).evaluate(e=>e.classList.contains('nav-active')))throw Error('ocorrências não ativa');
 await nav.getByRole('button',{name:'Coleta embarcada'}).click();await p.getByRole('heading',{name:'Coleta embarcada'}).waitFor();
 await p.getByRole('button',{name:'Gerar pareamento'}).click();const t=await p.locator('.collector-code strong').textContent();if(!t)throw Error('código não exibido');
 const mobile=await c.newPage();let failedOnce=false;await mobile.route('**/capture',async route=>{if(!failedOnce){failedOnce=true;await route.abort()}else await route.continue()});await mobile.goto('http://127.0.0.1:8012/');await mobile.locator('#code').fill(t);await mobile.locator('#pair').click();await mobile.locator('#start').click();await mobile.waitForFunction(()=>document.querySelector('#connection').textContent==='Falha de envio',null,{timeout:15000});await mobile.waitForFunction(()=>Number(document.querySelector('#received').textContent)>=1,null,{timeout:20000});
 await p.waitForFunction(()=>document.querySelectorAll('.collector-capture').length>0,null,{timeout:10000});
 await nav.getByRole('button',{name:'Ocorrências'}).click();await p.locator('.queue').waitFor({state:'visible'});await nav.getByRole('button',{name:'Monitoramento da Frota'}).click();await nav.getByRole('button',{name:'Ocorrências'}).click();await nav.getByRole('button',{name:'Coleta embarcada'}).click();
 await mobile.waitForFunction(()=>Number(document.querySelector('#received').textContent)>=2,null,{timeout:15000});if(!await p.locator('.collector-map .leaflet-container').isVisible())throw Error('mapa da coleta não está visível');
 await mobile.locator('#stop').click();await mobile.waitForFunction(()=>document.querySelector('#monitor').textContent==='Encerrado');
 await nav.getByRole('button',{name:'Nova análise'}).click();await p.getByText('Nova análise',{exact:true}).first().waitFor();
 if(errors.length)throw Error(errors.join('; '));console.log('PASS: navegação, sessão ativa, câmera e GPS simulados, falha e retomada da conexão, capturas, encerramento e nova análise');
 await b.close();
})().catch(e=>{console.error(e);process.exit(1)});


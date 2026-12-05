const {chromium}=require('playwright')
;(async()=>{
 const b=await chromium.launch({headless:true,...(process.env.CHROME_PATH?{executablePath:process.env.CHROME_PATH}:{})})
 const p=await b.newPage({viewport:{width:1366,height:768}});const errors=[];p.on('pageerror',e=>errors.push(e.message))
 const now=Date.now()/1000,session=(id,created,status)=>({id,created,status,last_seen:created,received:10,pair_expires:now+300,expires:now+1800})
 let latest=session('new',now,'closed'),sessions=[latest,session('old',now-1000,'closed')]
 const capture=(id,state,extra={})=>({id,session_id:'new',captured_at:new Date().toISOString(),lat:-12.97,lon:-38.5,accuracy:20,status:state,job_id:null,analysis_status:null,result:null,error_code:null,...extra})
 const captures=[capture('pending','pending_review',{quality:{classification:'possible_blur'}}),capture('pending2','pending_review',{quality:{classification:'adequate'}}),capture('pending3','pending_review',{quality:{classification:'poor_lighting'}}),capture('location','pending_location',{lat:null,lon:null}),capture('queued','approved',{analysis_status:'queued',job_id:'j1'}),capture('processing','approved',{analysis_status:'processing',job_id:'j2'}),capture('detected','approved',{analysis_status:'completed',job_id:'j3',result:{image_assessment:'sufficient',occurrence_ids:['occ-1']}}),capture('negative','approved',{analysis_status:'completed',job_id:'j4',result:{image_assessment:'sufficient',occurrence_ids:[]}}),capture('insufficient','approved',{analysis_status:'completed',job_id:'j5',result:{image_assessment:'insufficient',occurrence_ids:[]}}),capture('failed','approved',{analysis_status:'failed',job_id:'j6',error_code:'ANALYSIS_FAILED'}),capture('discarded','discarded'),capture('older','pending_review',{session_id:'old'})]
 let submitted=[]
 await p.route('**/api/v1/**',async route=>{const req=route.request(),u=new URL(req.url()),path=u.pathname;let body={}
  if(path.endsWith('/collector/state'))body={session:latest,sessions,captures}
  else if(path.endsWith('/collector/session')&&req.method()==='POST'){latest=session('fresh',now+1,'waiting');sessions=[latest,...sessions];body={id:'fresh',pairing_code:'TESTCODE1234',pair_expires_at:now+300}}
  else if(path.endsWith('/collector/approve')){submitted=JSON.parse(req.postData()).capture_ids;body={items:submitted.map(id=>({capture_id:id,status:'queued'}))}}
  else if(path.includes('/collector/captures/')&&path.endsWith('/image'))return route.fulfill({status:200,contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/lN8AAAAASUVORK5CYII=','base64')})
  else if(path.endsWith('/occurrences/occ-1'))body={id:'occ-1',category:'pothole',description:'Possível buraco',severity:'high',evidence:[{job_id:'j3',confidence_label:'medium',has_image:true}]}
  else if(path.includes('/analyses/'))body={provider:'grok',metrics:{model:'grok-4.7',latency_ms:4057,input_tokens:1000,output_tokens:100,structured_ok:true}}
  else if(path.endsWith('/occurrences')||path.endsWith('/videos'))body={items:[]}
  else if(path.endsWith('/dashboard/summary'))body={total:0,pending:0,in_progress:0,resolved:0}
  else if(path.endsWith('/config'))body={grok_configured:true}
  else body={items:[]}
  await route.fulfill({status:200,contentType:'application/json',body:JSON.stringify(body)})
 })
 await p.goto('http://127.0.0.1:5175/');await p.locator('nav').getByRole('button',{name:'Coleta embarcada'}).click()
 for(const label of ['Aguardando revisão','Aguardando localização','Aguardando análise','Processando','Problema identificado','Nenhum problema identificado na imagem','Imagem insuficiente para avaliação','Falha na análise','Descartada'])await p.locator('.collector-state').getByText(label,{exact:true}).first().waitFor()
 await p.getByText('Possível buraco',{exact:true}).waitFor();await p.getByText('Confiança qualitativa: Média',{exact:false}).waitFor()
 if(!(await p.locator('.collector-capture img').first().getAttribute('src')).includes('/pending2/'))throw Error('qualidade adequada não priorizada')
 await p.getByText('Triagem local: Possível borrão',{exact:true}).waitFor();await p.getByText('Triagem local: Iluminação inadequada',{exact:true}).waitFor()
 if(await p.getByLabel('Selecionar após revisão').first().isChecked())throw Error('seleção automática indevida')
 if(await p.locator('.collector-captures pre:visible').count())throw Error('JSON exposto fora dos detalhes')
 const insufficient=p.locator('.collector-capture').filter({hasText:'Imagem insuficiente para avaliação'});await insufficient.getByText('Detalhes técnicos',{exact:true}).click();await insufficient.getByText('4.06 s',{exact:false}).waitFor();await insufficient.getByText('custo estimado',{exact:false}).waitFor();if(await insufficient.locator('pre:visible').count())throw Error('JSON visível sem expansão');await insufficient.getByText('Resultado técnico (JSON)',{exact:true}).click();await insufficient.locator('pre:visible').waitFor()
 await p.getByRole('button',{name:'Ampliar imagem'}).first().click();await p.getByRole('dialog').waitFor();await p.getByRole('button',{name:'Fechar imagem'}).click()
 const check=p.getByLabel('Selecionar após revisão');await p.getByRole('button',{name:'Selecionar sem alertas'}).click();if(await check.nth(0).isChecked()!==true||await check.nth(1).isChecked())throw Error('seleção automática deve limitar-se às imagens sem alerta');await p.getByLabel('Revisei as imagens selecionadas').check();await p.locator('.collector-capture').filter({has:p.locator('img[src*="/pending/"]')}).getByLabel('Selecionar após revisão').check();if(await p.getByLabel('Revisei as imagens selecionadas').isChecked())throw Error('confirmação não invalidada')
 await p.getByLabel('Revisei as imagens selecionadas').check();await p.getByRole('button',{name:'Analisar selecionadas'}).click();if(submitted.length!==2)throw Error('envio em lote inválido');await p.getByText('2 imagens encaminhadas para análise.',{exact:true}).waitFor()
 await p.getByLabel('Filtrar por estado').selectOption('insufficient');if(await p.locator('.collector-capture').count()!==1)throw Error('filtro inválido')
 await p.getByLabel('Sessão',{exact:true}).selectOption('old');if(await p.locator('.collector-capture').count()!==1)throw Error('sessão não filtrada');await p.getByLabel('Sessão',{exact:true}).selectOption('new')
 await p.getByRole('button',{name:'Nova coleta'}).click();await p.locator('.collector-code strong').waitFor();latest={...latest,status:'active'};sessions=[latest,...sessions.slice(1)];await p.locator('.collector-code').waitFor({state:'hidden',timeout:6000})
 await p.locator('nav').getByRole('button',{name:'Visão geral'}).click();await p.locator('nav').getByRole('button',{name:'Ocorrências'}).click();await p.locator('.queue').waitFor({state:'visible'});if(await p.locator('nav').getByRole('button',{name:'Monitoramento da Frota'}).count())throw Error('frota ainda aparece no menu')
 if(errors.length)throw Error(errors.join('; '));console.log('PASS: estados, galeria, filtros, sessões, revisão, métricas e navegação')
 await b.close()
})().catch(e=>{console.error(e);process.exit(1)})

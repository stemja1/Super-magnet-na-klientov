const {chromium}=require('playwright-core');
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true,args:['--mute-audio']});
 try{
 const page=await browser.newPage({viewport:{width:1280,height:940}});
 page.setDefaultTimeout(20000);
 const errors=[]; page.on("pageerror", e=>errors.push(e.message));
 await page.goto('http://127.0.0.1:1420');
 const click=t=>page.getByText(t,{exact:true}).first().click();
 await click('Prvý účet');
 await page.getByPlaceholder("Používateľské meno").fill("demo6");
 await page.getByPlaceholder("Heslo").fill(require('crypto').randomUUID());
 await click('Registrovať');
 const assert=require('node:assert/strict');
 await page.getByText('Zatiaľ nemáte žiadne kontakty.').waitFor();
 const token=await page.evaluate(()=>localStorage.getItem('smk_token'));
 const api='http://127.0.0.1:8000/api/';
 const headers={Authorization:'Bearer '+token};
 for(const [company_name,sector] of [['Lipa','IT'],['Dub','Textil']]){
   const res=await page.request.post(api+'leads',{headers,data:{company_name,sector}});
   assert.equal(res.status(),201);
 }
 const nav=name=>page.locator('nav').getByText(name,{exact:true}).click();
 await nav('Kanban');
 const card=page.getByLabel('Fáza pre Lipa');
 await card.selectOption('offer');
 await page.getByText('Lipa · Ponuka').waitFor();
 await page.locator('article').filter({hasText:'Lipa'}).dragTo(page.locator('section[aria-label="Vyhrané"]'));
 await page.getByText('Lipa · Vyhrané').waitFor();
 await page.reload(); await nav('Kanban');
 await card.waitFor(); assert.equal(await card.inputValue(),'won');
 for(let i=3;i<=10;i++) await page.request.post(api+'leads',{headers,data:{company_name:'Demo '+i}});
 await nav('Reporty');
 await page.getByText('100 %',{exact:true}).waitFor();
 await page.getByLabel('Filtrovať kontakty').fill('#1');
 await page.getByText('Rozdelenie podľa fázy · 1').waitFor();
 const download=page.waitForEvent('download');
 await click('Stiahnuť CSV');
 const csv=require('node:fs').readFileSync(await (await download).path(),'utf8');
 assert(csv.includes('Vyhrané;1;100 %'));
 await nav('Postupy');
 await page.getByPlaceholder('Názov postupu').fill('Test vetiev');
 await page.getByLabel('Typ kroku').first().selectOption('condition');
 await page.getByLabel('Pole',{exact:true}).selectOption('sector');
 await page.getByLabel('Porovnanie').selectOption('==');
 await page.getByPlaceholder('Hodnota').fill('IT');
 for(const [name,note] of [['Áno','Zhoda'],['Nie','Iné']]){
  const branch=page.getByRole('group',{name,exact:true});
  await branch.getByText('+ Pridať krok').click();
  await branch.getByLabel('Typ kroku').selectOption('log');
  await branch.getByPlaceholder('Poznámka').fill(note);
 }
 await page.getByText('+ Pridať krok').last().click();
 await page.getByLabel('Typ kroku').last().selectOption('wait');
 await page.getByLabel('Posunúť vyššie').last().click();
 assert.equal(await page.getByLabel('Typ kroku').first().inputValue(),'wait');
 await page.getByLabel('Posunúť nižšie').first().click();
 await click('Uložiť postup');
 await click('Upraviť kópiu');
 assert.equal(await page.getByPlaceholder('Poznámka').first().inputValue(),'Zhoda');
 let dialogs=0;
 page.on('dialog',d=>{dialogs++;return d.accept()});
 for(const id of ['12abc','1e2','12.5','-1','9007199254740993']){
  await page.getByPlaceholder('ID kontaktu').fill(id);
  await click('Spustiť'); await click('Naplánovať');
  await page.getByText('Zadajte platné ID kontaktu.').waitFor();
 }
 assert.equal(dialogs,0);
 for(const [id,note] of [['1','Zhoda'],['2','Iné']]){
  await page.getByPlaceholder('ID kontaktu').fill(id);
  await click('Spustiť');
  await page.getByText('Zapísať poznámku · '+note,{exact:false}).waitFor();
 }
 await nav('Kampane');
 await page.getByPlaceholder('Názov',{exact:true}).fill('Test');
 await page.getByPlaceholder(/Predmet .*contact_name/).fill('Test');
 await page.getByPlaceholder(/Text e-mailu/).fill('Test');
 await click('Vytvoriť');
 const ids=page.getByPlaceholder('ID kontaktov oddelené čiarkou');
 await ids.fill('1,2abc'); await click('Zapísať');
 await page.getByText('Zadajte platné ID kontaktov oddelené čiarkou.').waitFor();
 await ids.fill('1,2'); await click('Zapísať');
 await page.getByText('Zaradené kontakty · 2').waitFor();
 for(const width of [320,390,820,1280]){
  await page.setViewportSize({width,height:850});
  if(width===320) assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth),0);
  for(const name of ['Kanban','Reporty','Kontakty','Kampane','Pošta','Prepisy','AI asistent','Postupy']){
   await nav(name); await page.waitForTimeout(140);
   const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth);
   assert.equal(overflow,0,name);
  }
 }
 assert.deepEqual(errors,[]);
 console.log('PASS Kanban, CSV, filters, branches, reorder, copy, navigation');
 }finally{await browser.close()}
})().catch(e=>{console.error(e.message);process.exit(1)});

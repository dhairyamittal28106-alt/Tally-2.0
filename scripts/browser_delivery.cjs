const { chromium } = require("playwright-core");
(async () => {
 const browser = await chromium.launch({executablePath:process.env.AUDIT_BROWSER, headless:true});
 try {
 const page = await browser.newPage();
 const url = "http://127.0.0.1:8000";
 await page.goto(url);
 await page.getByRole("button",{name:"Create a workspace"}).click();
 await page.getByPlaceholder("Your business name").fill("Browser demo company");
 await page.getByPlaceholder("Full name").fill("Demo Owner");
 await page.getByPlaceholder("you@company.com").fill(crypto.randomUUID()+"@example.test");
 await page.getByLabel("Password",{exact:true}).fill(crypto.randomUUID());
 await page.getByRole("checkbox").check();
 await page.getByRole("button",{name:"Create workspace",exact:true}).click();
 await page.getByRole("button",{name:/Ask Audit/}).first().waitFor();
 const accounts=await (await page.request.get(url+"/api/accounts")).json();
 const supplier=accounts.find(a=>a.category==="supplier");
 const day=new Date().toLocaleDateString("en-CA");
 const response=await page.request.post(url+"/api/purchase-orders",{data:{supplier_id:supplier.id,order_date:day,expected_date:day,request_key:crypto.randomUUID(),items:[{description:"Browser demo delivery",quantity:"2",rate:"5"}]}});
 if(!response.ok())throw Error(await response.text());
 const order=await response.json();
 await page.getByRole("button",{name:/Ask Audit/}).first().click();
 await page.getByLabel("Message Audit").fill("Receive 1 on "+order.number+" line 1 due "+day);
 await page.getByLabel("Send message").click();
 const confirmed=page.waitForResponse(r=>r.url().endsWith("/confirm"));
 await page.getByRole("button",{name:"Post bill & receive delivery"}).last().click();
 const result=await confirmed; if(!result.ok())throw Error(await result.text());
 await page.getByText("Posted to your books",{exact:true}).last().waitFor();
 const orders=await (await page.request.get(url+"/api/purchase-orders")).json();
 const saved=orders.find(x=>x.id===order.id);
 if(saved.status!=="partially_billed" || Number(saved.billed_total)!==5)throw Error("Database state differs from displayed approval");
 console.log("Browser onboarding, chat draft review and bill approval passed",order.number);
 } finally {await browser.close();}
})().catch(e=>{console.error(e.message);process.exitCode=1;});

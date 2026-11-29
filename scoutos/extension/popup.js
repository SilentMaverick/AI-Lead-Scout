const statusEl=document.getElementById("status");
document.getElementById("capture").addEventListener("click",async()=>{
 statusEl.textContent="Reading the active page…";
 try{
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  if(!tab?.id||!/^https?:/.test(tab.url||""))throw new Error("Open an HTTP/HTTPS company page first.");
  const [page]=await chrome.scripting.executeScript({target:{tabId:tab.id},func:()=>({url:location.href,title:document.title,text:(document.body?.innerText||"").slice(0,12000)})});
  if(!page?.result)throw new Error("Could not read this page.");
  statusEl.textContent="Sending page to ScoutOS…";
  const response=await fetch("http://127.0.0.1:8000/api/capture",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(page.result)});
  const data=await response.json();if(!response.ok)throw new Error(data.detail||"Capture failed.");
  statusEl.textContent="Saved "+data.company+" as lead #"+data.id+".";
 }catch(error){statusEl.textContent=error.message+" Ensure ScoutOS is running at http://127.0.0.1:8000."}
});
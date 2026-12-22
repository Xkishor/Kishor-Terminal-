import asyncio, hmac, re
from aiohttp import web

PAGE = r"""<!doctype html><html lang="bn"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#000000"><link rel="manifest" href="/manifest.json">
<title>Kishor Terminal</title><style>
*{box-sizing:border-box}html,body{height:100%;margin:0;background:#000;color:#eee;font:14px monospace}
body{display:flex;flex-direction:column;height:100dvh}
#out{flex:1;overflow:auto;padding:8px;white-space:pre-wrap;word-break:break-all}
form{display:flex;gap:6px;padding:4px 8px}#ps{color:#5f5;white-space:nowrap}
input{flex:1;min-width:0;background:#000;color:#eee;border:0;outline:0;font:inherit}
#keys{display:flex;background:#111}button{flex:1;background:none;color:#eee;border:0;padding:12px 0;font:inherit}
</style></head><body><div id="out">Kishor Terminal
</div><form id="f"><span id="ps">$</span><input id="c" autocapitalize="off" autocomplete="off" autocorrect="off" spellcheck="false" enterkeyhint="send"></form>
<div id="keys"><button data-k="stop">STOP</button><button data-k="up">↑</button><button data-k="down">↓</button><button data-t="/">/</button><button data-t="-">-</button><button data-t="|">|</button><button data-k="clear">CLR</button></div>
<script>
const out=document.getElementById('out'),c=document.getElementById('c'),ps=document.getElementById('ps');
let pw='',hist=[],i=0;
function print(t){out.append(t+'\n');out.scrollTop=out.scrollHeight}
async function api(path,body){
  if(!pw)pw=prompt('পাসওয়ার্ড')||'';
  const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw,...body})});
  if(r.status==401){pw='';throw Error('ভুল পাসওয়ার্ড')}
  if(!r.ok)throw Error('সার্ভার error '+r.status);
  return r.json();
}
document.getElementById('f').onsubmit=async e=>{
  e.preventDefault();const cmd=c.value;c.value='';if(!cmd.trim())return;
  if(cmd=='clear'){out.textContent='';return}
  hist.push(cmd);i=hist.length;print(ps.textContent+' '+cmd);
  try{const d=await api('/api/run',{command:cmd});print(d.output);ps.textContent=d.cwd+' $'}catch(x){print(x.message)}
};
document.getElementById('keys').onclick=async e=>{
  const {k,t}=e.target.dataset;
  if(t)c.value+=t;
  if(k=='clear')out.textContent='';
  if(k=='up'&&i>0)c.value=hist[--i];
  if(k=='down'&&i<hist.length)c.value=hist[++i]||'';
  if(k=='stop')try{await api('/api/stop',{});print('^C')}catch(x){print(x.message)}
  c.focus();
};
</script></body></html>"""


async def start_web(port, password, shell, stop_all, get_cwd):
    async def check(request):
        data = await request.json()
        given = str(data.get("password", ""))
        if len(password) < 8 or not hmac.compare_digest(given.encode(), password.encode()):
            await asyncio.sleep(2)
            raise web.HTTPUnauthorized()
        return data

    async def run(request):
        data = await check(request)
        output = await shell(str(data.get("command", "")))
        output = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", output)
        return web.json_response({"output": output, "cwd": str(get_cwd())})

    async def stop(request):
        await check(request)
        stop_all()
        return web.json_response({})

    async def page(request):
        return web.Response(text=PAGE, content_type="text/html")

    async def manifest(request):
        return web.json_response({"name": "Kishor Terminal", "short_name": "Terminal", "start_url": "/",
                                  "display": "standalone", "background_color": "#000000"})

    async def health(request):
        return web.Response(text="ok")

    app = web.Application()
    app.add_routes([web.get("/", page), web.get("/health", health), web.get("/manifest.json", manifest),
                    web.post("/api/run", run), web.post("/api/stop", stop)])
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", port).start()
    return runner

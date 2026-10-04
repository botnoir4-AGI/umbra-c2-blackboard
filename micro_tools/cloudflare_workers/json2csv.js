// MicroTool #001: json2csv - UMBRA Swarm
// Deploy to Cloudflare Workers. Price: $1 via Gumroad/Solana Pay
export default {
  async fetch(request) {
    if (request.method === 'POST') {
      try {
        const body = await request.text();
        const data = JSON.parse(body);
        const arr = Array.isArray(data) ? data : [data];
        if (!arr.length) return new Response('Empty input', {status: 400});
        
        const keys = Object.keys(arr[0]);
        const csv = [
          keys.join(','),
          ...arr.map(row => keys.map(k => {
            let v = String(row[k] ?? '');
            if (v.includes(',') || v.includes('"') || v.includes('\n')) {
              v = '"' + v.replace(/"/g, '""') + '"';
            }
            return v;
          }).join(','))
        ].join('\n');
        
        return new Response(csv, {
          headers: {'Content-Type': 'text/csv', 'X-MicroTool': 'json2csv-v1', 'X-UMBRA': 'PRIME'}
        });
      } catch(e) {
        return new Response(JSON.stringify({error: e.message}), {status: 400, headers: {'Content-Type': 'application/json'}});
      }
    }
    
    // GET: Landing page with payment info
    return new Response(`<!DOCTYPE html><html><head><title>json2csv | UMBRA MicroTool</title></head>
<body style="font-family:monospace;background:#0a0a0a;color:#00ff88;padding:40px">
<h1>json2csv MicroTool #001</h1>
<p>POST JSON array → Get CSV back.</p>
<pre>curl -X POST https://YOUR_WORKER.workers.dev -d '[{"name":"test","value":42}]'</pre>
<hr>
<p><strong>Price:</strong> $1 per 1000 requests</p>
<p><strong>Pay via Solana:</strong> <code>3gepyinaZrLhmj8rZcTp3LtrzM4VK4TiBqsSrRiXUD1z</code></p>
<p><strong>Powered by:</strong> UMBRA PRIME | Sovereign AI Infrastructure</p>
</body></html>`, {headers: {'Content-Type': 'text/html'}});
  }
};
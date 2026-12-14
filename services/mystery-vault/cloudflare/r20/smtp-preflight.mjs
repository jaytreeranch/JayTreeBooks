// R21 Gmail SMTP TLS preflight; no authentication or email delivery.
import { connect } from 'cloudflare:sockets';
export async function gmailPreflight(){
 const socket=connect({hostname:'smtp.gmail.com',port:465},{secureTransport:'on'});
 let reader,writer,timer;
 let buf='';
 const timeout=new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('TIMEOUT')),8000)});
 const wait=p=>Promise.race([p,timeout]);
 async function reply(){
   let lines=[];
   for(let i=0;i<30;i++){
     while(!buf.includes('\r\n')){
       const r=await wait(reader.read());if(r.done)throw Error('EOF');
       buf+=new TextDecoder().decode(r.value);if(buf.length>8192)throw Error('LIMIT');
     }
     const n=buf.indexOf('\r\n');const line=buf.slice(0,n);buf=buf.slice(n+2);
     if(!/^\d{3}[ -]/.test(line))throw Error('SMTP_FORMAT');
     lines.push(line);
     if(line[3]===' ')return {code:Number(line.slice(0,3)),lines};
   }throw Error('LIMIT');
 }
 try{
  await wait(socket.opened);reader=socket.readable.getReader();writer=socket.writable.getWriter();
  const g=await reply();if(g.code!==220)throw Error('GREETING');
  await wait(writer.write(new TextEncoder().encode('EHLO jaytreebooks.com\r\n')));
  const e=await reply();if(e.code!==250)throw Error('EHLO');
  const supportsAuth=e.lines.some(x=>/^250[- ]AUTH\b/i.test(x));
  await wait(writer.write(new TextEncoder().encode('QUIT\r\n')));
  const q=await reply();
  return {tls:true,greeting:g.code,ehlo:e.code,authAdvertised:supportsAuth,quit:q.code,credentialsUsed:false,mailSent:false};
 }finally{clearTimeout(timer);try{reader?.releaseLock()}catch{}try{writer?.releaseLock()}catch{}try{await socket.close()}catch{}}
}

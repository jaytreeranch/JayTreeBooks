import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const tiers=new Map([[10,'ten'],[15,'fifteen'],[20,'twenty'],[25,'twentyfive'],[100,'audiobook']]);
export function validateStock(rows,readJournal){
 const expected=new Set(),seen=new Set();
 for(const percent of tiers.keys())for(let i=1;i<=10;i++)
  expected.add('tier-'+percent+'-'+String(i).padStart(3,'0'));
 if(!Array.isArray(rows)||rows.length!==expected.size)throw Error('COUNT');
 return rows.map(row=>{
  const {id,percent,product,uses,verifiedUnused,localJournalSHA256}=row;
  if(!expected.delete(id)||!tiers.has(percent)||!id.startsWith('tier-'+percent+'-')||
     product!=='GejHn'||uses!==1||verifiedUnused!==true)throw Error('SCOPE');
  const bytes=readJournal(id+'.dpapi');
  const digest=createHash('sha256').update(bytes).digest('hex');
  if(!bytes.length||seen.has(digest)||digest!==localJournalSHA256.toLowerCase())throw Error('JOURNAL');
  seen.add(digest);
  return {id,scope:'live',tier:tiers.get(percent),product,journal_hash:digest};
 });
}
export function freeInventory(rows,readJournal){
 const awards=validateStock(rows,readJournal).filter(item=>item.tier==='audiobook');
 if(awards.length!==10)throw Error('FREE_STOCK');
 return awards;
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const rows=JSON.parse(readFileSync(process.argv[2],'utf8').replace(/^\uFEFF/,''));
 const stock=freeInventory(rows,name=>readFileSync(join(process.argv[3],name)));
 console.log(JSON.stringify({verifiedJournals:rows.length,privateAwardStock:stock.length,tiers:new Set(stock.map(x=>x.tier)).size,imported:0}));
}

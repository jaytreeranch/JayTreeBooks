import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve,join} from 'node:path';
import {createRequire} from 'node:module';
import {createHash} from 'node:crypto';
const [tools,site,dest]=process.argv.slice(2).map(p=>resolve(p));
const require=createRequire(join(tools,'package.json'));
const esbuild=require('esbuild');
if(esbuild.version!=='0.25.12')throw Error('Unpinned bundler');
const manifest={};
function put(path,b){
 const target=join(dest,path);
 mkdirSync(resolve(target,'..'),{recursive:true});
 writeFileSync(target,b);
 manifest[path]=createHash('sha256').update(readFileSync(target)).digest('hex');
}
const output=esbuild.buildSync({entryPoints:['router.mjs'],format:'esm',target:'es2022',platform:'browser',bundle:true,write:false,legalComments:'none'});
const script=output.outputFiles[0].text;
if(/vaultqa|@gmail|BEGIN PRIVATE KEY|\bJTV(?:QA)?[A-F0-9]{16}/i.test(script))throw Error('Private content');
put('worker/index.mjs',script);
const config={MV_ORIGIN:'https://jaytree-mystery-vault.jaytreebooks.workers.dev',MV_KIT_FORM_ID:'10338926',MV_KIT_FORM_NAME:'JayTree Mystery Vault - Subscriber Rewards',MV_KIT_FORM_URL:'https://jaytree-books.kit.com/9053222398',MV_RULES_URL:'https://www.jaytreebooks.com/mystery-vault-rules.html'};
put('worker/public-bindings.json',JSON.stringify(config,null,2));
const schema=JSON.parse(readFileSync('schema.json','utf8'));
put('worker/fresh-database.sql',schema.join(';\n')+';\n');
put('worker/statements.json',JSON.stringify(schema));
for(const f of ['delivery.py','private_adapter.py','runtime_host.py'])put('private/'+f,readFileSync(f));
for(const f of ['pwa.js','cinematic-site-v2.js','mystery-vault-popup.js','mystery-vault-rules.html','mystery-vault.html','privacy.html'])put('website/'+f,readFileSync(join(site,f)));
put('README.txt',[
 'JayTree Mystery Vault | Restricted release candidate | R45',
 'Bind the Workers-scoped Secrets Store secret MV_KIT_API_KEY to the production Worker under the same name. Never include the value in public settings.',
 'This package contains three separate targets. Never publish the ZIP or the private directory.',
 'worker/index.mjs is a bundled ES module. public-bindings.json holds public settings only.',
 'Do not reinitialize an existing D1. Schema is for fresh installs only. The SQL file and statements.json are equivalent. The gate defaults closed.',
 'Missing from this archive by design: VAULT_DB live binding, MV_KIT_API_KEY, R27_ID_KEY, R27_PUBLIC_KEY, R27_WORKER_HASH, R27_WORKER_EXPIRES, actual stock, mail credentials and private key.',
 'private contains Python delivery components for the trusted host only. No autostart or secrets. Requires approved runtime configuration, supervised process and protected durable journal.',
 'Host contract: runtime_host.run(custody, stop, report). The host provides exclusive_lease(), journal path, pinned story and manifest paths, stock_root, load_private_key(), unprotect(bytes), sender, password(), dispatch_token(), transport_ready(). Keep local stock, credentials and journal outside the archive. Tested Python 3.12 requests 2.34.2 and cryptography 50.0.0.',
 'website is a six-file overlay for JayTreeBooks main 9337f194d2bf72e15b39452028bf8efa6c38aa30. Check upstream changes before release.',
 'Do not open public admission until rules, provider bindings, durable dispatch and complete private acceptance are verified. No automatic production actions.',
 'Rollback: disable admission, retain outstanding delivery records and reconcile without repeat sends. Restore previous site files. Leave existing QA and Kit subscriptions intact.'
].join('\n'));
writeFileSync(join(dest,'manifest.json'),JSON.stringify(manifest,null,2));
console.log('Package entries',Object.keys(manifest).length,'Worker bytes',Buffer.byteLength(script));

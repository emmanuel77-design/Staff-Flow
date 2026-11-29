import { build } from 'esbuild';
await build({
  entryPoints:['src/main.tsx'],bundle:true,minify:true,legalComments:'external',
  define:{'process.env.NODE_ENV':'"production"'},
  outfile:'../staffflow/static/app.js'
});

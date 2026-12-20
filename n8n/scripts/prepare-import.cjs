// Prepare DPDP Lens workflows and credentials for `n8n import:*` (run by docker-entrypoint.sh).
//
//   node prepare-import.cjs <workflows-dir> <out-dir>
//
// Writes <out-dir>/workflows/*.json (API base URL and sender address taken from the environment),
// <out-dir>/credentials.json (SMTP + internal token, plain JSON that n8n encrypts on import)
// and <out-dir>/ids.txt (workflow ids to publish). <out-dir> is deleted after import.
'use strict';
const fs = require('fs');
const path = require('path');

const [srcDir, outDir] = process.argv.slice(2);
if (!srcDir || !outDir) {
  console.error('usage: node prepare-import.cjs <workflows-dir> <out-dir>');
  process.exit(2);
}
const env = process.env;
const DEFAULT_API = 'http://api:8080';
const apiUrl = (env.DPDP_API_URL || DEFAULT_API).replace(/\/+$/, '');
const mailFrom = env.MAIL_FROM || 'DPDP Lens <no-reply@dpdplens.local>';
const token = env.INTERNAL_API_TOKEN || '';

if (!token || token.startsWith('change-me')) {
  console.warn('[dpdp-n8n] WARNING: INTERNAL_API_TOKEN is not set to a real value. ' +
    'Set the same random token for the api and n8n services in .env.');
}

fs.mkdirSync(path.join(outDir, 'workflows'), { recursive: true });
const ids = [];
for (const file of fs.readdirSync(srcDir).filter((f) => f.endsWith('.json')).sort()) {
  const wf = JSON.parse(fs.readFileSync(path.join(srcDir, file), 'utf8'));
  for (const node of wf.nodes || []) {
    const p = node.parameters || {};
    if (node.type === 'n8n-nodes-base.httpRequest' && typeof p.url === 'string') {
      p.url = p.url.replace(DEFAULT_API, apiUrl);
    }
    if (node.type === 'n8n-nodes-base.emailSend') {
      p.fromEmail = mailFrom;
    }
  }
  if (wf.id) ids.push(wf.id);
  fs.writeFileSync(path.join(outDir, 'workflows', file), JSON.stringify(wf));
}

const credentials = [
  {
    id: 'dpdpSmtpMailpit1',
    name: 'DPDP Lens SMTP',
    type: 'smtp',
    data: {
      user: env.N8N_SMTP_USER || '',
      password: env.N8N_SMTP_PASSWORD || '',
      host: env.SMTP_HOST || 'mailpit',
      port: Number(env.SMTP_PORT || 1025),
      secure: env.N8N_SMTP_SSL === 'true',
      // Mailpit speaks plain SMTP; set N8N_SMTP_STARTTLS=true for a real mail server.
      disableStartTls: env.N8N_SMTP_STARTTLS !== 'true',
      hostName: '',
    },
  },
  {
    id: 'dpdpInternalTok1',
    name: 'DPDP Lens internal API token',
    type: 'httpHeaderAuth',
    data: { name: 'X-Internal-Token', value: token },
  },
];
fs.writeFileSync(path.join(outDir, 'credentials.json'), JSON.stringify(credentials), { mode: 0o600 });
fs.writeFileSync(path.join(outDir, 'ids.txt'), ids.join('\n') + '\n');
console.log(`[dpdp-n8n] prepared ${ids.length} workflows (API ${apiUrl})`);

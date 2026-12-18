'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

// Render the app's configuration in isolation. Never start the daemon.
function render(options) {
  const script = fs.readFileSync(path.join(__dirname, '../addon/telefon/run.sh'), 'utf8');
  const end = script.indexOf('\n: > /var/log/asterisk/messages.log');
  assert.ok(end > 0);
  const generate = script.slice(0, end).replace(/C=\/etc\/asterisk\nmkdir -p .*/, 'C=.');
  assert.ok(generate.includes('\nC=.\n'));
  const cwd = fs.mkdtempSync(path.join(os.tmpdir(), 'ca-assist-'));
  try {
    fs.writeFileSync(path.join(cwd, 'options.json'), JSON.stringify({
      sip_username: 'one', sip2_provider: 'custom', sip2_username: 'two',
      sip2_registrar: 'two.invalid', fritzbox_host: 'one.invalid',
      secret: 'a'.repeat(24), ...options,
    }));
    execFileSync('bash', ['-c', generate], {cwd, env: {PATH: process.env.PATH, OPTIONS: 'options.json'}});
    return ['extensions', 'pjsip'].map(file => fs.readFileSync(path.join(cwd, file + '.conf'), 'utf8'));
  } finally {
    fs.rmSync(cwd, {recursive: true, force: true});
  }
}

test('Both trunks keep ringing cards and only the authenticated SIP account enters *44', () => {
  const [normal, accounts] = render({});
  assert.doesNotMatch(normal + accounts, /ca-assist|caassist|AudioSocket/);
  const [plan, sip] = render({assist_enabled: true, assist_password: 'b'.repeat(24)});
  assert.equal(plan.split('[ca-assist]')[0].trim(), normal.trim());
  for (const line of ['from-line1', 'from-line2']) {
    assert.ok(sip.includes('context = ' + line));
    const section = normal.split('[' + line + ']')[1].split('\n\n')[0];
    assert.match(section, /Goto\(from-fritz,/);
  }
  assert.match(normal, /UserEvent\(CAIncoming,[\s\S]*Ringing\(\)[\s\S]*PJSIP_DIAL_CONTACTS\(ca\)/);
  assert.match(sip, /auth = caassist\naors = caassist\ncontext = ca-assist/);
  const route = plan.split('[ca-assist]')[1];
  assert.match(route, /exten => \*44,1,[\s\S]*UserEvent\(CAAssist\)[\s\S]*Answer\(\)[\s\S]*AudioSocket\(\$\{CA_MEDIA\}\)/);
  assert.doesNotMatch(route, /CAIncoming|Dial\(|CALLERID|PJSIP_HEADER/);
});

test('Assist stays locked with missing credentials, exposed AMI or verbose logging', () => {
  for (const override of [{assist_password: ''}, {listen_lan: true}, {debug: true}]) {
    const files = render({assist_enabled: true, assist_password: 'b'.repeat(24), ...override});
    assert.doesNotMatch(files.join(''), /ca-assist|caassist|AudioSocket/);
  }
});

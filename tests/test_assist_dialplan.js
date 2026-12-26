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
  assert.doesNotMatch(normal + accounts, /ca-assist|caassist|CAAssist/);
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
    assert.doesNotMatch(files.join(''), /ca-assist|caassist|CAAssist/);
  }
});

test('The doorman is asked only when switched on and takes only unanswered calls', () => {
  const [plan] = render({});
  const ring = plan.split('[from-fritz]')[1].split('\n\n')[0];
  // Off: straight to the usual ringing, before anything waits
  assert.match(ring, /GotoIf\(\$\["\$\{DB\(ca\/guard\)\}" != "1"\]\?look\)[\s\S]*Wait\(/);
  assert.doesNotMatch(ring, /AudioSocket|Answer\(/);
  const guard = plan.split('[ca-guard]')[1].split('\n\n')[0];
  const [wait, take] = guard.split('exten => take,1,');
  assert.match(wait, /Dial\(\$\{DIALS\},\$\{LEFT\}/);
  assert.doesNotMatch(wait, /AudioSocket|Answer\(/);
  // Refused or no reply: rings on, and only then answer
  assert.match(take, /"\$\{CA_MEDIA\}" = "-"\]\?from-fritz,ring,plain\)[\s\S]*TIMEOUT\(absolute\)=150[\s\S]*Answer\(\)[\s\S]*AudioSocket\(/);
});

test('Automated calls speak first, then read one key only when asked, and always end', () => {
  for (const options of [{}, {assist_enabled: true, assist_password: 'b'.repeat(24)}]) {
    const [plan] = render(options);
    const call = plan.split('[ca-call]')[1].split('\n\n')[0];
    assert.match(call, /^exten => up,1,Set\(TIMEOUT\(absolute\)=300\)/m);
    assert.match(call, /UserEvent\(CACall\)[\s\S]*GotoIf\(\$\[\$\{TRIES\} < 100\]\?wait\)\n same => n,Hangup\(\)/);
    assert.match(call, /n\(ready\),AudioSocket\(\$\{CA_MEDIA\}\)\n same => n,GotoIf\(\$\["\$\{CA_KEYS\}" != "1"\]\?done\)/);
    assert.match(call, /Read\(CA_KEY,,1,,1,\$\{CA_KEY_S\}\)\n same => n,UserEvent\(CACallKey,Key: \$\{CA_KEY\}\)\n same => n\(done\),Hangup\(\)\n?$/);
    // Nothing here dials on or reaches another context
    assert.doesNotMatch(call, /Dial\(|Goto\(|PJSIP_HEADER/);
  }
  const script = fs.readFileSync(path.join(__dirname, '../addon/telefon/run.sh'), 'utf8');
  assert.match(script, /\nwrite = call,system,originate\n/);
});

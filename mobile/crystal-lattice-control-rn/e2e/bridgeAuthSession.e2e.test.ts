/// <reference types="detox" />

import * as detox from 'detox';
import { startBridgeAuthFixture } from '../../../test/fixture/bridge-auth/backend';

const detoxExpect = detox.expect;
let fixture: Awaited<ReturnType<typeof startBridgeAuthFixture>>;

async function settleModal() {
  await new Promise(resolve => setTimeout(resolve, 500));
}

async function showStatus(expected = 'Bridge login complete') {
  await element(by.id('sessions-actions-menu')).tap();
  await waitFor(element(by.text('Bridge login status'))).toBeVisible().withTimeout(15000);
  await settleModal();
  await element(by.text('Bridge login status')).tap();
  await waitFor(element(by.text(expected))).toBeVisible().withTimeout(15000);
  await settleModal();
  if (expected === 'Bridge login complete') {
    await detoxExpect(element(by.text('This Crystal server can register with the authenticated bridge.')))
      .toBeVisible();
  }
  await element(by.id('action-result-close')).tap();
  await waitFor(element(by.id('action-result-card'))).not.toExist().withTimeout(10000);
  await settleModal();
}

describe('saved server bridge login', () => {
  beforeAll(async () => {
    fixture = await startBridgeAuthFixture();
  }, 600000);

  beforeAll(async () => {
    await device.launchApp({
      newInstance: true, delete: true, launchArgs: { detoxEnableSynchronization: '0' },
    });
    await device.disableSynchronization();
  }, 600000);

  afterAll(async () => {
    await fixture?.stop();
  }, 600000);

  it('retains the server account across real expiry, bridge outage and restart', async () => {
    await waitFor(element(by.id('connections-new-connection'))).toBeVisible().withTimeout(30000);
    await element(by.id('connections-new-connection')).tap();
    await waitFor(element(by.id('connection-wizard-modal'))).toBeVisible().withTimeout(15000);
    await settleModal();
    await waitFor(element(by.id('connection-method-manual'))).toBeVisible().withTimeout(15000);
    await element(by.id('connection-method-manual')).tap();
    await waitFor(element(by.id('manual-host-input'))).toBeVisible().withTimeout(15000);
    await element(by.id('manual-host-input')).replaceText('127.0.0.1');
    const port = element(by.id('manual-port-input'));
    await port.tap();
    await port.clearText();
    await port.typeText(String(fixture.record.port));
    await waitFor(port).toHaveText(String(fixture.record.port)).withTimeout(5000);
    await element(by.id('manual-host-input')).tap();
    await element(by.id('manual-host-input')).tapReturnKey();
    await element(by.id('manual-connect-button')).tap();
    await waitFor(element(by.id('connection-wizard-modal'))).not.toExist().withTimeout(30000);
    await settleModal();
    await element(by.id('sessions-tab')).tap();
    await waitFor(element(by.id('sessions-screen-title'))).toBeVisible().withTimeout(15000);
    await showStatus();
    await fixture.command('expire-offline');
    await showStatus();
    await fixture.command('recover');
    await fixture.verifyProxy();
    await fixture.command('expire-provider');
    await showStatus('Bridge login temporarily unavailable');
    await fixture.command('recover-provider');
    await showStatus();
    await fixture.verifyProxy();
    await fixture.command('restart');
    await showStatus();
    await fixture.verifyProxy();
  }, 300000);
});
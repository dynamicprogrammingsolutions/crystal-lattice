/** Hosted checks must never print Playwright call logs containing private input. */
export default class PrivateReporter {
  onTestEnd(_test, result) {
    console.log(`Public waitlist check: ${result.status}`);
  }
  onError() {
    console.error("Public waitlist check failed; private diagnostics are withheld.");
  }
  onEnd(result) {
    console.log(`Public waitlist verification: ${result.status}`);
  }
}
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { load } from "js-yaml";

export type WaitlistContent = {
  consentVersion: string;
  emailLabel: string;
  intro: string;
  noScript: string;
  unavailable: string;
  consent: string;
  privacyLabel: string;
  submit: string;
  pending: string;
  accepted: string;
  invalid_request: string;
  capacity_reached: string;
  service_unavailable: string;
  withdraw: {
    title: string;
    description: string;
    submit: string;
    pending: string;
    accepted: string;
    invalid: string;
    unavailable: string;
    contact: string;
  };
};

export function loadWaitlist(): WaitlistContent {
  return load(readFileSync(join(process.cwd(), "src/content/waitlist.yaml"), "utf8")) as WaitlistContent;
}
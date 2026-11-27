/**
 * Hand-off between screens, in memory only.
 *
 * "My claim" puts its confirmed request here when the user asks for an
 * appeal letter, and "Appeal" reads it, so bill -> claim -> appeal needs no
 * retyping. Nothing is written to storage: a reload forgets it, which is the
 * privacy rule (November plan, 1.2 rule 4: uploads are not stored).
 */
let claimRequest: Record<string, unknown> | null = null;

export function setClaimRequest(req: Record<string, unknown> | null): void {
  claimRequest = req;
}

export function takeClaimRequest(): Record<string, unknown> | null {
  return claimRequest;
}

/**
 * "My policy" puts its last estimate request here, so the pre-authorisation
 * pack can be built on the same policy, schedule and admission without
 * retyping. Same rule: memory only, gone on reload.
 */
export type MyPolicyHandoff = { request: Record<string, unknown>; label: string };

let myPolicy: MyPolicyHandoff | null = null;

export function setMyPolicy(h: MyPolicyHandoff | null): void {
  myPolicy = h;
}

export function getMyPolicy(): MyPolicyHandoff | null {
  return myPolicy;
}

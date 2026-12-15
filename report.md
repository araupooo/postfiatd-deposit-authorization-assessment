# Postfiatd deposit authorization and preauthorization assessment

Pinned upstream: postfiatorg/postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line citations are at this commit, verified in a local checkout of the pinned commit.

Labels: [source-derived] = read directly from pinned source; [modelled] = deterministic harness model of that source, not a live node run; [unsupported] = not established by this pack.

## Source inventory [source-derived]
- `src/xrpld/app/tx/detail/DepositPreauth.cpp#L34-L44` credential preauth fields require `featureCredentials` (checkExtraFeatures).
- `DepositPreauth.cpp#L56-L67` exactly one of Authorize/Unauthorize/AuthorizeCredentials/UnauthorizeCredentials, else `temMALFORMED` (return at L67).
- `DepositPreauth.cpp#L74-L87` zero target `temINVALID_ACCOUNT_ID` (L79); preauthorizing self `temCANNOT_PREAUTH_SELF` (L87).
- `DepositPreauth.cpp#L111-L121` authorize target must exist (`tecNO_TARGET` L116); existing entry `tecDUPLICATE` (L121).
- `DepositPreauth.cpp#L124-L128` unauthorize of a missing entry `tecNO_ENTRY` (L128).
- `DepositPreauth.cpp#L130-L156` credential preauth: missing issuer `tecNO_ISSUER` (L138), duplicate `tecDUPLICATE` (L147), missing unauthorize entry `tecNO_ENTRY` (L156).
- `DepositPreauth.cpp#L170-L178` and `#L221-L229` creating a preauth checks reserve for ownerCount+1; below reserve returns `tecINSUFFICIENT_RESERVE` (L178/L229). Success increments owner count (`adjustOwnerCount(...,1)` L206/L270); removal decrements it (L313). Owner-directory insert failure returns `tecDIR_FULL` (L201/L265).
- `src/xrpld/app/tx/detail/Payment.cpp#L459-L471` deposit-auth requirement is amendment-gated (`featureDepositAuth` L459, `lsfDepositAuth` flag L460-L461); without `featureDepositPreauth` (L463) a ripple payment to a deposit-auth destination returns `tecNO_PERMISSION` (L470-L471).
- `Payment.cpp#L478-L492` ripple payments with both amendments verify preauthorization via `verifyDepositPreauth` (L485); MPT-direct path likewise (L561).
- `Payment.cpp#L672-L705` direct native payment: deposit-auth destination allows self, preauthorized sender, or the un-wedge exception (destination balance and amount both <= base reserve); otherwise `verifyDepositPreauth` at L698.
- `src/libxrpl/ledger/CredentialHelpers.cpp#L361-L390` `verifyDepositPreauth`: expired credentials `tecEXPIRED`; if destination has `lsfDepositAuth` and src != dst and no account preauth entry exists, returns `tecNO_PERMISSION` unless credential preauth authorizes.
- `src/xrpld/app/tx/detail/DeleteAccount.cpp#L252-L258` account deletion to a deposit-auth destination without preauthorization returns `tecNO_PERMISSION` (L258); credential path defers to `verifyDepositPreauth` in doApply (L383).
- `DeleteAccount.cpp#L211-L212` `ltDEPOSIT_PREAUTH` entries are non-obligation deleters, so account deletion cleans up owned preauth entries.

## Harness cases [modelled]
Deterministic model in `harness/deposit.py`, unedited output in `evidence/harness.log`, fresh-clone transcript in `evidence/transcript.txt`. 33 cases:
unauthorized-deposit, open-account-deposit, valid-preauth-create, authorized-deposit, authorized-ripple-deposit, duplicate-preauth, self-preauth, both-fields-malformed, zero-target, no-target, unauthorize-cancel, deposit-after-unauthorize, unauthorize-missing, credential-preauth-create, credential-preauth-duplicate, credential-no-issuer, credential-deposit, credential-expired, credential-unauthorize, amendment-depositauth-off, amendment-preauth-off-ripple, amendment-credentials-off, unwedge-exception, unwedge-boundary-exceeded, insufficient-reserve, dir-full, resource-exhaustion-20-preauth, delete-to-depositauth-blocked, preauth-for-delete, delete-to-depositauth-allowed, delete-cleans-owned-preauth, shrunk-manifest, manifest-tamper (full SHA-256 digests printed).

## Findings
1. **MEDIUM** [modelled] DepositAuth blocks unsolicited deposits but also breaks legitimate senders until preauthorized, and stale preauth entries persist (each holding owner reserve) until explicitly removed. Remediation: periodic preauth review; wallet sender guidance; surface reserve locked per entry.
2. **MEDIUM** [source-derived] Enforcement is amendment-dependent: with `featureDepositAuth` off the flag does not gate payments (Payment.cpp#L459-L461), and with `featureDepositPreauth` off ripple payments to deposit-auth destinations are rejected outright rather than preauth-checked (Payment.cpp#L470-L471). Remediation: clients must check amendment status before relying on either behaviour.
3. **LOW** [source-derived] Self/duplicate/missing-target/malformed preauth are rejected in preflight/preclaim before any state change (DepositPreauth.cpp#L56-L128). Remediation: none; keep.
4. **LOW** [modelled] Unauthorizing immediately blocks further deposits from that sender (deposit-after-unauthorize), and account deletion is likewise gated by destination deposit-auth while cleaning up owned preauth entries. Remediation: warn counterparties before revocation/deletion.
5. **LOW** [modelled] Resource exhaustion is bounded by reserve: every preauth entry raises owner count and required reserve, and creation fails with `tecINSUFFICIENT_RESERVE`/`tecDIR_FULL` at the limits; 20 entries modelled at reserve 50 (modelled units). Remediation: none required; monitor owner-count growth.
6. **INFO** [unsupported] Live-network amendment activation state, real reserve amounts in drops, and behaviour under concurrent ledger load are not measured here; reserve numbers in the harness are modelled units only.

## Claim-to-evidence index
- Field combination: [source-derived] DepositPreauth.cpp#L56-L67; harness case=both-fields-malformed.
- Zero/self target: [source-derived] DepositPreauth.cpp#L74-L87; cases zero-target, self-preauth.
- Duplicate/no-target: [source-derived] DepositPreauth.cpp#L111-L121; cases duplicate-preauth, no-target, valid-preauth-create.
- Unauthorize lifecycle: [source-derived] DepositPreauth.cpp#L124-L128; cases unauthorize-cancel, unauthorize-missing, deposit-after-unauthorize.
- Credential preauth: [source-derived] DepositPreauth.cpp#L34-L44, #L130-L156; CredentialHelpers.cpp#L361-L390; cases credential-preauth-create, credential-preauth-duplicate, credential-no-issuer, credential-deposit, credential-expired, credential-unauthorize, amendment-credentials-off.
- Authorized/unauthorized deposits: [source-derived] Payment.cpp#L459-L492, #L672-L705; cases authorized-deposit, authorized-ripple-deposit, unauthorized-deposit, open-account-deposit, unwedge-exception, unwedge-boundary-exceeded.
- Amendments: [source-derived] Payment.cpp#L459-L471; cases amendment-depositauth-off, amendment-preauth-off-ripple, amendment-credentials-off.
- Account deletion: [source-derived] DeleteAccount.cpp#L211-L212, #L252-L258, #L383; cases delete-to-depositauth-blocked, preauth-for-delete, delete-to-depositauth-allowed, delete-cleans-owned-preauth.
- Resource exhaustion/reserve: [source-derived] DepositPreauth.cpp#L170-L178, #L201-L206, #L313; [modelled] cases insufficient-reserve, dir-full, resource-exhaustion-20-preauth.
- Manifest guards: [modelled] cases shrunk-manifest and manifest-tamper, full digests in evidence/harness.log.
- Live activation/reserve amounts: [unsupported] — see Finding 6.

## Reproduction
`git clone <repo> && cd <repo> && sha256sum -c evidence/SHA256SUMS && bash run_all.sh; echo exit=$?` — see `evidence/transcript.txt`. CI verifies the committed manifest before regeneration. Exit 0, `harness=PASS`.

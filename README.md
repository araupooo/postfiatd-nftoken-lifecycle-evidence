# Postfiatd NFToken mint, offer, accept, burn, and modify evidence pack

NFTokenMint (taxon, transfer fee, URI, issuer/minter, flags, page
allocation, reserve, NFTokenID fields), NFTokenCreateOffer and
NFTokenCancelOffer (sell vs buy validation, amount, destination,
expiration, owner vs issuer, offer reserve and deletion),
NFTokenAcceptOffer (direct, brokered, and buy-offer modes,
royalty and broker-fee arithmetic, balance/trustline/freeze
checks, cleanup, result codes and branch order), and NFTokenBurn
and NFTokenModify (owner/issuer authorization, burnable and
mutable flags, URI modification and amendment gating, page
cleanup and reserve release) at a pinned commit.
Evidence: `evidence/2026-12-23-nftoken-lifecycle/` (REPORT.md,
INDEX.md, harness/model.py, scripts/verify-upstream-pin.sh,
unedited logs, MANIFEST.sha256, local-copy transcript; the genuine
clean-clone check runs in CI, not in that transcript). CI:
harness, upstream pin, manifest, tamper detection, clean clone;
separate tamper-abort expected-failure workflow.

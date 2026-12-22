# Index — 2026-12-23 NFToken mint, offer, accept, burn, and modify

Pinned postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`.
Every claim in REPORT.md maps to a pinned citation or a harness case.
Literal-table cases are self-consistency guards labelled
documented-only; citations are source truth for those values
(`harness/model.py`, output in `logs/harness.json` / `logs/harness.log`).
NFTokenMint.cpp / NFTokenBurn.cpp / NFTokenCreateOffer.cpp /
NFTokenCancelOffer.cpp / NFTokenAcceptOffer.cpp / NFTokenModify.cpp /
NFTokenUtils.cpp / NFTokenUtils.h / Transactor.cpp / Transactor.h =
`src/xrpld/app/tx/detail/<name>`;
TxFlags.h / Protocol.h / nft.h / nftPageMask.h / LedgerFormats.h /
TER.h = `include/xrpl/protocol/<name>`;
transactions.macro = `include/xrpl/protocol/detail/transactions.macro`;
features.macro = `include/xrpl/protocol/detail/features.macro`;
View.cpp = `src/libxrpl/ledger/View.cpp`;
Rate2.cpp / STAmount.cpp = `src/libxrpl/protocol/<name>`.

| Claim | Source / case | Label |
|---|---|---|
| Type values 25-29, 61, delegatable, field tables (S1) | transactions.macro:335-402,801-809 (transcribed literals) | documented-only |
| Type-feature temDISABLED before field checks, all six types (S1) | transactions.macro:337,355,368,384,396,803; Transactor.h:419-435; amendment_gates | verified |
| Mint-offer extra gate featureNFTokenMintOffer (S1) | NFTokenMint.cpp:41-53; amendment_gates | verified |
| Modify extra gate featureNonFungibleTokensV1_1 (S1/S9) | NFTokenModify.cpp:29-32; amendment_gates | verified |
| No checkExtraFeatures override in burn/create/cancel/accept (S1) | NFTokenBurn.cpp, NFTokenCreateOffer.cpp, NFTokenCancelOffer.cpp, NFTokenAcceptOffer.cpp (search); Transactor.h:375-379 | documented-only |
| Supported/VoteBehavior declarations at pin (Limits) | features.macro:48,58,60,68,70,72,80,88,89,92,94,96,139-141 | documented-only |
| Mint/ID flag values, tfSellNFToken, lsfSellNFToken (S1) | TxFlags.h:139-143,230; nft.h:53-57; LedgerFormats.h:180; flag_and_type_constants (literal guard) | documented-only |
| Create-offer and cancel/accept flag masks (S1) | TxFlags.h:60-63,231-238; NFTokenCreateOffer.cpp:29-33; NFTokenCancelOffer.cpp:31-34; NFTokenAcceptOffer.cpp:30-34; Transactor.cpp:87-93; create_cancel_accept_flag_masks | verified |
| Burn/modify flag masks, base mask (S1) | NFTokenBurn.cpp, NFTokenModify.cpp (search); Transactor.cpp:302-306; TxFlags.h:60-63 | documented-only |
| Mint mask trustline/mutable amendment dependence (S1) | NFTokenMint.cpp:55-81; TxFlags.h:216-227; mint_flag_masks | verified |
| Generic inner-flag rejection after mint mask (S1) | Transactor.cpp:234-235 | documented-only |
| Transfer-fee max 50000, non-zero fee needs tfTransferable, order (S2) | NFTokenMint.cpp:84-95; Protocol.h:78-86; mint_preflight_transfer_fee | verified |
| Issuer equal account, URI length 0/256/257 (S2) | NFTokenMint.cpp:97-105; Protocol.h:223; mint_preflight_issuer_uri | verified |
| No taxon range check in mint preflight (S2) | NFTokenMint.cpp:84-131; transactions.macro:340-347 | documented-only |
| Mint-offer fields: amount required, sell-only shared preflight, low-16 flags (S2) | NFTokenMint.cpp:35-39,107-128; NFTokenUtils.h:116-125; mint_offer_fields_preflight | verified |
| Mint preclaim issuer/minter before offer checks (S2) | NFTokenMint.cpp:182-196; mint_preclaim_issuer_minter | verified |
| Mint-offer expiry then composed shared preclaim tecNO_LINE (S2) | NFTokenMint.cpp:198-220; mint_preclaim_offer_expiry_shared (calls shared-preclaim model), expiration_semantics | verified |
| Expiry at-or-after parent close time (S2) | View.cpp:175-181; expiration_semantics | verified |
| NFTokenID layout, ciphered taxon, parse-back (S2) | NFTokenMint.cpp:133-179; nft.h:59-123; nftoken_id_layout | verified |
| Token sequence legacy and remint, overflow (S2) | NFTokenMint.cpp:227-295; token_sequence_legacy_and_remint | verified |
| Mint reserve order: offer-apply check before final check, final only on owner-count increase (S2) | NFTokenMint.cpp:330-363; NFTokenUtils.cpp:1035-1038; mint_apply_reserve_owner_count, mint_offer_reserve_order | verified |
| Page capacity 32, low-96 ordering, split/merge/erase owner deltas incl. empty-page erase+merge -2, equivalent-full failure (S2) | NFTokenUtils.cpp:66-243,279-384,401-557; Protocol.h:66; nftPageMask.h:30-33; page_allocation_split_merge | modelled |
| Page key/link mechanics (S2) | NFTokenUtils.cpp:66-228,321-557 | documented-only |
| Shared offer preflight amount/only-XRP/zero/expiration (S3) | NFTokenUtils.cpp:837-894; create_offer_preflight_amount | verified |
| Shared offer preflight owner/destination rules (S3) | NFTokenUtils.cpp:837-894; create_offer_preflight_owner_dest_expiration | verified |
| Create preclaim expiry then token-found tecNO_ENTRY (S3) | NFTokenCreateOffer.cpp:59-85; create_offer_preclaim_expiry_token | verified |
| Shared preclaim issuer trustline/freeze gate (S3) | NFTokenUtils.cpp:897-931; offer_create_preclaim_trustline_issuer | verified |
| Non-transferable, account frozen, buy unfunded (S3) | NFTokenUtils.cpp:933-971; offer_create_preclaim_transferable_frozen_funds | verified |
| Destination/owner existence, disallow-incoming, composed auth tail (S3) | NFTokenUtils.cpp:973-1020; offer_create_preclaim_dest_owner_disallow_auth | verified |
| Offer apply reserve, directories, fields, owner count (S3) | NFTokenUtils.cpp:1023-1094; offer_create_apply_reserve_fields | verified |
| Cancel preflight count 0/500/501 and duplicates (S3) | NFTokenCancelOffer.cpp:38-52; Protocol.h:72; cancel_offer_preflight | verified |
| Cancel preclaim missing/non-offer/expired/owner/destination/stranger (S3) | NFTokenCancelOffer.cpp:55-94; cancel_offer_preclaim_permissions | verified |
| Cancel apply delete/skip/tefBAD_LEDGER (S3) | NFTokenCancelOffer.cpp:97-113; NFTokenUtils.cpp:681-714; cancel_offer_apply_delete | verified |
| Accept preflight modes and broker-fee presence/sign (S4) | NFTokenAcceptOffer.cpp:37-58; accept_preflight_modes_brokerfee | verified |
| Accept lookup buy-before-sell, zero/missing/expired/negative (S4) | NFTokenAcceptOffer.cpp:63-94; accept_preclaim_offer_lookup | verified |
| Brokered mismatch/loop/payment/destination/broker-fee order (S4) | NFTokenAcceptOffer.cpp:96-182; accept_brokered_mismatch_order | verified |
| Direct buy-side type/own/token/destination/funds/trustline (S4) | NFTokenAcceptOffer.cpp:184-261; accept_direct_buy_offer_checks | verified |
| Direct sell-side type/own/seller/destination/funds/trustline (S4) | NFTokenAcceptOffer.cpp:263-352; accept_direct_sell_offer_checks | verified |
| accountFunds vs accountHolds selection (S4) | NFTokenAcceptOffer.cpp:208-228,286-320 | documented-only |
| Transfer-fee issuer trustline gate last in preclaim (S4) | NFTokenAcceptOffer.cpp:354-391; accept_transferfee_trustline_gate | verified |
| Direct payout royalty, issuer-as-party exemption, zero amount (S5) | NFTokenAcceptOffer.cpp:477-509; accept_direct_payout_arithmetic | verified |
| Brokered payout broker-then-royalty-on-remainder (S5) | NFTokenAcceptOffer.cpp:543-602; accept_brokered_payout_arithmetic | verified |
| Offer deletion before payout/transfer, tecINTERNAL on failure (S5) | NFTokenAcceptOffer.cpp:512-611; NFTokenUtils.cpp:681-714; accept_cleanup_and_transfer_order | verified |
| Payment negative/signum guard (S5) | NFTokenAcceptOffer.cpp:394-420 | documented-only |
| Buyer reserve under fixNFTokenReserve on owner-count increase (S5) | NFTokenAcceptOffer.cpp:422-474; accept_buyer_reserve | verified |
| Royalty exact fraction fee/100000 via transfer_fee_rate model function (S6) | Rate2.cpp:33-61; royalty_rate_rational | verified |
| Sub-unit STAmount rounding, +7 bias, switchover, fee-to-zero note (S6) | STAmount.cpp:1365-1435; Protocol.h:82-85 | documented-only |
| checkTrustlineAuthorized branches incl. low/high auth side selection (S7) | NFTokenUtils.cpp:1097-1150; trustline_authorized_helper | verified |
| checkTrustlineDeepFrozen branches incl. either-side deep freeze (S7) | NFTokenUtils.cpp:1153-1204; trustline_deep_frozen_helper | verified |
| Burn preflight unconditional tesSUCCESS (S8) | NFTokenBurn.cpp:29-33 | documented-only |
| Burn authorization owner/burnable/issuer/minter/missing-issuer (S8) | NFTokenBurn.cpp:36-75; burn_preclaim_authorization | verified |
| Burn too-many-offers tefTOO_BIG before V1_2, 500 passes / 501 fails (S8) | NFTokenBurn.cpp:66-75; NFTokenUtils.cpp:654-679; Protocol.h:75; burn_offer_cleanup_limits | verified |
| Burn cleanup cap 500 sell-first vs delete-all, burned count (S8) | NFTokenBurn.cpp:78-135; burn_offer_cleanup_limits | verified |
| Modify preflight owner-equal and URI bounds, absent removes (S9) | NFTokenModify.cpp:35-47; modify_gates_preflight | verified |
| Modify preclaim token/mutable/issuer/minter order (S9) | NFTokenModify.cpp:50-75; modify_preclaim_authorization | verified |
| Modify apply set/remove URI, tecINTERNAL, no reserve change (S9) | NFTokenModify.cpp:78-87; NFTokenUtils.cpp:245-276; modify_apply_uri | verified |
| Negative-case collection with exact codes (S10) | sections S1-S9 above and their cases | verified |
| Exact result-code values (S11) | TER.h:87-144,166-188,244,281-327; exact_result_codes (literal guard) | documented-only |
| Canonical constants digest, full SHA-256, asserted against hardcoded expected value (integrity guard, not source verification) | harness/model.py EXPECTED_CONSTANTS_SHA256; constants_canonical_sha256_full | documented-only |
| Live amendment state, reserves, account/page/offer state (S12) | no live source consulted | unproven |

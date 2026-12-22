# Postfiatd NFToken mint, offer, accept, burn, and modify evidence

Pinned commit: `0085a1ff885d6a446369cf73a4430f75af22be55`
(postfiatorg/postfiatd). Every line citation below was verified with
`grep -n` / direct reads on a local checkout at that pin
(`git rev-parse HEAD` equal to the pin). Labels: **verified** =
citation plus harness case; **modelled** = branch order or state
transition reproduced in `harness/model.py`; **documented-only** =
cited in source, not modelled; **unproven** = not established by
this pack. Literal-table cases (`flag_and_type_constants`,
`exact_result_codes`) compare transcribed literals against literals:
they are self-consistency guards only, labelled **documented-only**,
with the citations as source truth; they do not verify the values.
The constants digest case is an integrity guard over the transcribed
table, not source verification. Where a case element is an input
assumption (account existence, balances, trustline state, page
contents, amendment booleans, directory-insert success), that is
stated at the claim.

Limits, stated plainly: no live node was run, no transaction was
signed or applied, and no ledger was observed. Live behaviour,
amendment state (featureNonFungibleTokensV1, featureDynamicNFT,
featureNonFungibleTokensV1_1, featureNFTokenMintOffer,
fixRemoveNFTokenAutoTrustLine, fixNFTokenRemint, fixNFTokenReserve,
fixNonFungibleTokensV1_2, fixEnforceNFTokenTrustline,
fixEnforceNFTokenTrustlineV2, featureDisallowIncoming,
featureDeepFreeze, fixNFTokenNegOffer, fixNFTokenDirV1,
fixNFTokenPageLinks), configured reserve/fee settings, and actual
account, page, offer, balance, and trustline state are **unproven**.
At the pin most of these are declared `Supported::yes,
VoteBehavior::DefaultYes` and featureNonFungibleTokensV1,
fixNFTokenNegOffer, and fixNFTokenDirV1 are `Supported::yes,
VoteBehavior::Obsolete` (features.macro:48,58,60,68,70,72,80,88,89,
92,94,96,139-141); what any running network has enabled is
**unproven**. The harness is a synthetic Python-stdlib model over
the cited rules: accounts are synthetic labels, amounts are integer
units of one labelled issue, amendment booleans are inputs. It does
not reproduce signature cryptography, STObject serialization,
directory keylet hashing, accountSend internals, or STAmount
canonicalisation rounding (section 6); exact royalty fractions are
shown before that rounding. Search results stated as "none found"
cover the files named, at the pin, and nothing wider.

File shorthands: NFTokenMint.cpp / NFTokenBurn.cpp /
NFTokenCreateOffer.cpp / NFTokenCancelOffer.cpp /
NFTokenAcceptOffer.cpp / NFTokenModify.cpp / NFTokenUtils.cpp /
NFTokenUtils.h = `src/xrpld/app/tx/detail/<name>`;
Transactor.cpp / Transactor.h = `src/xrpld/app/tx/detail/<name>`;
TxFlags.h = `include/xrpl/protocol/TxFlags.h`;
Protocol.h = `include/xrpl/protocol/Protocol.h`;
nft.h = `include/xrpl/protocol/nft.h`;
nftPageMask.h = `include/xrpl/protocol/nftPageMask.h`;
LedgerFormats.h = `include/xrpl/protocol/LedgerFormats.h`;
TER.h = `include/xrpl/protocol/TER.h`;
transactions.macro = `include/xrpl/protocol/detail/transactions.macro`;
features.macro = `include/xrpl/protocol/detail/features.macro`;
View.cpp = `src/libxrpl/ledger/View.cpp`;
Rate2.cpp = `src/libxrpl/protocol/Rate2.cpp`;
STAmount.cpp = `src/libxrpl/protocol/STAmount.cpp`.

## 1. Types, flags, and amendment gates

- Transaction types and field tables (transactions.macro:335-347
  mint 25, 353-360 burn 26, 366-376 create-offer 27, 382-388
  cancel-offer 28, 394-402 accept-offer 29, 801-809 modify 61):
  mint requires sfNFTokenTaxon, optional sfTransferFee, sfIssuer,
  sfURI, sfAmount, sfDestination, sfExpiration; burn requires
  sfNFTokenID, optional sfOwner; create-offer requires sfNFTokenID
  and sfAmount, optional sfDestination, sfOwner, sfExpiration;
  cancel-offer requires sfNFTokenOffers; accept-offer has optional
  sfNFTokenBuyOffer, sfNFTokenSellOffer, sfNFTokenBrokerFee;
  modify requires sfNFTokenID, optional sfOwner, sfURI. All six
  are Delegation::delegatable. **documented-only** for type values,
  delegation class, and field tables (transcribed literals)
- Type features: mint, burn, create-offer, cancel-offer, and
  accept-offer are gated on featureNonFungibleTokensV1
  (transactions.macro:337,355,368,384,396); modify is gated on
  featureDynamicNFT (transactions.macro:803). The generic preflight
  returns temDISABLED when the type feature is not enabled, then
  temDISABLED when checkExtraFeatures fails, before preflight1,
  the type preflight, and preflight2 (Transactor.h:419-435).
  Amendment-blocked transactions of all six types are therefore
  temDISABLED before any field check. **verified**
  (`amendment_gates` enumerates mint, burn, create-offer,
  cancel-offer, accept-offer, and modify distinctly, feature off
  and on, plus the two extra-feature gates below)
- checkExtraFeatures overrides: mint requires
  featureNFTokenMintOffer when any offer field (sfAmount,
  sfDestination, sfExpiration) is present, and passes without it
  when none is (NFTokenMint.cpp:41-53); modify additionally
  requires featureNonFungibleTokensV1_1 (NFTokenModify.cpp:29-32),
  so modify needs both featureDynamicNFT (type gate) and
  featureNonFungibleTokensV1_1 (extra gate). No override was found
  in NFTokenBurn.cpp, NFTokenCreateOffer.cpp,
  NFTokenCancelOffer.cpp, or NFTokenAcceptOffer.cpp, so the base
  implementation returning true (Transactor.h:375-379) applies
  there. **verified** (`amendment_gates`); the no-override search
  result is **documented-only**
- Mint flags (TxFlags.h:139-143): tfBurnable 0x0001, tfOnlyXRP
  0x0002, tfTrustLine 0x0004, tfTransferable 0x0008, tfMutable
  0x0010; the same low bits are the NFTokenID flag bits
  (nft.h:53-57, flagBurnable/flagOnlyXRP/flagCreateTrustLines/
  flagTransferable/flagMutable). tfSellNFToken is 0x0001
  (TxFlags.h:230) and lsfSellNFToken is 0x0001 on the offer object
  (LedgerFormats.h:180). **documented-only** (citations are source
  truth; `flag_and_type_constants` is a literal self-consistency
  guard)
- Flag masks: create-offer allows tfUniversal plus tfSellNFToken
  (TxFlags.h:231-232, NFTokenCreateOffer.cpp:29-33); cancel-offer
  and accept-offer allow tfUniversal only (TxFlags.h:235,238;
  NFTokenCancelOffer.cpp:31-34, NFTokenAcceptOffer.cpp:30-34);
  burn and modify define no getFlagsMask override (none found in
  NFTokenBurn.cpp / NFTokenModify.cpp), so the base mask
  tfUniversalMask = ~tfUniversal applies (Transactor.cpp:302-306,
  TxFlags.h:60-63). A set mask bit is temINVALID_FLAG in preflight0
  (Transactor.cpp:87-93). **verified** for the create-offer mask
  and the cancel/accept universal-only masks
  (`create_cancel_accept_flag_masks` computes both masks and the
  preflight0 rejection); **documented-only** for burn/modify
  (no-override search result, base mask); mint mask below is
  **verified**
- Mint mask depends on two amendments (NFTokenMint.cpp:55-81,
  TxFlags.h:216-227): tfBurnable, tfOnlyXRP, tfTransferable, and
  tfUniversal are always allowed; tfTrustLine is allowed only
  before fixRemoveNFTokenAutoTrustLine; tfMutable is allowed only
  with featureDynamicNFT. Unknown bits are temINVALID_FLAG. The
  mask itself allows both universal bits; tfInnerBatchTxn is then
  rejected by the generic preflight1 branch when featureBatch is
  not enabled (Transactor.cpp:234-235). **verified**
  (`mint_flag_masks` computes the mask; the generic inner-flag
  branch is **documented-only** here)

## 2. NFTokenMint

- Preflight order (NFTokenMint.cpp:84-131): transfer fee, issuer,
  URI, then mint-offer fields. TransferFee above maxTransferFee
  50000 (Protocol.h:86; tenths of a basis point, 0-50%,
  Protocol.h:78-86) is temBAD_NFTOKEN_TRANSFER_FEE; a non-zero
  TransferFee without tfTransferable is temMALFORMED; fee 50000
  with tfTransferable, fee 0 without it, and an absent fee all
  pass. The fee check fires before issuer and URI checks.
  **verified** (`mint_preflight_transfer_fee`)
- sfIssuer equal to the executing account is temMALFORMED
  (NFTokenMint.cpp:97-99); a different issuer (authorized-minter
  mint) passes preflight. URI present with length 0 or above
  maxTokenURILength 256 (Protocol.h:223) is temMALFORMED; length
  256 and an absent URI pass (NFTokenMint.cpp:101-105). No taxon
  range check exists in mint preflight: sfNFTokenTaxon is required
  by the field table and any uint32 taxon is accepted by the
  checks above (NFTokenMint.cpp:84-131, transactions.macro:
  340-347). **verified** (`mint_preflight_issuer_uri`); the taxon
  absence-of-check is **documented-only**
- Mint-offer fields (NFTokenMint.cpp:107-128): sfDestination or
  sfExpiration without sfAmount is temMALFORMED. With sfAmount,
  the shared offer-create preflight runs as a sell offer with the
  mint transaction's low 16 flag bits as the token flags
  (NFTokenMint.cpp:35-39,117-127; defaults in NFTokenUtils.h:
  116-125), so a tfOnlyXRP mint with a non-native amount is
  temBAD_AMOUNT, a zero native sell ask passes, a zero non-native
  amount is temBAD_AMOUNT, and sfDestination equal to the account
  is temMALFORMED. **verified** (`mint_offer_fields_preflight`)
- Preclaim (NFTokenMint.cpp:182-220): with sfIssuer present, a
  missing issuer account is tecNO_ISSUER and an issuer whose
  sfNFTokenMinter is not the executing account (including no
  minter set) is tecNO_PERMISSION; this fires before the offer
  checks. With sfAmount present, an expired sfExpiration is
  tecEXPIRED (expiry: parent close time at or after expiration,
  View.cpp:175-181), then the shared offer-create preclaim runs
  with issuer defaulting to the account and TransferFee defaulting
  to 0 (NFTokenMint.cpp:198-218). **verified**
  (`mint_preclaim_issuer_minter`, `mint_preclaim_offer_expiry_shared`,
  `expiration_semantics`); the shared preclaim outcome there is
  composed by actually calling the section 3 shared-preclaim model
  (non-native amount, non-zero fee, no issuer trustline gives
  tecNO_LINE, with expiry checked before that call), not an
  injected literal
- NFTokenID layout (NFTokenMint.cpp:133-179, nft.h:59-123):
  32 bytes, big-endian: flags (2), transfer fee (2), issuer
  account ID (20), ciphered taxon (4), token sequence (4). The
  taxon is XOR-ciphered with the token sequence,
  taxon ^ (384160001 * seq + 2459) in uint32 wraparound
  (nft.h:83-105), and getTaxon reverses it by applying the same
  XOR with the serial from bytes 28-31 (nft.h:75-81,107-117).
  getFlags reads bytes 0-1, getTransferFee bytes 2-3, getIssuer
  bytes 4-23 (nft.h:59-73,119-123). The harness packs and parses a
  synthetic ID and recovers flags, fee, issuer, taxon, and serial
  exactly. **verified** (`nftoken_id_layout`)
- Token sequence (NFTokenMint.cpp:227-295): before
  fixNFTokenRemint, the sequence is the issuer's sfMintedNFTokens
  count (default 0), incremented after use, with wraparound to a
  smaller value giving tecMAX_SEQUENCE_REACHED. With
  fixNFTokenRemint, sfFirstNFTokenSequence is set on first mint to
  the issuer account sequence, minus 1 when the issuer itself
  mints with a sequence number (pre-incremented), as-is for a
  ticket or an authorized minter; the token sequence is
  first-sequence plus minted count, and count wraparound to 0 or
  sequence overflow past the offset is tecMAX_SEQUENCE_REACHED.
  **verified** (`token_sequence_legacy_and_remint`)
- Apply (NFTokenMint.cpp:300-363): the token object carries
  sfNFTokenID and sfURI when present, and is inserted into the
  executing account's page directory (not the issuer's, when a
  minter mints); insert failure propagates (tecNO_SUITABLE_
  NFTOKEN_PAGE from NFTokenUtils.cpp:279-319). A mint-offer is
  then created through the shared apply (section 3). Reserve
  order on the mint-offer path: the shared offer apply runs its
  own reserve check first (prior balance below
  accountReserve(ownerCountAtOffer + 1) is
  tecINSUFFICIENT_RESERVE, NFTokenUtils.cpp:1035-1038), and only
  after it succeeds does the final mint reserve check run, and
  only when the owner count increased overall (new page and/or
  sell offer): prior balance below
  accountReserve(ownerCountAfter) is tecINSUFFICIENT_RESERVE, so
  a new page plus offer can pass the offer check and still fail
  the final check for the +2 total. Minting into an existing
  page with no offer performs no reserve check. **verified**
  (`mint_apply_reserve_owner_count`, `mint_offer_reserve_order`
  composes page insert, offer apply, and final check in source
  order); page-insert outcome is an input there, computed in
  `page_allocation_split_merge`
- Page allocation (NFTokenUtils.cpp:66-228,279-319): pages hold at
  most dirMaxTokensPerPage 32 tokens (Protocol.h:66), ordered by
  the low 96 bits of the NFTokenID (nftPageMask.h:30-33,
  compareTokens NFTokenUtils.cpp:230-243). Inserting into a
  non-full page does not change the owner count; creating the
  first/last page or splitting a full page increments it by 1. A
  page full of equivalent tokens (same low 96 bits) cannot split:
  before fixNFTokenDirV1 insertion fails, and with it an incoming
  token belonging on that exact page still fails with
  tecNO_SUITABLE_NFTOKEN_PAGE, while one sorting before or after
  splits lopsidedly. Removal merges adjacent pages when the
  combined size fits in 32 (owner count -1 per merge) and erases
  an emptied page (owner count -1), with fixNFTokenPageLinks
  moving the previous page's contents into an emptied last page
  instead (also -1); after an emptied middle page is erased, the
  code then merges its previous and next pages if they fit in 32,
  for -2 total — the source comment says that merge should never
  happen when tokens are removed one at a time, but the code path
  exists (NFTokenUtils.cpp:321-384,401-557). **modelled**
  (`page_allocation_split_merge` reproduces owner-count deltas and
  the equivalent-full failure; page key/link mechanics are
  **documented-only**)

## 3. NFTokenCreateOffer and NFTokenCancelOffer

- Shared offer-create preflight (NFTokenUtils.cpp:837-894), in
  order: negative amount with fixNFTokenNegOffer is temBAD_AMOUNT
  (without the fix it passes this check); non-native amount on a
  tfOnlyXRP token is temBAD_AMOUNT; zero non-native amount is
  temBAD_AMOUNT; zero amount on a buy offer is temBAD_AMOUNT while
  a zero native sell ask passes; expiration 0 is
  temBAD_EXPIRATION; sfOwner present on a sell offer or absent on
  a buy offer is temMALFORMED; sfOwner equal to the account is
  temMALFORMED; sfDestination on a buy offer before
  fixNFTokenNegOffer is temMALFORMED (after it, a buy destination
  naming a broker is allowed); sfDestination equal to the account
  is temMALFORMED. Create-offer passes the token flags read from
  the NFTokenID itself (NFTokenCreateOffer.cpp:36-56).
  **verified** (`create_offer_preflight_amount`,
  `create_offer_preflight_owner_dest_expiration`)
- Create-offer preclaim (NFTokenCreateOffer.cpp:59-85): expired
  sfExpiration is tecEXPIRED first; then the token must be found
  in the seller's pages for a sell offer (executing account) or
  the sfOwner's pages for a buy offer, else tecNO_ENTRY — an offer
  for a nonexistent or not-owned token is tecNO_ENTRY, for both
  directions. Then the shared preclaim runs with issuer, flags,
  and transfer fee read from the NFTokenID. **verified**
  (`create_offer_preclaim_expiry_token`)
- Shared offer-create preclaim (NFTokenUtils.cpp:897-1020), in
  order: (a) when the token lacks tfTrustLine, the amount is
  non-native, and the transfer fee is non-zero, a missing token
  issuer account is tecNO_ISSUER, a missing issuer trustline for
  the amount issue is tecNO_LINE (with featureNFTokenMintOffer
  the issuer needs no line for its own currency; without it the
  line must exist regardless), and a frozen issuer line is
  tecFROZEN; (b) a non-transferable token offered by an account
  that is neither issuer nor the issuer's authorized minter is
  tefNFTOKEN_IS_NOT_TRANSFERABLE; (c) the executing account frozen
  for the amount issue is tecFROZEN; (d) a buy offer whose funds
  signum is zero or negative (frozen funds count as zero) is
  tecUNFUNDED_OFFER, with no equivalent funds check for sell
  offers and no reservation of buy funds; (e) sfDestination must
  exist (tecNO_DST) and, with featureDisallowIncoming, must not
  have disallowed incoming NFToken offers (tecNO_PERMISSION);
  (f) the buy-offer sfOwner, with featureDisallowIncoming, must
  exist (tecNO_TARGET) and not have disallowed incoming offers;
  (g) with fixEnforceNFTokenTrustlineV2 and a non-native amount,
  the executing account must be authorized for the issue
  (section 7 helper). **verified**
  (`offer_create_preclaim_trustline_issuer`,
  `offer_create_preclaim_transferable_frozen_funds`,
  `offer_create_preclaim_dest_owner_disallow_auth`); balance and
  freeze states are inputs, and the (g) authorization outcome is
  composed by calling the section 7 helper model, not injected
- Offer-create apply (NFTokenUtils.cpp:1023-1094): prior balance
  below accountReserve(ownerCount + 1) is
  tecINSUFFICIENT_RESERVE, checked before any directory insert;
  the offer is inserted into the owner's owner directory and the
  token's sell or buy directory (directory failure is
  tecDIR_FULL), carries sfOwner, sfNFTokenID, sfAmount, flags
  (lsfSellNFToken for sell, 0 for buy), node fields, and
  sfExpiration / sfDestination only when present; owner count
  increments by 1. **verified**
  (`offer_create_apply_reserve_fields`); directory-insert success
  is an input
- Cancel-offer preflight (NFTokenCancelOffer.cpp:38-52): an empty
  sfNFTokenOffers list or more than maxTokenOfferCancelCount 500
  (Protocol.h:72) is temMALFORMED, as is any duplicate offer ID;
  exactly 500 distinct IDs pass. **verified**
  (`cancel_offer_preflight`)
- Cancel-offer preclaim (NFTokenCancelOffer.cpp:55-94): a listed
  ID not in the ledger is skipped (assumed already consumed); an
  ID naming a non-NFTokenOffer object is tecNO_PERMISSION; anyone
  may cancel an expired offer; the offer owner and the offer
  sfDestination may always cancel; anyone else is
  tecNO_PERMISSION. The first offending ID decides. **verified**
  (`cancel_offer_preclaim_permissions`)
- Cancel-offer apply (NFTokenCancelOffer.cpp:97-113) deletes each
  existing listed offer (owner count -1 each, via
  deleteTokenOffer NFTokenUtils.cpp:681-714, which also removes
  both directory entries), skips missing IDs with tesSUCCESS, and
  a delete failure is tefBAD_LEDGER. **verified**
  (`cancel_offer_apply_delete`); delete success is an input

## 4. NFTokenAcceptOffer: modes and preclaim order

- Preflight (NFTokenAcceptOffer.cpp:37-58): neither buy nor sell
  offer specified is temMALFORMED (direct mode is exactly one,
  brokered mode is both); sfNFTokenBrokerFee present in direct
  mode is temMALFORMED; broker fee zero or negative in brokered
  mode is temMALFORMED; a positive broker fee in brokered mode
  passes preflight. **verified** (`accept_preflight_modes_brokerfee`)
- Offer lookup (NFTokenAcceptOffer.cpp:63-94): the buy offer is
  checked before the sell offer. A zero ID or a missing offer
  object is tecOBJECT_NOT_FOUND; an expired offer is tecEXPIRED;
  a negative offer amount with fixNFTokenNegOffer is temBAD_OFFER
  (checked after expiry). **verified**
  (`accept_preclaim_offer_lookup`)
- Brokered block (NFTokenAcceptOffer.cpp:96-182), in order:
  different NFTokenIDs is tecNFTOKEN_BUY_SELL_MISMATCH; different
  amount issues is tecNFTOKEN_BUY_SELL_MISMATCH; same buy and sell
  owner with fixNonFungibleTokensV1_2 is
  tecCANT_ACCEPT_OWN_NFTOKEN_OFFER (a broker may not sell the
  token to its current owner); sell amount above buy amount is
  tecINSUFFICIENT_PAYMENT; a buy- or sell-offer sfDestination
  must, with fixNonFungibleTokensV1_2, be the submitting account
  (else tecNO_PERMISSION), and before it could be the counterparty
  owner or the submitter (else tecNFTOKEN_BUY_SELL_MISMATCH);
  broker fee in a different issue is
  tecNFTOKEN_BUY_SELL_MISMATCH, broker fee at or above the buy
  amount is tecINSUFFICIENT_PAYMENT, and a sell amount above
  buy amount minus broker fee is tecINSUFFICIENT_PAYMENT, so the
  seller's ask must survive the broker cut before royalty; a
  non-native broker fee with fixEnforceNFTokenTrustlineV2 also
  requires the broker to be authorized and not deep-frozen for
  the issue (section 7 helpers, composed by calling the helper
  models; a native broker fee skips that tail). **verified**
  (`accept_brokered_mismatch_order`)
- Buy-offer side (NFTokenAcceptOffer.cpp:184-261): a sell-flagged
  offer in the buy slot is tecNFTOKEN_OFFER_TYPE_MISMATCH;
  accepting one's own buy offer is
  tecCANT_ACCEPT_OWN_NFTOKEN_OFFER; in direct mode the acceptor
  must own the token (tecNO_PERMISSION) and must be the offer
  sfDestination when present (tecNO_PERMISSION, wrong-destination
  accept); the buy-offer owner must hold the full amount with
  frozen funds counting as zero, else tecINSUFFICIENT_FUNDS
  (accountFunds with fixNonFungibleTokensV1_2, which lets an IOU
  issuer pay in its own currency, accountHolds before it); with
  fixEnforceNFTokenTrustlineV2 and a non-native amount the buyer
  must be authorized, and in direct mode the acceptor must also
  be authorized and not deep-frozen. In brokered mode the token-
  ownership and destination checks on this side are skipped.
  **verified** (`accept_direct_buy_offer_checks`); funds are an
  input and the authorization/deep-frozen outcomes are composed
  from the section 7 helper models (buyer authorization is also
  checked in brokered mode, acceptor authorization/deep-frozen
  only in direct mode), the accountFunds/accountHolds selection
  is **documented-only**
- Sell-offer side (NFTokenAcceptOffer.cpp:263-352): a
  non-sell-flagged offer in the sell slot is
  tecNFTOKEN_OFFER_TYPE_MISMATCH; accepting one's own sell offer
  is tecCANT_ACCEPT_OWN_NFTOKEN_OFFER; the seller must own the
  token (tecNO_PERMISSION); in direct mode the acceptor must be
  the sfDestination when present (tecNO_PERMISSION); funds: before
  fixNonFungibleTokensV1_2 the submitter's holdings are checked
  even in brokered mode, with it only a direct buyer is checked
  (accountFunds, frozen as zero) and the broker is not, else
  tecINSUFFICIENT_FUNDS; for a non-native amount the seller must
  not be deep-frozen, and with fixEnforceNFTokenTrustlineV2 the
  seller (and, in direct mode, the buyer) must be authorized;
  the seller deep-frozen check runs for any non-native amount
  without needing fixEnforceNFTokenTrustlineV2 (the helper itself
  is featureDeepFreeze-gated). **verified**
  (`accept_direct_sell_offer_checks`); funds are an input and
  the authorization/deep-frozen outcomes are composed from the
  section 7 helper models
- Transfer-fee trustline gate (NFTokenAcceptOffer.cpp:354-391),
  last in preclaim, using the buy offer when present else the
  sell offer: when the token transfer fee is non-zero and the
  amount is non-native, with fixEnforceNFTokenTrustline, no
  tfTrustLine flag on the token, the token issuer different from
  the amount issuer, and no issuer trustline, the result is
  tecNO_LINE; with fixEnforceNFTokenTrustlineV2 the issuer must
  also be authorized and not deep-frozen for the issue
  (composed from the section 7 helper models). Native amounts
  and zero-fee tokens skip the gate. **verified**
  (`accept_transferfee_trustline_gate`)

## 5. NFTokenAcceptOffer: payout, cleanup, reserve

- Direct payout (NFTokenAcceptOffer.cpp:477-509): seller and
  buyer are derived from the offer direction (sell offer: owner
  sells to submitter; buy offer: submitter sells to owner). A
  zero amount pays nothing. Otherwise the issuer royalty is
  amount * transferFee / 100000 (section 6), paid buyer-to-issuer
  only when the cut is non-zero and neither seller nor buyer is
  the issuer; the remainder is paid buyer-to-seller. At fee 10000
  (10%) on 1,000,000 units the cut is 100,000 and the seller
  receives 900,000; at the maximum fee 50000 the cut is half.
  **verified** (`accept_direct_payout_arithmetic`)
- Brokered payout (NFTokenAcceptOffer.cpp:543-602): the amount is
  the buy offer amount. Order is broker fee first (buyer to
  submitter), royalty computed on the remainder after the broker
  cut, then the rest to the seller; the royalty is not paid and
  not subtracted when seller or buyer is the issuer. Buy
  1,000,000, broker fee 50,000, fee 10000 gives broker 50,000,
  royalty 95,000, seller 855,000; a broker fee of 900,000 leaves
  royalty 10,000 and seller 90,000 (a fee at or above the buy
  amount never reaches payout: section 4 rejects it with
  tecINSUFFICIENT_PAYMENT, so no such payout case is modelled).
  Computing royalty before the
  broker cut would overpay relative to the seller's ask, which
  the source comment calls out (NFTokenAcceptOffer.cpp:553-564).
  **verified** (`accept_brokered_payout_arithmetic`)
- Cleanup order (NFTokenAcceptOffer.cpp:512-611): both offers are
  deleted (buy first, then sell; delete failure is tecINTERNAL)
  before any payment or token transfer, releasing each offer
  owner's reserve unit (deleteTokenOffer, NFTokenUtils.cpp:
  681-714). Direct mode then runs the direct payout; brokered
  mode the brokered payout; the token transfer is last in both.
  **verified** (`accept_cleanup_and_transfer_order`); delete
  success is an input
- Payment guard (NFTokenAcceptOffer.cpp:394-420): a negative
  payment amount is tecINTERNAL; with fixNonFungibleTokensV1_2 a
  payment leaving either side with a negative accountFunds signum
  is tecINSUFFICIENT_FUNDS. **documented-only** (accountSend and
  accountFunds internals are not modelled)
- Buyer reserve (NFTokenAcceptOffer.cpp:422-474): the token is
  removed from the seller's page and inserted into the buyer's;
  with fixNFTokenReserve, when the buyer's owner count increased
  (new page) and the buyer's post-price balance is below
  accountReserve(ownerCountAfter), the result is
  tecINSUFFICIENT_RESERVE; without the fix, or with no owner-count
  increase, no reserve check runs. **verified**
  (`accept_buyer_reserve`); page insert outcome is an input from
  `page_allocation_split_merge`

## 6. Royalty rate and rounding

- transferFeeAsRate maps fee f to Rate{f * 10000}
  (Rate2.cpp:43-48), and multiply(amount, rate) treats the rate as
  an amount with exponent -9 (Rate2.cpp:33-61), so the exact
  royalty fraction is f / 100000 of the amount: fee 10000 is 1/10,
  fee 50000 is 1/2, fee 1 is 1/100000. **verified**
  (`royalty_rate_rational` computes both steps through the model
  function `transfer_fee_rate`: rate value f * 10000, exact
  fraction rate / 10^9)
- The harness payout cases use amounts where the royalty is an
  exact integer number of units, so no rounding arises there.
  Sub-unit royalties pass through STAmount multiply and
  canonicalisation (STAmount.cpp:1365-1435, including a +7
  mantissa bias in the legacy path, and a Number-based path when
  the STNumber switchover is set, STAmount.cpp:1397-1401), and
  the Protocol.h comment notes an extremely low fee can calculate
  to 0 (Protocol.h:82-85). The exact sub-unit rounding outcome is
  **documented-only** in this pack: the harness shows the exact
  pre-canonicalisation fraction (for example 3 units at fee 1000
  is exactly 3/100 of a unit) and does not claim the canonicalised
  STAmount result. Live switchover state is **unproven**.

## 7. Trustline helpers

- checkTrustlineAuthorized (NFTokenUtils.cpp:1097-1150): with
  fixEnforceNFTokenTrustlineV2 off it always passes; a missing
  issue-issuer account is tecNO_ISSUER; the issuer itself always
  passes; when the issuer requires authorization, a missing
  trustline is tecNO_LINE and an unauthorized line is tecNO_AUTH
  (auth side selected by account ordering: id above the issuer
  reads the low-auth flag, otherwise the high-auth flag,
  NFTokenUtils.cpp:1139-1143); without require-auth it passes.
  **verified** (`trustline_authorized_helper`, including both
  side-selection directions)
- checkTrustlineDeepFrozen (NFTokenUtils.cpp:1153-1204): with
  featureDeepFreeze off it always passes; a missing issue-issuer
  account is tecNO_ISSUER; the issuer itself passes; no trustline
  passes; a line deep-frozen on either side (low or high) is
  tecFROZEN. **verified** (`trustline_deep_frozen_helper`,
  including each side alone)

## 8. NFTokenBurn

- Burn preflight is unconditionally tesSUCCESS
  (NFTokenBurn.cpp:29-33); all authorization is in preclaim.
  **documented-only**
- Preclaim (NFTokenBurn.cpp:36-75): the token must be found in
  the sfOwner's pages (default the executing account), else
  tecNO_ENTRY, checked first. The owner can always burn, burnable
  or not. A non-owner can burn only a tfBurnable token
  (else tecNO_PERMISSION — including the issuer burning a
  non-burnable token it does not own), and must be the issuer or
  the issuer's authorized minter (else tecNO_PERMISSION); if the
  issuer account does not exist, the minter check is skipped in
  the source and a burnable token passes. Before
  fixNonFungibleTokensV1_2, a token with more than
  maxDeletableTokenOfferEntries 500 total offers is tefTOO_BIG
  (notTooManyOffers counts buy offers first, then sell offers,
  checking the running total, NFTokenUtils.cpp:654-679; exactly
  500 total passes and 501 is tefTOO_BIG, modelled at the
  boundary). **verified**
  (`burn_preclaim_authorization`, `burn_offer_cleanup_limits`)
- Apply (NFTokenBurn.cpp:78-135): the token is removed from the
  owner's page directory (page merge/erase and owner-count
  release per section 2), the issuer's sfBurnedNFTokens increments
  when the issuer account exists, and offers are cleaned up: with
  fixNonFungibleTokensV1_2 at most 500 offers total are deleted,
  sell offers first, then buy offers with the remaining budget,
  leaving any excess offers in place; before it, all sell and buy
  offers are deleted. Deleted offers release their owners' reserve
  units (deleteTokenOffer). **verified**
  (`burn_offer_cleanup_limits`); page-removal deltas are modelled
  in `page_allocation_split_merge`

## 9. NFTokenModify

- Gates: type feature featureDynamicNFT plus extra feature
  featureNonFungibleTokensV1_1 (section 1); either off is
  temDISABLED before preflight. The mutable flag itself can only
  be minted with featureDynamicNFT enabled (section 1 mint mask).
  **verified** (`amendment_gates`, `mint_flag_masks`)
- Preflight (NFTokenModify.cpp:35-47): sfOwner equal to the
  executing account is temMALFORMED; sfURI present with length 0
  or above 256 is temMALFORMED; an absent sfURI passes and means
  remove the URI. **verified** (`modify_gates_preflight`)
- Preclaim (NFTokenModify.cpp:50-75), in order: token not found
  in the sfOwner's pages (default executing account) is
  tecNO_ENTRY; a token without tfMutable is tecNO_PERMISSION,
  checked before issuer authorization, so even the issuer cannot
  modify a non-mutable token; a non-issuer submitter must be the
  issuer's authorized minter (tecNO_PERMISSION), with a missing
  issuer account giving tecINTERNAL. The token owner as such has
  no modify right: only issuer or authorized minter.
  **verified** (`modify_preclaim_authorization`)
- Apply (NFTokenModify.cpp:78-87, NFTokenUtils.cpp:245-276): the
  URI is set to sfURI when present and removed when absent
  (removing an absent URI is a no-op success); a missing page or
  token at apply is tecINTERNAL. Owner count and reserve do not
  change. **verified** (`modify_apply_uri`)

## 10. Negative cases, collected

Each is covered above with its exact code: transfer fee above
50000 (temBAD_NFTOKEN_TRANSFER_FEE, S2); non-zero fee without
tfTransferable (temMALFORMED, S2); invalid URI length 0 or 257 on
mint and modify (temMALFORMED, S2/S9); issuer equal to account on
mint (temMALFORMED, S2); offer for a nonexistent or not-owned
token (tecNO_ENTRY, S3); expired offer creation (tecEXPIRED, S3)
and expired offer acceptance (tecEXPIRED, S4); wrong-destination
accept, direct (tecNO_PERMISSION, S4) and brokered
(tecNO_PERMISSION under fixNonFungibleTokensV1_2, S4); broker fee
at or above the buy amount, or leaving the seller below ask
(tecINSUFFICIENT_PAYMENT, S4), and broker fee in direct mode or
non-positive (temMALFORMED, S4); burn of a non-burnable token by a
non-owner, including the issuer (tecNO_PERMISSION, S8); modify by
a non-issuer non-minter, and modify of a non-mutable token
(tecNO_PERMISSION, S9); insufficient reserve on mint page/offer
creation, offer creation, and buyer page creation
(tecINSUFFICIENT_RESERVE, S2/S3/S5); amendment-blocked paths for
all six types plus mint-offer and modify extra gates
(temDISABLED, S1). **verified** via the cases cited in each
section.

## 11. Exact result codes

Values from TER.h:87-144 (tem), 166-188 (tef), 244 (tes),
281-327 (tec), counting implicit enumerators from the anchored
values temMALFORMED -299, tefFAILURE -199, tesSUCCESS 0, and the
explicit tec values. **documented-only** (citations are source
truth; `exact_result_codes` is a literal self-consistency guard,
not verification of the values): temMALFORMED -299, temBAD_AMOUNT
-298, temBAD_EXPIRATION -296, temBAD_OFFER -292, temINVALID_FLAG
-276, temDISABLED -273, temBAD_NFTOKEN_TRANSFER_FEE -262,
tefFAILURE -199, tefBAD_LEDGER -195, tefINTERNAL -192, tefTOO_BIG
-181, tefNFTOKEN_IS_NOT_TRANSFERABLE -179, tesSUCCESS 0,
tecUNFUNDED_OFFER 103, tecDIR_FULL 121, tecNO_DST 124,
tecNO_ISSUER 133, tecNO_AUTH 134, tecNO_LINE 135, tecFROZEN 137,
tecNO_TARGET 138, tecNO_PERMISSION 139, tecNO_ENTRY 140,
tecINSUFFICIENT_RESERVE 141, tecINTERNAL 144, tecEXPIRED 148,
tecMAX_SEQUENCE_REACHED 154, tecNO_SUITABLE_NFTOKEN_PAGE 155,
tecNFTOKEN_BUY_SELL_MISMATCH 156, tecNFTOKEN_OFFER_TYPE_MISMATCH
157, tecCANT_ACCEPT_OWN_NFTOKEN_OFFER 158, tecINSUFFICIENT_FUNDS
159, tecOBJECT_NOT_FOUND 160, tecINSUFFICIENT_PAYMENT 161.

## 12. What remains unproven

Live amendment activation for every feature and fix named in the
limits paragraph, configured reserve increments and fee settings,
actual account/page/offer/balance/trustline state, signature
cryptography, STObject serialization and directory keylet hashing,
accountSend/accountFunds/accountHolds internals, the exact
sub-unit STAmount royalty rounding and STNumber switchover state,
metadata contents, invariant checks after apply, and any behaviour
of operations not searched above are **unproven** by this pack.
The harness establishes the branch orders, authorization rules,
NFTokenID layout, token-sequence derivation, page owner-count
deltas, offer cleanup limits, and integer-exact payout arithmetic
above at the pinned commit; flag, type, bound, and code values
rest on their citations, with literal-table cases and the
constants digest as self-consistency/integrity guards only. It
establishes nothing about a running ledger.

#!/usr/bin/env python3
"""Offline NFToken mint/offer/accept/burn/modify rules model.

Pinned postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55.
Mint: src/xrpld/app/tx/detail/NFTokenMint.cpp:35-365.
CreateOffer/CancelOffer/Burn/Modify/AcceptOffer: same directory,
NFTokenCreateOffer.cpp:29-104, NFTokenCancelOffer.cpp:31-115,
NFTokenBurn.cpp:28-135, NFTokenModify.cpp:28-87,
NFTokenAcceptOffer.cpp:30-613.
Shared offer/page/trustline helpers: NFTokenUtils.cpp:37-1207,
NFTokenUtils.h:108-168.
Flags: include/xrpl/protocol/TxFlags.h:60-63,139-143,206-238;
include/xrpl/protocol/nft.h:53-123; nftPageMask.h:30-33.
Bounds: include/xrpl/protocol/Protocol.h:66-86,223.
Types/features: include/xrpl/protocol/detail/transactions.macro:
335-402,801-809; features.macro:48,58,60,68,70,72,80,88,89,92,94,96,
139-141. Generic gate/mask: Transactor.h:375-435,
Transactor.cpp:80-93,302-306. Expiry: src/libxrpl/ledger/View.cpp:
175-181. Royalty rate: src/libxrpl/protocol/Rate2.cpp:43-61;
STAmount multiply: src/libxrpl/protocol/STAmount.cpp:1365-1435.
Codes: include/xrpl/protocol/TER.h:87-144,166-188,244,281-327.
Synthetic stdlib model only; it does not execute postfiatd code,
sign or apply a transaction, or observe any ledger. Accounts,
amounts, balances, trustlines, pages and amendment booleans are
synthetic inputs, not live-state claims. Amounts are integer units
of one labelled issue; exact royalty fractions are shown before
STAmount canonicalisation (see REPORT.md rounding limits).
"""
import hashlib, json, struct, sys
from fractions import Fraction

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"
# TxFlags.h:60-63,139-143,230; nft.h:53-57 (same low bits)
TF = {"tfFullyCanonicalSig": 0x80000000, "tfInnerBatchTxn": 0x40000000,
      "tfBurnable": 0x0001, "tfOnlyXRP": 0x0002, "tfTrustLine": 0x0004,
      "tfTransferable": 0x0008, "tfMutable": 0x0010, "tfSellNFToken": 0x0001}
TF["tfUniversal"] = TF["tfFullyCanonicalSig"] | TF["tfInnerBatchTxn"]
MAX_TRANSFER_FEE = 50000       # Protocol.h:86
MAX_URI = 256                  # Protocol.h:223
DIR_MAX_TOKENS_PER_PAGE = 32   # Protocol.h:66
MAX_CANCEL = 500               # Protocol.h:72
MAX_DELETABLE_OFFERS = 500     # Protocol.h:75
TT = {"ttNFTOKEN_MINT": 25, "ttNFTOKEN_BURN": 26,
      "ttNFTOKEN_CREATE_OFFER": 27, "ttNFTOKEN_CANCEL_OFFER": 28,
      "ttNFTOKEN_ACCEPT_OFFER": 29, "ttNFTOKEN_MODIFY": 61}
# TER.h:87-144,166-188 (implicit, counted), 244, 281-327 (explicit tec)
CODES = {"temMALFORMED": -299, "temBAD_AMOUNT": -298,
         "temBAD_EXPIRATION": -296, "temBAD_OFFER": -292,
         "temINVALID_FLAG": -276, "temDISABLED": -273,
         "temBAD_NFTOKEN_TRANSFER_FEE": -262, "tefFAILURE": -199,
         "tefBAD_LEDGER": -195, "tefINTERNAL": -192, "tefTOO_BIG": -181,
         "tefNFTOKEN_IS_NOT_TRANSFERABLE": -179, "tesSUCCESS": 0,
         "tecUNFUNDED_OFFER": 103, "tecDIR_FULL": 121, "tecNO_DST": 124,
         "tecNO_ISSUER": 133, "tecNO_AUTH": 134, "tecNO_LINE": 135,
         "tecFROZEN": 137, "tecNO_TARGET": 138, "tecNO_PERMISSION": 139,
         "tecNO_ENTRY": 140, "tecINSUFFICIENT_RESERVE": 141, "tecINTERNAL": 144,
         "tecEXPIRED": 148, "tecMAX_SEQUENCE_REACHED": 154,
         "tecNO_SUITABLE_NFTOKEN_PAGE": 155,
         "tecNFTOKEN_BUY_SELL_MISMATCH": 156,
         "tecNFTOKEN_OFFER_TYPE_MISMATCH": 157,
         "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER": 158,
         "tecINSUFFICIENT_FUNDS": 159, "tecOBJECT_NOT_FOUND": 160,
         "tecINSUFFICIENT_PAYMENT": 161}
CONSTANTS = {"pin": PIN, "tf": TF, "max_transfer_fee": MAX_TRANSFER_FEE,
             "max_token_uri_length": MAX_URI,
             "dir_max_tokens_per_page": DIR_MAX_TOKENS_PER_PAGE,
             "max_token_offer_cancel_count": MAX_CANCEL,
             "max_deletable_token_offer_entries": MAX_DELETABLE_OFFERS,
             "tt": TT, "codes": CODES}
EXPECTED_CONSTANTS_SHA256 = "ec8dfdba4a41536c86b21f8bb2b6c9b915d765cbec583310750ceb783cf35ce8"

CASES = []
def case(name, expected, got):
    CASES.append({"case": name, "expected": expected, "got": got,
                  "pass": expected == got})

# ---------- shared helpers (NFTokenUtils.cpp) ----------
def offer_create_preflight(acct, amount, dest, expiration, nft_flags,
                           neg_fix, owner=None, sell=True):
    # NFTokenUtils.cpp:837-894; amount=(native:bool, value:int, issue:str)
    native, value, _issue = amount
    if value < 0 and neg_fix:
        return "temBAD_AMOUNT"
    if not native:
        if nft_flags & TF["tfOnlyXRP"]:
            return "temBAD_AMOUNT"
        if value == 0:
            return "temBAD_AMOUNT"
    if not sell and value == 0:
        return "temBAD_AMOUNT"
    if expiration is not None and expiration == 0:
        return "temBAD_EXPIRATION"
    if (owner is not None) == sell:
        return "temMALFORMED"
    if owner is not None and owner == acct:
        return "temMALFORMED"
    if dest is not None:
        if not sell and not neg_fix:
            return "temMALFORMED"
        if dest == acct:
            return "temMALFORMED"
    return "tesSUCCESS"

def trustline_authorized(v2, issuer_exists, self_issue, require_auth,
                         line_exists, authorized, low_auth=None,
                         high_auth=None, id_gt_issuer=None):
    # NFTokenUtils.cpp:1097-1150; auth side: id > issue.account selects
    # lsfLowAuth, else lsfHighAuth (NFTokenUtils.cpp:1139-1143)
    if low_auth is not None or high_auth is not None:
        authorized = low_auth if id_gt_issuer else high_auth
    if v2:
        if not issuer_exists:
            return "tecNO_ISSUER"
        if self_issue:
            return "tesSUCCESS"
        if require_auth:
            if not line_exists:
                return "tecNO_LINE"
            if not authorized:
                return "tecNO_AUTH"
    return "tesSUCCESS"

def trustline_deep_frozen(deep_feature, issuer_exists, self_issue,
                          line_exists, deep_frozen, low_deep=None,
                          high_deep=None):
    # NFTokenUtils.cpp:1153-1204; either side deep-frozen counts
    # (lsfLowDeepFreeze | lsfHighDeepFreeze, NFTokenUtils.cpp:1195-1197)
    if low_deep is not None or high_deep is not None:
        deep_frozen = bool(low_deep or high_deep)
    if deep_feature:
        if not issuer_exists:
            return "tecNO_ISSUER"
        if self_issue:
            return "tesSUCCESS"
        if not line_exists:
            return "tesSUCCESS"
        if deep_frozen:
            return "tecFROZEN"
    return "tesSUCCESS"

AUTH_OK = dict(v2=True, issuer_exists=True, self_issue=False,
               require_auth=False, line_exists=True, authorized=True)
DEEP_OK = dict(deep_feature=True, issuer_exists=True, self_issue=False,
               line_exists=True, deep_frozen=False)
def auth_call(state=None):
    # composed checkTrustlineAuthorized call; state overrides AUTH_OK
    return trustline_authorized(**{**AUTH_OK, **(state or {})})
def deep_call(state=None):
    # composed checkTrustlineDeepFrozen call; state overrides DEEP_OK
    return trustline_deep_frozen(**{**DEEP_OK, **(state or {})})

def offer_create_preclaim(acct, issuer, amount, dest, nft_flags, xfer_fee,
                          *, mint_offer_feature, issuer_exists,
                          issuer_line, issuer_frozen, minter, acct_frozen,
                          buy_funds_signum, dest_exists, dest_disallow,
                          owner, owner_exists, owner_disallow,
                          disallow_feature, enforce_v2=False, auth_state=None, sell=True):
    # NFTokenUtils.cpp:897-1020, in source order
    native, _value, issue = amount
    if not (nft_flags & TF["tfTrustLine"]) and not native and xfer_fee:
        if not issuer_exists:
            return "tecNO_ISSUER"
        if mint_offer_feature:
            if issuer != issue and not issuer_line:
                return "tecNO_LINE"
        elif not issuer_line:
            return "tecNO_LINE"
        if issuer_frozen:
            return "tecFROZEN"
    if issuer != acct and not (nft_flags & TF["tfTransferable"]):
        if minter != acct:
            return "tefNFTOKEN_IS_NOT_TRANSFERABLE"
    if acct_frozen:
        return "tecFROZEN"
    if not sell and buy_funds_signum <= 0:
        return "tecUNFUNDED_OFFER"
    if dest is not None:
        if not dest_exists:
            return "tecNO_DST"
        if disallow_feature and dest_disallow:
            return "tecNO_PERMISSION"
    if owner is not None and disallow_feature:
        if not owner_exists:
            return "tecNO_TARGET"
        if owner_disallow:
            return "tecNO_PERMISSION"
    # NFTokenUtils.cpp:1011-1019: V2 + non-native -> composed helper call
    if enforce_v2 and not native:
        return auth_call(auth_state)
    return "tesSUCCESS"

def ocp(**kw):
    d = dict(acct="alice", issuer="alice", amount=(True, 100, "XRP"),
             dest=None, nft_flags=TF["tfTransferable"], xfer_fee=0,
             mint_offer_feature=True, issuer_exists=True, issuer_line=True,
             issuer_frozen=False, minter=None, acct_frozen=False,
             buy_funds_signum=1, dest_exists=True, dest_disallow=False,
             owner=None, owner_exists=True, owner_disallow=False,
             disallow_feature=True, enforce_v2=False, auth_state=None, sell=True)
    d.update(kw)
    return offer_create_preclaim(**d)

def has_expired(parent_close, expiration):
    # View.cpp:175-181: exp present and parentCloseTime >= exp
    return expiration is not None and parent_close >= expiration

# ---------- mint ----------
def mint_mask(remove_auto, dynamic):
    # NFTokenMint.cpp:71-80 with TxFlags.h:216-227
    allowed = TF["tfUniversal"] | TF["tfBurnable"] | TF["tfOnlyXRP"] | TF["tfTransferable"]
    if not remove_auto:
        allowed |= TF["tfTrustLine"]
    if dynamic:
        allowed |= TF["tfMutable"]
    return (~allowed) & 0xFFFFFFFF

def mint_preflight(acct="alice", fee=None, flags=0, issuer=None, uri_len=None,
                   amount=None, dest=None, expiration=None, neg_fix=True):
    # NFTokenMint.cpp:84-131 (generic feature/mask gates modelled separately)
    if fee is not None:
        if fee > MAX_TRANSFER_FEE:
            return "temBAD_NFTOKEN_TRANSFER_FEE"
        if fee > 0 and not (flags & TF["tfTransferable"]):
            return "temMALFORMED"
    if issuer is not None and issuer == acct:
        return "temMALFORMED"
    if uri_len is not None and (uri_len == 0 or uri_len > MAX_URI):
        return "temMALFORMED"
    if amount is not None or dest is not None or expiration is not None:
        if amount is None:
            return "temMALFORMED"
        # shared helper, sell-only, nftFlags = low 16 bits of mint flags
        return offer_create_preflight(acct, amount, dest, expiration,
                                      flags & 0xFFFF, neg_fix,
                                      owner=None, sell=True)
    return "tesSUCCESS"

def mint_preclaim(acct="alice", issuer=None, issuer_exists=True, minter=None,
                  amount_present=False, expired=False, shared_kwargs=None):
    # NFTokenMint.cpp:182-220; shared_kwargs feeds the composed
    # tokenOfferCreatePreclaim call (ocp) with issuer defaulting to acct
    # and TransferFee defaulting to 0 at the call site
    if issuer is not None:
        if not issuer_exists:
            return "tecNO_ISSUER"
        if minter != acct:
            return "tecNO_PERMISSION"
    if amount_present:
        if expired:
            return "tecEXPIRED"
        return ocp(**(shared_kwargs or {}))
    return "tesSUCCESS"

def ciphered_taxon(seq, taxon):
    # nft.h:83-105, uint32 wraparound
    return (taxon ^ ((384160001 * seq + 2459) & 0xFFFFFFFF)) & 0xFFFFFFFF

def create_id(flags, fee, issuer20, taxon, seq):
    # NFTokenMint.cpp:133-179: BE flags|fee|issuer(20)|ciphered taxon|seq
    return struct.pack(">HH", flags, fee) + issuer20 + struct.pack(
        ">II", ciphered_taxon(seq, taxon), seq)

def parse_id(raw):
    # nft.h:59-123
    flags, fee = struct.unpack(">HH", raw[:4])
    issuer = raw[4:24]
    ctaxon, seq = struct.unpack(">II", raw[24:32])
    return [flags, fee, issuer.hex(), ciphered_taxon(seq, ctaxon), seq]

def token_seq(remint, minted, first_seq_present=True, first_seq=0,
              acct_seq=0, issuer_field=False, ticket=False):
    # NFTokenMint.cpp:227-295; returns [result, tokenSeq-or-None, mintedAfter]
    if not remint:
        nxt = (minted + 1) & 0xFFFFFFFF
        if nxt < minted:
            return ["tecMAX_SEQUENCE_REACHED", None, minted]
        return ["tesSUCCESS", minted, nxt]
    if not first_seq_present:
        first_seq = acct_seq if (issuer_field or ticket) else acct_seq - 1
    minted_after = (minted + 1) & 0xFFFFFFFF
    if minted_after == 0:
        return ["tecMAX_SEQUENCE_REACHED", None, minted_after]
    seq = (first_seq + minted) & 0xFFFFFFFF
    if (seq + 1) & 0xFFFFFFFF == 0 or seq < first_seq:
        return ["tecMAX_SEQUENCE_REACHED", None, minted_after]
    return ["tesSUCCESS", seq, minted_after]

def reserve_gate(owner_before, owner_after, prior_balance, reserve):
    # NFTokenMint.cpp:350-362 / AcceptOffer transfer:454-471 shape
    if owner_after > owner_before and prior_balance < reserve:
        return "tecINSUFFICIENT_RESERVE"
    return "tesSUCCESS"

def page_insert(page_size, all_equivalent_full=False, same_low96=False,
                dir_v1=True):
    # NFTokenUtils.cpp:66-228 outcome shape: [result, ownerCountDelta]
    if page_size is None:            # no suitable page: create last page
        return ["tesSUCCESS", 1]
    if page_size < DIR_MAX_TOKENS_PER_PAGE:
        return ["tesSUCCESS", 0]
    if all_equivalent_full:
        if not dir_v1 or same_low96:
            return ["tecNO_SUITABLE_NFTOKEN_PAGE", 0]
    return ["tesSUCCESS", 1]         # split creates one page

def page_remove(remaining, prev_size=None, next_size=None, is_last=False,
                page_links=True):
    # NFTokenUtils.cpp:401-557 outcome shape: [result, ownerCountDelta]
    if remaining > 0:
        delta = 0
        if prev_size is not None and prev_size + remaining <= DIR_MAX_TOKENS_PER_PAGE:
            delta -= 1
            remaining += prev_size
        if next_size is not None and remaining + next_size <= DIR_MAX_TOKENS_PER_PAGE:
            delta -= 1
        return ["tesSUCCESS", delta]
    # Empty page: fixNFTokenPageLinks + last page + prev moves prev
    # contents into it and erases prev (-1). Otherwise the page is
    # erased (-1), and prev+next are then merged if they fit, which
    # the source comment says should not happen but the code allows
    # (-2 total). NFTokenUtils.cpp:478-557.
    if page_links and is_last and prev_size is not None:
        return ["tesSUCCESS", -1]
    if (prev_size is not None and next_size is not None
            and prev_size + next_size <= DIR_MAX_TOKENS_PER_PAGE):
        return ["tesSUCCESS", -2]
    return ["tesSUCCESS", -1]

# ---------- create / cancel offer ----------
def create_preclaim(expired, token_found, shared_kwargs=None):
    # NFTokenCreateOffer.cpp:59-85; shared_kwargs feeds composed ocp call
    if expired:
        return "tecEXPIRED"
    if not token_found:
        return "tecNO_ENTRY"
    return ocp(**(shared_kwargs or {}))

def offer_apply(prior_balance, reserve_for_owner_plus1, owner_dir_ok=True,
                offer_dir_ok=True, sell=True, dest=None, expiration=None):
    # NFTokenUtils.cpp:1023-1094
    if prior_balance < reserve_for_owner_plus1:
        return ["tecINSUFFICIENT_RESERVE", None, 0]
    if not owner_dir_ok or not offer_dir_ok:
        return ["tecDIR_FULL", None, 0]
    fields = {"flags": TF["tfSellNFToken"] if sell else 0,
              "destination": dest, "expiration": expiration}
    return ["tesSUCCESS", fields, 1]

def cancel_preflight(ids):
    # NFTokenCancelOffer.cpp:37-52 (file-local lines)
    if len(ids) == 0 or len(ids) > MAX_CANCEL:
        return "temMALFORMED"
    if len(set(ids)) != len(ids):
        return "temMALFORMED"
    return "tesSUCCESS"

def cancel_preclaim(acct, offers):
    # NFTokenCancelOffer.cpp:55-94; offer=(exists,is_nft_offer,expired,owner,dest)
    for exists, is_offer, expired, owner, dest in offers:
        if not exists:
            continue
        if not is_offer:
            return "tecNO_PERMISSION"
        if expired or owner == acct or dest == acct:
            continue
        return "tecNO_PERMISSION"
    return "tesSUCCESS"

def cancel_apply(offers):
    # NFTokenCancelOffer.cpp:97-113; offer=(exists, delete_ok)
    delta = 0
    for exists, delete_ok in offers:
        if exists:
            if not delete_ok:
                return ["tefBAD_LEDGER", delta]
            delta -= 1
    return ["tesSUCCESS", delta]

# ---------- accept offer ----------
def accept_preflight(buy, sell, broker_fee):
    # NFTokenAcceptOffer.cpp:37-58; broker_fee None or signed value
    if not buy and not sell:
        return "temMALFORMED"
    if broker_fee is not None:
        if not buy or not sell:
            return "temMALFORMED"
        if broker_fee <= 0:
            return "temMALFORMED"
    return "tesSUCCESS"

def check_offer(offer, neg_fix=True):
    # NFTokenAcceptOffer.cpp:63-87; offer None or dict
    if offer is None:
        return "tesSUCCESS"
    if offer.get("zero_id") or not offer.get("exists", True):
        return "tecOBJECT_NOT_FOUND"
    if offer.get("expired"):
        return "tecEXPIRED"
    if offer.get("amount", 0) < 0 and neg_fix:
        return "temBAD_OFFER"
    return "tesSUCCESS"

def transfer_fee_rate(fee):
    # Rate2.cpp:43-48 transferFeeAsRate: Rate{fee * 10000}; as_amount
    # exponent -9 (Rate2.cpp:33-36), so exact fraction is rate / 10^9
    rate = fee * 10000
    return [rate, str(Fraction(rate, 1000000000))]

def royalty(amount, fee):
    # exact fraction amount*fee/100000 (Rate2.cpp:43-48); integer cases exact
    frac = Fraction(amount * fee, 100000)
    return frac.numerator // frac.denominator if frac.denominator == 1 else frac

def direct_payout(amount, fee, seller, buyer, issuer):
    # NFTokenAcceptOffer.cpp:486-508: [issuer_cut, seller_amount]
    if amount == 0:
        return [0, 0]
    cut = 0
    if fee != 0:
        c = royalty(amount, fee)
        if c != 0 and seller != issuer and buyer != issuer:
            cut = c
    return [cut, amount - cut]

def brokered_payout(buy_amount, broker_fee, fee, seller, buyer, issuer):
    # NFTokenAcceptOffer.cpp:566-601: broker first, royalty on remainder
    amount = buy_amount
    broker = 0
    if broker_fee:
        broker = broker_fee
        amount -= broker
    cut = 0
    if amount != 0 and fee != 0:
        c = royalty(amount, fee)
        if seller != issuer and buyer != issuer:
            cut = c
            amount -= cut
    return [broker, cut, amount]

def brokered_preclaim(bo, so, acct, broker_fee, v1_2=True,
                      broker_fee_native=True, broker_v2=False,
                      broker_auth_state=None, broker_deep_state=None):
    # NFTokenAcceptOffer.cpp:96-182 (brokered block only)
    if bo["token"] != so["token"]:
        return "tecNFTOKEN_BUY_SELL_MISMATCH"
    if bo["issue"] != so["issue"]:
        return "tecNFTOKEN_BUY_SELL_MISMATCH"
    if v1_2 and bo["owner"] == so["owner"]:
        return "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER"
    if so["amount"] > bo["amount"]:
        return "tecINSUFFICIENT_PAYMENT"
    for offer, other_owner in ((bo, so["owner"]), (so, bo["owner"])):
        dest = offer.get("dest")
        if dest is not None:
            if v1_2:
                if dest != acct:
                    return "tecNO_PERMISSION"
            elif dest != other_owner and dest != acct:
                return "tecNFTOKEN_BUY_SELL_MISMATCH"
    if broker_fee is not None:
        if broker_fee[1] != bo["issue"]:
            return "tecNFTOKEN_BUY_SELL_MISMATCH"
        if broker_fee[0] >= bo["amount"]:
            return "tecINSUFFICIENT_PAYMENT"
        if so["amount"] > bo["amount"] - broker_fee[0]:
            return "tecINSUFFICIENT_PAYMENT"
        # NFTokenAcceptOffer.cpp:161-180: non-native fee + V2 only
        if not broker_fee_native and broker_v2:
            res = auth_call(broker_auth_state)
            if res != "tesSUCCESS":
                return res
            return deep_call(broker_deep_state)
    return "tesSUCCESS"

def buy_side_preclaim(bo, acct, has_sell, token_owned, funds_ok,
                      v2=False, amount_native=True, buyer_auth_state=None,
                      acct_auth_state=None, acct_deep_state=None):
    # NFTokenAcceptOffer.cpp:184-261; auth/deep composed (232-261)
    if bo["sell_flag"]:
        return "tecNFTOKEN_OFFER_TYPE_MISMATCH"
    if bo["owner"] == acct:
        return "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER"
    if not has_sell and not token_owned:
        return "tecNO_PERMISSION"
    if not has_sell and bo.get("dest") is not None and bo["dest"] != acct:
        return "tecNO_PERMISSION"
    if not funds_ok:
        return "tecINSUFFICIENT_FUNDS"
    if v2 and not amount_native:
        res = auth_call(buyer_auth_state)
        if res != "tesSUCCESS":
            return res
        if not has_sell:
            res = auth_call(acct_auth_state)
            if res != "tesSUCCESS":
                return res
            return deep_call(acct_deep_state)
    return "tesSUCCESS"

def sell_side_preclaim(so, acct, has_buy, seller_owns, funds_ok,
                       v2=False, amount_native=True, seller_auth_state=None,
                       acct_auth_state=None, seller_deep_state=None):
    # NFTokenAcceptOffer.cpp:263-352 (funds_ok encodes V1_2/brokered branch)
    if not so["sell_flag"]:
        return "tecNFTOKEN_OFFER_TYPE_MISMATCH"
    if so["owner"] == acct:
        return "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER"
    if not seller_owns:
        return "tecNO_PERMISSION"
    if not has_buy and so.get("dest") is not None and so["dest"] != acct:
        return "tecNO_PERMISSION"
    if not funds_ok:
        return "tecINSUFFICIENT_FUNDS"
    # NFTokenAcceptOffer.cpp:324-352: auth under V2, deep-frozen check
    # for any non-native amount (helper itself featureDeepFreeze-gated)
    if not amount_native:
        if v2:
            res = auth_call(seller_auth_state)
            if res != "tesSUCCESS":
                return res
            if not has_buy:
                res = auth_call(acct_auth_state)
                if res != "tesSUCCESS":
                    return res
        return deep_call(seller_deep_state)
    return "tesSUCCESS"

def accept_fee_trustline_gate(fee, native, enforce, v2, nft_flags,
                              issuer, amount_issuer, issuer_line,
                              auth_state=None, deep_state=None):
    # NFTokenAcceptOffer.cpp:365-389
    if fee != 0 and not native:
        if (enforce and not (nft_flags & TF["tfTrustLine"])
                and issuer != amount_issuer and not issuer_line):
            return "tecNO_LINE"
        if v2:
            res = auth_call(auth_state)
            if res != "tesSUCCESS":
                return res
            return deep_call(deep_state)
    return "tesSUCCESS"

# ---------- burn / modify ----------
def not_too_many_offers(buy_offers, sell_offers):
    # NFTokenUtils.cpp:654-679: buys counted first, then sells; running
    # total above maxDeletableTokenOfferEntries (500) is tefTOO_BIG
    total = 0
    for count in (buy_offers, sell_offers):
        total += count
        if total > MAX_DELETABLE_OFFERS:
            return "tefTOO_BIG"
    return "tesSUCCESS"

def burn_preclaim(acct, owner, token_found, flags, issuer,
                  issuer_exists=True, minter=None, v1_2=True,
                  buy_offers=0, sell_offers=0):
    # NFTokenBurn.cpp:36-75 (file-local lines)
    if not token_found:
        return "tecNO_ENTRY"
    if owner != acct:
        if not (flags & TF["tfBurnable"]):
            return "tecNO_PERMISSION"
        if issuer != acct and issuer_exists and minter != acct:
            return "tecNO_PERMISSION"
    if not v1_2:
        return not_too_many_offers(buy_offers, sell_offers)
    return "tesSUCCESS"

def burn_cleanup(v1_2, sell_offers, buy_offers):
    # NFTokenBurn.cpp:99-131: [deleted_sell, deleted_buy, remaining]
    if v1_2:
        ds = min(sell_offers, MAX_DELETABLE_OFFERS)
        db = min(buy_offers, MAX_DELETABLE_OFFERS - ds)
    else:
        ds, db = sell_offers, buy_offers
    return [ds, db, sell_offers + buy_offers - ds - db]

def modify_preflight(acct="alice", owner=None, uri_len=None):
    # NFTokenModify.cpp:34-47 (file-local lines)
    if owner is not None and owner == acct:
        return "temMALFORMED"
    if uri_len is not None and (uri_len == 0 or uri_len > MAX_URI):
        return "temMALFORMED"
    return "tesSUCCESS"

def modify_preclaim(acct, token_found, flags, issuer, issuer_exists=True,
                    minter=None):
    # NFTokenModify.cpp:49-75 (file-local lines)
    if not token_found:
        return "tecNO_ENTRY"
    if not (flags & TF["tfMutable"]):
        return "tecNO_PERMISSION"
    if issuer != acct:
        if not issuer_exists:
            return "tecINTERNAL"
        if minter != acct:
            return "tecNO_PERMISSION"
    return "tesSUCCESS"

def modify_apply(page_found, token_in_page, uri, had_uri):
    # NFTokenUtils.cpp:245-276 changeTokenURI
    if not page_found or not token_in_page:
        return ["tecINTERNAL", had_uri]
    return ["tesSUCCESS", uri]  # uri None removes the field

# ================= cases =================
case("flag_and_type_constants",
     [1, 2, 4, 8, 16, 1, 25, 26, 27, 28, 29, 61, 50000, 256, 32, 500, 500],
     [TF["tfBurnable"], TF["tfOnlyXRP"], TF["tfTrustLine"],
      TF["tfTransferable"], TF["tfMutable"], TF["tfSellNFToken"],
      TT["ttNFTOKEN_MINT"], TT["ttNFTOKEN_BURN"], TT["ttNFTOKEN_CREATE_OFFER"],
      TT["ttNFTOKEN_CANCEL_OFFER"], TT["ttNFTOKEN_ACCEPT_OFFER"],
      TT["ttNFTOKEN_MODIFY"], MAX_TRANSFER_FEE, MAX_URI,
      DIR_MAX_TOKENS_PER_PAGE, MAX_CANCEL, MAX_DELETABLE_OFFERS])

def type_gate(feature_on, extra_ok=True):
    # Transactor.h:419-423: type feature, then checkExtraFeatures
    if not feature_on:
        return "temDISABLED"
    if not extra_ok:
        return "temDISABLED"
    return "tesSUCCESS"
# Six types enumerated distinctly: [type, type-feature off, on];
# mint/burn/create/cancel/accept gate on featureNonFungibleTokensV1,
# modify on featureDynamicNFT; then the two extra-feature gates.
case("amendment_gates",
     [["mint", "temDISABLED", "tesSUCCESS"],
      ["burn", "temDISABLED", "tesSUCCESS"],
      ["create-offer", "temDISABLED", "tesSUCCESS"],
      ["cancel-offer", "temDISABLED", "tesSUCCESS"],
      ["accept-offer", "temDISABLED", "tesSUCCESS"],
      ["modify", "temDISABLED", "tesSUCCESS"],
      ["mint-offer-extra", "temDISABLED", "tesSUCCESS"],
      ["modify-extra", "temDISABLED", "tesSUCCESS"]],
     [[name, type_gate(False), type_gate(True)] for name in
      ["mint", "burn", "create-offer", "cancel-offer", "accept-offer",
       "modify"]]
     + [["mint-offer-extra", type_gate(True, extra_ok=False),
         type_gate(True, extra_ok=True)],     # featureNFTokenMintOffer
        ["modify-extra", type_gate(True, extra_ok=False),
         type_gate(True, extra_ok=True)]])    # featureNonFungibleTokensV1_1

def flag_mask_result(flags, mask):
    # Transactor.cpp:87-93 preflight0: set mask bit is temINVALID_FLAG
    return "temINVALID_FLAG" if flags & mask else "tesSUCCESS"
CREATE_OFFER_MASK = (~(TF["tfUniversal"] | TF["tfSellNFToken"])) & 0xFFFFFFFF
UNIVERSAL_ONLY_MASK = (~TF["tfUniversal"]) & 0xFFFFFFFF
case("create_cancel_accept_flag_masks",
     ["tesSUCCESS", "tesSUCCESS", "temINVALID_FLAG", "temINVALID_FLAG",
      "tesSUCCESS", "temINVALID_FLAG", "tesSUCCESS", "temINVALID_FLAG"],
     [flag_mask_result(TF["tfSellNFToken"], CREATE_OFFER_MASK),
      flag_mask_result(TF["tfUniversal"], CREATE_OFFER_MASK),
      flag_mask_result(0x0002, CREATE_OFFER_MASK),
      flag_mask_result(0x0004, CREATE_OFFER_MASK),
      flag_mask_result(TF["tfUniversal"], UNIVERSAL_ONLY_MASK),  # cancel
      flag_mask_result(TF["tfSellNFToken"], UNIVERSAL_ONLY_MASK),
      flag_mask_result(0, UNIVERSAL_ONLY_MASK),                  # accept
      flag_mask_result(0x0008, UNIVERSAL_ONLY_MASK)])

case("mint_flag_masks",
     ["tesSUCCESS", "temINVALID_FLAG", "tesSUCCESS", "temINVALID_FLAG",
      "tesSUCCESS", "temINVALID_FLAG", "tesSUCCESS", "tesSUCCESS"],
     ["tesSUCCESS" if not (f & mint_mask(ra, dyn)) else "temINVALID_FLAG"
      for f, ra, dyn in [
          (TF["tfTrustLine"], False, False),   # legacy mask allows trustline
          (TF["tfTrustLine"], True, False),    # RemoveAutoTrustLine blocks it
          (TF["tfMutable"], True, True),
          (TF["tfMutable"], True, False),
          (TF["tfBurnable"] | TF["tfOnlyXRP"] | TF["tfTransferable"], True, False),
          (0x20, True, True),                  # unknown bit
          (TF["tfInnerBatchTxn"], True, True), # mask allows universal; generic inner-flag gate is separate
          (TF["tfFullyCanonicalSig"] | TF["tfBurnable"], True, False)]])

case("mint_preflight_transfer_fee",
     ["tesSUCCESS", "temBAD_NFTOKEN_TRANSFER_FEE", "temMALFORMED",
      "tesSUCCESS", "tesSUCCESS", "temBAD_NFTOKEN_TRANSFER_FEE"],
     [mint_preflight(fee=50000, flags=TF["tfTransferable"]),
      mint_preflight(fee=50001, flags=TF["tfTransferable"]),
      mint_preflight(fee=1, flags=0),
      mint_preflight(fee=0, flags=0),
      mint_preflight(fee=None, flags=0),
      mint_preflight(fee=50001, flags=0, issuer="alice", uri_len=0)])

case("mint_preflight_issuer_uri",
     ["temMALFORMED", "tesSUCCESS", "temMALFORMED", "tesSUCCESS",
      "temMALFORMED", "tesSUCCESS"],
     [mint_preflight(issuer="alice"),
      mint_preflight(issuer="issuer"),
      mint_preflight(uri_len=0),
      mint_preflight(uri_len=256),
      mint_preflight(uri_len=257),
      mint_preflight(uri_len=None)])

case("mint_offer_fields_preflight",
     ["temMALFORMED", "temMALFORMED", "temBAD_AMOUNT", "tesSUCCESS",
      "temMALFORMED", "temBAD_AMOUNT"],
     [mint_preflight(dest="bob"),
      mint_preflight(expiration=100),
      mint_preflight(flags=TF["tfOnlyXRP"], amount=(False, 5, "USD")),
      mint_preflight(amount=(True, 0, "XRP")),          # zero sell ask allowed
      mint_preflight(amount=(True, 5, "XRP"), dest="alice"),
      mint_preflight(amount=(False, 0, "USD"))])        # zero IOU amount

case("mint_preclaim_issuer_minter",
     ["tecNO_ISSUER", "tecNO_PERMISSION", "tesSUCCESS", "tesSUCCESS",
      "tecNO_ISSUER"],
     [mint_preclaim(issuer="issuer", issuer_exists=False),
      mint_preclaim(issuer="issuer", minter="carol"),
      mint_preclaim(issuer="issuer", minter="alice"),
      mint_preclaim(issuer=None),
      mint_preclaim(issuer="issuer", issuer_exists=False,
                    amount_present=True, expired=True)])

# Shared outcome composed from ocp: non-native amount, non-zero fee,
# no issuer trustline -> tecNO_LINE (S3 branch a); expiry fires first.
NO_LINE_KW = dict(amount=(False, 5, "USD"), xfer_fee=100, issuer_line=False)
case("mint_preclaim_offer_expiry_shared",
     ["tecEXPIRED", "tecNO_LINE", "tesSUCCESS", "tesSUCCESS", "tecNO_LINE"],
     [mint_preclaim(amount_present=True, expired=True,
                    shared_kwargs=NO_LINE_KW),
      mint_preclaim(amount_present=True, expired=False,
                    shared_kwargs=NO_LINE_KW),
      mint_preclaim(amount_present=True, expired=False),
      mint_preclaim(amount_present=False, expired=True),
      # sfIssuer present: shared call uses that issuer, minter passes first
      mint_preclaim(issuer="issuer", minter="alice", amount_present=True,
                    shared_kwargs={**NO_LINE_KW, "issuer": "issuer"})])

issuer20 = bytes(range(20))
raw = create_id(0x0009, 10000, issuer20, 7, 42)
case("nftoken_id_layout",
     [32, "00092710", [9, 10000, issuer20.hex(), 7, 42],
      parse_id(create_id(0x0010, 0, issuer20, 0, 0))[3],
      ciphered_taxon(42, ciphered_taxon(42, 7))],
     [len(raw), raw[:4].hex(), parse_id(raw),
      0, 7])

case("token_sequence_legacy_and_remint",
     [["tesSUCCESS", 0, 1], ["tesSUCCESS", 5, 6],
      ["tecMAX_SEQUENCE_REACHED", None, 0xFFFFFFFF],
      ["tesSUCCESS", 99, 1], ["tesSUCCESS", 100, 1],
      ["tesSUCCESS", 100, 1], ["tesSUCCESS", 102, 3],
      ["tecMAX_SEQUENCE_REACHED", None, 0],
      ["tecMAX_SEQUENCE_REACHED", None, 2]],
     [token_seq(False, 0), token_seq(False, 5),
      token_seq(False, 0xFFFFFFFF),
      token_seq(True, 0, first_seq_present=False, acct_seq=100),
      token_seq(True, 0, first_seq_present=False, acct_seq=100, ticket=True),
      token_seq(True, 0, first_seq_present=False, acct_seq=100, issuer_field=True),
      token_seq(True, 2, first_seq=100),
      token_seq(True, 0xFFFFFFFF, first_seq=0),
      token_seq(True, 1, first_seq=0xFFFFFFFF)])

case("mint_apply_reserve_owner_count",
     ["tecINSUFFICIENT_RESERVE", "tesSUCCESS", "tesSUCCESS", "tesSUCCESS"],
     [reserve_gate(0, 1, 999, 1000),    # new page, prior below reserve
      reserve_gate(0, 1, 1000, 1000),
      reserve_gate(1, 1, 0, 1000),      # existing page: no reserve check
      reserve_gate(1, 2, 1000, 1000)])  # page+offer, exactly covered

def mint_apply_order(page_delta, offer_present, prior_balance,
                     reserve_for_offer, reserve_final):
    # NFTokenMint.cpp:330-363: page insert, then shared offer apply
    # (its own reserve check, NFTokenUtils.cpp:1035-1038), then the
    # final mint reserve check on the total owner-count increase.
    steps = ["insert-page"]
    offer_delta = 0
    if offer_present:
        steps.append("offer-apply")
        res, _fields, offer_delta = offer_apply(prior_balance,
                                                reserve_for_offer)
        if res != "tesSUCCESS":
            return [steps, res]
    steps.append("final-reserve")
    return [steps, reserve_gate(0, page_delta + offer_delta,
                                prior_balance, reserve_final)]
case("mint_offer_reserve_order",
     [[["insert-page", "offer-apply"], "tecINSUFFICIENT_RESERVE"],
      [["insert-page", "offer-apply", "final-reserve"],
       "tecINSUFFICIENT_RESERVE"],
      [["insert-page", "offer-apply", "final-reserve"], "tesSUCCESS"],
      [["insert-page", "final-reserve"], "tesSUCCESS"],
      [["insert-page", "final-reserve"], "tecINSUFFICIENT_RESERVE"]],
     [mint_apply_order(1, True, 999, 1000, 1200),   # offer reserve fires
      mint_apply_order(1, True, 1000, 1000, 1200),  # final (+2) still fails
      mint_apply_order(0, True, 1000, 1000, 1000),
      mint_apply_order(0, False, 0, 1000, 1000),     # no increase: no check
      mint_apply_order(1, False, 999, 1000, 1000)])

case("page_allocation_split_merge",
     [["tesSUCCESS", 1], ["tesSUCCESS", 0], ["tesSUCCESS", 1],
      ["tecNO_SUITABLE_NFTOKEN_PAGE", 0], ["tecNO_SUITABLE_NFTOKEN_PAGE", 0],
      ["tesSUCCESS", 1], ["tesSUCCESS", -1], ["tesSUCCESS", -2],
      ["tesSUCCESS", 0], ["tesSUCCESS", -1], ["tesSUCCESS", -2],
      ["tesSUCCESS", -1], ["tesSUCCESS", -1]],
     [page_insert(None), page_insert(31), page_insert(32),
      page_insert(32, all_equivalent_full=True, same_low96=True),
      page_insert(32, all_equivalent_full=True, dir_v1=False),
      page_insert(32, all_equivalent_full=True, same_low96=False),
      page_remove(5, prev_size=27),          # 27+5=32 merges
      page_remove(5, prev_size=20, next_size=7),  # both merge
      page_remove(20, prev_size=20),         # 40 > 32 no merge
      page_remove(0, prev_size=10),          # empty page erased
      page_remove(0, prev_size=10, next_size=20),   # erase + prev/next merge
      page_remove(0, prev_size=20, next_size=20),   # 40 > 32: erase only
      page_remove(0, prev_size=10, is_last=True)])  # PageLinks move: -1

case("create_offer_preflight_amount",
     ["temBAD_AMOUNT", "tesSUCCESS", "temBAD_AMOUNT", "temBAD_AMOUNT",
      "tesSUCCESS", "temBAD_AMOUNT", "tesSUCCESS", "temBAD_AMOUNT"],
     [offer_create_preflight("alice", (True, -1, "XRP"), None, None, 0, True),
      offer_create_preflight("alice", (True, -1, "XRP"), None, None, 0, False),
      offer_create_preflight("alice", (False, 5, "USD"), None, None,
                             TF["tfOnlyXRP"], True),
      offer_create_preflight("alice", (False, 0, "USD"), None, None, 0, True),
      offer_create_preflight("alice", (True, 0, "XRP"), None, None, 0, True),
      offer_create_preflight("alice", (True, 0, "XRP"), None, None, 0, True,
                             owner="bob", sell=False),
      offer_create_preflight("alice", (True, 5, "XRP"), None, None, 0, True,
                             owner="bob", sell=False),
      offer_create_preflight("alice", (False, -5, "USD"), None, None,
                             TF["tfOnlyXRP"], True)])

case("create_offer_preflight_owner_dest_expiration",
     ["temMALFORMED", "temMALFORMED", "temMALFORMED", "temMALFORMED",
      "tesSUCCESS", "temMALFORMED", "temBAD_EXPIRATION", "tesSUCCESS"],
     [offer_create_preflight("alice", (True, 5, "XRP"), None, None, 0, True,
                             owner="bob", sell=True),
      offer_create_preflight("alice", (True, 5, "XRP"), None, None, 0, True,
                             owner=None, sell=False),
      offer_create_preflight("alice", (True, 5, "XRP"), None, None, 0, True,
                             owner="alice", sell=False),
      offer_create_preflight("alice", (True, 5, "XRP"), "carol", None, 0,
                             False, owner="bob", sell=False),
      offer_create_preflight("alice", (True, 5, "XRP"), "carol", None, 0,
                             True, owner="bob", sell=False),
      offer_create_preflight("alice", (True, 5, "XRP"), "alice", None, 0, True),
      offer_create_preflight("alice", (True, 5, "XRP"), None, 0, 0, True),
      offer_create_preflight("alice", (True, 5, "XRP"), "bob", 100, 0, True)])

case("create_offer_preclaim_expiry_token",
     ["tecEXPIRED", "tecNO_ENTRY", "tecNO_ENTRY", "tesSUCCESS"],
     [create_preclaim(True, False), create_preclaim(False, False),
      create_preclaim(False, False, {"acct_frozen": True}),
      create_preclaim(False, True)])

case("offer_create_preclaim_trustline_issuer",
     ["tecNO_ISSUER", "tecNO_LINE", "tesSUCCESS", "tecNO_LINE",
      "tecFROZEN", "tesSUCCESS", "tesSUCCESS", "tesSUCCESS"],
     [ocp(amount=(False, 5, "USD"), xfer_fee=100, issuer_exists=False),
      ocp(amount=(False, 5, "USD"), xfer_fee=100, issuer_line=False),
      ocp(amount=(False, 5, "alice"), xfer_fee=100, issuer_line=False),
      ocp(amount=(False, 5, "alice"), xfer_fee=100, issuer_line=False,
          mint_offer_feature=False),
      ocp(amount=(False, 5, "USD"), xfer_fee=100, issuer_frozen=True),
      ocp(amount=(False, 5, "USD"), xfer_fee=100,
          nft_flags=TF["tfTransferable"] | TF["tfTrustLine"],
          issuer_line=False, issuer_frozen=True),
      ocp(amount=(True, 5, "XRP"), xfer_fee=100, issuer_line=False),
      ocp(amount=(False, 5, "USD"), xfer_fee=0, issuer_line=False)])

case("offer_create_preclaim_transferable_frozen_funds",
     ["tefNFTOKEN_IS_NOT_TRANSFERABLE", "tesSUCCESS", "tesSUCCESS",
      "tecFROZEN", "tecUNFUNDED_OFFER", "tecUNFUNDED_OFFER",
      "tesSUCCESS", "tesSUCCESS"],
     [ocp(issuer="issuer", nft_flags=0),
      ocp(issuer="issuer", nft_flags=0, minter="alice"),
      ocp(issuer="alice", nft_flags=0),
      ocp(acct_frozen=True),
      ocp(sell=False, owner="bob", buy_funds_signum=0),
      ocp(sell=False, owner="bob", buy_funds_signum=-1),
      ocp(sell=True, buy_funds_signum=0),
      ocp(sell=False, owner="bob", buy_funds_signum=1)])

NO_AUTH_STATE = dict(require_auth=True, line_exists=True, authorized=False)
case("offer_create_preclaim_dest_owner_disallow_auth",
     ["tecNO_DST", "tecNO_PERMISSION", "tecNO_TARGET", "tecNO_PERMISSION",
      "tesSUCCESS", "tecNO_AUTH", "tecNO_DST", "tesSUCCESS"],
     [ocp(dest="bob", dest_exists=False),
      ocp(dest="bob", dest_disallow=True),
      ocp(sell=False, owner="bob", owner_exists=False),
      ocp(sell=False, owner="bob", owner_disallow=True),
      ocp(sell=False, owner="bob", owner_disallow=True,
          disallow_feature=False),
      ocp(amount=(False, 5, "USD"), enforce_v2=True,
          auth_state=NO_AUTH_STATE),
      ocp(dest="bob", dest_exists=False, amount=(False, 5, "USD"),
          enforce_v2=True, auth_state=NO_AUTH_STATE),
      # native amount: V2 auth tail does not run
      ocp(enforce_v2=True, auth_state=NO_AUTH_STATE)])

case("offer_create_apply_reserve_fields",
     [["tecINSUFFICIENT_RESERVE", None, 0],
      ["tecDIR_FULL", None, 0],
      ["tesSUCCESS", {"flags": 1, "destination": "bob", "expiration": 100}, 1],
      ["tesSUCCESS", {"flags": 0, "destination": None, "expiration": None}, 1]],
     [offer_apply(999, 1000), offer_apply(1000, 1000, owner_dir_ok=False),
      offer_apply(1000, 1000, sell=True, dest="bob", expiration=100),
      offer_apply(1000, 1000, sell=False)])

case("cancel_offer_preflight",
     ["temMALFORMED", "tesSUCCESS", "temMALFORMED", "temMALFORMED",
      "tesSUCCESS"],
     [cancel_preflight([]), cancel_preflight(list(range(500))),
      cancel_preflight(list(range(501))), cancel_preflight([1, 2, 1]),
      cancel_preflight([1])])

case("cancel_offer_preclaim_permissions",
     ["tesSUCCESS", "tecNO_PERMISSION", "tesSUCCESS", "tesSUCCESS",
      "tesSUCCESS", "tecNO_PERMISSION", "tecNO_PERMISSION"],
     [cancel_preclaim("alice", [(False, True, False, "bob", None)]),
      cancel_preclaim("alice", [(True, False, False, "bob", None)]),
      cancel_preclaim("alice", [(True, True, True, "bob", None)]),
      cancel_preclaim("alice", [(True, True, False, "alice", None)]),
      cancel_preclaim("alice", [(True, True, False, "bob", "alice")]),
      cancel_preclaim("alice", [(True, True, False, "bob", "carol")]),
      cancel_preclaim("alice", [(True, True, False, "alice", None),
                                (True, True, False, "bob", None)])])

case("cancel_offer_apply_delete",
     [["tesSUCCESS", -2], ["tesSUCCESS", 0], ["tefBAD_LEDGER", -1]],
     [cancel_apply([(True, True), (False, True), (True, True)]),
      cancel_apply([(False, True)]),
      cancel_apply([(True, True), (True, False)])])

case("accept_preflight_modes_brokerfee",
     ["temMALFORMED", "tesSUCCESS", "tesSUCCESS", "tesSUCCESS",
      "temMALFORMED", "temMALFORMED", "temMALFORMED", "tesSUCCESS"],
     [accept_preflight(False, False, None), accept_preflight(True, False, None),
      accept_preflight(False, True, None), accept_preflight(True, True, None),
      accept_preflight(False, True, 5), accept_preflight(True, True, 0),
      accept_preflight(True, True, -5), accept_preflight(True, True, 5)])

case("accept_preclaim_offer_lookup",
     ["tecOBJECT_NOT_FOUND", "tecOBJECT_NOT_FOUND", "tecEXPIRED",
      "temBAD_OFFER", "tesSUCCESS", "tecEXPIRED"],
     [check_offer({"zero_id": True}), check_offer({"exists": False}),
      check_offer({"expired": True, "amount": -5}),
      check_offer({"amount": -5}),
      check_offer({"amount": -5}, neg_fix=False),
      # buy checked before sell (AcceptOffer.cpp:89-94)
      check_offer({"expired": True}) if check_offer({"expired": True}) != "tesSUCCESS"
      else check_offer({"exists": False})])

bo = {"token": "t1", "issue": "XRP", "owner": "buyer", "amount": 1000,
      "dest": None, "sell_flag": False}
so = {"token": "t1", "issue": "XRP", "owner": "seller", "amount": 900,
      "dest": None, "sell_flag": True}
case("accept_brokered_mismatch_order",
     ["tecNFTOKEN_BUY_SELL_MISMATCH", "tecNFTOKEN_BUY_SELL_MISMATCH",
      "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER", "tecINSUFFICIENT_PAYMENT",
      "tecNO_PERMISSION", "tecNFTOKEN_BUY_SELL_MISMATCH", "tesSUCCESS",
      "tecNFTOKEN_BUY_SELL_MISMATCH", "tecINSUFFICIENT_PAYMENT",
      "tecINSUFFICIENT_PAYMENT", "tesSUCCESS", "tecNO_LINE", "tecFROZEN",
      "tesSUCCESS"],
     [brokered_preclaim({**bo, "token": "t2"}, so, "broker", None),
      brokered_preclaim({**bo, "issue": "USD"}, so, "broker", None),
      brokered_preclaim(bo, {**so, "owner": "buyer"}, "broker", None),
      brokered_preclaim(bo, {**so, "amount": 1001}, "broker", None),
      brokered_preclaim({**bo, "dest": "seller"}, so, "broker", None),
      brokered_preclaim({**bo, "dest": "carol"}, so, "broker", None,
                        v1_2=False),
      brokered_preclaim({**bo, "dest": "seller"}, so, "broker", None,
                        v1_2=False),
      brokered_preclaim(bo, so, "broker", (50, "USD")),
      brokered_preclaim(bo, so, "broker", (1000, "XRP")),
      brokered_preclaim(bo, so, "broker", (101, "XRP")),
      brokered_preclaim(bo, so, "broker", (100, "XRP")),
      brokered_preclaim({**bo, "issue": "USD"}, {**so, "issue": "USD"},
                        "broker", (50, "USD"), broker_fee_native=False,
                        broker_v2=True,
                        broker_auth_state=dict(require_auth=True,
                                               line_exists=False)),
      brokered_preclaim({**bo, "issue": "USD"}, {**so, "issue": "USD"},
                        "broker", (50, "USD"), broker_fee_native=False,
                        broker_v2=True,
                        broker_deep_state=dict(deep_frozen=True)),
      # native broker fee: auth/deep tail does not run
      brokered_preclaim(bo, so, "broker", (50, "XRP"), broker_v2=True,
                        broker_auth_state=dict(require_auth=True,
                                               line_exists=False))])

case("accept_direct_buy_offer_checks",
     ["tecNFTOKEN_OFFER_TYPE_MISMATCH", "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER",
      "tecNO_PERMISSION", "tecNO_PERMISSION", "tecINSUFFICIENT_FUNDS",
      "tecNO_AUTH", "tecFROZEN", "tesSUCCESS", "tesSUCCESS", "tecNO_AUTH"],
     [buy_side_preclaim({**bo, "sell_flag": True}, "alice", False, True, True),
      buy_side_preclaim(bo, "buyer", False, True, True),
      buy_side_preclaim(bo, "alice", False, False, True),
      buy_side_preclaim({**bo, "dest": "carol"}, "alice", False, True, True),
      buy_side_preclaim(bo, "alice", False, True, False),
      buy_side_preclaim(bo, "alice", False, True, True, v2=True,
                        amount_native=False, buyer_auth_state=NO_AUTH_STATE),
      buy_side_preclaim(bo, "alice", False, True, True, v2=True,
                        amount_native=False,
                        acct_deep_state=dict(deep_frozen=True)),
      buy_side_preclaim({**bo, "dest": "carol"}, "broker", True, False, True),
      buy_side_preclaim(bo, "alice", False, True, True),
      # brokered: buyer auth still checked, acceptor auth/deep skipped
      buy_side_preclaim(bo, "broker", True, False, True, v2=True,
                        amount_native=False, buyer_auth_state=NO_AUTH_STATE)])

case("accept_direct_sell_offer_checks",
     ["tecNFTOKEN_OFFER_TYPE_MISMATCH", "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER",
      "tecNO_PERMISSION", "tecNO_PERMISSION", "tecINSUFFICIENT_FUNDS",
      "tecNO_AUTH", "tecFROZEN", "tesSUCCESS", "tesSUCCESS"],
     [sell_side_preclaim({**so, "sell_flag": False}, "alice", False, True, True),
      sell_side_preclaim(so, "seller", False, True, True),
      sell_side_preclaim(so, "alice", False, False, True),
      sell_side_preclaim({**so, "dest": "carol"}, "alice", False, True, True),
      sell_side_preclaim(so, "alice", False, True, False),
      sell_side_preclaim(so, "alice", False, True, True, v2=True,
                         amount_native=False, seller_auth_state=NO_AUTH_STATE),
      # deep-frozen seller: non-native only, no V2 needed
      sell_side_preclaim(so, "alice", False, True, True,
                         amount_native=False,
                         seller_deep_state=dict(deep_frozen=True)),
      # brokered: submitter funds not checked (funds_ok input True), dest skipped
      sell_side_preclaim({**so, "dest": "carol"}, "broker", True, True, True),
      sell_side_preclaim(so, "alice", False, True, True)])

case("accept_transferfee_trustline_gate",
     ["tecNO_LINE", "tesSUCCESS", "tesSUCCESS", "tecNO_AUTH",
      "tesSUCCESS", "tesSUCCESS", "tesSUCCESS", "tecFROZEN"],
     [accept_fee_trustline_gate(100, False, True, True, 0, "issuer", "USD",
                                False),
      accept_fee_trustline_gate(100, False, True, True, 0, "issuer", "issuer",
                                False),
      accept_fee_trustline_gate(100, False, True, True, TF["tfTrustLine"],
                                "issuer", "USD", False),
      accept_fee_trustline_gate(100, False, True, True, 0, "issuer", "USD",
                                True, auth_state=NO_AUTH_STATE),
      accept_fee_trustline_gate(100, True, True, True, 0, "issuer", "XRP",
                                False),
      accept_fee_trustline_gate(0, False, True, True, 0, "issuer", "USD",
                                False),
      accept_fee_trustline_gate(100, False, False, False, 0, "issuer", "USD",
                                False),
      accept_fee_trustline_gate(100, False, True, True, 0, "issuer", "USD",
                                True, deep_state=dict(deep_frozen=True))])

case("accept_direct_payout_arithmetic",
     [[100000, 900000], [0, 1000000], [0, 1000000], [0, 0],
      [500000, 500000], [0, 1000000]],
     [direct_payout(1000000, 10000, "seller", "buyer", "issuer"),
      direct_payout(1000000, 10000, "issuer", "buyer", "issuer"),
      direct_payout(1000000, 10000, "seller", "issuer", "issuer"),
      direct_payout(0, 10000, "seller", "buyer", "issuer"),
      direct_payout(1000000, 50000, "seller", "buyer", "issuer"),
      direct_payout(1000000, 0, "seller", "buyer", "issuer")])

case("accept_brokered_payout_arithmetic",
     [[50000, 95000, 855000], [0, 100000, 900000], [50000, 0, 950000],
      [50000, 0, 950000], [900000, 10000, 90000]],
     [brokered_payout(1000000, 50000, 10000, "seller", "buyer", "issuer"),
      brokered_payout(1000000, None, 10000, "seller", "buyer", "issuer"),
      brokered_payout(1000000, 50000, 10000, "issuer", "buyer", "issuer"),
      brokered_payout(1000000, 50000, 10000, "seller", "issuer", "issuer"),
      # broker fee below buy amount (fee >= buy is tecINSUFFICIENT_PAYMENT
      # in preclaim, so a fee equal to the buy amount is unreachable)
      brokered_payout(1000000, 900000, 10000, "seller", "buyer", "issuer")])

case("royalty_rate_rational",
     [[100000000, "1/10"], [500000000, "1/2"], [10000, "1/100000"],
      "3/100", 0],
     [transfer_fee_rate(10000), transfer_fee_rate(50000),
      transfer_fee_rate(1),
      str(royalty(3, 1000)),          # exact pre-canonicalisation fraction
      royalty(0, 50000)])

def accept_apply_order(bo_del, so_del):
    # AcceptOffer.cpp:524-608: delete buy, then sell, before payout/transfer
    steps = []
    if bo_del is not None:
        steps.append("delete-buy")
        if not bo_del:
            return [steps, "tecINTERNAL"]
    if so_del is not None:
        steps.append("delete-sell")
        if not so_del:
            return [steps, "tecINTERNAL"]
    steps += ["pay", "transfer"]
    return [steps, "tesSUCCESS"]
case("accept_cleanup_and_transfer_order",
     [[["delete-buy", "delete-sell", "pay", "transfer"], "tesSUCCESS"],
      [["delete-buy"], "tecINTERNAL"],
      [["delete-buy", "delete-sell"], "tecINTERNAL"],
      [["delete-sell", "pay", "transfer"], "tesSUCCESS"]],
     [accept_apply_order(True, True), accept_apply_order(False, True),
      accept_apply_order(True, False), accept_apply_order(None, True)])

def accept_buyer_reserve(fix_on, before, after, balance, reserve):
    # NFTokenAcceptOffer.cpp:454-471: gate only under fixNFTokenReserve
    if not fix_on:
        return "tesSUCCESS"
    return reserve_gate(before, after, balance, reserve)
case("accept_buyer_reserve",
     ["tecINSUFFICIENT_RESERVE", "tesSUCCESS", "tesSUCCESS", "tesSUCCESS"],
     [accept_buyer_reserve(True, 0, 1, 500, 1000),
      accept_buyer_reserve(True, 1, 1, 500, 1000),
      accept_buyer_reserve(True, 0, 1, 1000, 1000),
      accept_buyer_reserve(False, 0, 1, 0, 1000)])

case("burn_preclaim_authorization",
     ["tesSUCCESS", "tesSUCCESS", "tecNO_PERMISSION", "tecNO_PERMISSION",
      "tesSUCCESS", "tecNO_PERMISSION", "tecNO_ENTRY", "tesSUCCESS"],
     [burn_preclaim("alice", "alice", True, 0, "issuer"),
      burn_preclaim("issuer", "alice", True, TF["tfBurnable"], "issuer"),
      burn_preclaim("issuer", "alice", True, 0, "issuer"),
      burn_preclaim("carol", "alice", True, TF["tfBurnable"], "issuer"),
      burn_preclaim("minter", "alice", True, TF["tfBurnable"], "issuer",
                    minter="minter"),
      burn_preclaim("minter", "alice", True, 0, "issuer", minter="minter"),
      burn_preclaim("alice", "alice", False, TF["tfBurnable"], "issuer"),
      # issuer account absent: minter check skipped in source
      burn_preclaim("carol", "alice", True, TF["tfBurnable"], "issuer",
                    issuer_exists=False)])

case("burn_offer_cleanup_limits",
     [[500, 0, 100], [300, 200, 100], [10, 10, 0],
      "tesSUCCESS", "tefTOO_BIG", "tefTOO_BIG", "tesSUCCESS",
      [600, 600, 0]],
     [burn_cleanup(True, 600, 0), burn_cleanup(True, 300, 300),
      burn_cleanup(True, 10, 10),
      # notTooManyOffers boundary: 500 total passes, 501 is tefTOO_BIG
      burn_preclaim("alice", "alice", True, 0, "issuer", v1_2=False,
                    buy_offers=300, sell_offers=200),
      burn_preclaim("alice", "alice", True, 0, "issuer", v1_2=False,
                    buy_offers=300, sell_offers=201),
      burn_preclaim("alice", "alice", True, 0, "issuer", v1_2=False,
                    buy_offers=501, sell_offers=0),
      burn_preclaim("alice", "alice", True, 0, "issuer", v1_2=True,
                    buy_offers=300, sell_offers=201),
      burn_cleanup(False, 600, 600)])

case("modify_gates_preflight",
     ["temMALFORMED", "tesSUCCESS", "temMALFORMED", "tesSUCCESS",
      "temMALFORMED", "tesSUCCESS"],
     [modify_preflight(owner="alice"), modify_preflight(owner="bob"),
      modify_preflight(uri_len=0), modify_preflight(uri_len=256),
      modify_preflight(uri_len=257), modify_preflight(uri_len=None)])

case("modify_preclaim_authorization",
     ["tecNO_ENTRY", "tecNO_PERMISSION", "tesSUCCESS", "tesSUCCESS",
      "tecNO_PERMISSION", "tecINTERNAL", "tecNO_PERMISSION"],
     [modify_preclaim("issuer", False, TF["tfMutable"], "issuer"),
      modify_preclaim("issuer", True, 0, "issuer"),
      modify_preclaim("issuer", True, TF["tfMutable"], "issuer"),
      modify_preclaim("minter", True, TF["tfMutable"], "issuer",
                      minter="minter"),
      modify_preclaim("carol", True, TF["tfMutable"], "issuer"),
      modify_preclaim("carol", True, TF["tfMutable"], "issuer",
                      issuer_exists=False),
      # non-mutable fires before issuer/minter check
      modify_preclaim("carol", True, 0, "issuer", issuer_exists=False)])

case("modify_apply_uri",
     [["tesSUCCESS", "new-uri"], ["tesSUCCESS", None],
      ["tesSUCCESS", None], ["tecINTERNAL", "old"], ["tecINTERNAL", "old"]],
     [modify_apply(True, True, "new-uri", "old"),
      modify_apply(True, True, None, "old"),
      modify_apply(True, True, None, None),
      modify_apply(False, True, "new-uri", "old"),
      modify_apply(True, False, "new-uri", "old")])

case("trustline_authorized_helper",
     ["tesSUCCESS", "tecNO_ISSUER", "tesSUCCESS", "tecNO_LINE",
      "tecNO_AUTH", "tesSUCCESS", "tesSUCCESS", "tecNO_AUTH",
      "tesSUCCESS"],
     [trustline_authorized(False, False, False, True, False, False),
      trustline_authorized(True, False, False, True, False, False),
      trustline_authorized(True, True, True, True, False, False),
      trustline_authorized(True, True, False, True, False, False),
      trustline_authorized(True, True, False, True, True, False),
      trustline_authorized(True, True, False, True, True, True),
      trustline_authorized(True, True, False, False, False, False),
      # side selection: id > issuer reads low auth, else high auth
      trustline_authorized(True, True, False, True, True, True,
                           low_auth=False, high_auth=True, id_gt_issuer=True),
      trustline_authorized(True, True, False, True, True, True,
                           low_auth=False, high_auth=True,
                           id_gt_issuer=False)])

case("trustline_deep_frozen_helper",
     ["tesSUCCESS", "tecNO_ISSUER", "tesSUCCESS", "tesSUCCESS",
      "tecFROZEN", "tesSUCCESS", "tecFROZEN", "tecFROZEN", "tesSUCCESS"],
     [trustline_deep_frozen(False, False, False, True, True),
      trustline_deep_frozen(True, False, False, True, True),
      trustline_deep_frozen(True, True, True, True, True),
      trustline_deep_frozen(True, True, False, False, True),
      trustline_deep_frozen(True, True, False, True, True),
      trustline_deep_frozen(True, True, False, True, False),
      # either side deep-frozen counts
      trustline_deep_frozen(True, True, False, True, False,
                            low_deep=True, high_deep=False),
      trustline_deep_frozen(True, True, False, True, False,
                            low_deep=False, high_deep=True),
      trustline_deep_frozen(True, True, False, True, False,
                            low_deep=False, high_deep=False)])

case("expiration_semantics",
     [False, True, True, False],
     [has_expired(99, 100), has_expired(100, 100), has_expired(101, 100),
      has_expired(100, None)])

case("exact_result_codes",
     [-299, -298, -296, -292, -276, -273, -262, -199, -195, -192, -181,
      -179, 0, 103, 121, 124, 133, 134, 135, 137, 138, 139, 140, 141, 144, 148,
      154, 155, 156, 157, 158, 159, 160, 161],
     [CODES[k] for k in
      ["temMALFORMED", "temBAD_AMOUNT", "temBAD_EXPIRATION", "temBAD_OFFER",
       "temINVALID_FLAG", "temDISABLED", "temBAD_NFTOKEN_TRANSFER_FEE",
       "tefFAILURE", "tefBAD_LEDGER", "tefINTERNAL", "tefTOO_BIG",
       "tefNFTOKEN_IS_NOT_TRANSFERABLE", "tesSUCCESS", "tecUNFUNDED_OFFER",
       "tecDIR_FULL", "tecNO_DST", "tecNO_ISSUER", "tecNO_AUTH", "tecNO_LINE",
       "tecFROZEN", "tecNO_TARGET", "tecNO_PERMISSION", "tecNO_ENTRY",
       "tecINSUFFICIENT_RESERVE", "tecINTERNAL", "tecEXPIRED", "tecMAX_SEQUENCE_REACHED",
       "tecNO_SUITABLE_NFTOKEN_PAGE", "tecNFTOKEN_BUY_SELL_MISMATCH",
       "tecNFTOKEN_OFFER_TYPE_MISMATCH", "tecCANT_ACCEPT_OWN_NFTOKEN_OFFER",
       "tecINSUFFICIENT_FUNDS", "tecOBJECT_NOT_FOUND",
       "tecINSUFFICIENT_PAYMENT"]])

digest = hashlib.sha256(json.dumps(
    CONSTANTS, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
case("constants_canonical_sha256_full", EXPECTED_CONSTANTS_SHA256, digest)

out = {"cases": CASES, "constants_canonical_sha256": digest,
       "overall_pass": all(c["pass"] for c in CASES), "pinned_commit": PIN}
print(json.dumps(out, indent=2, sort_keys=True))
print("HARNESS %s: all %d cases passed" % (
    "PASS" if out["overall_pass"] else "FAIL", len(CASES)),
    file=sys.stderr)
sys.exit(0 if out["overall_pass"] else 1)

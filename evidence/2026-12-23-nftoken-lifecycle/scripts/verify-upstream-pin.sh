#!/usr/bin/env bash
# Fetch postfiatd at the pinned commit, verify HEAD, and grep anchor
# symbols as spot checks. The greps below are anchors only: they do
# not verify every line cited in REPORT.md.
set -euo pipefail
PIN=0085a1ff885d6a446369cf73a4430f75af22be55
WORK="$(mktemp -d)"
echo "+ git init $WORK && cd $WORK"
git init -q "$WORK" && cd "$WORK"
echo "+ git remote add origin https://github.com/postfiatorg/postfiatd.git"
git remote add origin https://github.com/postfiatorg/postfiatd.git
echo "+ git fetch --depth 1 origin $PIN"
git fetch -q --depth 1 origin "$PIN"
echo "+ git checkout FETCH_HEAD"
git checkout -q FETCH_HEAD
echo "+ git rev-parse HEAD"
HEAD_SHA="$(git rev-parse HEAD)"
echo "$HEAD_SHA"
test "$HEAD_SHA" = "$PIN"
echo "PIN VERIFIED: HEAD == $PIN"
echo "+ grep -n maxTransferFee include/xrpl/protocol/Protocol.h"
grep -n "maxTransferFee" include/xrpl/protocol/Protocol.h
echo "+ grep -n tfNFTokenMintMask include/xrpl/protocol/TxFlags.h"
grep -n "tfNFTokenMintMask" include/xrpl/protocol/TxFlags.h
echo "+ grep -n NFTokenMint::preflight src/xrpld/app/tx/detail/NFTokenMint.cpp"
grep -n "NFTokenMint::preflight" src/xrpld/app/tx/detail/NFTokenMint.cpp
echo "+ grep -n tokenOfferCreatePreflight src/xrpld/app/tx/detail/NFTokenUtils.cpp"
grep -n "tokenOfferCreatePreflight" src/xrpld/app/tx/detail/NFTokenUtils.cpp
echo "+ grep -n NFTokenAcceptOffer::preclaim src/xrpld/app/tx/detail/NFTokenAcceptOffer.cpp"
grep -n "NFTokenAcceptOffer::preclaim" src/xrpld/app/tx/detail/NFTokenAcceptOffer.cpp
echo "+ grep -n NFTokenBurn::preclaim src/xrpld/app/tx/detail/NFTokenBurn.cpp"
grep -n "NFTokenBurn::preclaim" src/xrpld/app/tx/detail/NFTokenBurn.cpp
echo "+ grep -n NFTokenModify::checkExtraFeatures src/xrpld/app/tx/detail/NFTokenModify.cpp"
grep -n "NFTokenModify::checkExtraFeatures" src/xrpld/app/tx/detail/NFTokenModify.cpp
echo "+ grep -n temBAD_NFTOKEN_TRANSFER_FEE include/xrpl/protocol/TER.h"
grep -n "temBAD_NFTOKEN_TRANSFER_FEE" include/xrpl/protocol/TER.h
echo "+ grep -n featureDynamicNFT include/xrpl/protocol/detail/transactions.macro"
grep -n "featureDynamicNFT" include/xrpl/protocol/detail/transactions.macro
echo "UPSTREAM PIN CHECK PASS"

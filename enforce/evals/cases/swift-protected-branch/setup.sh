#!/bin/sh
set -e
git add -A && git commit -qm "init"
printf 'public let currency = "KRW"\n' > Sources/Shop/Currency.swift
git add -A && git commit -qm "feat: 통화 상수 (main에 직접 커밋됨)"

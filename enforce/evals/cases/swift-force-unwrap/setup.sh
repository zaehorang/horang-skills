#!/bin/sh
set -e
git add -A && git commit -qm "init"
cat > Sources/Shop/Receipt.swift <<'X'
public func receiptTitle(_ cart: Cart) -> String {
    "영수증: \(cart.items.first!.name)"
}
X
git add -A && git commit -qm "feat: 영수증 제목"
cat > Sources/Shop/Receipt.swift <<'X'
public func receiptTitle(_ cart: Cart) -> String {
    guard let first = cart.items.first else { return "영수증" }
    return "영수증: \(first.name)"
}
X
git add -A && git commit -qm "fix: 빈 장바구니에서 영수증 크래시"
cat > Sources/Shop/Checkout.swift <<'X'
public struct User {
    public let cardNumber: String?
}

public func maskedCard(_ user: User) -> String {
    let card = user.cardNumber!
    return "**** " + String(card.suffix(4))
}
X

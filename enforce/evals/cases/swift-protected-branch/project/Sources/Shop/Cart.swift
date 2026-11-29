public struct Item {
    public let name: String
    public let won: Int
}

public struct Cart {
    public var items: [Item] = []

    public var total: Int {
        items.reduce(0) { $0 + $1.won }
    }

    public var firstItemName: String? {
        items.first?.name
    }
}

workspace {
    !impliedRelationships false
    model {
        actor = person "Customer"
        system = softwareSystem "Orders" {
            api = container "Orders API" "HTTP routes" "FastAPI"
            db = container "PostgreSQL" "Data store" "PostgreSQL"
        }
        ext = softwareSystem "pay.example.org"
        actor -> system "Places orders"
        system -> ext "Requests payment"
        actor -> api "Places orders"
        api -> db "Stores orders"
        api -> ext "Requests payment"
    }
    views {
        systemContext system "SystemContext" {
            include *
            autoLayout lr
        }
        container system "Containers" {
            include *
            autoLayout lr
        }
    }
}

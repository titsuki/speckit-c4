# C4 design

Design intent. Verify against the current implementation.

## System Context, Container and Component

```structurizr
// speckit-c4 {"features":[{"components":[["Order API","Checkout handler","Accepts checkout requests"],["Order API","Order service","Coordinates storage and payment"]],"elements":[["container","Order API"],["container","Order database"],["external","Payments"],["person","Customer"]],"key":"checkout","name":"Checkout","relationships":[["Checkout handler","Order service","Submits validated order"],["Customer","Checkout handler","Places order"],["Order service","Order database","Stores order"],["Order service","Payments","Requests payment"]],"system":"Shop"}]}
workspace {
    !impliedRelationships false
    model {
        nbf3763383aaf43 = person "Customer"
        n632e1c5839411a = softwareSystem "Payments"
        system = softwareSystem "Shop" {
            n8b3925ca8ad794 = container "Order API" {
                na7c98779a45db1 = component "Checkout handler" "Accepts checkout requests"
                n644387dc458dc9 = component "Order service" "Coordinates storage and payment"
            }
            n57596a6faacf74 = container "Order database"
        }
        na7c98779a45db1 -> n644387dc458dc9 "Submits validated order"
        nbf3763383aaf43 -> na7c98779a45db1 "Places order"
        nbf3763383aaf43 -> n8b3925ca8ad794 "Places order"
        nbf3763383aaf43 -> system "Places order"
        n8b3925ca8ad794 -> n57596a6faacf74 "Stores order"
        n8b3925ca8ad794 -> n632e1c5839411a "Requests payment"
        n644387dc458dc9 -> n57596a6faacf74 "Stores order"
        n644387dc458dc9 -> n632e1c5839411a "Requests payment"
        system -> n632e1c5839411a "Requests payment"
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
        component n8b3925ca8ad794 "Components_n8b3925ca8ad794" {
            include *
            autoLayout lr
        }
    }
}
```

## Checkout

System · Shop · Feature key · `checkout`

- Container · Order API
- Container · Order database
- External · Payments
- Person · Customer

| Container | Component | Responsibility |
| --- | --- | --- |
| Order API | Checkout handler | Accepts checkout requests |
| Order API | Order service | Coordinates storage and payment |

| From | To | Purpose |
| --- | --- | --- |
| Checkout handler | Order service | Submits validated order |
| Customer | Checkout handler | Places order |
| Order service | Order database | Stores order |
| Order service | Payments | Requests payment |

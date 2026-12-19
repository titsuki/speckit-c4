from buildzr.dsl import Workspace, Person, SoftwareSystem, Container, SystemContextView, ContainerView

with Workspace("Orders") as w:
    user = Person("Customer")
    payment = SoftwareSystem("Payment provider")
    with SoftwareSystem("Orders") as orders:
        api = Container("Order API", technology="Python")
        db = Container("Order storage", technology="PostgreSQL")
    user >> "Orders" >> orders
    orders >> "Charges" >> payment
    user >> "Places order" >> api
    api >> "Saves orders" >> db
    api >> "Charges" >> payment
    SystemContextView(orders, "Context", "System context")
    ContainerView(orders, "Containers", "Containers")
print(w.to_json())

# 注文処理の設計例

[元の設計](checkout.md) から出力した3つの図です。

## L1 · System Context

```mermaid
graph LR
  linkStyle default fill:#ffffff

  subgraph diagram ["System Context View: Shop"]
    style diagram fill:#ffffff,stroke:#ffffff

    1["<div style='font-weight: bold'>Customer</div><div style='font-size: 70%; margin-top: 0px'>[Person]</div>"]
    style 1 fill:#ffffff,stroke:#444444,color:#444444
    2["<div style='font-weight: bold'>Payments</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 2 fill:#ffffff,stroke:#444444,color:#444444
    3["<div style='font-weight: bold'>Shop</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 3 fill:#ffffff,stroke:#444444,color:#444444

    1-. "<div>Places order</div><div style='font-size: 70%'></div>" .->3
    3-. "<div>Requests payment</div><div style='font-size: 70%'></div>" .->2

  end
```

## L2 · Container

```mermaid
graph LR
  linkStyle default fill:#ffffff

  subgraph diagram ["Container View: Shop"]
    style diagram fill:#ffffff,stroke:#ffffff

    1["<div style='font-weight: bold'>Customer</div><div style='font-size: 70%; margin-top: 0px'>[Person]</div>"]
    style 1 fill:#ffffff,stroke:#444444,color:#444444
    2["<div style='font-weight: bold'>Payments</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 2 fill:#ffffff,stroke:#444444,color:#444444

    subgraph 3 ["Shop"]
      style 3 fill:#ffffff,stroke:#444444,color:#444444

      4["<div style='font-weight: bold'>Order API</div><div style='font-size: 70%; margin-top: 0px'>[Container]</div>"]
      style 4 fill:#ffffff,stroke:#444444,color:#444444
      7["<div style='font-weight: bold'>Order database</div><div style='font-size: 70%; margin-top: 0px'>[Container]</div>"]
      style 7 fill:#ffffff,stroke:#444444,color:#444444
    end

    1-. "<div>Places order</div><div style='font-size: 70%'></div>" .->4
    4-. "<div>Stores order</div><div style='font-size: 70%'></div>" .->7
    4-. "<div>Requests payment</div><div style='font-size: 70%'></div>" .->2

  end
```

## L3 · Component · Order API

```mermaid
graph LR
  linkStyle default fill:#ffffff

  subgraph diagram ["Component View: Shop - Order API"]
    style diagram fill:#ffffff,stroke:#ffffff

    1["<div style='font-weight: bold'>Customer</div><div style='font-size: 70%; margin-top: 0px'>[Person]</div>"]
    style 1 fill:#ffffff,stroke:#444444,color:#444444

    2["<div style='font-weight: bold'>Payments</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 2 fill:#ffffff,stroke:#444444,color:#444444

    subgraph 3 ["Shop"]
      style 3 fill:#ffffff,stroke:#444444,color:#444444

      subgraph 4 ["Order API"]
        style 4 fill:#ffffff,stroke:#444444,color:#444444

        5["<div style='font-weight: bold'>Checkout handler</div><div style='font-size: 70%; margin-top: 0px'>[Component]</div><div style='font-size: 80%; margin-top:10px'>Accepts checkout requests</div>"]
        style 5 fill:#ffffff,stroke:#444444,color:#444444
        6["<div style='font-weight: bold'>Order service</div><div style='font-size: 70%; margin-top: 0px'>[Component]</div><div style='font-size: 80%; margin-top:10px'>Coordinates storage and<br />payment</div>"]
        style 6 fill:#ffffff,stroke:#444444,color:#444444
      end

      7["<div style='font-weight: bold'>Order database</div><div style='font-size: 70%; margin-top: 0px'>[Container]</div>"]
      style 7 fill:#ffffff,stroke:#444444,color:#444444
    end

    6-. "<div>Stores order</div><div style='font-size: 70%'></div>" .->7
    6-. "<div>Requests payment</div><div style='font-size: 70%'></div>" .->2
    5-. "<div>Submits validated order</div><div style='font-size: 70%'></div>" .->6
    1-. "<div>Places order</div><div style='font-size: 70%'></div>" .->5

  end
```

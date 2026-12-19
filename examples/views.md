# 注文システムの出力例

## SystemContext

```mermaid
graph LR
  linkStyle default fill:#ffffff

  subgraph diagram ["System Context View: Order system"]
    style diagram fill:#ffffff,stroke:#ffffff

    1["<div style='font-weight: bold'>Form submitter</div><div style='font-size: 70%; margin-top: 0px'>[Person]</div>"]
    style 1 fill:#ffffff,stroke:#444444,color:#444444
    2["<div style='font-weight: bold'>Order system</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 2 fill:#ffffff,stroke:#444444,color:#444444
    5["<div style='font-weight: bold'>External payment</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 5 fill:#ffffff,stroke:#444444,color:#444444

    1-. "<div>Submits form</div><div style='font-size: 70%'></div>" .->2
    2-. "<div>Requests payment via POST</div><div style='font-size: 70%'></div>" .->5

  end
```

## Containers

```mermaid
graph LR
  linkStyle default fill:#ffffff

  subgraph diagram ["Container View: Order system"]
    style diagram fill:#ffffff,stroke:#ffffff

    1["<div style='font-weight: bold'>Form submitter</div><div style='font-size: 70%; margin-top: 0px'>[Person]</div>"]
    style 1 fill:#ffffff,stroke:#444444,color:#444444
    5["<div style='font-weight: bold'>External payment</div><div style='font-size: 70%; margin-top: 0px'>[Software System]</div>"]
    style 5 fill:#ffffff,stroke:#444444,color:#444444

    subgraph 2 ["Order system"]
      style 2 fill:#ffffff,stroke:#444444,color:#444444

      3["<div style='font-weight: bold'>Web API</div><div style='font-size: 70%; margin-top: 0px'>[Container: FastAPI]</div><div style='font-size: 80%; margin-top:10px'>HTTP routes</div>"]
      style 3 fill:#ffffff,stroke:#444444,color:#444444
      4["<div style='font-weight: bold'>PostgreSQL</div><div style='font-size: 70%; margin-top: 0px'>[Container: PostgreSQL]</div><div style='font-size: 80%; margin-top:10px'>Data store</div>"]
      style 4 fill:#ffffff,stroke:#444444,color:#444444
    end

    3-. "<div>Requests payment via POST</div><div style='font-size: 70%'></div>" .->5
    1-. "<div>Submits form</div><div style='font-size: 70%'></div>" .->3
    3-. "<div>Inserts records</div><div style='font-size: 70%'></div>" .->4

  end
```

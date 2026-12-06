*** Settings ***
Documentation    An order placed through the API is persisted, published, exported and visible to users.

Resource         features/orders/orders.resource

Test Tags        regression


*** Test Cases ***
Placed Order Flows Through Every Channel
    ${order} =    A Valid Order Is Placed    amount=${120.50}    currency=EUR
    Order Created Event Should Be Published    ${order}
    Order Should Be Persisted    ${order}
    Order Report Should Be Valid    ${order}
    Order Should Be Visible In The UI    ${order}

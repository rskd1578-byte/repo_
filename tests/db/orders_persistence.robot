*** Settings ***
Documentation    Orders are persisted with the expected state.

Resource         domain/orders.resource

Test Tags        owner-orders-team


*** Test Cases ***
Created Order Is Persisted
    [Tags]    smoke    regression
    ${order}=    A Valid Order Is Placed
    Order Should Be Persisted    ${order}

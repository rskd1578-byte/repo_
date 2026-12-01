*** Settings ***
Documentation    Order report XML export.

Resource         domain/orders.resource

Test Tags        owner-orders-team


*** Test Cases ***
Order Report Is Valid Against XSD
    [Tags]    smoke    regression
    ${order}=    A Valid Order Is Placed    currency=INR
    Order Report Should Be Valid    ${order}

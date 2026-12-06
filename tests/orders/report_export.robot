*** Settings ***
Documentation    Order report XML export, validated against its XSD.

Resource         features/orders/orders.resource

Test Tags        files    regression


*** Test Cases ***
Order Report Is Valid Against XSD
    [Tags]    smoke
    ${order} =    A Valid Order Is Placed    currency=INR
    Order Report Should Be Valid    ${order}

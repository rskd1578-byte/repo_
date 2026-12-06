*** Settings ***
Documentation    Orders API: create, read, validation errors.

Resource         features/orders/orders.resource

Test Tags        api    regression


*** Test Cases ***
Created Order Can Be Read Back
    [Tags]    smoke
    ${order} =    A Valid Order Is Placed
    Order Should Have Status    ${order}[id]    CREATED

Order For Unknown Id Returns 404
    Unknown Order Should Not Be Found

Invalid Orders Are Rejected With Problem Details
    [Documentation]    Data-driven negative cases against one validation keyword.
    [Template]    Placing The Order Should Be Rejected
    amount must be > 0    amount=${0}
    amount must be > 0    amount=${-5}
    currency must be one of    currency=GBP
    customerId is required    customer_id=${EMPTY}

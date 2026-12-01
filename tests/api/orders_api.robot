*** Settings ***
Documentation    Orders API: create, read, validation errors.

Resource         domain/orders.resource

Test Tags        regression    owner-orders-team


*** Test Cases ***
Created Order Can Be Read Back
    [Tags]    smoke
    ${order}=    A Valid Order Is Placed
    Order Should Have Status    ${order}[id]    CREATED

Order For Unknown Id Returns 404
    ${resp}=    GET Order    00000000-0000-0000-0000-000000000000    expected_status=404
    Should Be Equal    ${resp.json()}[status]    ${404}

Invalid Orders Are Rejected With Problem Details
    [Documentation]    Data-driven negative cases against one validation keyword.
    [Template]    Placing The Order Should Be Rejected
    amount must be > 0    amount=${0}
    amount must be > 0    amount=${-5}
    currency must be one of    currency=GBP
    customerId is required    customer_id=${EMPTY}

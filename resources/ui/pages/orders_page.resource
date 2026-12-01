*** Settings ***
Documentation    Page object: Orders overview.

Library          String
Resource         ui/browser.resource


*** Variables ***
${ORDERS_TITLE}    css=[data-testid="page-title"]
${ORDER_ROW}       css=#orders tr[data-order-id="{id}"]


*** Keywords ***
Orders Page Should Be Open
    [Documentation]    The current page is the Orders overview.
    Get Url    *=    /orders
    Get Text    ${ORDERS_TITLE}    ==    Orders

Order Row Should Show Status
    [Documentation]    The row for the order shows the given status.
    [Arguments]    ${order_id}    ${status}
    ${row}=    Format String    ${ORDER_ROW}    id=${order_id}
    Get Text    ${row} >> css=td.status    ==    ${status}

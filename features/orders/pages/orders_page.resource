*** Settings ***
Documentation    Page object (adapter): the orders overview. Private to the orders feature.
...              Returns state; the only check here is the page invariant in Open Orders Page.

Library          String
Resource         core/browser.resource


*** Variables ***
${ORDERS_TITLE}    css=[data-testid="page-title"]
${ORDER_ROW}       css=#orders tr[data-order-id="{id}"]


*** Keywords ***
Open Orders Page
    [Documentation]    Navigates to /orders and checks the page invariant (its title).
    Go To    ${UI}[base_url]/orders
    Get Text    ${ORDERS_TITLE}    ==    Orders

Get Order Row Status
    [Documentation]    Returns the status shown in the row for this order (fails if the row is missing).
    [Arguments]    ${order_id}
    ${row} =    Format String    ${ORDER_ROW}    id=${order_id}
    ${status} =    Get Text    ${row} >> css=td.status
    RETURN    ${status}

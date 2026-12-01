*** Settings ***
Documentation    Service object for the Orders REST API.
...              One keyword per endpoint. Returns the raw response; NO business assertions here,
...              so negative tests can reuse the same keywords.

Library          RequestsLibrary
Resource         common/setup.resource


*** Variables ***
${ORDERS_SESSION}    orders-api


*** Keywords ***
Open Orders API Session
    [Documentation]    Basic-auth session to the Orders API, reused by every API keyword in the suite.
    Required Secret Should Be Set    APP_USER
    Required Secret Should Be Set    APP_PASSWORD
    VAR    @{auth}=    ${APP_USER}    ${APP_PASSWORD}
    VAR    &{headers}=    Accept=application/json
    Create Session    ${ORDERS_SESSION}    ${API}[base_url]    auth=${auth}    timeout=${API}[timeout]
    ...    headers=${headers}

Close API Sessions
    [Documentation]    Suite teardown counterpart of Open Orders API Session.
    Delete All Sessions

POST Order
    [Documentation]    POST /api/orders. Returns the response; pass expected_status to assert the HTTP code.
    [Arguments]    ${payload}    ${expected_status}=any
    ${resp}=    POST On Session    ${ORDERS_SESSION}    /api/orders    json=${payload}
    ...    expected_status=${expected_status}
    RETURN    ${resp}

GET Order
    [Documentation]    GET /api/orders/{id}. Returns the response.
    [Arguments]    ${order_id}    ${expected_status}=any
    ${resp}=    GET On Session    ${ORDERS_SESSION}    /api/orders/${order_id}    expected_status=${expected_status}
    RETURN    ${resp}

GET Order Report
    [Documentation]    GET /api/orders/{id}/report.xml. Returns the response (body bytes in the response's content attribute).
    [Arguments]    ${order_id}    ${expected_status}=any
    VAR    &{headers}=    Accept=application/xml
    ${resp}=    GET On Session    ${ORDERS_SESSION}    /api/orders/${order_id}/report.xml
    ...    expected_status=${expected_status}    headers=${headers}
    RETURN    ${resp}

*** Settings ***
Documentation    Service object (adapter, Fowler's Gateway) for the Orders REST API. Private to the feature.
...              One keyword per endpoint. Returns the raw response; no business assertions here,
...              so negative tests can reuse the same keywords.

Library          RequestsLibrary
Resource         core/api_session.resource


*** Keywords ***
POST Order
    [Documentation]    POST /api/orders. Returns the response; pass expected_status to assert the HTTP code.
    [Arguments]    ${payload}    ${expected_status}=any
    ${resp} =    POST On Session    ${API_SESSION}    /api/orders    json=${payload}
    ...    expected_status=${expected_status}
    RETURN    ${resp}

GET Order
    [Documentation]    GET /api/orders/{id}. Returns the response.
    [Arguments]    ${order_id}    ${expected_status}=any
    ${resp} =    GET On Session    ${API_SESSION}    /api/orders/${order_id}    expected_status=${expected_status}
    RETURN    ${resp}

GET Order Report
    [Documentation]    GET /api/orders/{id}/report.xml. Returns the response (XML bytes in its content).
    [Arguments]    ${order_id}    ${expected_status}=any
    VAR    &{headers} =    Accept=application/xml
    ${resp} =    GET On Session    ${API_SESSION}    /api/orders/${order_id}/report.xml
    ...    expected_status=${expected_status}    headers=${headers}
    RETURN    ${resp}

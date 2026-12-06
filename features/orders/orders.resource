*** Settings ***
Documentation    PUBLIC keywords of the orders feature (its use cases): the vocabulary tests are written in.
...              Composes the feature's private adapters (api, db, pages) and qa_lib. Tests and other
...              features import only this file.

Library          qa_lib.QaLibrary
Resource         features/orders/api.resource
Resource         features/orders/db.resource
Resource         features/orders/pages/orders_page.resource
Resource         features/auth/auth.resource


*** Keywords ***
A Valid Order Is Placed
    [Documentation]    Creates an order via the API and returns its JSON body (a plain dict).
    [Arguments]    &{overrides}
    ${payload} =    Build Order Payload    &{overrides}
    ${resp} =    POST Order    ${payload}    expected_status=201
    ${schema} =    Feature File    orders    schemas/order.schema.json
    Json Should Match Schema    ${resp.json()}    ${schema}
    RETURN    ${resp.json()}

Placing The Order Should Be Rejected
    [Documentation]    Posts an invalid order and expects HTTP 400 problem+json containing the detail text.
    [Arguments]    ${expected_detail}    &{overrides}
    ${payload} =    Build Order Payload    &{overrides}
    ${resp} =    POST Order    ${payload}    expected_status=400
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json
    Should Contain    ${resp.json()}[detail]    ${expected_detail}

Order Details
    [Documentation]    Reads an existing order through the API and returns it as a plain dict.
    [Arguments]    ${order_id}
    ${resp} =    GET Order    ${order_id}    expected_status=200
    RETURN    ${resp.json()}

Order Should Have Status
    [Documentation]    Reads the order back through the API and checks its status.
    [Arguments]    ${order_id}    ${status}
    ${order} =    Order Details    ${order_id}
    Should Be Equal    ${order}[status]    ${status}

Unknown Order Should Not Be Found
    [Documentation]    GET of a non-existent order returns 404 problem+json.
    ${resp} =    GET Order    00000000-0000-0000-0000-000000000000    expected_status=404
    Should Be Equal    ${resp.json()}[status]    ${404}

Order Report Should Be Valid
    [Documentation]    Fetches the XML export, validates it against the XSD and checks key values.
    [Arguments]    ${order}
    ${resp} =    GET Order Report    ${order}[id]    expected_status=200
    ${xsd} =    Feature File    orders    xsd/order_report.xsd
    Xml Should Be Valid Against Xsd    ${resp.content}    ${xsd}
    ${order_id} =    Get Xml Value    ${resp.content}    /r:OrderReport/r:OrderId
    ${currency} =    Get Xml Value    ${resp.content}    /r:OrderReport/r:Amount/@currency
    Should Be Equal    ${order_id}    ${order}[id]
    Should Be Equal    ${currency}    ${order}[currency]

Order Should Be Persisted
    [Documentation]    Exactly one stored row for the order, with the status the API reported.
    [Arguments]    ${order}
    ${statuses} =    Get Stored Order Statuses    ${order}[id]
    Should Be Equal    ${statuses}    ${{ [$order['status']] }}

Order Created Event Should Be Published
    [Documentation]    An OrderCreated event for this order arrives (needs Start Listening For Events in setup).
    [Arguments]    ${order}
    Wait For Event    timeout=10    type=OrderCreated    orderId=${order}[id]    customerId=${order}[customerId]

Order Should Be Visible In The UI
    [Documentation]    Signs in, opens the orders overview and finds the order with its current status.
    [Arguments]    ${order}
    User Signs In
    Open Orders Page
    ${status} =    Get Order Row Status    ${order}[id]
    Should Be Equal    ${status}    ${order}[status]

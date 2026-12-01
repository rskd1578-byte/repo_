*** Settings ***
Documentation    Business-level keywords for the Orders domain: the vocabulary test cases are written in.
...              Composes the technical layers (api/, ui/, db/, qa_lib). Tests import THIS, not the layers.

Library          qa_lib.QaLibrary
Resource         api/orders_api.resource
Resource         db/orders_db.resource
Resource         ui/browser.resource
Resource         ui/pages/login_page.resource
Resource         ui/pages/orders_page.resource


*** Keywords ***
A Valid Order Is Placed
    [Documentation]    Creates an order via the API and returns its JSON body.
    [Arguments]    &{overrides}
    ${payload}=    Build Order Payload    &{overrides}
    ${resp}=    POST Order    ${payload}    expected_status=201
    Json Should Match Schema    ${resp.json()}    ${DATA_DIR}/schemas/order.schema.json
    RETURN    ${resp.json()}

Placing The Order Should Be Rejected
    [Documentation]    Posts an invalid order and expects HTTP 400 problem+json containing the detail text.
    [Arguments]    ${expected_detail}    &{overrides}
    ${payload}=    Build Order Payload    &{overrides}
    ${resp}=    POST Order    ${payload}    expected_status=400
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json
    Should Contain    ${resp.json()}[detail]    ${expected_detail}

Order Should Have Status
    [Documentation]    Reads the order back through the API and checks its status.
    [Arguments]    ${order_id}    ${status}
    ${resp}=    GET Order    ${order_id}    expected_status=200
    Should Be Equal    ${resp.json()}[status]    ${status}

Order Report Should Be Valid
    [Documentation]    Fetches the XML export, validates it against the XSD and checks key values.
    [Arguments]    ${order}
    ${resp}=    GET Order Report    ${order}[id]    expected_status=200
    Xml Should Be Valid Against Xsd    ${resp.content}    ${DATA_DIR}/xsd/order_report.xsd
    ${order_id}=    Get Xml Value    ${resp.content}    /r:OrderReport/r:OrderId
    ${currency}=    Get Xml Value    ${resp.content}    /r:OrderReport/r:Amount/@currency
    Should Be Equal    ${order_id}    ${order}[id]
    Should Be Equal    ${currency}    ${order}[currency]

Order Should Be Persisted
    [Documentation]    The order is stored with the status the API reported.
    [Arguments]    ${order}
    Order Row Should Exist    ${order}[id]    ${order}[status]

Order Created Event Should Be Published
    [Documentation]    An OrderCreated event for this order arrives (needs Start Listening For Events in setup).
    [Arguments]    ${order}
    Wait For Event    timeout=10    type=OrderCreated    orderId=${order}[id]    customerId=${order}[customerId]

User Signs In
    [Documentation]    Signs in with the configured test user and lands on the Orders page.
    Open Login Page
    Submit Credentials    ${APP_USER}    ${APP_PASSWORD}
    Orders Page Should Be Open

Order Should Be Visible In The UI
    [Documentation]    Signs in and finds the order in the overview with its current status.
    [Arguments]    ${order}
    User Signs In
    Order Row Should Show Status    ${order}[id]    ${order}[status]

*** Settings ***
Documentation    Every API endpoint rejects anonymous calls. Add new endpoints to the table.

Library          RequestsLibrary

Test Template    Anonymous Request Should Be Rejected

Test Tags        regression    security    owner-orders-team


*** Test Cases ***    METHOD    PATH
Get Order Requires Credentials    GET    /api/orders/any-id
Create Order Requires Credentials    POST    /api/orders
Get Import Requires Credentials    GET    /api/imports/any-id
Search Imports Requires Credentials    GET    /api/imports?reference=x
Upload Import Requires Credentials    POST    /api/imports


*** Keywords ***
Anonymous Request Should Be Rejected
    [Documentation]    Sends the request without an Authorization header and expects 401 problem+json.
    [Arguments]    ${method}    ${path}
    ${resp}=    Run Keyword    ${method}    ${API}[base_url]${path}    expected_status=401
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json

*** Settings ***
Documentation    Imports API protocol behaviour: status codes, headers, resource contract.
...              Business outcomes of imports are covered in tests/imports; this suite is about HTTP.

Library          OperatingSystem
Resource         domain/imports.resource

Test Tags        regression    owner-orders-team


*** Test Cases ***
Accepted Upload Returns 202 With Location And Contract-Valid Body
    [Tags]    smoke
    ${case}=    Load Test Case    order_imports    valid_single_order
    ${file}=    Create XML Input File    ${case}
    ${resp}=    POST Import File    ${file}    expected_status=202
    Should Be Equal    ${resp.headers}[Location]    /api/imports/${resp.json()}[id]
    Json Should Match Schema    ${resp.json()}    ${DATA_DIR}/schemas/import.schema.json
    Should Be Equal    ${resp.json()}[reference]    ${case}[reference]

Same Import Reference Twice Is Rejected With 409
    ${case}=    Load Test Case    order_imports    valid_single_order
    ${file}=    Create XML Input File    ${case}
    POST Import File    ${file}    expected_status=202
    ${resp}=    POST Import File    ${file}    expected_status=409
    Should Contain    ${resp.json()}[detail]    ${case}[reference]

Unsupported File Type Is Rejected With 415
    ${dir}=    Test Workdir
    Create File    ${dir}/orders.txt    not an import
    ${resp}=    POST Import File    ${dir}/orders.txt    expected_status=415
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json

Empty File Is Rejected With 400
    ${dir}=    Test Workdir
    Create File    ${dir}/empty.xml
    POST Import File    ${dir}/empty.xml    expected_status=400

File Over The Size Limit Is Rejected With 413
    ${dir}=    Test Workdir
    ${big}=    Evaluate    "x" * 1_100_000
    Create File    ${dir}/big.xml    ${big}
    POST Import File    ${dir}/big.xml    expected_status=413

Unknown Import Returns 404
    ${resp}=    GET Import    00000000-0000-0000-0000-000000000000    expected_status=404
    Should Be Equal    ${resp.json()}[status]    ${404}

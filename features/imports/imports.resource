*** Settings ***
Documentation    PUBLIC keywords of the imports feature (its use cases), for every input channel.
...
...              Every channel follows the same four steps, so a case from data/datasets/order_imports.yaml
...              behaves identically whichever way it enters the system:
...              1. Load Test Case          -> case with unique reference and customers (parallel-safe)
...              2. Create <format> file    -> written to this test's own folder, linked in the log
...              3. Deliver it              -> upload API or email
...              4. Import Should Match Case -> status, errors, and every created order checked field by field

Library          qa_lib.QaLibrary
Resource         features/imports/api.resource
Resource         features/orders/orders.resource


*** Variables ***
${IMPORT_DATASET}    imports/order_imports


*** Keywords ***
# ----------------------------------------------------------------- channel templates (used by [Template])
Import Via XML Upload Should Behave As Catalogued
    [Documentation]    Generates the case as XML, uploads it and checks the outcome the catalogue expects.
    [Arguments]    ${case_name}
    ${case} =    Load Test Case    ${IMPORT_DATASET}    ${case_name}
    ${file} =    Create XML Input File    ${case}    imports/order_import.xml.j2    imports/order_import.xsd
    ${import} =    File Is Uploaded And Processed    ${file}
    Import Should Match Case    ${import}    ${case}

Import Via Excel Upload Should Behave As Catalogued
    [Documentation]    Generates the case from the Excel template, uploads it and checks the expected outcome.
    [Arguments]    ${case_name}
    ${case} =    Load Test Case    ${IMPORT_DATASET}    ${case_name}
    ${file} =    Create Excel Input File    ${case}    imports/order_import.xlsx
    ${import} =    File Is Uploaded And Processed    ${file}
    Import Should Match Case    ${import}    ${case}

Import Via Email Should Behave As Catalogued
    [Documentation]    Sends the case as an XML attachment to the ingest mailbox and checks the expected outcome.
    ...    The import is found by the unique reference inside the file, never by "latest email".
    [Arguments]    ${case_name}
    ${case} =    Load Test Case    ${IMPORT_DATASET}    ${case_name}
    ${file} =    Create XML Input File    ${case}    imports/order_import.xml.j2    imports/order_import.xsd
    Send Email With Attachment    ${EMAIL}    ${file}    subject=Order import ${case}[reference]
    ${import_id} =    Wait Until Keyword Succeeds    ${IMPORTS}[timeout]    ${IMPORTS}[poll_interval]
    ...    Import With Reference Should Exist    ${case}[reference]
    ${import} =    Import Should Finish    ${import_id}
    Should Be Equal    ${import}[source]    email
    Import Should Match Case    ${import}    ${case}

Sample File Should Be Rejected
    [Documentation]    Uploads a static sample (with a unique reference substituted) and expects REJECTED.
    [Arguments]    ${sample}    ${expected_error}
    ${reference} =    Unique Id    imp
    ${file} =    Copy Sample Input    imports/${sample}    reference=${reference}
    ${import} =    File Is Uploaded And Processed    ${file}
    Should Be Equal    ${import}[status]    REJECTED
    Should Contain    ${import}[errors][0]    ${expected_error}

# ----------------------------------------------------------------- protocol-level use cases (tests/imports/api.robot)

Valid Upload Should Be Accepted With Location
    [Documentation]    202 Accepted, Location header and a contract-valid body for a valid file.
    ${case} =    Load Test Case    ${IMPORT_DATASET}    valid_single_order
    ${file} =    Create XML Input File    ${case}    imports/order_import.xml.j2    imports/order_import.xsd
    ${resp} =    POST Import File    ${file}    expected_status=202
    Should Be Equal    ${resp.headers}[Location]    /api/imports/${resp.json()}[id]
    ${schema} =    Feature File    imports    schemas/import.schema.json
    Json Should Match Schema    ${resp.json()}    ${schema}
    Should Be Equal    ${resp.json()}[reference]    ${case}[reference]

Duplicate Upload Should Be Rejected
    [Documentation]    The same import reference twice: first 202, then 409 naming the reference.
    ${case} =    Load Test Case    ${IMPORT_DATASET}    valid_single_order
    ${file} =    Create XML Input File    ${case}    imports/order_import.xml.j2    imports/order_import.xsd
    POST Import File    ${file}    expected_status=202
    ${resp} =    POST Import File    ${file}    expected_status=409
    Should Contain    ${resp.json()}[detail]    ${case}[reference]

Upload Should Be Refused With Status
    [Documentation]    Writes ``content`` to ``filename`` in the test folder, uploads it, expects ``status``.
    [Arguments]    ${filename}    ${content}    ${status}
    ${path} =    Write Test File    ${filename}    ${content}
    ${resp} =    POST Import File    ${path}    expected_status=${status}
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json

Unknown Import Should Not Be Found
    [Documentation]    GET of a non-existent import returns 404 problem+json.
    ${resp} =    GET Import    00000000-0000-0000-0000-000000000000    expected_status=404
    Should Be Equal    ${resp.json()}[status]    ${404}

# ----------------------------------------------------------------- building blocks

File Is Uploaded And Processed
    [Documentation]    Uploads a file (expects 202 Accepted) and waits until processing has finished.
    [Arguments]    ${file}
    ${resp} =    POST Import File    ${file}    expected_status=202
    Should Be Equal    ${resp.json()}[status]    PROCESSING
    ${import} =    Import Should Finish    ${resp.json()}[id]
    RETURN    ${import}

Import Should Finish
    [Documentation]    Polls the import until it leaves PROCESSING (bounded by ${IMPORTS}[timeout]); returns it.
    [Arguments]    ${import_id}
    ${import} =    Wait Until Keyword Succeeds    ${IMPORTS}[timeout]    ${IMPORTS}[poll_interval]
    ...    Import Should Not Be Processing    ${import_id}
    RETURN    ${import}

Import Should Not Be Processing
    [Documentation]    One poll. Fails while the import is still PROCESSING, so the caller retries.
    [Arguments]    ${import_id}
    ${resp} =    GET Import    ${import_id}    expected_status=200
    Should Not Be Equal    ${resp.json()}[status]    PROCESSING    msg=Import ${import_id} still processing
    RETURN    ${resp.json()}

Import With Reference Should Exist
    [Documentation]    One poll. Fails until exactly one import with this reference exists; returns its id.
    [Arguments]    ${reference}
    ${resp} =    GET Imports By Reference    ${reference}
    Length Should Be    ${resp.json()}    1    msg=No import with reference ${reference} yet
    RETURN    ${resp.json()}[0][id]

Import Should Match Case
    [Documentation]    Status, error text and created orders must match ``expect`` in the catalogue.
    ...    For completed imports every created order is read back (via the orders feature) and compared
    ...    field by field with the input.
    [Arguments]    ${import}    ${case}
    VAR    ${expect} =    ${case}[expect]
    Should Be Equal    ${import}[status]    ${expect}[status]    msg=Import status for case ${case}[name]: ${import}
    Length Should Be    ${import}[createdOrderIds]    ${expect}[created]
    IF    'error' in $expect
        Should Contain    ${import}[errors][0]    ${expect}[error]
    END
    FOR    ${order_id}    ${expected}    IN ZIP    ${import}[createdOrderIds]    ${case}[orders]
        ${order} =    Order Details    ${order_id}
        Should Be Equal    ${order}[customerId]    ${expected}[customer]
        Should Be Equal As Numbers    ${order}[amount]    ${expected}[amount]
        Should Be Equal    ${order}[currency]    ${expected}[currency]
    END

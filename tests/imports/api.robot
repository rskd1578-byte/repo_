*** Settings ***
Documentation    Imports API protocol behaviour: status codes, headers, resource contract.
...              Business outcomes of imports are covered by the channel suites next to this one.

Resource         features/imports/imports.resource

Test Tags        api    regression


*** Test Cases ***
Accepted Upload Returns 202 With Location And Contract-Valid Body
    [Tags]    smoke
    Valid Upload Should Be Accepted With Location

Same Import Reference Twice Is Rejected With 409
    Duplicate Upload Should Be Rejected

Invalid Uploads Are Refused
    [Template]    Upload Should Be Refused With Status
    orders.txt    not an import    415
    empty.xml    ${EMPTY}    400
    big.xml    ${{ "x" * 1_100_000 }}    413

Unknown Import Returns 404
    Unknown Import Should Not Be Found

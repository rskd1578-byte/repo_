*** Settings ***
Documentation    Order import by XML upload. Generated cases from the catalogue, plus static negative samples.

Resource         domain/imports.resource

Test Template    Import Via XML Upload Should Behave As Catalogued

Test Tags        regression    channel-xml    owner-orders-team


*** Test Cases ***    CASE
Single Valid Order Is Imported
    [Tags]    smoke
    valid_single_order
Several Orders In Mixed Currencies Are Imported
    valid_multi_order
File With One Negative Amount Is Rejected Entirely
    negative_amount
Unsupported Currency Is Rejected
    unsupported_currency
Missing Customer Is Rejected
    missing_customer
Malformed XML Is Rejected
    [Template]    Sample File Should Be Rejected
    malformed.xml    malformed XML
XML Violating The Schema Is Rejected
    [Template]    Sample File Should Be Rejected
    wrong_namespace.xml    schema violation

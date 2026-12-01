*** Settings ***
Documentation    Order import by Excel upload (template: data/inputs/templates/order_import.xlsx).

Resource         domain/imports.resource

Test Template    Import Via Excel Upload Should Behave As Catalogued

Test Tags        regression    channel-excel    owner-orders-team


*** Test Cases ***    CASE
Single Valid Order Is Imported
    [Tags]    smoke
    valid_single_order
Several Orders In Mixed Currencies Are Imported
    valid_multi_order
File With One Negative Amount Is Rejected Entirely
    negative_amount
Missing Customer Is Rejected
    missing_customer

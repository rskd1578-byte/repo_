*** Settings ***
Documentation    Order import by Excel upload (template: features/imports/data/templates/order_import.xlsx).

Resource         features/imports/imports.resource

Test Template    Import Via Excel Upload Should Behave As Catalogued

Test Tags        api    regression    channel-excel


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

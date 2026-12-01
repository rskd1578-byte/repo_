*** Settings ***
Documentation    Order import by email: XML attached to a message sent to the ingest mailbox.
...              Slower on real environments (mailbox polling), so only the cases that prove the channel.

Resource         domain/imports.resource

Test Template    Import Via Email Should Behave As Catalogued

Test Tags        regression    channel-email    owner-orders-team


*** Test Cases ***    CASE
Emailed Valid File Is Imported
    [Tags]    smoke
    valid_single_order
Emailed File With Several Orders Is Imported
    valid_multi_order
Emailed Invalid File Is Rejected
    negative_amount

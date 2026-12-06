*** Settings ***
Documentation     Orders are persisted with the expected state (read-only DB checks).

Resource          features/orders/orders.resource

Suite Setup       Connect To Orders Database
Suite Teardown    Disconnect From Orders Database

Test Tags         db    regression


*** Test Cases ***
Created Order Is Persisted
    [Tags]    smoke
    ${order} =    A Valid Order Is Placed
    Order Should Be Persisted    ${order}

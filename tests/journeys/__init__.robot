*** Settings ***
Documentation     Cross-feature user journeys (end-to-end). Few, slow, high value: keep this folder small.
...               The only test folder allowed to use several features' public resources.

Resource          core/api_session.resource
Resource          core/browser.resource
Resource          features/orders/orders.resource

Suite Setup       Run Keywords    Open API Session    AND    Connect To Orders Database
...                   AND    Open Application Browser
Suite Teardown    Run Keywords    Close Application Browser    AND    Disconnect From Orders Database
...                   AND    Close API Session
Test Setup        Run Keywords    Open Fresh Context    AND    Start Listening For Events    ${MESSAGING}

Test Tags         e2e    owner-orders-team

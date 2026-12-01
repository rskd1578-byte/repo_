*** Settings ***
Documentation     Cross-layer business flows. Few, slow, high value: keep this folder small.

Resource          domain/orders.resource

Suite Setup       Run Keywords    Open Orders API Session    AND    Connect To Orders Database
...                   AND    Open Application Browser
Suite Teardown    Run Keywords    Close Application Browser    AND    Disconnect From Orders Database
...                   AND    Close API Sessions
Test Setup        Run Keywords    Open Fresh Context    AND    Start Listening For Events    ${MESSAGING}

Test Tags         e2e

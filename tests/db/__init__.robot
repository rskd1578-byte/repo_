*** Settings ***
Documentation     Persistence checks (read-only).

Resource          api/orders_api.resource
Resource          db/orders_db.resource

Suite Setup       Run Keywords    Open Orders API Session    AND    Connect To Orders Database
Suite Teardown    Run Keywords    Disconnect From Orders Database    AND    Close API Sessions

Test Tags         db

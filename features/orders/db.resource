*** Settings ***
Documentation    Data adapter: read-only DB access for the orders feature. Private to the feature.
...              Returns plain values; the domain layer asserts. Never writes test data via SQL.

Library          DatabaseLibrary


*** Keywords ***
Connect To Orders Database
    [Documentation]    Uses ${DB} from the environment config: sqlite file locally, Postgres on deployed envs.
    IF    $DB['module'] == 'sqlite3'
        Connect To Database    sqlite3    database=${DB}[database]    isolation_level=${None}
    ELSE
        Connect To Database    ${DB}[module]    db_name=${DB}[database]    db_user=${DB_USER}
        ...    db_password=${DB_PASSWORD}    db_host=${DB}[host]    db_port=${DB}[port]
    END

Disconnect From Orders Database
    [Documentation]    Suite teardown counterpart of Connect To Orders Database.
    Disconnect From All Databases

Get Stored Order Statuses
    [Documentation]    Returns the status of every stored row with this order id (normally exactly one).
    [Arguments]    ${order_id}
    @{rows} =    Query    SELECT status FROM orders WHERE id = '${order_id}'
    @{statuses} =    Evaluate    [row[0] for row in $rows]
    RETURN    ${statuses}

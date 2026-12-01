*** Settings ***
Documentation    Read-only DB checks. Tests verify state through the API/UI first; the DB is for
...              what those can't show (persisted columns, audit rows). Never write test data via SQL
...              on shared environments.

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

Order Row Should Exist
    [Documentation]    Exactly one row for the order, with the given status.
    [Arguments]    ${order_id}    ${status}
    Check Row Count    SELECT id FROM orders WHERE id = '${order_id}'    ==    1
    @{rows}=    Query    SELECT status FROM orders WHERE id = '${order_id}'
    Should Be Equal    ${rows}[0][0]    ${status}

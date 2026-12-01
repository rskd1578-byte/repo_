*** Settings ***
Documentation    Suite-level lifecycle shared by every layer. Imported by suite __init__.robot files.

Library          RequestsLibrary


*** Keywords ***
Environment Should Be Up
    [Documentation]    Fail fast with one clear message instead of 200 confusing test failures.
    ${resp}=    GET    ${API}[base_url]/actuator/health    expected_status=any    timeout=${API}[timeout]
    Should Be Equal As Integers    ${resp.status_code}    200
    ...    msg=Backend at ${API}[base_url] is not healthy (HTTP ${resp.status_code}). Env: ${ENV}
    Should Be Equal    ${resp.json()}[status]    UP

Required Secret Should Be Set
    [Documentation]    Secrets come from the environment (.env locally, GitHub Secrets in CI).
    [Arguments]    ${name}
    ${value}=    Get Variable Value    ${${name}}    ${EMPTY}
    Should Not Be Empty    ${value}
    ...    msg=${name} is not set. Locally: copy .env.example to .env. In CI: add it as a repository secret.

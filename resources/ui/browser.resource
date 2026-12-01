*** Settings ***
Documentation    Browser lifecycle. One browser per suite, one fresh context per test (isolated cookies/storage).

Library          Browser    run_on_failure=Take Screenshot


*** Keywords ***
Open Application Browser
    [Documentation]    Suite Setup for UI suites. Team standard is Microsoft Edge (channel msedge, set in ${UI}).
    ${channel}=    Get Variable Value    ${UI}[channel]    ${None}
    Set Browser Timeout    ${UI}[timeout]
    New Browser    ${UI}[browser]    headless=${UI}[headless]    channel=${channel}

Open Fresh Context
    [Documentation]    Test Setup for UI tests. Tracing is kept only for failed tests (see Close Context With Trace).
    New Context    baseURL=${UI}[base_url]    tracing=retain-on-failure    viewport={'width': 1366, 'height': 900}

Close Application Browser
    [Documentation]    Suite teardown counterpart of Open Application Browser.
    Close Browser    ALL

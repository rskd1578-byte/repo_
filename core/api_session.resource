*** Settings ***
Documentation    The one authenticated HTTP session every feature's service objects use.
...              Features never create their own sessions; they call endpoints on ${API_SESSION}.

Library          RequestsLibrary
Resource         core/setup.resource


*** Variables ***
${API_SESSION}    backend-api


*** Keywords ***
Open API Session
    [Documentation]    Basic-auth session to the backend, shared by every feature in the suite.
    Required Secret Should Be Set    APP_USER
    Required Secret Should Be Set    APP_PASSWORD
    VAR    @{auth} =    ${APP_USER}    ${APP_PASSWORD}
    VAR    &{headers} =    Accept=application/json
    Create Session    ${API_SESSION}    ${API}[base_url]    auth=${auth}    timeout=${API}[timeout]
    ...    headers=${headers}

Close API Session
    [Documentation]    Suite teardown counterpart of Open API Session.
    Delete All Sessions

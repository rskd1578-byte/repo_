*** Settings ***
Documentation    Standard checks every feature gets for free, generated from its feature.yaml
...              (like LangChain's standard-tests or transformers' ModelTesterMixin).
...              Used by tests/_generated/standard_api.robot; do not call from hand-written tests.

Library          RequestsLibrary


*** Keywords ***
Anonymous Request Should Be Rejected
    [Documentation]    Calls the endpoint without credentials and expects 401 with a problem+json body.
    ...    Path parameters such as {id} are filled with a placeholder; auth must fail before lookup.
    [Arguments]    ${method}    ${path}
    ${url} =    Evaluate    re.sub(r"\\{[^}]+\\}", "any-id", $path)    modules=re
    ${resp} =    Run Keyword    ${method}    ${API}[base_url]${url}    expected_status=401
    Should Be Equal    ${resp.headers}[Content-Type]    application/problem+json

*** Settings ***
Documentation    Service object (adapter) for the Imports API: file upload + async status. Private to the feature.
...              One keyword per endpoint; returns the raw response. No business assertions here.

Library          RequestsLibrary
Library          qa_lib.QaLibrary
Resource         core/api_session.resource


*** Keywords ***
POST Import File
    [Documentation]    Multipart upload of ``path`` as part ``file``. ``content_type`` overrides the guessed type.
    [Arguments]    ${path}    ${content_type}=${None}    ${expected_status}=any
    ${files} =    Multipart File    ${path}    content_type=${content_type}
    ${resp} =    POST On Session    ${API_SESSION}    /api/imports    files=${files}
    ...    expected_status=${expected_status}
    RETURN    ${resp}

GET Import
    [Documentation]    GET /api/imports/{id}. Returns the response.
    [Arguments]    ${import_id}    ${expected_status}=any
    ${resp} =    GET On Session    ${API_SESSION}    /api/imports/${import_id}    expected_status=${expected_status}
    RETURN    ${resp}

GET Imports By Reference
    [Documentation]    GET /api/imports?reference=... Returns the response (body is a list).
    [Arguments]    ${reference}
    VAR    &{params} =    reference=${reference}
    ${resp} =    GET On Session    ${API_SESSION}    /api/imports    params=${params}    expected_status=200
    RETURN    ${resp}

*** Settings ***
Documentation    Page object (adapter): the sign-in page. Private to the auth feature.
...              Locators live here, next to the only keywords that use them. No assertions about
...              test outcomes (Fowler, PageObject): it returns state, the domain layer asserts.

Resource         core/browser.resource


*** Variables ***
${LOGIN_USERNAME}    id=username
${LOGIN_PASSWORD}    id=password
${LOGIN_SUBMIT}      id=sign-in
${LOGIN_ERROR}       id=login-error
${PAGE_TITLE}        css=[data-testid="page-title"]


*** Keywords ***
Open Login Page
    [Documentation]    Opens /login relative to the context baseURL and checks the page invariant (its title).
    New Page    /login
    Get Text    ${PAGE_TITLE}    ==    Sign in

Submit Credentials
    [Documentation]    Fills and submits the sign-in form. The password is never written to the log.
    [Arguments]    ${username}    ${password}
    Fill Text    ${LOGIN_USERNAME}    ${username}
    Fill Secret    ${LOGIN_PASSWORD}    $password
    Click    ${LOGIN_SUBMIT}

Get Login Error
    [Documentation]    Returns the error message shown on the page, or an empty string when there is none.
    ${count} =    Get Element Count    ${LOGIN_ERROR}
    IF    ${count} == 0    RETURN    ${EMPTY}
    ${text} =    Get Text    ${LOGIN_ERROR}
    RETURN    ${text}

Get Current Path
    [Documentation]    Returns the path of the current URL, e.g. /orders.
    ${url} =    Get Url
    ${path} =    Evaluate    urllib.parse.urlsplit($url).path    modules=urllib.parse
    RETURN    ${path}

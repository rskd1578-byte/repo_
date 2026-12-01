*** Settings ***
Documentation    Page object: Sign-in page. Locators live HERE, next to the only keywords that use them.
...              Prefer ids / data-testid over CSS paths or text; ask the dev team to add data-testid.

Resource         ui/browser.resource


*** Variables ***
${LOGIN_USERNAME}    id=username
${LOGIN_PASSWORD}    id=password
${LOGIN_SUBMIT}      id=sign-in
${LOGIN_ERROR}       id=login-error
${PAGE_TITLE}        css=[data-testid="page-title"]


*** Keywords ***
Open Login Page
    [Documentation]    Opens /login relative to the context baseURL.
    New Page    /login
    Get Text    ${PAGE_TITLE}    ==    Sign in

Submit Credentials
    [Documentation]    Fills and submits the sign-in form. The password is never written to the log.
    [Arguments]    ${username}    ${password}
    Fill Text    ${LOGIN_USERNAME}    ${username}
    Fill Secret    ${LOGIN_PASSWORD}    $password
    Click    ${LOGIN_SUBMIT}

Login Error Should Be Shown
    [Documentation]    The invalid-credentials message is displayed.
    Get Text    ${LOGIN_ERROR}    ==    Invalid username or password

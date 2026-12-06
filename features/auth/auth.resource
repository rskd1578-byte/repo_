*** Settings ***
Documentation    PUBLIC keywords of the auth feature (its use cases). Tests and other features import
...              only this file; pages/ is private to the feature.

Resource         features/auth/pages/login_page.resource


*** Keywords ***
User Signs In
    [Documentation]    Signs in with the configured test user and checks the user left the sign-in page.
    Open Login Page
    Submit Credentials    ${APP_USER}    ${APP_PASSWORD}
    ${path} =    Get Current Path
    Should Not Be Equal    ${path}    /login    msg=Still on the sign-in page after submitting valid credentials

Sign In Should Be Refused For Wrong Password
    [Documentation]    Submits a wrong password and expects the invalid-credentials message.
    Open Login Page
    Submit Credentials    ${APP_USER}    not-the-password
    ${error} =    Get Login Error
    Should Be Equal    ${error}    Invalid username or password

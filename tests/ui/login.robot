*** Settings ***
Documentation    Sign-in and orders overview.

Resource         domain/orders.resource

Test Tags        regression    owner-web-team


*** Test Cases ***
User Can Sign In And See The Orders Page
    [Tags]    smoke
    User Signs In

Wrong Password Shows An Error
    Open Login Page
    Submit Credentials    ${APP_USER}    not-the-password
    Login Error Should Be Shown

Order Created Via API Is Listed In The UI
    [Documentation]    Seed through the API (fast, reliable), verify through the UI (what we actually test here).
    ${order}=    A Valid Order Is Placed
    Order Should Be Visible In The UI    ${order}

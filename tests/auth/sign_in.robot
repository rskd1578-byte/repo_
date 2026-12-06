*** Settings ***
Documentation    Signing in to the web application.

Resource         features/auth/auth.resource

Test Tags        ui    regression


*** Test Cases ***
User Can Sign In
    [Tags]    smoke
    User Signs In

Wrong Password Is Refused
    Sign In Should Be Refused For Wrong Password

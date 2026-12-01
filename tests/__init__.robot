*** Settings ***
Documentation    Root suite. Fails the whole run early if the target environment is down.

Resource         common/setup.resource

Suite Setup      Environment Should Be Up
Test Timeout     ${TEST_TIMEOUT}

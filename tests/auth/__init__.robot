*** Settings ***
Documentation     Tests of the auth feature (features/auth). Feature and owner tags must match its feature.yaml.

Resource          core/browser.resource

Suite Setup       Open Application Browser
Suite Teardown    Close Application Browser
Test Setup        Open Fresh Context

Test Tags         feature-auth    owner-platform-team

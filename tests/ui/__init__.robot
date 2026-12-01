*** Settings ***
Documentation     Browser UI. API session is opened too so tests can seed data fast instead of clicking.

Resource          api/orders_api.resource
Resource          ui/browser.resource

Suite Setup       Run Keywords    Open Orders API Session    AND    Open Application Browser
Suite Teardown    Run Keywords    Close Application Browser    AND    Close API Sessions
Test Setup        Open Fresh Context

Test Tags         ui

*** Settings ***
Documentation     REST API contract and behaviour.

Resource          api/orders_api.resource

Suite Setup       Open Orders API Session
Suite Teardown    Close API Sessions

Test Tags         api

*** Settings ***
Documentation     Generated artefacts (XML/JSON exports) validated against their schemas.

Resource          api/orders_api.resource

Suite Setup       Open Orders API Session
Suite Teardown    Close API Sessions

Test Tags         files

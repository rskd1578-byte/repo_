*** Settings ***
Documentation     File-based inputs into the system: XML upload, Excel upload, XML by email.
...               Scenarios come from data/datasets/order_imports.yaml; each channel suite lists which cases it runs.

Resource          api/orders_api.resource

Suite Setup       Open Orders API Session
Suite Teardown    Close API Sessions

Test Tags         imports

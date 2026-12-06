*** Settings ***
Documentation     Tests of the imports feature (features/imports): XML upload, Excel upload, XML by email.
...               Scenarios come from features/imports/data/datasets/order_imports.yaml.
...               Feature and owner tags must match its feature.yaml.

Resource          core/api_session.resource

Suite Setup       Open API Session
Suite Teardown    Close API Session

Test Tags         feature-imports    owner-orders-team

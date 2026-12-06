*** Settings ***
Documentation     Tests of the orders feature (features/orders). Feature and owner tags must match its feature.yaml.

Resource          core/api_session.resource

Suite Setup       Open API Session
Suite Teardown    Close API Session

Test Tags         feature-orders    owner-orders-team

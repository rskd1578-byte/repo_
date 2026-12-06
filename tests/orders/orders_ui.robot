*** Settings ***
Documentation     Orders overview in the browser. Data is seeded through the API (fast, reliable)
...               and verified through the UI (what this suite actually tests).

Resource          core/browser.resource
Resource          features/orders/orders.resource

Suite Setup       Open Application Browser
Suite Teardown    Close Application Browser
Test Setup        Open Fresh Context

Test Tags         ui    regression


*** Test Cases ***
Order Created Via API Is Listed In The UI
    ${order} =    A Valid Order Is Placed
    Order Should Be Visible In The UI    ${order}

# Azure skill script cases. Syntax: see tests/run_tests.sh.

# ---- azure-cloud-master
PK="$AZ/azure-cloud-master/scripts/azure_service_picker.py"
t 'azure_service_picker: api with vnet and scale to zero' 0 'Recommendation: Azure Container Apps (apps and jobs)' "$PK" --workload api --runtime python --scale-to-zero --needs-vnet
t 'azure_service_picker: event spec picks Flex' 0 'Recommendation: Azure Functions, Flex Consumption plan' "$PK" --spec "$FX/az/workload_event.json"
t 'azure_service_picker: event spec routes to app developer' 0 'Next skill: azure-functions-app-developer' "$PK" --spec "$FX/az/workload_event.json"
t 'azure_service_picker: static site excludes others' 0 'Recommendation: Azure Static Web Apps' "$PK" --workload static
t 'azure_service_picker: gpu job' 0 'Next skill: azure-container-apps-deployer' "$PK" --workload job --gpu
t 'azure_service_picker: windows web with slots' 0 'Recommendation: Azure App Service' "$PK" --workload web --slots --os windows
t 'azure_service_picker: many microservices' 0 'Recommendation: Azure Kubernetes Service' "$PK" --workload microservices --services 15
t 'azure_service_picker: json output' 0 '"recommendation":' "$PK" --workload api --json
t 'azure_service_picker: unknown spec key exits 2' 2 'unknown key(s): budget' "$PK" --spec "$FX/az/workload_bad.json"
t 'azure_service_picker: bad workload exits 2' 2 'invalid choice' "$PK" --workload nope

# ---- azure-cli-tooling-guide
AL="$AZ/azure-cli-tooling-guide/scripts/az_script_lint.py"
t 'az_script_lint: clean bash' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$AL" "$FX/az/provision_good.sh"
t 'az_script_lint: clean pwsh' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$AL" "$FX/az/provision_good.ps1"
t 'az_script_lint: literal password' 1 'AZC001 [high] tests/fixtures/az/provision_bad.sh:4: literal secret passed on the command line (-p)' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: account key connection string' 1 'AZC001 [high] tests/fixtures/az/provision_bad.sh:7: connection string with an account key' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: username password login' 1 'AZC002 [high] tests/fixtures/az/provision_bad.sh:4:' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: no strict mode' 1 'AZC003 [medium] tests/fixtures/az/provision_bad.sh:1: no `set -euo pipefail`' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: subscription not pinned' 1 'AZC004 [medium] tests/fixtures/az/provision_bad.sh:5:' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: captured without output format' 1 'AZC005 [medium] tests/fixtures/az/provision_bad.sh:11: az output captured without -o/--output' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: legacy consumption plan' 1 'AZC006 [medium] tests/fixtures/az/provision_bad.sh:8: --consumption-plan-location creates a legacy Consumption app' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: unquoted variable' 1 'AZC007 [low] tests/fixtures/az/provision_bad.sh:5: unquoted variable' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: pipe to jq' 1 'AZC008 [low] tests/fixtures/az/provision_bad.sh:12: piping az to jq' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: create-for-rbac secret' 1 'AZC009 [low] tests/fixtures/az/provision_bad.sh:13:' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: bash summary' 1 '11 finding(s): 4 high, 4 medium, 3 low' "$AL" "$FX/az/provision_bad.sh"
t 'az_script_lint: pwsh no stop preference' 1 "AZC003 [medium] tests/fixtures/az/provision_bad.ps1:1: no \`\$ErrorActionPreference = 'Stop'\`" "$AL" "$FX/az/provision_bad.ps1"
t 'az_script_lint: pwsh Y1 plan' 1 'AZC006 [medium] tests/fixtures/az/provision_bad.ps1:4: plan SKU Y1 is the legacy Consumption plan' "$AL" "$FX/az/provision_bad.ps1"
t 'az_script_lint: pwsh summary' 1 '4 finding(s): 0 high, 4 medium, 0 low' "$AL" "$FX/az/provision_bad.ps1"
t 'az_script_lint: json output' 1 '"code": "AZC009"' "$AL" "$FX/az/provision_bad.sh" --json
t 'az_script_lint: wrong extension exits 2' 2 'not a .sh/.bash/.ps1 file' "$AL" "$FX/az/readme.txt"
t 'az_script_lint: missing file exits 2' 2 'cannot read' "$AL" "$FX/az/nope.sh"

# ---- azure-functions-app-developer
FL="$AZ/azure-functions-app-developer/scripts/function_app_lint.py"
t 'function_app_lint: clean project' 0 '4 function(s) checked; 0 finding(s): 0 high, 0 medium, 0 low' "$FL" "$FX/az/funcapp_good"
t 'function_app_lint: connection string literal' 1 'AFD001 [high] tests/fixtures/az/funcapp_bad/function_app.py:11: secret in a connection string' "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: unregistered blueprint' 1 "AFD002 [high] tests/fixtures/az/funcapp_bad/blueprints/unused.py:3: Blueprint 'reports' is never registered" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: duplicate route' 1 "AFD003 [high] tests/fixtures/az/funcapp_bad/blueprints/orders_http.py:7: route 'orders' already served by 'list_orders'" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: duplicate function name' 1 "AFD003 [high] tests/fixtures/az/funcapp_bad/blueprints/orders_http.py:13: duplicate function name 'hourly'" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: time.sleep in async' 1 'AFD004 [high] tests/fixtures/az/funcapp_bad/function_app.py:17: blocking call time.sleep()' "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: requests in async' 1 'AFD004 [high] tests/fixtures/az/funcapp_bad/function_app.py:18: blocking call requests.get()' "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: anonymous route' 1 "AFD005 [medium] tests/fixtures/az/funcapp_bad/function_app.py:16: function 'list_orders' is anonymous" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: run_on_startup timer' 1 "AFD006 [medium] tests/fixtures/az/funcapp_bad/function_app.py:23: timer 'hourly' has run_on_startup=True" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: v1 function.json present' 1 'AFD007 [medium] tests/fixtures/az/funcapp_bad/LegacyHttp/function.json:1:' "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: global state' 1 "AFD008 [low] tests/fixtures/az/funcapp_bad/function_app.py:24: function 'hourly' writes module-level state" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: missing return annotation' 1 "AFD009 [low] tests/fixtures/az/funcapp_bad/function_app.py:16: HTTP function 'list_orders' has no return annotation" "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: summary' 1 '5 function(s) checked; 11 finding(s): 6 high, 3 medium, 2 low' "$FL" "$FX/az/funcapp_bad"
t 'function_app_lint: anonymous ASGI app' 1 'AFD005 [medium] tests/fixtures/az/funcapp_asgi/function_app.py:12: AsgiFunctionApp serves every route anonymously' "$FL" "$FX/az/funcapp_asgi"
t 'function_app_lint: json output' 1 '"code": "AFD002"' "$FL" "$FX/az/funcapp_bad" --json
t 'function_app_lint: syntax error exits 2' 2 'invalid syntax' "$FL" "$FX/az/broken.py"

HJ="$AZ/azure-functions-app-developer/scripts/host_json_check.py"
t 'host_json_check: clean host and settings' 0 '0 finding(s): 0 high, 0 medium, 0 low (plan: flex)' "$HJ" "$FX/az/host_good.json" --plan flex --local-settings "$FX/az/local_settings_good.json" --gitignore "$FX/az/gitignore_good.txt"
t 'host_json_check: wrong version' 1 'AFD011 [high] tests/fixtures/az/host_bad.json: "version" is '"'1.0'"'' "$HJ" "$FX/az/host_bad.json" --plan consumption
t 'host_json_check: retired bundle' 1 'extension bundle [3.*, 4.0.0) is retired' "$HJ" "$FX/az/host_bad.json" --plan consumption
t 'host_json_check: timeout above consumption max' 1 'functionTimeout 00:30:00 exceeds the consumption plan maximum of 10 minutes' "$HJ" "$FX/az/host_bad.json" --plan consumption
t 'host_json_check: sampling drops exceptions' 1 'AFD011 [low] tests/fixtures/az/host_bad.json: sampling can drop requests/exceptions' "$HJ" "$FX/az/host_bad.json" --plan flex
t 'host_json_check: bad host summary' 1 '4 finding(s): 3 high, 0 medium, 1 low (plan: consumption)' "$HJ" "$FX/az/host_bad.json" --plan consumption
t 'host_json_check: http timeout note only' 0 'HTTP responses still cap at 230 s' "$HJ" "$FX/az/host_good.json" --plan flex --http
t 'host_json_check: preview bundle' 1 'AFD011 [medium] tests/fixtures/az/host_asgi.json: Preview extension bundle' "$HJ" "$FX/az/host_asgi.json" --asgi
t 'host_json_check: asgi route prefix' 1 'extensions.http.routePrefix is '"'api'" "$HJ" "$FX/az/host_asgi.json" --asgi
t 'host_json_check: account key in local settings' 1 "AFD010 [high] tests/fixtures/az/local_settings_bad.json: 'AzureWebJobsStorage' contains a real AccountKey" "$HJ" "$FX/az/host_good.json" --local-settings "$FX/az/local_settings_bad.json" --gitignore "$FX/az/gitignore_good.txt"
t 'host_json_check: api key in local settings' 1 "'PaymentsApiKey' looks like a secret" "$HJ" "$FX/az/host_good.json" --local-settings "$FX/az/local_settings_bad.json" --gitignore "$FX/az/gitignore_good.txt"
t 'host_json_check: gitignore misses local settings' 1 "gitignore_bad.txt doesn't ignore local.settings.json" "$HJ" "$FX/az/host_good.json" --local-settings "$FX/az/local_settings_good.json" --gitignore "$FX/az/gitignore_bad.txt"
t 'host_json_check: json output' 1 '"code": "AFD011"' "$HJ" "$FX/az/host_bad.json" --json
t 'host_json_check: invalid json exits 2' 2 'cannot read tests/fixtures/az/host_invalid.json' "$HJ" "$FX/az/host_invalid.json"
t 'host_json_check: bad plan exits 2' 2 'invalid choice' "$HJ" "$FX/az/host_good.json" --plan y1

# ---- azure-functions-cli-deployment
GD="$AZ/azure-functions-cli-deployment/scripts/gen_functions_deploy.py"
t 'gen_functions_deploy: bash flex script' 0 '--flexconsumption-location "$LOCATION" --runtime python --runtime-version "$PYTHON_VERSION"' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope
t 'gen_functions_deploy: identity-based host storage' 0 '"AzureWebJobsStorage__accountName=$STORAGE" "AzureWebJobsStorage__credential=managedidentity"' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope
t 'gen_functions_deploy: derived storage name' 0 'STORAGE="stordersprod"' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope
t 'gen_functions_deploy: bash output passes az_script_lint' 0 'self-check: 0 finding(s) from az_script_lint.py' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --always-ready-http 1 --verify
t 'gen_functions_deploy: zip deploy with system identity passes lint' 0 'self-check: 0 finding(s) from az_script_lint.py' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --identity system --deploy zip --verify
t 'gen_functions_deploy: pwsh output passes az_script_lint' 0 'self-check: 0 finding(s) from az_script_lint.py' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --shell pwsh --deploy zip --verify
t 'gen_functions_deploy: pwsh stop preference' 0 "\$ErrorActionPreference = 'Stop'" "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --shell pwsh
t 'gen_functions_deploy: always-ready instances' 0 '--settings http=2' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --always-ready-http 2
t 'gen_functions_deploy: check valid names' 0 'names valid: app=func-orders-prod rg=rg-orders-prod storage=stordersprod location=westeurope' "$GD" --app func-orders-prod --rg rg-orders-prod --location westeurope --check
t 'gen_functions_deploy: invalid storage name' 1 "invalid: storage account 'Bad_Name': 3-24 lowercase letters and digits only" "$GD" --app func-orders-prod --rg rg --location westeurope --storage Bad_Name --check
t 'gen_functions_deploy: display-name region' 1 "invalid: location 'West Europe': use the region name, e.g. 'westeurope'" "$GD" --app func-orders-prod --rg rg --location 'West Europe' --check
t 'gen_functions_deploy: trailing hyphen app name' 1 "invalid: function app 'orders-api-'" "$GD" --app=orders-api- --rg rg --location westeurope --check
t 'gen_functions_deploy: unsupported python' 1 'invalid: Python 3.9: supported versions are 3.11, 3.12, 3.13, 3.14' "$GD" --app func-orders-prod --rg rg --location westeurope --python 3.9
t 'gen_functions_deploy: long app name warning' 0 'longer than 32 characters' "$GD" --app func-a-very-long-function-app-name-prod-weu --rg rg --location westeurope --check
t 'gen_functions_deploy: missing app exits 2' 2 'the following arguments are required: --app' "$GD" --rg rg --location westeurope

# ---- azure-functions-cicd-pipeline
WL="$AZ/azure-functions-cicd-pipeline/scripts/functions_workflow_lint.py"
t 'functions_workflow_lint: clean github workflow' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$WL" "$FX/az/workflow_good.yml" --python 3.13 --plan flex
t 'functions_workflow_lint: clean azure pipeline' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$WL" "$FX/az/pipeline_good.yml" --python 3.13 --plan flex
t 'functions_workflow_lint: publish profile' 1 'AFP001 [high] tests/fixtures/az/workflow_bad.yml:19: publish profile is a long-lived credential' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: missing id-token permission' 1 'AFP002 [high] tests/fixtures/az/workflow_bad.yml:20: azure/login without `permissions: id-token: write`' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: client secret login' 1 'AFP003 [medium] tests/fixtures/az/workflow_bad.yml:22: service principal secret used for login' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: old azure/login' 1 'AFP004 [medium] tests/fixtures/az/workflow_bad.yml:20: azure/login@v2 is outdated; use azure/login@v3' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: unpinned action' 1 "AFP005 [medium] tests/fixtures/az/workflow_bad.yml:14: action 'actions/checkout@main' is not pinned" "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: remote-build with oryx' 1 'AFP006 [high] tests/fixtures/az/workflow_bad.yml:28: remote-build can'"'"'t be combined' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: flex with slots' 1 'AFP007 [high] tests/fixtures/az/pipeline_bad.yml:23: Flex Consumption doesn'"'"'t support' "$WL" "$FX/az/pipeline_bad.yml" --plan flex
t 'functions_workflow_lint: legacy AzureFunctionApp@1' 1 'AFP008 [high] tests/fixtures/az/pipeline_bad.yml:17: AzureFunctionApp@1 is legacy' "$WL" "$FX/az/pipeline_bad.yml"
t 'functions_workflow_lint: no tests' 1 'AFP009 [medium] tests/fixtures/az/workflow_bad.yml:1: no test step found' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: github job without environment' 1 "AFP010 [medium] tests/fixtures/az/workflow_bad.yml:11: deploy job 'build-and-deploy' has no environment:" "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: azure pipelines plain job' 1 'AFP010 [medium] tests/fixtures/az/pipeline_bad.yml:17: AzureFunctionApp runs in a plain job' "$WL" "$FX/az/pipeline_bad.yml"
t 'functions_workflow_lint: echoed secret' 1 'AFP011 [high] tests/fixtures/az/workflow_bad.yml:19: secret written to the log' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: python version drift' 1 'AFP012 [medium] tests/fixtures/az/workflow_bad.yml:8: pipeline uses Python 3.11 but the app runs 3.13' "$WL" "$FX/az/workflow_bad.yml" --python 3.13
t 'functions_workflow_lint: windows runner build' 1 'AFP013 [medium] tests/fixtures/az/workflow_bad.yml:12: pip install on a Windows/macOS runner' "$WL" "$FX/az/workflow_bad.yml"
t 'functions_workflow_lint: github summary' 1 '11 finding(s): 4 high, 7 medium, 0 low' "$WL" "$FX/az/workflow_bad.yml" --python 3.13
t 'functions_workflow_lint: pipeline summary' 1 '5 finding(s): 2 high, 3 medium, 0 low' "$WL" "$FX/az/pipeline_bad.yml" --python 3.13 --plan flex
t 'functions_workflow_lint: json output' 1 '"code": "AFP008"' "$WL" "$FX/az/pipeline_bad.yml" --json
t 'functions_workflow_lint: not a pipeline exits 2' 2 'not a GitHub Actions workflow or Azure Pipelines file' "$WL" "$FX/az/not_pipeline.yml"
t 'functions_workflow_lint: wrong extension exits 2' 2 'not a .yml/.yaml file' "$WL" "$FX/az/readme.txt"

GW="$AZ/azure-functions-cicd-pipeline/scripts/gen_functions_workflow.py"
t 'gen_functions_workflow: github flex uses remote build' 0 'remote-build: true' "$GW" --target github --app func-orders-prod
t 'gen_functions_workflow: github uses azure/login v3' 0 'uses: azure/login@v3' "$GW" --target github --app func-orders-prod
t 'gen_functions_workflow: github output passes lint' 0 'self-check: 0 finding(s) from functions_workflow_lint.py' "$GW" --target github --app func-orders-prod --verify
t 'gen_functions_workflow: premium slot swap passes lint' 0 'self-check: 0 finding(s) from functions_workflow_lint.py' "$GW" --target github --app func-orders-prod --plan premium --slot staging --rg rg-orders-prod --verify
t 'gen_functions_workflow: premium swap step' 0 'az functionapp deployment slot swap --name func-orders-prod --resource-group rg-orders-prod --slot staging' "$GW" --target github --app func-orders-prod --plan premium --slot staging --rg rg-orders-prod
t 'gen_functions_workflow: azure pipelines flex' 0 'isFlexConsumption: true' "$GW" --target azure-pipelines --app func-orders-prod
t 'gen_functions_workflow: azure pipelines passes lint' 0 'self-check: 0 finding(s) from functions_workflow_lint.py' "$GW" --target azure-pipelines --app func-orders-prod --plan premium --slot staging --verify
t 'gen_functions_workflow: package path' 0 'pip install -r src/requirements.txt pytest' "$GW" --target github --app func-orders-prod --package-path src
t 'gen_functions_workflow: slot on flex exits 2' 2 'Flex Consumption has no deployment slots' "$GW" --target github --app func-orders-prod --plan flex --slot staging
t 'gen_functions_workflow: unsupported python exits 2' 2 '--python must be one of 3.11, 3.12, 3.13, 3.14' "$GW" --app func-orders-prod --python 3.9


# ---- azure-container-apps-deployer
CA="$AZ/azure-container-apps-deployer/scripts/containerapp_yaml_lint.py"
t 'containerapp_yaml_lint: clean template' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$CA" "$FX/az2/containerapp_good.yaml" --expect-port 8000
t 'containerapp_yaml_lint: no probes' 1 'ACA001 [high] tests/fixtures/az2/containerapp_bad.yaml:4: ingress is enabled but no container defines probes' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: scale to zero on external app' 1 'ACA002 [medium] tests/fixtures/az2/containerapp_bad.yaml:32: external ingress with minReplicas 0' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: plain secret value' 1 'ACA003 [high] tests/fixtures/az2/containerapp_bad.yaml:21: container api: env DATABASE_PASSWORD has a plain value' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: account key in value' 1 'env STORAGE_CONN has a plain value' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: registry password' 1 'ACA004 [high] tests/fixtures/az2/containerapp_bad.yaml:11: registry acrorders.azurecr.io uses username/password' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: latest tag' 1 "ACA005 [medium] tests/fixtures/az2/containerapp_bad.yaml:18: container api: image 'acrorders.azurecr.io/orders-api:latest'" "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: untagged image' 1 "container sidecar: image 'nginx' uses latest or no tag" "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: no resources' 1 'ACA006 [medium] tests/fixtures/az2/containerapp_bad.yaml:17: container api: set resources.cpu' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: port mismatch' 1 'ACA007 [high] tests/fixtures/az2/containerapp_bad.yaml:6: ingress targetPort is 80, but the app listens on 8000' "$CA" "$FX/az2/containerapp_bad.yaml" --expect-port 8000
t 'containerapp_yaml_lint: allow insecure' 1 'ACA008 [high] tests/fixtures/az2/containerapp_bad.yaml:7: ingress allowInsecure is true' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: max replicas 1' 1 'ACA009 [medium] tests/fixtures/az2/containerapp_bad.yaml:33: maxReplicas is 1' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: multiple mode without traffic' 1 'ACA010 [low] tests/fixtures/az2/containerapp_bad.yaml:3: multiple revision mode' "$CA" "$FX/az2/containerapp_bad.yaml"
t 'containerapp_yaml_lint: summary' 1 '12 finding(s): 6 high, 5 medium, 1 low' "$CA" "$FX/az2/containerapp_bad.yaml" --expect-port 8000
t 'containerapp_yaml_lint: json output' 1 '"code": "ACA004"' "$CA" "$FX/az2/containerapp_bad.yaml" --json
t 'containerapp_yaml_lint: bad indentation exits 2' 2 'unexpected indentation' "$CA" "$FX/az2/containerapp_broken.yaml"
t 'containerapp_yaml_lint: missing file exits 2' 2 'error: cannot read' "$CA" "$FX/az2/nope.yaml"

# ---- azure-app-service-deployer
AS="$AZ/azure-app-service-deployer/scripts/appservice_config_check.py"
t 'appservice_config_check: hardened config' 0 '0 finding(s): 0 high, 0 medium, 0 low' "$AS" "$FX/az2/appservice_good.json"
t 'appservice_config_check: https only off' 1 'ASD001 [high] httpsOnly is false' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: old TLS' 1 'ASD002 [high] minTlsVersion is 1.0' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: plain FTP' 1 'ASD003 [medium] ftpsState is AllAllowed' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: always on off on premium' 1 'ASD004 [medium] alwaysOn is false on P1v3' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: no health check' 1 'ASD005 [medium] no healthCheckPath' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: reload in startup' 1 'ASD006 [high] startup command uses --reload' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: FastAPI 3.13 without startup' 1 'ASD006 [high] FastAPI on Python 3.13 with no startup command' "$AS" --config "$FX/az2/appservice_config.json" --site "$FX/az2/appservice_site.json" --settings "$FX/az2/appservice_settings.json"
t 'appservice_config_check: flask needs no startup' 0 '0 finding(s)' "$AS" --config "$FX/az2/appservice_config.json" --framework flask
t 'appservice_config_check: WSGI gunicorn for FastAPI' 1 "runs Gunicorn's WSGI worker; FastAPI needs -k uvicorn.workers.UvicornWorker" "$AS" "$FX/az2/appservice_gunicorn_wsgi.json"
t 'appservice_config_check: no Oryx build' 1 'ASD007 [medium] SCM_DO_BUILD_DURING_DEPLOYMENT is not true' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: plain secret setting' 1 'ASD008 [high] app setting STRIPE_API_KEY holds a plain-text secret' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: remote debugging' 1 'ASD009 [high] remote debugging is enabled' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: python EOL' 1 'ASD010 [medium] Python 3.10 reached end of support on 2026-10-31' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: python EOL soon is low' 0 'ASD010 [low] Python 3.13 support ends on 2029-10-31' "$AS" "$FX/az2/appservice_good.json" --today 2029-06-01
t 'appservice_config_check: summary' 1 '11 finding(s): 6 high, 5 medium, 0 low' "$AS" "$FX/az2/appservice_bad.json"
t 'appservice_config_check: json output' 1 '"code": "ASD009"' "$AS" "$FX/az2/appservice_bad.json" --json
t 'appservice_config_check: invalid JSON exits 2' 2 'invalid JSON' "$AS" "$FX/az2/appservice_broken.json"
t 'appservice_config_check: no input exits 2' 2 'error: give a combined JSON file or --config' "$AS"

# ---- azure-bicep-iac-writer
BL="$AZ/azure-bicep-iac-writer/scripts/bicep_lint.py"
t 'bicep_lint: clean template' 0 '0 finding(s): 0 high, 0 medium, 0 low in 1 file(s)' "$BL" "$FX/az2/bicep/good.bicep"
t 'bicep_lint: secret param without secure' 1 'BIC001 [high] tests/fixtures/az2/bicep/bad.bicep:2: parameter adminPassword looks like a secret but has no @secure()' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: connection string param' 1 'BIC001 [high] tests/fixtures/az2/bicep/bad.bicep:3: parameter storageConnectionString' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: listKeys in output' 1 'BIC002 [high] tests/fixtures/az2/bicep/bad.bicep:41: output storageKey exposes a secret via listKeys(' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: secret param in output' 1 'BIC002 [high] tests/fixtures/az2/bicep/bad.bicep:42: output password exposes a secret via secret parameter adminPassword' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: hardcoded location' 1 'BIC003 [medium] tests/fixtures/az2/bicep/bad.bicep:8: hardcoded location' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: TLS 1.0' 1 'BIC004 [high] tests/fixtures/az2/bicep/bad.bicep:12: minimumTlsVersion is TLS1_0' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: https only off' 1 'BIC004 [high] tests/fixtures/az2/bicep/bad.bicep:23: httpsOnly is false' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: public blob access' 1 'BIC005 [high] tests/fixtures/az2/bicep/bad.bicep:14: allowBlobPublicAccess is true' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: public network access' 1 "BIC006 [low] tests/fixtures/az2/bicep/bad.bicep:15: publicNetworkAccess is 'Enabled'" "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: stale API version' 1 'BIC007 [low] tests/fixtures/az2/bicep/bad.bicep:6: Microsoft.Storage/storageAccounts@2021-09-01 is 5 years old' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: latest-stable exception' 0 '0 finding(s)' "$BL" "$FX/az2/bicep/good.bicep" --today 2027-06-01
t 'bicep_lint: role assignment without guid' 1 'BIC008 [high] tests/fixtures/az2/bicep/bad.bicep:33: role assignment name is not built with guid(...)' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: hardcoded subscription' 1 'BIC009 [medium] tests/fixtures/az2/bicep/bad.bicep:36: hardcoded subscription/tenant ID' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: account key connection string' 1 'BIC010 [medium] tests/fixtures/az2/bicep/bad.bicep:26: connection string with AccountKey' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: missing description' 1 'BIC011 [low] tests/fixtures/az2/bicep/bad.bicep:4: parameter keyVaultName has no @description' "$BL" "$FX/az2/bicep/bad.bicep"
t 'bicep_lint: directory scan' 1 '20 finding(s): 10 high, 3 medium, 7 low in 2 file(s)' "$BL" "$FX/az2/bicep"
t 'bicep_lint: json output' 1 '"code": "BIC008"' "$BL" "$FX/az2/bicep/bad.bicep" --json
t 'bicep_lint: bad date exits 2' 2 'error: --today must be YYYY-MM-DD' "$BL" "$FX/az2/bicep/good.bicep" --today tomorrow
t 'bicep_lint: missing file exits 2' 2 'error: cannot read' "$BL" "$FX/az2/nope.bicep"

# ---- azure-identity-rbac-designer
RF="$AZ/azure-identity-rbac-designer/scripts/role_finder.py"
t 'role_finder: blob read' 0 'storage-blob / read: Storage Blob Data Reader (2a2b9908-6ea1-4ae2-8e65-a410df84e7d1)' "$RF" --service storage-blob --access read
t 'role_finder: command with principal and scope' 0 'az role assignment create --assignee-object-id abc --assignee-principal-type ServicePrincipal --role "Azure Service Bus Data Sender" --scope "rg-scope-id"' "$RF" --service servicebus --access write --principal-id abc --scope rg-scope-id
t 'role_finder: access alias receive' 0 'Azure Service Bus Data Receiver' "$RF" --service servicebus --access receive
t 'role_finder: key vault secrets' 0 'Key Vault Secrets User (4633458b-17de-408a-b874-0445c86b69e6)' "$RF" --service keyvault-secrets --access read
t 'role_finder: acr pull' 0 'AcrPull (7f951dda-4ed3-4680-a7ca-43fe172d538d)' "$RF" --service acr --access read
t 'role_finder: cosmos uses sql role assignment' 0 'az cosmosdb sql role assignment create' "$RF" --service cosmos --access read
t 'role_finder: functions host storage bundle' 0 'Storage Table Data Contributor' "$RF" --service functions-host-storage --access manage
t 'role_finder: needs file' 0 'Cosmos DB Built-in Data Contributor (00000000-0000-0000-0000-000000000002)' "$RF" --needs "$FX/az2/rbac_needs.json"
t 'role_finder: json output' 0 '"roleId": "3913510d-42f4-4e42-8a64-420c390055eb"' "$RF" --service appinsights --access write --json
t 'role_finder: list' 0 'keyvault-secrets' "$RF" --list
t 'role_finder: unknown service exits 2' 2 "error: unknown service 'nosuch'" "$RF" --service nosuch --access read
t 'role_finder: unknown access exits 2' 2 "error: unknown access 'manage' for acr" "$RF" --service acr --access manage
t 'role_finder: no args exits 2' 2 'error: give --service and --access' "$RF"
t 'role_finder: audit clean' 0 '3 assignment(s) checked, 0 finding(s): 0 high, 0 medium, 0 low' "$RF" --audit "$FX/az2/ra_good.json"
t 'role_finder: audit owner on sp' 1 'RBAC001 [high] Owner -> sp-legacy-deploy (ServicePrincipal)' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit uaa on sp' 1 'RBAC002 [high] User Access Administrator -> sp-iac' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit contributor at subscription' 1 'RBAC003 [medium] Contributor -> func-orders' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit user privileged' 1 'RBAC004 [medium] Contributor -> dev@contoso.com (User)' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit deleted principal' 1 'RBAC005 [low] Reader -> 22222222-aaaa-4bbb-8ccc-000000000005 (Unknown)' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit summary' 1 '6 assignment(s) checked, 5 finding(s): 2 high, 2 medium, 1 low' "$RF" --audit "$FX/az2/ra_bad.json"
t 'role_finder: audit not a list exits 2' 2 'error: audit file must be a JSON list' "$RF" --audit "$FX/az2/rbac_notlist.json"
t 'role_finder: audit missing file exits 2' 2 'error: cannot read' "$RF" --audit "$FX/az2/nope.json"

# ---- azure-monitor-observability
KQ="$AZ/azure-monitor-observability/scripts/kql_builder.py"
t 'kql_builder: error rate workspace tables' 0 '| summarize total = count(), failed = countif(Success == false) by bin(TimeGenerated, 5m)' "$KQ" --query error-rate
t 'kql_builder: classic tables and role filter' 0 "| where cloud_RoleName == 'orders-api'" "$KQ" --query error-rate --table-style classic --app-role orders-api
t 'kql_builder: latency percentiles' 0 'p95 = percentile(DurationMs, 95)' "$KQ" --query latency-percentiles --window 7d
t 'kql_builder: top exceptions' 0 'by ExceptionType' "$KQ" --query top-exceptions
t 'kql_builder: slow dependencies classic' 0 'by target, name' "$KQ" --query slow-dependencies --table-style classic
t 'kql_builder: cold starts' 0 "where Message has 'Host started'" "$KQ" --query cold-starts --bin 1h
t 'kql_builder: availability' 0 'availability_pct = round(100.0 * passed / tests, 3)' "$KQ" --query availability
t 'kql_builder: trace by operation' 0 "where OperationId == '4bf92f3577b34da6a3ce929d0e0e4736'" "$KQ" --query trace-by-operation --operation-id 4bf92f3577b34da6a3ce929d0e0e4736
t 'kql_builder: list' 0 'failed-requests-by-operation' "$KQ" --list
t 'kql_builder: unknown query exits 2' 2 "unknown query 'p99'" "$KQ" --query p99
t 'kql_builder: bad window exits 2' 2 'is not a KQL timespan' "$KQ" --query error-rate --window yesterday
t 'kql_builder: trace without id exits 2' 2 'needs --operation-id' "$KQ" --query trace-by-operation

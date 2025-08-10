#!/bin/bash
#
# Grafana RBAC Health Check Script
# Usage: ./health-check.sh [OPTIONS] [ENVIRONMENT]
#

set -e

# Default values
ENVIRONMENT=""
CLUSTER_INFO_FILE="test/data/cluster-info.txt"
ORGS_EMPLOYEES_FILE="test/data/orgs_employees.yaml"
VERBOSE=false
JSON_OUTPUT=false
TIMEOUT=30
CHECK_ALL=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Health check status
HEALTH_STATUS="healthy"
HEALTH_ISSUES=()
HEALTH_WARNINGS=()

# Logging functions
log_info() {
    if [[ $JSON_OUTPUT == false ]]; then
        echo -e "${BLUE}[INFO]${NC} $1"
    fi
}

log_success() {
    if [[ $JSON_OUTPUT == false ]]; then
        echo -e "${GREEN}[SUCCESS]${NC} $1"
    fi
}

log_warning() {
    if [[ $JSON_OUTPUT == false ]]; then
        echo -e "${YELLOW}[WARNING]${NC} $1"
    fi
    HEALTH_WARNINGS+=("$1")
    if [[ $HEALTH_STATUS == "healthy" ]]; then
        HEALTH_STATUS="warning"
    fi
}

log_error() {
    if [[ $JSON_OUTPUT == false ]]; then
        echo -e "${RED}[ERROR]${NC} $1"
    fi
    HEALTH_ISSUES+=("$1")
    HEALTH_STATUS="unhealthy"
}

log_check() {
    if [[ $JSON_OUTPUT == false ]]; then
        echo -e "${CYAN}[CHECK]${NC} $1"
    fi
}

# Help function
show_help() {
    cat << EOF
Grafana RBAC Health Check Script

Usage: $0 [OPTIONS] [ENVIRONMENT]

ARGUMENTS:
    ENVIRONMENT             Target environment to check (optional, checks all if not specified)

OPTIONS:
    -h, --help              Show this help message
    -v, --verbose           Enable verbose output
    -j, --json              Output results in JSON format
    -t, --timeout           Connection timeout in seconds (default: 30)
    -a, --check-all         Check all environments regardless of individual argument
    -c, --cluster-info      Path to cluster-info.txt file (default: test/data/cluster-info.txt)
    -o, --orgs-employees    Path to orgs_employees.yaml file (default: test/data/orgs_employees.yaml)

Examples:
    $0                              # Check all environments
    $0 hq-prod                      # Check specific environment
    $0 --json hq-test              # Output JSON format
    $0 --verbose --check-all       # Verbose check of all environments

Exit Codes:
    0  - All checks passed
    1  - Warnings found (degraded health)
    2  - Errors found (unhealthy)
    3  - Script configuration error
EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -j|--json)
            JSON_OUTPUT=true
            shift
            ;;
        -t|--timeout)
            TIMEOUT="$2"
            shift 2
            ;;
        -a|--check-all)
            CHECK_ALL=true
            shift
            ;;
        -c|--cluster-info)
            CLUSTER_INFO_FILE="$2"
            shift 2
            ;;
        -o|--orgs-employees)
            ORGS_EMPLOYEES_FILE="$2"
            shift 2
            ;;
        -*)
            log_error "Unknown option: $1"
            show_help
            exit 3
            ;;
        *)
            if [[ -z "$ENVIRONMENT" ]]; then
                ENVIRONMENT="$1"
            else
                log_error "Multiple environments specified. Please specify only one."
                exit 3
            fi
            shift
            ;;
    esac
done

# Health check functions
check_prerequisites() {
    log_check "Checking prerequisites..."
    
    # Check Python
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is not installed"
        return 1
    fi
    
    # Check CLI tool
    if [[ ! -f "cli.py" ]]; then
        log_error "CLI tool not found: cli.py"
        return 1
    fi
    
    # Check data files
    if [[ ! -f "$CLUSTER_INFO_FILE" ]]; then
        log_error "Cluster info file not found: $CLUSTER_INFO_FILE"
        return 1
    fi
    
    if [[ ! -f "$ORGS_EMPLOYEES_FILE" ]]; then
        log_error "Orgs employees file not found: $ORGS_EMPLOYEES_FILE"
        return 1
    fi
    
    log_success "Prerequisites check passed"
    return 0
}

check_configuration() {
    log_check "Checking configuration integrity..."
    
    local errors=0
    
    # Check global config
    if [[ ! -d "config/global" ]]; then
        log_error "Global config directory not found"
        ((errors++))
    fi
    
    if [[ ! -f "config/global/rbac_mappings.yaml" ]]; then
        log_error "RBAC mappings file not found"
        ((errors++))
    fi
    
    # Validate YAML syntax
    if ! python3 -c "
import yaml
try:
    with open('config/global/rbac_mappings.yaml', 'r') as f:
        yaml.safe_load(f)
except Exception as e:
    print(f'YAML syntax error: {e}')
    exit(1)
" 2>/dev/null; then
        log_error "Invalid YAML syntax in rbac_mappings.yaml"
        ((errors++))
    fi
    
    if [[ $errors -eq 0 ]]; then
        log_success "Configuration integrity check passed"
        return 0
    else
        return 1
    fi
}

check_data_sources() {
    log_check "Checking data sources..."
    
    # Use Python to validate data sources
    if python3 -c "
import sys
sys.path.insert(0, 'src')

from parsers import ClusterInfoParser, OrgsEmployeesParser, DataSourceValidator

try:
    # Parse cluster info
    cluster_infos = ClusterInfoParser.parse_file('$CLUSTER_INFO_FILE')
    if not cluster_infos:
        print('ERROR: No cluster info entries found')
        sys.exit(1)
    
    # Parse department info
    dept_infos = OrgsEmployeesParser.parse_file('$ORGS_EMPLOYEES_FILE')
    if not dept_infos:
        print('ERROR: No department info found')
        sys.exit(1)
    
    # Validate data consistency
    errors = DataSourceValidator.validate_cluster_info(cluster_infos)
    errors.extend(DataSourceValidator.validate_department_info(dept_infos))
    
    if errors:
        print('ERROR: Data validation failed:')
        for error in errors:
            print(f'  - {error}')
        sys.exit(1)
    
    print(f'SUCCESS: Found {len(cluster_infos)} cluster entries and {len(dept_infos)} departments')
    
except Exception as e:
    print(f'ERROR: {e}')
    sys.exit(1)
"; then
        log_success "Data sources check passed"
        return 0
    else
        log_error "Data sources check failed"
        return 1
    fi
}

check_environment_health() {
    local env="$1"
    log_check "Checking environment health: $env"
    
    # Check if environment config exists
    if [[ ! -d "config/$env" ]]; then
        log_error "Environment configuration not found: $env"
        return 1
    fi
    
    # Check API key availability
    local api_key_var="GRAFANA_$(echo "$env" | tr '[:lower:]' '[:upper:]' | tr '-' '_')_API_KEY"
    if [[ -z "${!api_key_var}" ]]; then
        log_warning "API key not configured for $env: $api_key_var"
    fi
    
    # Test configuration validation
    if timeout "$TIMEOUT" python3 cli.py --env "$env" validate \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE" 2>/dev/null; then
        log_success "Environment $env configuration is valid"
    else
        log_error "Environment $env configuration validation failed"
        return 1
    fi
    
    # Test Grafana connectivity (if API key is available)
    if [[ -n "${!api_key_var}" ]]; then
        if timeout "$TIMEOUT" python3 -c "
import sys
sys.path.insert(0, 'src')
from rbac_manager import RBACManager

try:
    rbac_manager = RBACManager('config')
    result = rbac_manager.test_grafana_connection('$env')
    
    if result['status'] == 'connected':
        print(f'✅ Connected to Grafana')
        if 'version' in result:
            print(f'  Version: {result[\"version\"]}')
        sys.exit(0)
    else:
        print(f'❌ Connection failed: {result.get(\"error\", \"Unknown error\")}')
        sys.exit(1)
        
except Exception as e:
    print(f'❌ Connection test failed: {e}')
    sys.exit(1)
" 2>/dev/null; then
            log_success "Grafana connectivity test passed for $env"
        else
            log_warning "Grafana connectivity test failed for $env"
        fi
    else
        log_warning "Skipping connectivity test for $env (no API key)"
    fi
    
    return 0
}

check_sync_status() {
    local env="$1"
    log_check "Checking sync status for: $env"
    
    # Check API key availability first
    local api_key_var="GRAFANA_$(echo "$env" | tr '[:lower:]' '[:upper:]' | tr '-' '_')_API_KEY"
    if [[ -z "${!api_key_var}" ]]; then
        log_warning "Cannot check sync status for $env: API key not configured"
        return 0
    fi
    
    # Get sync status
    if timeout "$TIMEOUT" python3 cli.py --env "$env" status \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE" 2>/dev/null >/dev/null; then
        log_success "Sync status check passed for $env"
        
        if [[ $VERBOSE == true ]]; then
            python3 cli.py --env "$env" status \
                --cluster-info "$CLUSTER_INFO_FILE" \
                --orgs-employees "$ORGS_EMPLOYEES_FILE" 2>/dev/null || true
        fi
    else
        log_warning "Sync status check failed for $env"
    fi
    
    return 0
}

# Generate JSON report
generate_json_report() {
    local environments=("$@")
    
    cat << EOF
{
  "timestamp": "$(date -u '+%Y-%m-%dT%H:%M:%SZ')",
  "overall_status": "$HEALTH_STATUS",
  "environments_checked": [$(printf '"%s",' "${environments[@]}" | sed 's/,$//')],
  "issues": [$(printf '"%s",' "${HEALTH_ISSUES[@]}" | sed 's/,$//')],
  "warnings": [$(printf '"%s",' "${HEALTH_WARNINGS[@]}" | sed 's/,$//')],
  "checks": {
    "prerequisites": "$(check_prerequisites >/dev/null 2>&1 && echo "passed" || echo "failed")",
    "configuration": "$(check_configuration >/dev/null 2>&1 && echo "passed" || echo "failed")",
    "data_sources": "$(check_data_sources >/dev/null 2>&1 && echo "passed" || echo "failed")"
  }
}
EOF
}

# Main health check function
main() {
    local environments=()
    
    # Determine which environments to check
    if [[ $CHECK_ALL == true ]] || [[ -z "$ENVIRONMENT" ]]; then
        # Check all available environments
        for env_dir in config/*/; do
            if [[ -d "$env_dir" && "$env_dir" != "config/global/" && "$env_dir" != "config/docker/" ]]; then
                env_name=$(basename "$env_dir")
                environments+=("$env_name")
            fi
        done
    else
        # Check specific environment
        environments=("$ENVIRONMENT")
    fi
    
    if [[ ${#environments[@]} -eq 0 ]]; then
        log_error "No environments found to check"
        exit 3
    fi
    
    if [[ $JSON_OUTPUT == false ]]; then
        log_info "Starting health check for environments: ${environments[*]}"
        echo
    fi
    
    # Run basic checks
    check_prerequisites
    check_configuration
    check_data_sources
    
    # Check each environment
    for env in "${environments[@]}"; do
        if [[ $JSON_OUTPUT == false ]]; then
            echo
            log_info "Checking environment: $env"
            echo "----------------------------------------"
        fi
        
        check_environment_health "$env"
        check_sync_status "$env"
    done
    
    # Output results
    if [[ $JSON_OUTPUT == true ]]; then
        generate_json_report "${environments[@]}"
    else
        echo
        echo "========================================"
        echo "Health Check Summary"
        echo "========================================"
        echo "Overall Status: $HEALTH_STATUS"
        echo "Environments Checked: ${environments[*]}"
        
        if [[ ${#HEALTH_ISSUES[@]} -gt 0 ]]; then
            echo
            echo "Issues Found:"
            for issue in "${HEALTH_ISSUES[@]}"; do
                echo "  ❌ $issue"
            done
        fi
        
        if [[ ${#HEALTH_WARNINGS[@]} -gt 0 ]]; then
            echo
            echo "Warnings:"
            for warning in "${HEALTH_WARNINGS[@]}"; do
                echo "  ⚠️  $warning"
            done
        fi
        
        echo
        case $HEALTH_STATUS in
            healthy)
                log_success "All health checks passed! ✅"
                ;;
            warning)
                log_warning "Health checks completed with warnings ⚠️"
                ;;
            unhealthy)
                log_error "Health checks failed ❌"
                ;;
        esac
    fi
    
    # Set exit code based on health status
    case $HEALTH_STATUS in
        healthy)
            exit 0
            ;;
        warning)
            exit 1
            ;;
        unhealthy)
            exit 2
            ;;
    esac
}

# Run main function
main "$@"
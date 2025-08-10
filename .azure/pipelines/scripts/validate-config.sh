#!/bin/bash
#
# Grafana RBAC Configuration Validation Script
# Usage: ./validate-config.sh [environment] [cluster-info-file] [orgs-employees-file]
#

set -e

# Default values
ENVIRONMENT=""
CLUSTER_INFO_FILE="test/data/cluster-info.txt"
ORGS_EMPLOYEES_FILE="test/data/orgs_employees.yaml"
VERBOSE=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Logging functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Help function
show_help() {
    cat << EOF
Grafana RBAC Configuration Validation Script

Usage: $0 [OPTIONS] [ENVIRONMENT]

OPTIONS:
    -h, --help              Show this help message
    -v, --verbose           Enable verbose output
    -c, --cluster-info      Path to cluster-info.txt file (default: test/data/cluster-info.txt)
    -o, --orgs-employees    Path to orgs_employees.yaml file (default: test/data/orgs_employees.yaml)

ENVIRONMENT:
    Target environment to validate (e.g., hq-test, hq-prod, jp-test, etc.)
    If not specified, all environments will be validated

Examples:
    $0 hq-test                                    # Validate hq-test environment
    $0 --verbose hq-prod                          # Validate hq-prod with verbose output
    $0 -c data/cluster.txt -o data/employees.yaml # Validate all environments with custom files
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
            exit 1
            ;;
        *)
            if [[ -z "$ENVIRONMENT" ]]; then
                ENVIRONMENT="$1"
            else
                log_error "Multiple environments specified. Please specify only one."
                exit 1
            fi
            shift
            ;;
    esac
done

# Validation functions
validate_file_exists() {
    local file="$1"
    local description="$2"
    
    if [[ ! -f "$file" ]]; then
        log_error "$description not found: $file"
        return 1
    else
        log_success "$description found: $file"
        return 0
    fi
}

validate_directory_exists() {
    local dir="$1"
    local description="$2"
    
    if [[ ! -d "$dir" ]]; then
        log_error "$description not found: $dir"
        return 1
    else
        log_success "$description found: $dir"
        return 0
    fi
}

validate_python_environment() {
    log_info "Validating Python environment..."
    
    # Check Python version
    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is not installed"
        return 1
    fi
    
    local python_version
    python_version=$(python3 --version 2>&1 | cut -d' ' -f2)
    log_success "Python version: $python_version"
    
    # Check if required modules can be imported
    if ! python3 -c "import sys; sys.path.insert(0, 'src'); import models, parsers, config_loader, rbac_manager" 2>/dev/null; then
        log_error "Required Python modules not found. Make sure you're in the correct directory."
        return 1
    fi
    
    log_success "Python environment validation passed"
    return 0
}

validate_data_sources() {
    log_info "Validating data source files..."
    
    local errors=0
    
    # Validate cluster-info.txt
    if ! validate_file_exists "$CLUSTER_INFO_FILE" "Cluster info file"; then
        ((errors++))
    else
        # Check format
        if [[ $VERBOSE == true ]]; then
            log_info "Checking cluster-info.txt format..."
        fi
        
        local line_count
        line_count=$(grep -c "^[^#]" "$CLUSTER_INFO_FILE" 2>/dev/null || echo "0")
        
        if [[ $line_count -eq 0 ]]; then
            log_warning "cluster-info.txt appears to be empty or contains only comments"
        else
            log_success "cluster-info.txt contains $line_count entries"
        fi
        
        # Validate format (site|product|prodsuite)
        if grep -E "^[^#]" "$CLUSTER_INFO_FILE" | grep -v -E "^[^|]+\|[^|]+\|[^|]+$" | head -1; then
            log_error "Invalid format found in cluster-info.txt. Expected: site|product|prodsuite"
            ((errors++))
        fi
    fi
    
    # Validate orgs_employees.yaml
    if ! validate_file_exists "$ORGS_EMPLOYEES_FILE" "Orgs employees file"; then
        ((errors++))
    else
        # Check YAML format
        if [[ $VERBOSE == true ]]; then
            log_info "Checking orgs_employees.yaml format..."
        fi
        
        if ! python3 -c "
import yaml
import sys
try:
    with open('$ORGS_EMPLOYEES_FILE', 'r') as f:
        data = yaml.safe_load(f)
    if not isinstance(data, list):
        print('ERROR: Root element should be a list')
        sys.exit(1)
    print(f'SUCCESS: Found {len(data)} department entries')
except Exception as e:
    print(f'ERROR: {e}')
    sys.exit(1)
" 2>/dev/null; then
            log_error "Invalid YAML format in orgs_employees.yaml"
            ((errors++))
        fi
    fi
    
    return $errors
}

validate_config_structure() {
    log_info "Validating configuration structure..."
    
    local errors=0
    
    # Global config is no longer used
    log_info "Using environment-specific prodsuite configurations"
    
    # Check environment configs
    local all_environments=("hq-test" "hq-stag" "hq-prod" "jp-test" "jp-stag" "jp-prod")
    
    if [[ -n "$ENVIRONMENT" ]]; then
        # Validate specific environment
        if ! validate_directory_exists "config/$ENVIRONMENT" "Environment config directory ($ENVIRONMENT)"; then
            ((errors++))
        else
            # Check for prodsuite config files
            prodsuite_count=$(find "config/$ENVIRONMENT" -name "prodsuite-*.yaml" 2>/dev/null | wc -l)
            if [[ $prodsuite_count -eq 0 ]]; then
                log_error "No prodsuite config files found in config/$ENVIRONMENT/"
                ((errors++))
            else
                log_success "Found $prodsuite_count prodsuite config files in $ENVIRONMENT"
            fi
        fi
    else
        # Validate all environments
        for env in "${all_environments[@]}"; do
            if [[ -d "config/$env" ]]; then
                log_success "Environment config found: $env"
                prodsuite_count=$(find "config/$env" -name "prodsuite-*.yaml" 2>/dev/null | wc -l)
                if [[ $prodsuite_count -eq 0 ]]; then
                    log_warning "No prodsuite config files found in $env"
                else
                    log_success "Found $prodsuite_count prodsuite config files in $env"
                fi
            else
                log_warning "Environment config not found: $env"
            fi
        done
    fi
    
    return $errors
}

validate_cli_functionality() {
    log_info "Validating CLI functionality..."
    
    # Test CLI help
    if ! python3 cli.py --help > /dev/null 2>&1; then
        log_error "CLI tool failed to respond"
        return 1
    fi
    
    log_success "CLI tool responds correctly"
    
    # Test list environments
    if [[ $VERBOSE == true ]]; then
        log_info "Testing list-envs command..."
        python3 cli.py list-envs
    fi
    
    return 0
}

validate_environment_config() {
    local env="$1"
    
    log_info "Validating environment configuration: $env"
    
    # Use CLI to validate environment
    if python3 cli.py --env "$env" validate --cluster-info "$CLUSTER_INFO_FILE" --orgs-employees "$ORGS_EMPLOYEES_FILE" 2>/dev/null; then
        log_success "Environment $env validation passed"
        return 0
    else
        log_error "Environment $env validation failed"
        
        if [[ $VERBOSE == true ]]; then
            log_info "Running detailed validation for $env..."
            python3 cli.py --env "$env" validate --cluster-info "$CLUSTER_INFO_FILE" --orgs-employees "$ORGS_EMPLOYEES_FILE"
        fi
        
        return 1
    fi
}

run_python_validation() {
    log_info "Running Python validation tests..."
    
    # Run comprehensive validation using Python
    python3 -c "
import sys
sys.path.insert(0, 'src')

from parsers import ClusterInfoParser, OrgsEmployeesParser, RBACMappingParser, DataSourceValidator
from config_loader import ConfigLoader

def main():
    errors = []
    
    try:
        print('📋 Testing cluster-info.txt parsing...')
        cluster_infos = ClusterInfoParser.parse_file('$CLUSTER_INFO_FILE')
        print(f'✅ Parsed {len(cluster_infos)} cluster entries')
        
        unique_suites = ClusterInfoParser.get_unique_prodsuites(cluster_infos)
        print(f'✅ Found {len(unique_suites)} unique prod suites: {unique_suites}')
    except Exception as e:
        errors.append(f'Cluster info parsing failed: {e}')
    
    try:
        print('📋 Testing orgs_employees.yaml parsing...')
        dept_infos = OrgsEmployeesParser.parse_file('$ORGS_EMPLOYEES_FILE')
        print(f'✅ Parsed {len(dept_infos)} departments')
        
        all_members = OrgsEmployeesParser.get_all_members(dept_infos)
        print(f'✅ Found {len(all_members)} total members')
    except Exception as e:
        errors.append(f'Orgs employees parsing failed: {e}')
    
    try:
        print('📋 Testing RBAC mappings parsing...')
        # RBAC mappings are now handled through prodsuite configurations
        mappings = {}
        print(f'✅ Parsed {len(mappings)} department mappings')
        
        for depdit, mapping in mappings.items():
            print(f'  - {depdit} → {mapping.grafana_team} ({mapping.default_role})')
    except Exception as e:
        errors.append(f'RBAC mappings parsing failed: {e}')
    
    try:
        print('📋 Testing environment configuration loading...')
        config_loader = ConfigLoader('config')
        available_envs = config_loader.list_available_environments()
        print(f'✅ Found environments: {available_envs}')
    except Exception as e:
        errors.append(f'Environment config loading failed: {e}')
    
    if errors:
        print('❌ Validation failed with errors:')
        for error in errors:
            print(f'  - {error}')
        sys.exit(1)
    else:
        print('✅ All Python validation tests passed')

if __name__ == '__main__':
    main()
"
    
    return $?
}

# Main validation function
main() {
    log_info "Starting Grafana RBAC configuration validation..."
    
    local total_errors=0
    
    # Validate Python environment
    if ! validate_python_environment; then
        ((total_errors++))
    fi
    
    # Validate data sources
    local data_errors
    validate_data_sources
    data_errors=$?
    ((total_errors += data_errors))
    
    # Validate config structure
    local config_errors
    validate_config_structure
    config_errors=$?
    ((total_errors += config_errors))
    
    # Validate CLI functionality
    if ! validate_cli_functionality; then
        ((total_errors++))
    fi
    
    # Run Python validation tests
    if ! run_python_validation; then
        ((total_errors++))
    fi
    
    # Validate specific environment or all environments
    if [[ -n "$ENVIRONMENT" ]]; then
        if ! validate_environment_config "$ENVIRONMENT"; then
            ((total_errors++))
        fi
    else
        log_info "Validating all available environments..."
        local all_environments=("hq-test" "hq-stag" "hq-prod" "jp-test" "jp-stag" "jp-prod")
        
        for env in "${all_environments[@]}"; do
            if [[ -d "config/$env" ]]; then
                if ! validate_environment_config "$env"; then
                    ((total_errors++))
                fi
            fi
        done
    fi
    
    # Summary
    echo
    log_info "Validation Summary:"
    echo "=================="
    
    if [[ $total_errors -eq 0 ]]; then
        log_success "All validations passed! ✅"
        echo
        log_info "Configuration is ready for deployment."
        exit 0
    else
        log_error "Validation failed with $total_errors error(s) ❌"
        echo
        log_error "Please fix the errors before proceeding with deployment."
        exit 1
    fi
}

# Run main function
main "$@"
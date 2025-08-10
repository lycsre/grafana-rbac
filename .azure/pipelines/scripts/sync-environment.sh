#!/bin/bash
#
# Grafana RBAC Environment Sync Script
# Usage: ./sync-environment.sh [OPTIONS] ENVIRONMENT
#

set -e

# Default values
ENVIRONMENT=""
CLUSTER_INFO_FILE="test/data/cluster-info.txt"
ORGS_EMPLOYEES_FILE="test/data/orgs_employees.yaml"
DRY_RUN=false
VERBOSE=false
FORCE=false
SKIP_VALIDATION=false

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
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

log_step() {
    echo -e "${CYAN}[STEP]${NC} $1"
}

# Help function
show_help() {
    cat << EOF
Grafana RBAC Environment Sync Script

Usage: $0 [OPTIONS] ENVIRONMENT

REQUIRED:
    ENVIRONMENT             Target environment (hq-test, hq-stag, hq-prod, jp-test, jp-stag, jp-prod)

OPTIONS:
    -h, --help              Show this help message
    -d, --dry-run           Preview changes without applying them
    -v, --verbose           Enable verbose output
    -f, --force             Force sync even if validation warnings exist
    --skip-validation       Skip pre-sync validation (not recommended)
    -c, --cluster-info      Path to cluster-info.txt file (default: test/data/cluster-info.txt)
    -o, --orgs-employees    Path to orgs_employees.yaml file (default: test/data/orgs_employees.yaml)

Environment Variables:
    GRAFANA_\${ENV}_API_KEY   Grafana API key for the target environment
                            (e.g., GRAFANA_HQ_TEST_API_KEY for hq-test)

Examples:
    $0 hq-test                                    # Sync to hq-test environment
    $0 --dry-run hq-prod                          # Preview changes for hq-prod
    $0 --verbose --force hq-stag                  # Force sync with verbose output
    $0 -c data/cluster.txt -o data/emp.yaml jp-test  # Sync with custom data files

Exit Codes:
    0  - Success
    1  - General error
    2  - Validation failed
    3  - Environment not configured
    4  - API connection failed
    5  - Sync failed
EOF
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            show_help
            exit 0
            ;;
        -d|--dry-run)
            DRY_RUN=true
            shift
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -f|--force)
            FORCE=true
            shift
            ;;
        --skip-validation)
            SKIP_VALIDATION=true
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

# Validate required parameters
if [[ -z "$ENVIRONMENT" ]]; then
    log_error "Environment is required"
    show_help
    exit 1
fi

# Validate environment name
VALID_ENVIRONMENTS=("hq-test" "hq-stag" "hq-prod" "jp-test" "jp-stag" "jp-prod")
if [[ ! " ${VALID_ENVIRONMENTS[@]} " =~ " ${ENVIRONMENT} " ]]; then
    log_error "Invalid environment: $ENVIRONMENT"
    log_error "Valid environments: ${VALID_ENVIRONMENTS[*]}"
    exit 1
fi

# Check required files
check_files() {
    log_step "Checking required files..."
    
    local errors=0
    
    if [[ ! -f "$CLUSTER_INFO_FILE" ]]; then
        log_error "Cluster info file not found: $CLUSTER_INFO_FILE"
        ((errors++))
    fi
    
    if [[ ! -f "$ORGS_EMPLOYEES_FILE" ]]; then
        log_error "Orgs employees file not found: $ORGS_EMPLOYEES_FILE"
        ((errors++))
    fi
    
    if [[ ! -f "cli.py" ]]; then
        log_error "CLI tool not found: cli.py"
        ((errors++))
    fi
    
    if [[ ! -d "config/$ENVIRONMENT" ]]; then
        log_error "Environment configuration not found: config/$ENVIRONMENT"
        ((errors++))
        exit 3
    fi
    
    if [[ $errors -gt 0 ]]; then
        log_error "Required files missing. Cannot proceed."
        exit 1
    fi
    
    log_success "All required files found"
}

# Check API key
check_api_key() {
    log_step "Checking API key configuration..."
    
    # Convert environment name to uppercase and replace hyphens with underscores
    local api_key_var="GRAFANA_$(echo "$ENVIRONMENT" | tr '[:lower:]' '[:upper:]' | tr '-' '_')_API_KEY"
    
    if [[ -z "${!api_key_var}" ]]; then
        log_error "API key not configured: $api_key_var"
        log_error "Please set the environment variable: export $api_key_var=your_api_key"
        exit 4
    fi
    
    log_success "API key configured: $api_key_var"
}

# Pre-sync validation
pre_sync_validation() {
    if [[ $SKIP_VALIDATION == true ]]; then
        log_warning "Skipping pre-sync validation as requested"
        return 0
    fi
    
    log_step "Running pre-sync validation..."
    
    # Run configuration validation
    if python3 cli.py --env "$ENVIRONMENT" validate \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE"; then
        log_success "Pre-sync validation passed"
        return 0
    else
        log_error "Pre-sync validation failed"
        
        if [[ $FORCE == true ]]; then
            log_warning "Continuing with sync despite validation errors (--force specified)"
            return 0
        else
            log_error "Use --force to proceed despite validation errors, or fix the issues first"
            exit 2
        fi
    fi
}

# Test Grafana connectivity
test_connectivity() {
    log_step "Testing Grafana connectivity for $ENVIRONMENT..."
    
    # Try to connect to Grafana and get basic info
    if python3 -c "
import sys
sys.path.insert(0, 'src')
from rbac_manager import RBACManager

rbac_manager = RBACManager('config')
result = rbac_manager.test_grafana_connection('$ENVIRONMENT')

if result['status'] == 'connected':
    print('✅ Connection successful')
    if 'version' in result:
        print(f'  Grafana version: {result[\"version\"]}')
    sys.exit(0)
else:
    print('❌ Connection failed')
    if 'error' in result:
        print(f'  Error: {result[\"error\"]}')
    sys.exit(1)
"; then
        log_success "Grafana connectivity test passed"
        return 0
    else
        log_error "Grafana connectivity test failed"
        return 1
    fi
}

# Show sync plan
show_sync_plan() {
    log_step "Generating sync plan for $ENVIRONMENT..."
    
    echo
    echo "==============================================="
    echo "Sync Plan for Environment: $ENVIRONMENT"
    echo "==============================================="
    echo "Cluster Info File: $CLUSTER_INFO_FILE"
    echo "Orgs Employees File: $ORGS_EMPLOYEES_FILE"
    echo "Dry Run: $DRY_RUN"
    echo "Verbose: $VERBOSE"
    echo "Force: $FORCE"
    echo
    
    # Show mappings for this environment
    log_info "Current RBAC mappings:"
    python3 cli.py --env "$ENVIRONMENT" show-mappings 2>/dev/null || log_warning "Could not retrieve mappings"
    
    echo
    
    # Show diff if possible
    log_info "Changes to be applied:"
    if python3 cli.py --env "$ENVIRONMENT" diff \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE" 2>/dev/null; then
        echo
    else
        log_warning "Could not generate diff (this is normal for new environments)"
        echo
    fi
}

# Execute dry run
execute_dry_run() {
    log_step "Executing dry-run sync for $ENVIRONMENT..."
    
    if python3 cli.py --env "$ENVIRONMENT" sync \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE" \
        --dry-run; then
        log_success "Dry-run completed successfully"
        return 0
    else
        log_error "Dry-run failed"
        return 1
    fi
}

# Execute actual sync
execute_sync() {
    log_step "Executing actual sync for $ENVIRONMENT..."
    
    local start_time
    start_time=$(date +%s)
    
    if python3 cli.py --env "$ENVIRONMENT" sync \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE"; then
        
        local end_time
        end_time=$(date +%s)
        local duration=$((end_time - start_time))
        
        log_success "Sync completed successfully in ${duration} seconds"
        return 0
    else
        log_error "Sync failed"
        return 1
    fi
}

# Post-sync verification
post_sync_verification() {
    log_step "Running post-sync verification for $ENVIRONMENT..."
    
    # Check sync status
    if python3 cli.py --env "$ENVIRONMENT" status \
        --cluster-info "$CLUSTER_INFO_FILE" \
        --orgs-employees "$ORGS_EMPLOYEES_FILE"; then
        log_success "Post-sync verification passed"
        return 0
    else
        log_warning "Post-sync verification completed with warnings"
        return 1
    fi
}

# Generate sync report
generate_report() {
    log_step "Generating sync report for $ENVIRONMENT..."
    
    local report_file="sync-report-${ENVIRONMENT}-$(date +%Y%m%d-%H%M%S).md"
    
    cat > "$report_file" << EOF
# Grafana RBAC Sync Report

**Environment:** $ENVIRONMENT  
**Date:** $(date -u '+%Y-%m-%d %H:%M:%S UTC')  
**Dry Run:** $DRY_RUN  
**Cluster Info:** $CLUSTER_INFO_FILE  
**Orgs Employees:** $ORGS_EMPLOYEES_FILE  

## Pre-Sync Status

EOF

    # Add pre-sync status if available
    if [[ $DRY_RUN == false ]]; then
        echo "## Post-Sync Status" >> "$report_file"
        echo "" >> "$report_file"
        echo '```' >> "$report_file"
        python3 cli.py --env "$ENVIRONMENT" status \
            --cluster-info "$CLUSTER_INFO_FILE" \
            --orgs-employees "$ORGS_EMPLOYEES_FILE" >> "$report_file" 2>&1 || echo "Status check failed" >> "$report_file"
        echo '```' >> "$report_file"
    fi
    
    log_success "Sync report generated: $report_file"
    
    if [[ $VERBOSE == true ]]; then
        log_info "Report content:"
        cat "$report_file"
    fi
}

# Main execution function
main() {
    log_info "Starting Grafana RBAC sync for environment: $ENVIRONMENT"
    
    if [[ $DRY_RUN == true ]]; then
        log_info "Running in DRY-RUN mode - no changes will be applied"
    fi
    
    # Step 1: Check files
    check_files
    
    # Step 2: Check API key
    check_api_key
    
    # Step 3: Pre-sync validation
    if ! pre_sync_validation; then
        exit 2
    fi
    
    # Step 4: Test connectivity
    if ! test_connectivity; then
        exit 4
    fi
    
    # Step 5: Show sync plan
    if [[ $VERBOSE == true ]]; then
        show_sync_plan
    fi
    
    # Step 6: Execute sync
    if [[ $DRY_RUN == true ]]; then
        if ! execute_dry_run; then
            exit 5
        fi
    else
        # First run dry-run
        log_info "Running dry-run before actual sync..."
        if ! execute_dry_run; then
            log_error "Dry-run failed, aborting actual sync"
            exit 5
        fi
        
        # Then run actual sync
        if ! execute_sync; then
            exit 5
        fi
        
        # Post-sync verification
        post_sync_verification
    fi
    
    # Step 7: Generate report
    generate_report
    
    # Success!
    echo
    log_success "================================"
    if [[ $DRY_RUN == true ]]; then
        log_success "DRY-RUN COMPLETED SUCCESSFULLY"
    else
        log_success "SYNC COMPLETED SUCCESSFULLY"
    fi
    log_success "Environment: $ENVIRONMENT"
    log_success "================================"
    
    exit 0
}

# Trap for cleanup
cleanup() {
    log_info "Cleaning up..."
    # Add any cleanup operations here
}

trap cleanup EXIT

# Run main function
main "$@"